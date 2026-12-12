"""Small RA2 1.006 trainer; patch references attributed in accompanying notice."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import struct
import time
import os
import winsound
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
"""Single-player RA2 sidebar ordering for the trainer's verified 1.006 build."""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import struct
import time



# Sidebar type, lifetime production counter, type list and player factory slots.
UNIT_TYPES = {16: (0x54c0, 0xa40350, (0x52dc,)),
              40: (0x54b0, 0xa35d48, (0x52e0, 0x52e4)),
              3: (0x54d0, 0xa3d278, (0x52d8,))}
user = ctypes.windll.user32

@dataclass
class Pending:
    goal: int
    last_count: int
    last_frame: int
    expires: float
    next_try: float

class Orders:
    """Reconcile physical orders with the number already admitted by the game."""
    def __init__(self):
        self.pending = {}
        self.hover = None
        self.left = False

    def press(self, key, before, count, shift, now, frame):
        order = self.pending.get(key)
        goal = (order.goal if order else before) + (5 if shift else 1)
        self.pending[key] = Pending(goal, count, frame, now + 8, now + .22)

    def needs_click(self, key, count, now, frame):
        order = self.pending.get(key)
        if order is None:
            return False
        if now > order.expires:
            del self.pending[key]
            return False
        # The completed object can briefly appear in both the factory and the
        # lifetime total. Keep the target across the whole burst of input.
        if count != order.last_count:
            order.last_count = count
            order.next_try = max(order.next_try, now + .15)
        if count >= order.goal:
            return False
        # Wait for simulation progress, including time to consume the previous click.
        if now < order.next_try or frame - order.last_frame < 6:
            return False
        order.next_try = now + .30
        order.last_frame = frame
        return True

def u32(t, address):
    return struct.unpack('<I', t.read(address, 4))[0]

def vec_item(t, address, index):
    ptr, size = struct.unpack('<II', t.read(address + 4, 8))
    if not ptr or index >= size or size > 8192:
        return 0
    return u32(t, ptr + index * 4)

def cameo(t, x, y, width, height):
    tab = u32(t, 0x8373b8)
    if tab not in (2, 3):
        return None
    sx, sy, sw, sh = struct.unpack('<4i', t.read(0x839620, 16))
    left, top, pitch, step = struct.unpack('<4i', t.read(0xabcd60, 16))
    if (width, height) != (sx + sw, sy + sh) or pitch not in (63, 64) or step != 50:
        return None
    col, dx = divmod(x-left, pitch)
    row, dy = divmod(y-top-1, step)
    rows = (height-top-(26 if pitch == 63 else 18)-7)//step
    if col not in (0, 1) or not 0 <= row < rows or dx >= 60 or dy >= 48:
        return None
    strip = 0x8324e0 + 0x1540 + tab * 0xe64
    first, scrolling, slide, _, length = struct.unpack('<5i', t.read(strip+0x40, 20))
    index = (first + row) * 2 + col
    if scrolling or slide or not 0 <= index < length <= 75:
        return None
    unit, kind, _, attached = struct.unpack('<4I', t.read(strip+0x54+48*index, 16))
    if kind not in UNIT_TYPES:
        return None
    return kind, unit, attached

def admitted(t, house, kind, unit, attached):
    counter, types, slots = UNIT_TYPES[kind]
    model = vec_item(t, types, unit)
    if not model:
        raise ValueError('Unit type unavailable')
    built = vec_item(t, house + counter, unit)
    total = built
    busy = False
    for slot in slots:
        factory = u32(t, house+slot)
        if not factory:
            continue
        state = t.read(factory+0x24, 0x49)
        if struct.unpack_from('<I', state, 0x44)[0] != house:
            raise ValueError('Production owner changed')
        data, capacity = struct.unpack_from('<II', state, 0x1c)
        length, = struct.unpack_from('<I', state, 0x28)
        if not (length <= capacity <= 4096) or (length and not data):
            raise ValueError('Production queue changed')
        if length:
            total += struct.unpack(f'<{length}I',t.read(data,length*4)).count(model)
        if factory == attached and struct.unpack_from('<I',state,0x30)[0]:
            total += 1
            busy = struct.unpack_from('<i',state)[0] >= 54 or bool(state[0x48])
    return total, busy

class SidebarOrders(Orders):
    def __init__(self):
        super().__init__()
        self.context = None

    def clear(self):
        self.pending.clear()
        self.hover = None
        self.context = None

    def poll(self, target):
        down = lambda vk: bool(user.GetAsyncKeyState(vk) & 0x8000)
        left = down(1)
        pressed, self.left = left and not self.left, left
        hwnd = user.GetForegroundWindow()
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not target or pid.value != target.pid or down(2) or down(17) or down(18):
            self.clear()
            return
        pt, rect = wintypes.POINT(), wintypes.RECT()
        if not user.GetCursorPos(ctypes.byref(pt)) or user.WindowFromPoint(pt) != hwnd:
            self.clear()
            return
        user.ScreenToClient(hwnd, ctypes.byref(pt))
        user.GetClientRect(hwnd, ctypes.byref(rect))
        # Avoid scanning the game's production state while the cursor is on the map.
        if pt.x < rect.right-168 or not 227 <= pt.y < rect.bottom-20:
            self.hover = None
            return
        if (u32(target, 0xa3d298) != 5 or target.read(0xa40958, 1) != b'\x01'
                or u32(target, 0xa40d48) != 0):
            self.clear()
            return
        house = target.player_house()
        frame = u32(target, 0xa40d2c)
        if self.context and (self.context[:2] != (target.pid,house) or frame < self.context[2]):
            self.clear()
        self.context = (target.pid,house,frame)
        icon = cameo(target, pt.x, pt.y, rect.right, rect.bottom)
        if not icon:
            self.hover = None
            return
        kind, unit, attached = icon
        key = (kind,unit)
        now = time.monotonic()
        self.pending = {k:o for k,o in self.pending.items() if now <= o.expires}
        count, busy = admitted(target, house, *icon)
        before = self.hover[1] if self.hover and self.hover[0] == key else count
        if pressed:
            self.press(key,before,count,down(16),now,frame)
        self.hover = key,count
        if not left and not busy and self.needs_click(key,count,now,frame):
            # cnc-ddraw uses the last mouse-move coordinates for sidebar hit testing.
            point = (pt.y << 16) | pt.x
            if user.GetForegroundWindow() == hwnd:
                for message, buttons in ((0x200,0),(0x201,1),(0x202,0)):
                    if not user.PostMessageW(hwnd,message,buttons,point):
                        self.clear()
                        break

"""Gameplay commands for the original single-player RA2 1.006 simulation."""
import struct

INFANTRY = 0x7a3540
VEHICLE = 0x7addf8
AIRCRAFT = 0x79b12c
BUILDING = 0x79cbbc
UNIT_LISTS = {INFANTRY: 0xa35e48, VEHICLE: 0x866198, AIRCRAFT: 0xa40398}
TYPE_LISTS = (0xa35cd8, 0xa40350, 0xa35d48, 0xa3d278)
FACTORIES = {b'GAPILE': INFANTRY, b'NAHAND': INFANTRY,
             b'GAWEAP': VEHICLE, b'NAWEAP': VEHICLE}
UNLIMITED = 0x7fffffff

def number(game, address):
    return int.from_bytes(game.read(address, 4), 'little')

def objects(game, address):
    buf = game.read(address, 20)
    array, capacity = struct.unpack_from('<Ii', buf, 4)
    count, = struct.unpack_from('<i', buf, 16)
    if not 0 <= count <= capacity <= 65536 or (count and not array):
        raise ValueError('Game list is changing. Try again.')
    return struct.unpack(f'<{count}I', game.read(array, count * 4)) if count else ()

class FieldCommands:
    def __init__(self, game):
        self.game = game
        self.context = None
        self.rapid = {}
        self.factories = {}
        self.limits = {}

    @property
    def active(self):
        return bool(self.rapid or self.factories or self.limits)

    def match(self):
        g = self.game
        if number(g,0xa3d298) != 5 or g.read(0xa40958,1) != b'\1':
            raise ValueError('Start a single-player Skirmish first.')
        context = (g.player_house(), number(g,0xa3d290))
        frame = number(g,0xa40d2c)
        if self.context and (self.context[:2] != context or frame < self.context[2]):
            self.reset()
        self.context = (*context,frame)
        return self.context

    def selected(self, house, allowed):
        result = {}
        for p in objects(self.game,0xa40c60):
            if not p:
                continue
            kind = number(self.game,p)
            if kind in allowed and number(self.game,p+0x1b4) == house:
                result[p] = (kind,number(self.game,p+0x10))
        return result

    def toggle_selection(self, name):
        house,scenario,_ = self.match()
        if name == 'Rapid fire':
            chosen = self.selected(house,UNIT_LISTS)
            table = self.rapid
        elif name == 'Veteran factory':
            chosen = self.selected(house,(BUILDING,))
            table = self.factories
            for p in list(chosen):
                model = number(self.game,p+0x418)
                tag = self.game.read(model+0x24,16).split(b'\0')[0]
                if tag not in FACTORIES:
                    del chosen[p]
                else:
                    chosen[p] += (FACTORIES[tag],number(self.game,scenario+0x214))
        else:
            raise ValueError('Unknown command.')
        if not chosen:
            raise ValueError('Select your barracks or war factory.' if table is self.factories else 'Select your combat units.')
        enable = any(p not in table or table[p][:2] != ident[:2] for p,ident in chosen.items())
        for p,ident in chosen.items():
            if enable:
                if p not in table or table[p][:2] != ident[:2]:
                    table[p] = ident
            else:
                table.pop(p,None)
        return f'{name} {"ON" if enable else "OFF"} for {len(chosen)} selected.'

    def set_limits(self, enable):
        if not enable:
            self.restore_limits()
            return
        house,_,_ = self.match()
        if self.limits:
            return
        g = self.game
        try:
            for vector in TYPE_LISTS:
                for p in objects(g,vector):
                    current = g.read(p+0x388,4)
                    if current != struct.pack('<i',UNLIMITED):
                        self.limits[p] = (vector,number(g,p+0x10),current)
                        g.write(p+0x388,struct.pack('<i',UNLIMITED))
            g.write(house+0x144,b'\x01')
        except (ValueError,OSError):
            self.restore_limits()
            raise

    def restore_limits(self):
        if not self.limits:
            return
        g = self.game
        live = {vector:set(objects(g,vector)) for vector in TYPE_LISTS}
        for p,(vector,uid,value) in list(self.limits.items()):
            if p in live[vector] and number(g,p+0x10)==uid and number(g,p+0x388)==UNLIMITED:
                g.write(p+0x388,value)
            del self.limits[p]
        if self.context and number(g,0xa35db4)==self.context[0]:
            g.write(self.context[0]+0x144,b'\x01')

    def reset(self):
        self.rapid.clear()
        self.factories.clear()
        self.restore_limits()
        self.context = None

    def tick(self):
        if not self.active:
            return
        house,_,_ = self.match()
        if not self.rapid and not self.factories:
            return
        g = self.game
        kinds = {v[0] for v in self.rapid.values()} | {v[2] for v in self.factories.values()}
        live = {kind:set(objects(g,UNIT_LISTS[kind])) for kind in kinds}
        for p,(kind,uid) in list(self.rapid.items()):
            if p not in live[kind]:
                del self.rapid[p]
                continue
            state = g.read(p,0x250)
            if (struct.unpack_from('<I',state,0x10)[0] != uid or
                struct.unpack_from('<I',state,0x1b4)[0] != house or
                struct.unpack_from('<I',state)[0] != kind):
                del self.rapid[p]
                continue
            start,_,delay = struct.unpack_from('<iii',state,0x244)
            if start >= 0 and delay > 1:
                g.write(p+0x24c,struct.pack('<i',1))
        if not self.factories:
            return
        buildings = set(objects(g,0xa40af8))
        for p,(_,uid,kind,born_after) in list(self.factories.items()):
            if (p not in buildings or number(g,p+0x10) != uid or
                    number(g,p+0x1b4) != house):
                del self.factories[p]
                continue
            # The native exit routine establishes a direct radio link to the
            # departing soldier or vehicle, including when another factory took over.
            links,capacity = struct.unpack('<Ii',g.read(p+0xcc,8))
            if not links or not 0 < capacity <= 64:
                continue
            for (child,) in struct.iter_unpack('<I',g.read(links,capacity*4)):
                if (child not in live[kind] or number(g,child+0x10) <= born_after
                        or number(g,child+0x1b4) != house):
                    continue
                rank, = struct.unpack('<d',g.read(child+0x118,8))
                if 0 <= rank < 2:
                    g.write(child+0x118,struct.pack('<d',2))


K = C.WinDLL('kernel32', use_last_error=True)
INVALID = C.c_void_p(-1).value
EXPECTED_HASH = '0a279098555fa593aaa66b5d6041ed7215bb097a9142fc72b0db0cf9785861e5'
BASE = 0x400000
PATCHES = {
    'Free spending': [(0x4e53a9, bytes.fromhex('2b c7'), bytes.fromhex('eb 58'))],
    'Build beyond base': [(0x49bc1c, bytes.fromhex('0f 84 c4 01 00 00'), b'\x90'*6), (0x49bc2a, bytes.fromhex('0f 84 b6 01 00 00'), b'\x90'*6)],
    'Reveal map': [(0x4f2ff8, bytes.fromhex('74 4a'), b'\x90'*2)],
    'Radar always on': [(0x4f2f1a, bytes.fromhex('74 49'), b'\x90'*2), (0x632f39, bytes.fromhex('75 5d'), b'\x90'*2)],
}
DESCRIPTIONS = {
 'All factions': 'Unlock units, defenses and superweapon buildings from all factions in Skirmish.',
 'Unlimited energy': 'Keep your base fully powered. Turn off to recalculate its normal supply.',
 'Free spending': 'Spending does not reduce credits. May also affect computer players.',
 'Build beyond base': 'Allows structures outside normal base range. Placement rules still apply.',
 'Reveal map': 'Reveals the map while you own a structure.',
 'Radar always on': 'Keeps the radar available without its usual requirements.',
 'Instant buildings': 'Make your structures and defenses ready to place as soon as funds are available.',
 'Instant units': 'Skirmish: click a unit to order one, or Shift-click for five. Keep the pointer over its icon while the queue fills.',
 'Build limit off': 'Lift per-type quantity caps for this Skirmish, including computer players. Turn off to restore them.',
}

class PROCESSENTRY32(C.Structure):
    _fields_ = [('dwSize',W.DWORD),('cntUsage',W.DWORD),('th32ProcessID',W.DWORD),('th32DefaultHeapID',C.c_size_t),('th32ModuleID',W.DWORD),('cntThreads',W.DWORD),('th32ParentProcessID',W.DWORD),('pcPriClassBase',C.c_long),('dwFlags',W.DWORD),('szExeFile',W.WCHAR*260)]
class MODULEENTRY32(C.Structure):
    _fields_ = [('dwSize',W.DWORD),('th32ModuleID',W.DWORD),('th32ProcessID',W.DWORD),('GlblcntUsage',W.DWORD),('ProccntUsage',W.DWORD),('modBaseAddr',C.c_void_p),('modBaseSize',W.DWORD),('hModule',C.c_void_p),('szModule',W.WCHAR*256),('szExePath',W.WCHAR*260)]

def api(name, restype, *args):
    f = getattr(K, name); f.restype = restype; f.argtypes = list(args); return f
snapshot = api('CreateToolhelp32Snapshot', C.c_void_p, W.DWORD,W.DWORD)
first_process = api('Process32FirstW',W.BOOL,C.c_void_p,C.POINTER(PROCESSENTRY32))
next_process = api('Process32NextW',W.BOOL,C.c_void_p,C.POINTER(PROCESSENTRY32))
first_module = api('Module32FirstW',W.BOOL,C.c_void_p,C.POINTER(MODULEENTRY32))
close_handle = api('CloseHandle',W.BOOL,C.c_void_p)
open_process = api('OpenProcess',C.c_void_p,W.DWORD,W.BOOL,W.DWORD)
read_memory = api('ReadProcessMemory',W.BOOL,C.c_void_p,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t))
write_memory = api('WriteProcessMemory',W.BOOL,C.c_void_p,C.c_void_p,C.c_void_p,C.c_size_t,C.POINTER(C.c_size_t))
protect = api('VirtualProtectEx',W.BOOL,C.c_void_p,C.c_void_p,C.c_size_t,W.DWORD,C.POINTER(W.DWORD))
flush = api('FlushInstructionCache',W.BOOL,C.c_void_p,C.c_void_p,C.c_size_t)
exit_code = api('GetExitCodeProcess',W.BOOL,C.c_void_p,C.POINTER(W.DWORD))

def processes():
    h = snapshot(2,0)
    if h == INVALID: raise C.WinError(C.get_last_error())
    try:
        entry=PROCESSENTRY32(); entry.dwSize=C.sizeof(entry); found=[]
        ok=first_process(h,C.byref(entry))
        while ok:
            if entry.szExeFile.lower() == 'game.exe': found.append(entry.th32ProcessID)
            ok=next_process(h,C.byref(entry))
        return found
    finally: close_handle(h)

class Target:
    def __init__(self, pid):
        self.fast_units=False
        self.fast_originals={}
        self.fast_buildings=False
        self.energy_house = None
        self.faction_house = None
        snap=snapshot(0x08|0x10,pid)
        if snap == INVALID: raise C.WinError(C.get_last_error())
        try:
            module=MODULEENTRY32(); module.dwSize=C.sizeof(module)
            if not first_module(snap,C.byref(module)): raise C.WinError(C.get_last_error())
            self.path=module.szExePath; self.base=module.modBaseAddr
        finally: close_handle(snap)
        with open(self.path,'rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
        if digest != EXPECTED_HASH: raise ValueError('This game.exe does not match the verified installed version. No changes were made.')
        self.handle=open_process(0x0008|0x0010|0x0020|0x0400,False,pid)
        if not self.handle: raise C.WinError(C.get_last_error())
        self.pid=pid
        self.field = FieldCommands(self)
    def close(self):
        if self.handle:
            try: self.field.reset()
            except (ValueError,OSError): pass
            if self.faction_house is not None:
                try: self.set_factions(False)
                except (ValueError, OSError): pass
            try: self.set_energy(False)
            except (ValueError, OSError): pass
            try: self.set_fast_units(False)
            except Exception: pass
            close_handle(self.handle); self.handle=None
    def alive(self):
        code=W.DWORD()
        return bool(self.handle and exit_code(self.handle,C.byref(code)) and code.value == 259)
    def add_credits(self, amount=25000):
        if not self.alive(): raise ValueError('Game is not connected.')
        ptr=struct.unpack('<I',self.read(self.base + 0xA35DB4 - BASE,4))[0]
        if ptr < 0x10000 or ptr > 0xff000000: raise ValueError('Start a match before adding credits.')
        vtable=struct.unpack('<I',self.read(ptr,4))[0]
        if vtable != self.base + 0x7a2de0 - BASE: raise ValueError('Player data is not ready. No credits were changed.')
        address=ptr+0x24c
        credits=struct.unpack('<i',self.read(address,4))[0]
        if not 0 <= credits <= 100000000: raise ValueError('Unexpected credit value; no change was made.')
        self.write(address,struct.pack('<i',credits+amount))
        return credits+amount
    def player_house(self):
        ptr=struct.unpack('<I',self.read(self.base+0xA35DB4-BASE,4))[0]
        if ptr < 0x10000 or ptr > 0xff000000: raise ValueError('Start a match first.')
        vtable=struct.unpack('<I',self.read(ptr,4))[0]
        if vtable != self.base+0x7a2de0-BASE: raise ValueError('Player data is not ready.')
        return ptr
    def set_energy(self, enabled):
        if enabled:
            house = self.player_house()
            self.maintain_energy(house)
            self.energy_house = house
        elif self.energy_house is not None:
            house, self.energy_house = self.energy_house, None
            if self.player_house() == house:
                self.write(house+0x5668, b'\x01')

    def faction_slot(self):
        if self.read(self.base+0xa3d298-BASE, 4) != struct.pack('<i', 5):
            raise ValueError('Start a single-player Skirmish to use All factions.')
        house = self.player_house()
        vector = self.read(self.base+0xa35cd8-BASE, 20)
        entries, capacity = struct.unpack_from('<Ii', vector, 4)
        count, = struct.unpack_from('<i', vector, 16)
        if not entries or not 0 < count <= capacity <= 4096:
            raise ValueError('The building list is not ready.')
        types = struct.unpack(f'<{count}I', self.read(entries, count*4))
        for index in reversed(range(count)):
            entry = types[index]
            if entry and self.read(entry+0x24, 9) == b'RA2AFKEY\0':
                break
        else:
            raise ValueError('This match uses older rules. Start a new Skirmish from the updated All-factions launcher.')
        counts, length = struct.unpack('<Ii', self.read(house+0x5464, 8))
        if not counts or not index < length <= 8192:
            raise ValueError('Build a barracks or war factory first.')
        return house, counts + 4*index

    def set_factions(self, enabled):
        if not enabled and self.faction_house is None:
            return
        house, slot = self.faction_slot()
        if not enabled and house != self.faction_house:
            self.faction_house = None
            return
        previous = self.read(slot, 4)
        if previous not in (bytes(4), struct.pack('<i', 1)):
            raise ValueError('Unexpected faction access state.')
        self.write(slot, struct.pack('<i', int(enabled)))
        try:
            self.write(house+0x144, b'\x01')  # Rebuild the local construction sidebar.
        except OSError:
            self.write(slot, previous)
            raise
        self.faction_house = house if enabled else None

    def maintain_energy(self, house):
        if house != self.player_house():
            raise ValueError('The match changed. Enable unlimited energy again.')
        supply, demand = struct.unpack('<ii', self.read(house+0x52d0, 8))
        if supply < demand + 1000:
            self.write(house+0x52d0, struct.pack('<i', demand + 1000))

    def apply_selection(self, action):
        house = self.player_house()
        selection = self.base + 0xa40c60 - BASE
        vector = self.read(selection, 20)
        items, capacity = struct.unpack_from('<Ii', vector, 4)
        count, = struct.unpack_from('<i', vector, 16)
        if not 0 < count <= capacity or count > 4096 or not items:
            raise ValueError('Select your units or a building on the map first.')
        entries = self.read(items, count * 4)
        supported = {0x79b12c, 0x79cbbc, 0x7a3540, 0x7addf8}
        frame = self.read(self.base + 0xa40d2c - BASE, 4)
        changed = 0
        for (obj,) in struct.iter_unpack('<I', entries):
            if not obj:
                continue
            table, = struct.unpack('<I', self.read(obj, 4))
            kind = table - self.base + BASE
            if kind not in supported or self.read(obj+0x1b4, 4) != struct.pack('<I', house):
                continue
            if kind == 0x79cbbc and action in ('Make elite', 'Speed increase', 'Normal speed'):
                continue
            if action == 'Make elite':
                # Keep units that already reached Elite at their existing rank.
                experience, = struct.unpack('<d', self.read(obj+0x118, 8))
                if experience < 2.0:
                    self.write(obj+0x118, struct.pack('<d', 2.0))
            elif action in ('Speed increase', 'Normal speed'):
                self.write(obj+0x470, struct.pack('<d', 2 if action == 'Speed increase' else 1))
            elif action in ('Protect selection', 'Remove protection'):
                duration = 100000000 if action == 'Protect selection' else 0
                self.write(obj+0x154, frame)
                self.write(obj+0x15c, struct.pack('<i', duration))
            else:
                raise ValueError('Unknown selection command.')
            changed += 1
        return changed
    def set_fast_units(self,enable):
        if enable:
            self.player_house()
            self.fast_units=True
            try: self.tick_fast_units()
            except Exception:
                self.set_fast_units(False)
                raise
        else:
            self.fast_units=False
            for factory,(house,obj,old_rate) in list(self.fast_originals.items()):
                try:
                    if (struct.unpack('<I',self.read(factory+0x68,4))[0] == house and
                        struct.unpack('<I',self.read(factory+0x54,4))[0] == obj and
                        struct.unpack('<i',self.read(factory+0x34,4))[0] == 1):
                        self.write(factory+0x34,struct.pack('<i',old_rate))
                except Exception: pass
            self.fast_originals.clear()
    def tick_fast_units(self):
        if not self.fast_units: return
        house=self.player_house()
        # Player-owned production queues for aircraft, infantry, vehicles and ships.
        for offset in (0x52d8,0x52dc,0x52e0,0x52e4):
            self.advance_order(house,offset,unit_queue=True)

    def finish_construction(self):
        house = self.player_house()
        changed = 0
        # Structures and defenses have independent production queues.
        for slot in (0x52e8, 0x52f8):
            if self.advance_order(house, slot, unit_queue=False):
                changed += 1
        return changed

    def advance_order(self, house, offset, unit_queue):
        factory=struct.unpack('<I',self.read(house+offset,4))[0]
        if factory < 0x10000 or factory > 0xff000000: return False
        data=self.read(factory+0x24,0x49)
        stage=struct.unpack_from('<i',data,0)[0]
        duration=struct.unpack_from('<i',data,0x0c)[0]
        rate=struct.unpack_from('<i',data,0x10)[0]
        obj=struct.unpack_from('<I',data,0x30)[0]
        owner=struct.unpack_from('<I',data,0x44)[0]
        suspended=data[0x48]
        if owner != house or not obj or suspended or not 0 <= stage < 54 or not 1 <= rate <= 255: return False
        if unit_queue:
            previous=self.fast_originals.get(factory)
            if previous is None or previous[0:2] != (house,obj) or rate != 1:
                self.fast_originals[factory]=(house,obj,rate)
        # Leave the last step to the game so it charges for and releases the unit.
        if stage < 53:
            self.write(factory+0x24, struct.pack('<i', 53))
        if unit_queue and rate != 1: self.write(factory+0x34,struct.pack('<i',1))
        if duration > 1: self.write(factory+0x30,struct.pack('<i',1))
        return True
    def read(self,address,size):
        buf=C.create_string_buffer(size); count=C.c_size_t()
        if not read_memory(self.handle,address,buf,size,C.byref(count)) or count.value != size: raise C.WinError(C.get_last_error())
        return buf.raw
    def write(self,address,data):
        old=W.DWORD(); size=len(data)
        if not protect(self.handle,address,size,0x40,C.byref(old)): raise C.WinError(C.get_last_error())
        try:
            buf=C.create_string_buffer(data); count=C.c_size_t()
            if not write_memory(self.handle,address,buf,size,C.byref(count)) or count.value != size: raise C.WinError(C.get_last_error())
            if not flush(self.handle,address,size): raise C.WinError(C.get_last_error())
        finally:
            ignored=W.DWORD(); protect(self.handle,address,size,old.value,C.byref(ignored))
    def state(self,name):
        if name == 'Build limit off': return bool(self.field.limits)
        if name == 'All factions':
            try:
                house, slot = self.faction_slot()
                self.faction_house = house if self.read(slot,4) == struct.pack('<i',1) else None
            except (ValueError,OSError):
                self.faction_house = None
            return self.faction_house is not None
        if name == 'Unlimited energy': return self.energy_house is not None
        if name == 'Instant buildings': return self.fast_buildings
        if name == 'Instant units': return self.fast_units
        states=[]
        for va,original,modified in PATCHES[name]:
            actual=self.read(self.base+va-BASE,len(original))
            if actual==original: states.append(False)
            elif actual==modified: states.append(True)
            else: raise ValueError('Game memory differs from the expected version; no changes made.')
        if len(set(states)) != 1: raise ValueError('Partial patch detected. Restart the game before continuing.')
        return states[0]
    def set(self,name,enable):
        if name == 'Build limit off':
            self.field.set_limits(enable)
            return
        if name == 'All factions':
            self.set_factions(enable)
            return
        if name == 'Unlimited energy':
            self.set_energy(enable)
            return
        if name == 'Instant buildings':
            if enable:
                self.finish_construction()
            self.fast_buildings = enable
            return
        if name == 'Instant units':
            self.set_fast_units(enable)
            return
        current=self.state(name)
        if current == enable: return
        done=[]
        try:
            for va,original,modified in PATCHES[name]:
                address=self.base+va-BASE
                done.append((address,original if enable else modified))
                self.write(address,modified if enable else original)
            if self.state(name) != enable: raise ValueError('Patch verification failed.')
        except Exception:
            for address, previous in reversed(done):
                try: self.write(address,previous)
                except Exception: pass
            raise

# Every shortcut uses Ctrl+Shift; the menu shortcut is available outside the game too.
SHORTCUTS = {
    'Unlimited energy': '1', 'Free spending': '2', 'Build beyond base': '3',
    'Reveal map': '4', 'Radar always on': '5', 'Instant buildings': '6', 'Instant units': '7',
    '+ $25,000': '8', '+ $100,000': '9', 'Finish current construction': '0',
    'Make elite': 'F1', 'Speed increase': 'F2', 'Normal speed': 'F3',
    'Protect selection': 'F4', 'Remove protection': 'F5', 'Selection menu': 'F6',
    'Connect': 'F7', 'All factions': 'F8', 'All off': 'F9', 'Command menu': 'F10',
    'Start all-factions Skirmish': 'F11',
    'Rapid fire': 'R', 'Veteran factory': 'V', 'Build limit off': 'L',
}
SELECTION_ACTIONS = ('Make elite','Speed increase','Normal speed','Protect selection','Remove protection','Rapid fire','Veteran factory')

def caption(action, label=None):
    return f'{label or action}  [{SHORTCUTS[action]}]'

def shortcut_vk(key):
    return 0x70 + int(key[1:]) - 1 if key.startswith('F') else ord(key)

from pathlib import Path
from tkinter import filedialog
import re,shutil,subprocess
MODS={'BuildSpeed':('5x production speed','0.14'),'VeteranRatio':('Faster promotions  /  3x','1.0'),'RepairPercent':('Low repair cost  /  1%','1%'),'RefundPercent':('Full resale value','100%')}
def prepare_yr(dest,enabled,GAME,rules):
    dest.mkdir(exist_ok=True,parents=True)
    raw=rules.read_bytes().decode('latin1')
    for k in enabled:
        raw,count=re.subn('(?mi)^'+k+'=[^;\\r\\n]*',k+'='+MODS[k][1],raw)
        if count!=1: raise ValueError('Unexpected rule: '+k)
    for f in GAME.iterdir():
        if f.is_file() and (f.suffix.lower() in ('.mix','.dll') or f.name.lower() in ('gamemd.exe','gamemd.exe.manifest','ra2md.ini','ddraw.ini')):
            out=dest/f.name
            if not out.exists() or (f.suffix.lower()!='.ini' and f.stat().st_size!=out.stat().st_size): shutil.copyfile(f,out)
    tmp=dest/'rulesmd.tmp'
    tmp.write_bytes(raw.encode('latin1')); tmp.replace(dest/'rulesmd.ini')
    return dest/'gamemd.exe'

class App:
    def __init__(self):
        self.root=tk.Tk(); self.root.title('Overcommand  /  Alpha'); self.root.minsize(580,440)
        self.root.configure(bg='#101b25'); self.target=None; self.toggles={}; self.controls={}; self.notice_queue=queue.Queue(); self.owned_patches=set()
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TButton',background='#224358',foreground='white',borderwidth=0,padding=5,font=('Segoe UI',9))
        style.map('TButton',background=[('active','#127a78'),('pressed','#105650')])
        style.configure('TCheckbutton',background='#101b25',foreground='white')
        style.map('TCheckbutton',background=[('active','#224358')])
        self.yrproc=None
        self.auto=tk.BooleanVar()
        self.reserve=tk.BooleanVar()
        self.root.after(800,self.assist)
        frame=tk.Frame(self.root,bg='#101b25',padx=24,pady=18); frame.pack(fill='both',expand=True)
        tk.Label(frame,text='OVERCOMMAND    /    ALPHA',fg='#e8f5fa',bg='#101b25',font=('Segoe UI',18,'bold')).pack(anchor='w')
        tk.Label(frame,text='Keyboard shortcuts: Ctrl + Shift + the key in brackets',fg='#52e0c5',bg='#101b25',font=('Segoe UI',10)).pack(anchor='w',pady=(0,10))
        self.status=tk.StringVar(value='Open Red Alert 2, then select Connect.')
        tk.Label(frame,textvariable=self.status,fg='#e1e7ea',bg='#1b3442',anchor='w',padx=12,pady=10,wraplength=600,justify='left').pack(fill='x')
        tabs=ttk.Notebook(frame); tabs.pack(fill='both',expand=True,pady=8)
        def page(label):
            outer=tk.Frame(tabs,bg='#101b25')
            tabs.add(outer,text='   '+label+'   ')
            c=tk.Canvas(outer,bg='#101b25',highlightthickness=0)
            bar=ttk.Scrollbar(outer,command=c.yview)
            bar.pack(side='right',fill='y'); c.pack(fill='both',expand=True)
            c.configure(yscrollcommand=bar.set)
            body=tk.Frame(c,bg='#101b25',padx=8,pady=8)
            w=c.create_window(0,0,window=body,anchor='nw')
            body.bind('<Configure>',lambda e:c.configure(scrollregion=c.bbox('all')))
            c.bind('<Configure>',lambda e:c.itemconfigure(w,width=e.width))
            def wheel(e):
                if c.winfo_ismapped() and body.winfo_height()>c.winfo_height(): c.yview_scroll(-int(e.delta/120),'units')
            self.root.bind_all('<MouseWheel>',wheel,add='+')
            return body
        commands=page('RA2   /   Commands')
        frame=page('RA2   /   Switches')
        yr=page("Yuri's Revenge")
        def heading(parent,title):
            tk.Label(parent,text=title,bg='#101b25',fg='#52e0c5',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(12,5))
        heading(commands,'SESSION    /    SINGLE PLAYER')
        for title,fn in [('Connect',self.connect),('All off',self.all_off),('Command menu',self.toggle_overlay),('Selection menu',self.selection_menu),('Start all-factions Skirmish',self.launch_factions)]:
            ttk.Button(commands,text=caption(title),command=fn).pack(fill='x',pady=2)
        heading(commands,'ECONOMY    /    PRODUCTION')
        for n in (25000,100000,500000):
            label=f'+ ${n:,}'
            ttk.Button(commands,text=caption(label) if label in SHORTCUTS else label,command=lambda n=n:self.add_credits(n)).pack(fill='x',pady=2)
        ttk.Button(commands,text=caption('Finish current construction'),command=self.finish_buildings_once).pack(fill='x',pady=2)
        self.assist_controls(commands)
        heading(yr,'OFFLINE SKIRMISH    /    PRE-MATCH RULES')
        tk.Label(yr,text='Applies to every side, including AI. Choose before launch. Exit Yuri before changing rules. RA2 live commands and All off do not apply here.',wraplength=470,justify='left',bg='#101b25',fg='white').pack(anchor='w',pady=10)
        self.mods={}
        for key,(label,value) in MODS.items():
            self.mods[key]=tk.BooleanVar()
            ttk.Checkbutton(yr,text=label,variable=self.mods[key]).pack(anchor='w',pady=6)
        ttk.Button(yr,text='Launch Yuri with selected rules',command=self.launch_yr).pack(fill='x',pady=12)
        ttk.Button(yr,text='Clear selections',command=lambda:[v.set(False) for v in self.mods.values()]).pack(fill='x')
        options=frame
        for name,description in DESCRIPTIONS.items():
            if name == 'Build limit off':
                var=tk.BooleanVar(); self.toggles[name]=var
                self.controls[name]=ttk.Checkbutton(options,text=caption(name),variable=var,command=lambda:self.toggle('Build limit off'))
                self.controls[name].pack(anchor='w')
                continue
            card=tk.Frame(frame,bg='#1b2b38',padx=12,pady=5); card.pack(fill='x',pady=3)
            var=tk.BooleanVar(); self.toggles[name]=var
            cb=tk.Checkbutton(card,text=caption(name),variable=var,command=lambda n=name:self.toggle(n),font=('Segoe UI',11,'bold'),fg='#edf7fa',selectcolor='#275167',activeforeground='white',activebackground='#1b2b38',bg='#1b2b38',anchor='w')
            cb.pack(anchor='w'); self.controls[name]=cb
            tk.Label(card,text=description,fg='#b4cbd4',bg='#1b2b38',font=('Segoe UI',9),anchor='w',wraplength=570,justify='left').pack(fill='x',padx=(25,0))
        tk.Label(frame,text='RA2 1.006  /  Offline only',fg='#f2c480',bg='#101b25').pack(anchor='w')
        self.root.geometry(f'730x{min(self.root.winfo_screenheight()-80,840)}')
        self.root.protocol('WM_DELETE_WINDOW',self.quit)
        self.selection_dialog = None
        self.game_pid = None
        self.sidebar_orders = SidebarOrders()
        self.root.after(10,self.poll_sidebar)
        self.root.after(25,self.poll_field)
        self.hotkeys_stop = threading.Event()
        self.create_overlay()
        threading.Thread(target=self.hotkey_worker,daemon=True).start()
        self.root.after(500,self.poll_events)
        self.root.after(1000,self.monitor)
        self.root.after(200,self.fast_monitor)
        self.root.after(500,self.connect)

    def create_overlay(self):
        self.overlay=tk.Toplevel(self.root); self.overlay.title('RA2 Command Menu')
        self.overlay.geometry(f'+{max(0,(self.root.winfo_screenwidth()-360)//2)}+60')
        self.overlay.configure(bg='#101b25'); self.overlay.attributes('-topmost',True)
        self.overlay.protocol('WM_DELETE_WINDOW',self.overlay.withdraw)
        tk.Label(self.overlay,text='COMMAND MENU',font=('Segoe UI',14,'bold'),bg='#101b25',fg='#e8f5fa').pack(anchor='w',padx=14,pady=(10,0))
        tk.Label(self.overlay,text='Shortcuts: Ctrl + Shift + the key in brackets',font=('Segoe UI',9),bg='#101b25',fg='#52e0c5').pack(anchor='w',padx=14,pady=(0,4))
        tk.Label(self.overlay,textvariable=self.status,font=('Segoe UI',9),bg='#1b3442',fg='white',anchor='w',wraplength=285).pack(fill='x',padx=10,pady=3)
        for name,var in self.toggles.items():
            cb=tk.Checkbutton(self.overlay,text=caption(name),variable=var,command=lambda n=name:self.toggle(n),font=('Segoe UI',10,'bold'),bg='#101b25',fg='white',selectcolor='#275167',activebackground='#101b25',activeforeground='white',anchor='w')
            cb.pack(fill='x',padx=12,pady=1); self.controls[name+' overlay']=cb
        row=tk.Frame(self.overlay,bg='#101b25'); row.pack(fill='x',padx=10,pady=5)
        ttk.Button(row,text=caption('Connect'),command=self.connect).pack(side='left')
        ttk.Button(row,text=caption('All off'),command=self.all_off).pack(side='left',padx=6)
        ttk.Button(row,text=caption('Command menu', 'Hide'),command=self.overlay.withdraw).pack(side='right')
        cashrow=tk.Frame(self.overlay,bg='#101b25'); cashrow.pack(fill='x',padx=10,pady=2)
        ttk.Button(cashrow,text=caption('+ $25,000'),command=lambda:self.add_credits(25000)).pack(side='left')
        ttk.Button(cashrow,text=caption('+ $100,000'),command=lambda:self.add_credits(100000)).pack(side='left',padx=6)
        ttk.Button(self.overlay,text=caption('Finish current construction'),command=self.finish_buildings_once).pack(fill='x',padx=10,pady=2)
        self.assist_controls(self.overlay)
        self.overlay.attributes('-alpha',0.95)
        self.overlay.bind('<Escape>',lambda e:self.overlay.withdraw())
        self.overlay.withdraw()
        ttk.Button(self.overlay,text=caption('Selection menu', 'Selected units and buildings'),command=self.selection_menu).pack(fill='x',padx=10,pady=2)
    def assist_controls(self,parent):
        for label,v in [('Maintain $100,000 minimum',self.reserve),('Auto-finish production',self.auto)]:
            ttk.Checkbutton(parent,text=label,variable=v,command=self.check_connection).pack(anchor='w',padx=10,pady=3)
    def check_connection(self):
        if not self.target:
            self.auto.set(False); self.reserve.set(False); self.status.set('Connect to RA2 first.')
    def assist(self):
        try:
            if self.target and self.target.alive():
                if self.reserve.get():
                    h=self.target.player_house()
                    money=struct.unpack('<i',self.target.read(h+0x24c,4))[0]
                    if 0<=money<100000: self.target.add_credits(100000-money)
                if self.auto.get(): self.target.finish_construction()
        except Exception as exc:
            self.auto.set(False); self.reserve.set(False); self.status.set(str(exc))
        finally: self.root.after(800,self.assist)
    def launch_yr(self):
        if self.yrproc and self.yrproc.poll() is None:
            self.status.set('Yuri is already running.'); return
        if self.target:
            self.status.set('Exit RA2 before launching Yuri.'); return
        try:
            path=filedialog.askopenfilename(title='Select gamemd.exe from your own installation',filetypes=[('Yuri','gamemd.exe')])
            if not path: return
            game=Path(path).resolve()
            if game.name.lower()!='gamemd.exe': raise ValueError('Select gamemd.exe')
            ini=filedialog.askopenfilename(title='Select your own original rulesmd.ini',filetypes=[('Rules','*.ini')])
            if not ini: return
            import tempfile
            dest=Path(tempfile.mkdtemp(prefix='Overcommand-',dir=os.environ['LOCALAPPDATA']))
            self.status.set('Preparing separate Yuri profile...'); self.root.update_idletasks()
            exe=prepare_yr(dest,[k for k,v in self.mods.items() if v.get()],game.parent,Path(ini))
            self.yrproc=subprocess.Popen([str(exe)],cwd=dest)
            self.status.set(f'Offline profile: {dest}')
        except Exception as exc: self.status.set(str(exc))

    def launch_factions(self):
        from pathlib import Path
        import sys, subprocess
        profile = Path(os.environ['LOCALAPPDATA']) / 'RA2Trainer' / 'All-Factions'
        if processes():
            self.status.set('Exit Red Alert 2 before starting the all-factions game.')
            return
        try:
            subprocess.Popen([str(profile / 'game.exe'), '-speedcontrol'],cwd=profile)
            self.status.set('Start Skirmish, build a production building, then toggle All factions (Ctrl+Shift+F8).')
            self.root.after(2000,self.connect)
        except OSError as exc:
            self.status.set('Optional All-Factions profile missing or unavailable. Profile not bundled.')

    def selection_menu(self):
        if self.selection_dialog and self.selection_dialog.winfo_exists():
            self.selection_dialog.lift()
            return
        dialog = self.selection_dialog = tk.Toplevel(self.root)
        dialog.title('Selected units and buildings')
        dialog.attributes('-topmost', True)
        ttk.Label(dialog,text='Shortcuts: Ctrl + Shift + the key in brackets').pack(padx=12,pady=6)
        ttk.Label(dialog,textvariable=self.status,wraplength=300).pack(padx=12,pady=4)
        for name in SELECTION_ACTIONS:
            ttk.Button(dialog,text=caption(name),command=lambda n=name: self.apply_selected(n)).pack(fill='x',padx=12,pady=3)
        ttk.Label(dialog,text='Rapid fire: select units and press again to restore normal reload.\nVeteran factory: select a barracks or war factory and toggle Elite training.',wraplength=300).pack(padx=12,pady=5)
        ttk.Checkbutton(dialog,text=caption('Build limit off'),variable=self.toggles['Build limit off'],command=lambda:self.toggle('Build limit off')).pack(anchor='w',padx=12)
        ttk.Label(dialog,text=DESCRIPTIONS['Build limit off'],wraplength=300).pack(padx=12,pady=(0,6))
        dialog.bind('<Escape>', lambda event: dialog.destroy())

    def apply_selected(self,name):
        try:
            if not self.target: raise ValueError('Connect to the game first.')
            if name in ('Rapid fire','Veteran factory'):
                self.status.set(self.target.field.toggle_selection(name))
                return
            count = self.target.apply_selection(name)
            self.status.set(f'{name}: {count} eligible selected.' if count else 'No eligible player-owned objects selected.')
        except (ValueError,OSError) as exc:
            self.status.set(str(exc))

    def show_overlay(self):
        self.overlay.deiconify(); self.overlay.lift()
    def toggle_overlay(self):
        if self.overlay.state() == 'withdrawn': self.show_overlay()
        else: self.overlay.withdraw()
    def hotkey_worker(self):
        user = C.WinDLL('user32', use_last_error=True)
        user.GetForegroundWindow.restype = W.HWND
        user.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
        keys = dict(enumerate(SHORTCUTS, start=1))
        registered = set()
        failures = set()
        last_scope = None
        next_retry = 0
        msg = W.MSG()
        try:
            while not self.hotkeys_stop.is_set():
                pid = W.DWORD()
                user.GetWindowThreadProcessId(user.GetForegroundWindow(), C.byref(pid))
                active = pid.value in (os.getpid(), self.game_pid)
                now = time.monotonic()
                if active != last_scope or now >= next_retry:
                    wanted = {i for i, action in keys.items() if active or action == 'Command menu'}
                    for i in registered - wanted:
                        user.UnregisterHotKey(None, i)
                        registered.remove(i)
                    for i in wanted - registered:
                        if user.RegisterHotKey(None, i, 0x4006, shortcut_vk(SHORTCUTS[keys[i]])):
                            registered.add(i)
                    missing = wanted - registered
                    if missing and missing != failures:
                        unavailable = ', '.join(SHORTCUTS[keys[i]] for i in sorted(missing))
                        self.notice_queue.put(('notice', 'Shortcut in use: ' + unavailable))
                    failures, last_scope, next_retry = missing, active, now + 2
                while user.PeekMessageW(C.byref(msg), None, 0x0312, 0x0312, 1):
                    action = keys.get(msg.wParam)
                    if action and (active or action == 'Command menu'):
                        self.notice_queue.put(('action', action))
                self.hotkeys_stop.wait(0.025)
        finally:
            for i in registered:
                user.UnregisterHotKey(None, i)

    def dispatch_shortcut(self, name):
        if name in self.toggles:
            self.toggles[name].set(not self.toggles[name].get())
            self.toggle(name)
        elif name in SELECTION_ACTIONS:
            self.apply_selected(name)
        else:
            action = {
                '+ $25,000': lambda: self.add_credits(25000),
                '+ $100,000': lambda: self.add_credits(100000),
                'Finish current construction': self.finish_buildings_once,
                'Selection menu': self.selection_menu, 'Connect': self.connect,
                'Start all-factions Skirmish': self.launch_factions,
                'All off': self.all_off, 'Command menu': self.toggle_overlay,
            }[name]
            action()

    def poll_events(self):
        try:
            while True:
                kind, value = self.notice_queue.get_nowait()
                if kind == 'action': self.dispatch_shortcut(value)
                else: self.status.set(value)
        except queue.Empty: pass
        self.root.after(40,self.poll_events)
    def monitor(self):
        if self.target and not self.target.alive():
            self.target.close(); self.target=None
            self.game_pid = None
            self.auto.set(False); self.reserve.set(False)
            self.owned_patches.clear()
            for var in self.toggles.values(): var.set(False)
            self.status.set('Game closed. Start Red Alert 2, then connect again.')
        self.root.after(1500,self.monitor)
    def fast_monitor(self):
        if self.target and self.target.energy_house is not None:
            try: self.target.maintain_energy(self.target.energy_house)
            except (ValueError, OSError) as exc:
                self.target.energy_house = None
                self.toggles['Unlimited energy'].set(False)
                self.status.set(str(exc))
        if self.target and self.target.fast_units:
            try: self.target.tick_fast_units()
            except Exception as exc:
                self.target.set_fast_units(False)
                self.toggles['Instant units'].set(False)
                self.status.set('Instant units stopped: '+str(exc))
        if self.target and self.target.fast_buildings:
            try:
                self.target.finish_construction()
            except Exception as exc:
                self.target.fast_buildings = False
                self.toggles['Instant buildings'].set(False)
                self.status.set(f'Instant buildings stopped: {exc}')
        self.root.after(100,self.fast_monitor)
    def poll_sidebar(self):
        try:
            if self.target and self.target.fast_units:
                self.sidebar_orders.poll(self.target)
            else:
                self.sidebar_orders.clear()
        except (OSError, ValueError):
            self.sidebar_orders.clear()
        self.root.after(10,self.poll_sidebar)
    def poll_field(self):
        if self.target and self.target.field.active:
            try:
                self.target.field.tick()
            except (OSError,ValueError):
                try: self.target.field.reset()
                except (OSError,ValueError): pass
            self.toggles['Build limit off'].set(bool(self.target.field.limits))
        self.root.after(25,self.poll_field)
    def connect(self):
        if self.target and self.target.alive():
            self.status.set('Already connected.'); return
        self.game_pid=None
        self.owned_patches.clear()
        self.auto.set(False); self.reserve.set(False)
        for v in self.toggles.values(): v.set(False)
        if self.target: self.target.close(); self.target=None
        try:
            ids=processes()
            if not ids: raise ValueError('Game not found. Start original Red Alert 2 (game.exe) first.')
            if len(ids)>1: raise ValueError('More than one game.exe is running. Close extra copies first.')
            self.target=Target(ids[0])
            for name,var in self.toggles.items(): var.set(self.target.state(name))
            self.game_pid = ids[0]
            self.status.set(f'Connected • Red Alert 2 1.006 • PID {ids[0]}')
        except Exception as exc:
            if self.target: self.target.close(); self.target=None
            self.status.set(str(exc))
    def toggle(self,name):
        try:
            if not self.target: raise ValueError('Connect to the game first.')
            self.target.set(name,self.toggles[name].get())
            if self.toggles[name].get(): self.owned_patches.add(name)
            else: self.owned_patches.discard(name)
            self.status.set(f'{name}: '+('ON' if self.toggles[name].get() else 'OFF'))
        except Exception as exc:
            try: self.toggles[name].set(self.target.state(name) if self.target else False)
            except Exception: self.toggles[name].set(False)
            self.status.set(str(exc))
    def add_credits(self,amount):
        try:
            if not self.target: raise ValueError('Connect to the game first.')
            balance=self.target.add_credits(amount)
            self.status.set(f'Added ${amount:,}. Player credits: ${balance:,}')
        except Exception as exc: self.status.set(str(exc))
    def finish_buildings_once(self):
        try:
            if not self.target:
                raise ValueError('Connect to the game first.')
            active = self.target.finish_construction()
            self.status.set('Active construction advanced.' if active else 'No active construction orders.')
        except Exception as exc:
            self.status.set(str(exc))

    def all_off(self):
        self.auto.set(False); self.reserve.set(False)
        if not self.target: self.status.set('Connect to the game first.'); return
        errors=[]
        self.target.field.rapid.clear()
        self.target.field.factories.clear()
        for name,var in self.toggles.items():
            try: self.target.set(name,False); var.set(False); self.owned_patches.discard(name)
            except Exception as exc: errors.append(f'{name}: {exc}')
        self.status.set('All cheats off.' if not errors else 'Could not turn off: ' + '; '.join(errors))
    def quit(self):
        self.hotkeys_stop.set()
        if self.target:
            for name in self.owned_patches:
                try: self.target.set(name,False)
                except Exception: pass
            self.target.close()
        self.root.destroy()
    def run(self): self.root.mainloop()
if __name__ == '__main__': App().run()

