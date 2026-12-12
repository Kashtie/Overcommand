import sys
from yuri import Yuri
from factions import factions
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

def processes(names=('game.exe',)):
    h = snapshot(2,0)
    if h == INVALID: raise C.WinError(C.get_last_error())
    try:
        entry=PROCESSENTRY32(); entry.dwSize=C.sizeof(entry); found=[]
        ok=first_process(h,C.byref(entry))
        while ok:
            if entry.szExeFile.lower() in names: found.append(entry.th32ProcessID)
            ok=next_process(h,C.byref(entry))
        return found
    finally: close_handle(h)

from detector import choose,NAMES
def process_path(pid):
    handle=open_process(0x1000,False,pid)
    if not handle: raise C.WinError(C.get_last_error())
    try:
        buf=C.create_unicode_buffer(32768);length=W.DWORD(len(buf))
        query=api('QueryFullProcessImageNameW',W.BOOL,C.c_void_p,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
        if not query(handle,0,buf,C.byref(length)):raise C.WinError(C.get_last_error())
        return buf.value
    finally:close_handle(handle)

def yuri_ids():
    return processes(('gamemd.exe','gamemd-spawn.exe'))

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
    return 0x70 + int(key[1:]) - 1 if key.startswith('F') and key[1:].isdigit() else ord(key)

from pathlib import Path
from tkinter import filedialog
import re,shutil,subprocess
MODS={'BuildSpeed':('5x production speed','0.14'),'VeteranRatio':('Faster promotions  /  3x','1.0'),'RepairPercent':('Low repair cost  /  1%','1%'),'RefundPercent':('Full resale value','100%')}
MODS['AllFactions']=('All factions • new Skirmish','')
def prepare_yr(dest,enabled,GAME,rules):
    dest.mkdir(exist_ok=True,parents=True)
    raw=rules.read_bytes().decode('latin1')
    for k in enabled:
        if k=='AllFactions':raw=factions(raw);continue
        raw,count=re.subn('(?mi)^'+k+'=[^;\\r\\n]*',k+'='+MODS[k][1],raw)
        if count!=1: raise ValueError('Unexpected rule: '+k)
    for f in GAME.iterdir():
        if f.is_file() and (f.suffix.lower() in ('.mix','.dll') or f.name.lower() in ('gamemd.exe','gamemd.exe.manifest','ra2md.ini','ddraw.ini')):
            out=dest/f.name
            if not out.exists() or (f.suffix.lower()!='.ini' and f.stat().st_size!=out.stat().st_size): shutil.copyfile(f,out)
    tmp=dest/'rulesmd.tmp'
    tmp.write_bytes(raw.encode('latin1')); tmp.replace(dest/'rulesmd.ini')
    return dest/'gamemd.exe'

import json
BG='#0c111a'; PANEL='#121b28'; CARD='#192536'; FG='#eff5ff'; MUT='#a5b6cc'; GREEN='#60e6bd'; GOLD='#ffbc72'
DEFAULTS=dict(SHORTCUTS)
DEFAULTS.update({'+ $500,000':'M','Credit floor':'C','Auto finish':'A'})
SHORTCUTS.update(DEFAULTS)
GROUPS={
'Economy':['+ $25,000','+ $100,000','+ $500,000','Credit floor','Free spending','Unlimited energy'],
'Production':['Finish current construction','Auto finish','Instant buildings','Instant units','Build beyond base','Build limit off'],
'Selection':list(SELECTION_ACTIONS),
'Intel & tech':['Reveal map','Radar always on','All factions','Start all-factions Skirmish'],
'Session':['Connect','Selection menu','Command menu','All off']}
PAGES=['Overview','Favorites',*GROUPS,'Yuri','Shortcuts','History']
ICON=dict(zip(DEFAULTS,('⚡','∞','↗','◎','◉','▥','»','+','$','✓','★','≫','↶','◆','◇','⌖','⇄','⚑','■','▤','▶','↯','✪','⊞','✚','≥','↻')))
HINT={**DESCRIPTIONS,'Credit floor':'Refill your balance to $100,000 every 0.8 seconds if needed.','Auto finish':'Advance current construction every 0.8 seconds.','Make elite':'Promote eligible selected units.','Speed increase':'Accelerate selected units.','Normal speed':'Restore speed for selected units.','Protect selection':'Protect selected units or buildings.','Remove protection':'Remove protection from your selection.','Rapid fire':'Toggle faster reload for the selected units.','Veteran factory':'Toggle elite training for a selected barracks or war factory.','Connect':'Find the supported game.exe process.','Command menu':'Show or hide the floating panel.','Selection menu':'Open the compact selection controls.','All off':'Disable switches. One-time actions cannot be undone.','Start all-factions Skirmish':'Requires a separate All-Factions profile.','Finish current construction':'Advance active production orders once.'}
for n in DEFAULTS:
    if n.startswith('+'): HINT[n]='Add '+n[2:]+' to your current balance once.'
CLASSIC=DEFAULTS.copy()
SIMPLE=dict(zip(DEFAULTS,'EFBMRIT12QSWPDXUCA0OYJZL3GH'))
OLD_SIMPLE=SIMPLE.copy()
SIMPLE.update({'Radar always on':'4','Veteran factory':'5','Credit floor':'6'})
assert len(set(SIMPLE.values()))==len(DEFAULTS)
PAGES.insert(2,'Profiles');PAGES.append('Settings')
THEMES={'Allied':('#0b1421','#102239','#17314b','#68deff'),'Soviet':('#190f14','#29171d','#3c2227','#ff8576'),'Yuri':('#130f22','#211835','#33254b','#c99bff')}
HE=dict(zip(DEFAULTS,'חשמל ללא הגבלה|קנייה בחינם|בנייה מחוץ לבסיס|חשיפת המפה|מכ״ם תמיד פעיל|בנייה מיידית|ייצור יחידות מיידי|+ $25,000|+ $100,000|סיום בנייה|קידום לדרגת עילית|הגברת מהירות|מהירות רגילה|הגנה על הבחירה|הסרת הגנה|תפריט בחירה|התחברות|כל הפלגים|כיבוי הכול|לוח צף|הפעלת כל הפלגים|ירי מהיר|מפעל ותיקים|ביטול מגבלת בנייה|+ $500,000|יתרה מינימלית|סיום אוטומטי'.split('|')))
HE.update(dict(zip(PAGES,'סקירה|מועדפים|פרופילים|כלכלה|ייצור|בחירה|מודיעין וטכנולוגיה|פעולות|יורי|קיצורים|היסטוריה|הגדרות'.split('|'))))
HE.update(dict(zip([HINT[n] for n in DEFAULTS],'שמירה על אספקת חשמל מלאה|עשוי להשפיע גם על המחשב|מגבלות השטח עדיין חלות|נדרש מבנה בבעלותך|זמינות גם ללא דרישות רגילות|הכנה להצבה כשיש מספיק כסף|לחיצה ליחידה אחת או שיפט לחמש|תוספת חד פעמית של 25 אלף|תוספת חד פעמית של 100 אלף|קידום הזמנות פעילות פעם אחת|שדרוג היחידות שנבחרו|האצת היחידות שנבחרו|שחזור מהירות היחידות|הגנה על יחידות ומבנים|ביטול ההגנה על הבחירה|פתיחת לוח בחירה מצומצם|איתור משחק תואם|זמין בפרופיל ייעודי בלבד|פעולות חד פעמיות לא יבוטלו|פתיחה או הסתרה של הלוח|נדרשת התקנה נפרדת|לחיצה חוזרת מחזירה קצב רגיל|החלפת מצב האימון במפעל שנבחר|משפיע גם על המחשב|תוספת חד פעמית של 500 אלף|השלמה למאה אלף בכל 0.8 שניות|קידום הבנייה בכל 0.8 שניות'.split('|'))))
HE.update({'Overlay':'לוח צף','Clear':'ניקוי','Hide':'הסתרה','Run':'בצע','OFF':'כבוי','ON':'פעיל','Search   Ctrl+K':'חיפוש Ctrl+K','Search results':'תוצאות חיפוש','Restore defaults':'איפוס קיצורים','Launch Yuri':'הפעלת יורי','Reset rules':'איפוס חוקים','No matches.':'אין תוצאות','No events this session.':'אין אירועים','Use the star on a command to add it here.':'לחץ על הכוכב כדי להוסיף למועדפים','Star a command in the main window.':'סמן כוכב בחלון הראשי','Connect to the game first.':'התחבר קודם למשחק','Game not found. Start original Red Alert 2 (game.exe) first.':'המשחק לא נמצא. הפעל את המשחק המקורי','Start an offline match, then connect.':'התחל משחק יחיד ואז התחבר','All cheats off.':'כל המתגים כבויים','Shortcuts updated.':'הקיצורים עודכנו','Apply':'הפעל','Delete':'מחק','Save profile':'שמור פרופיל','Save settings':'שמור הגדרות','Sound':'צלילים','Visual feedback':'משוב חזותי','Keep overlay on top':'לוח צף מעל החלונות','Opacity':'אטימות','Keyboard':'מקלדת','Language':'שפה','Theme':'ערכת נושא','Settings saved':'ההגדרות נשמרו','Profile saved':'הפרופיל נשמר','Profile applied':'הפרופיל הופעל','Select switches and enter a name':'בחר מתגים והזן שם','Only selected switches turn on. Others stay unchanged.':'רק המתגים שסימנת יופעלו. יתר המתגים יישארו במצבם הנוכחי','Swaps occupied keys automatically':'מקשים תפוסים יוחלפו אוטומטית','Single player only':'משחק יחיד בלבד','Matches':'תוצאות','LOG':'יומן','Custom':'מותאם','Profile incomplete':'הפעלה חלקית','Profile name':'שם הפרופיל','Reset':'איפוס','Save':'שמירה'})
HE.update(dict(zip([v[0] for v in MODS.values()],['ייצור מהיר פי 5','קידום מהיר פי 3','תיקון בעלות אחוז אחד','החזר מלא במכירה','כל הפלגים למשחק חדש'])))
import omega
PAGES.insert(PAGES.index('Yuri')+1,'Mental Omega')
LANG='English'
def tr(t):return HE.get(t,t) if LANG=='עברית' else t
def art(p,n,size):
    c=tk.Canvas(p,width=size,height=size,bg=CARD,highlightthickness=0)
    def xy(v):return [a*size/40 for a in v]
    def line(*v,col=GREEN):c.create_line(*xy(v),fill=col,width=2,joinstyle='round',capstyle='round')
    def ring(x,y,r,col=GREEN):c.create_oval(*xy((x-r,y-r,x+r,y+r)),outline=col,width=2)
    def rect(x,y,w,h,col=GREEN):line(x,y,x+w,y,x+w,y+h,x,y+h,x,y,col=col)
    def poly(*v,col=GREEN):c.create_polygon(*xy(v),fill=col)
    def star(x,y,r):
        import math
        poly(*[a for i in range(10) for a in (x+math.sin(i*.6283)*r*(1 if i%2==0 else .48),y-math.cos(i*.6283)*r*(1 if i%2==0 else .48))],col=GOLD)
    i=list(DEFAULTS).index(n)
    if i==0:poly(22,2,7,23,18,23,14,38,34,14,22,14,27,2,col=GOLD)
    elif i in (1,7,8,24,25):
        for j in range({7:1,8:2,24:3}.get(i,1)):
            x=12+j*7; y=24-j*5
            for d in range(3):c.create_oval(*xy((x-8,y-3-d*4,x+8,y+4-d*4)),fill=CARD,outline=GOLD,width=2)
        if i==1:line(23,15,27,19,36,8)
        elif i==25:line(4,34,35,34,35,26,29,30)
        else:line(30,23,30,33);line(25,28,35,28)
    elif i in (2,5,22,23):
        line(5,34,5,19,14,13,14,20,23,14,23,21,32,16,32,34,5,34)
        for x in (11,18,25):line(x,26,x,29,col=GOLD)
        if i==22:star(22,9,8)
        elif i==2:line(22,12,33,3,33,11);line(33,3,25,3)
        elif i==5:line(4,5,18,5,col=GOLD);line(8,10,15,10,col=GOLD)
        else:line(8,4,30,4,26,9);line(8,4,12,9)
    elif i in (3,4,15):
        if i==3:line(3,11,14,6,26,11,37,6,37,29,26,34,14,29,3,34,3,11);line(14,6,14,29,col=GOLD);line(26,11,26,34,col=GOLD)
        else:
            ring(20,20,13);ring(20,20,6,GOLD)
            if i==4:line(20,20,31,6);ring(12,16,1,GOLD)
            else:line(20,2,20,11);line(20,29,20,38);line(2,20,11,20);line(29,20,38,20)
    elif i in (6,10,11,21):
        for y in (18,27):line(7,y,20,y-8,33,y,col=GREEN if i!=11 else GOLD)
        if i==10:star(20,9,8)
        if i==21:line(7,35,20,27,33,35)
        if i==6:rect(15,24,10,10,GOLD)
        if i==11:line(6,33,34,33)
    elif i in (9,12,26):
        ring(20,21,14);line(20,11,20,21,27,24,col=GOLD)
        if i==9:line(20,31,25,36,37,21)
        if i==12:line(6,6,6,16,16,16)
        if i==26:poly(28,3,37,16,24,13,col=GOLD)
    elif i in (13,14):
        line(20,4,34,9,31,25,20,36,9,25,6,9,20,4)
        if i==13:line(13,19,18,24,27,14,col=GOLD)
        else:line(7,33,33,6,col=GOLD)
    elif i==16:ring(11,20,7);ring(29,20,7);line(11,20,29,20,col=GOLD)
    elif i==17:line(9,36,9,4);poly(10,5,34,5,28,13,34,21,10,21,col=GOLD)
    elif i==18:ring(20,21,15);rect(14,15,12,12,GOLD)
    elif i==19:rect(4,7,32,26);line(4,14,36,14);line(14,14,14,33,col=GOLD)
    else:ring(20,20,16);poly(15,10,30,20,15,30,col=GOLD)
    return c


def box(p,b=BG,**kw): return tk.Frame(p,bg=b,**kw)
def label(p,t,size=10,c=FG,bold=False,**kw):
    return tk.Label(p,text=tr(t),bg=p['bg'],fg=c,font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)
def btn(p,t,fn,b=CARD,c=FG,**kw):
    return tk.Button(p,text=tr(t),command=fn,bg=b,fg=c,activeforeground=GREEN,activebackground='#284257',relief='flat',bd=0,highlightthickness=1,highlightbackground=b,cursor='hand2',font=('Segoe UI',10,'bold'),padx=9,pady=5,**kw)
def scroll(p):
    c=tk.Canvas(p,bg=p['bg'],highlightthickness=0)
    sb=ttk.Scrollbar(p,command=c.yview); sb.pack(side='right',fill='y')
    c.configure(yscrollcommand=sb.set); c.pack(fill='both',expand=True)
    f=box(c,p['bg']); w=c.create_window(0,0,window=f,anchor='nw')
    f.bind('<Configure>',lambda e:c.configure(scrollregion=c.bbox('all')))
    c.bind('<Configure>',lambda e:c.itemconfigure(w,width=e.width))
    return c,f

class App:
    def __init__(self):
        global LANG,BG,PANEL,CARD,GREEN
        self.config=Path(os.environ['LOCALAPPDATA'])/'Overcommand'/'settings.json'
        try:data=json.loads(self.config.read_text())
        except Exception:data={}
        self.opts=dict(language='עברית',theme='Allied',mode='Alt',sound=True,flash=True,top=True,opacity=96)
        if data.get('keys') and not data.get('opts') and data['keys']!=CLASSIC:self.opts['mode']='Ctrl+Shift'
        self.opts.update(data.get('opts',{}))
        if self.opts.get('customAlt')==OLD_SIMPLE:self.opts['customAlt']=SIMPLE.copy()
        self.profiles={k:[v for v in vs if v in (*DESCRIPTIONS,'Credit floor','Auto finish')] for k,vs in data.get('profiles',{}).items()}
        LANG=self.opts['language'];BG,PANEL,CARD,GREEN=THEMES[self.opts['theme']]
        SHORTCUTS.update(SIMPLE if self.opts['mode']=='Alt' else CLASSIC)
        self.root=r=tk.Tk();r.title('Overcommand    /    0.6.3 Alpha');r.configure(bg=BG)
        r.geometry(f'{min(1120,r.winfo_screenwidth()-40)}x{min(820,r.winfo_screenheight()-85)}');r.minsize(760,530)
        ico=Path(__file__).with_name('mark.ico')
        if ico.exists():r.iconbitmap(default=str(ico))
        style=ttk.Style();style.theme_use('clam');style.configure('Vertical.TScrollbar',background=CARD,troughcolor=BG,arrowcolor=MUT,bordercolor=BG)
        self.identity=None;self.mode='idle';self.yuri=();self.target=self.game_pid=self.yrproc=None;self.owned_patches=set();self.notice_queue=queue.Queue()
        self.auto=tk.BooleanVar();self.reserve=tk.BooleanVar()
        self.toggles={n:tk.BooleanVar() for n in DESCRIPTIONS}
        self.flags={**self.toggles,'Credit floor':self.reserve,'Auto finish':self.auto}
        self.mods={k:tk.BooleanVar() for k in MODS}
        self.status=tk.StringVar(value=tr('Start an offline match, then connect.'))
        self.status.set=lambda msg:tk.StringVar.set(self.status,tr(str(msg)));self.history=[]
        self.status.trace_add('write',self.record)
        self.config=Path(os.environ['LOCALAPPDATA'])/'Overcommand'/'settings.json'
        self.favs=['+ $100,000','Unlimited energy','Instant buildings','Make elite']
        try:
            data=json.loads(self.config.read_text())
            keys=data['keys']
            if self.opts['mode']=='Alt' and keys==OLD_SIMPLE:keys=SIMPLE.copy()
            if (self.opts["mode"]!="Alt" or (data.get("opts") and all(len(k)==1 for k in keys.values()))) and set(keys)==set(DEFAULTS) and len(set(keys.values()))==len(keys) and all(re.fullmatch('[A-Z0-9]|F(?:[1-9]|1[01])',k) for k in keys.values()):SHORTCUTS.update(keys)
            self.favs=[n for n in data['favorites'] if n in DEFAULTS]
        except Exception: pass
        self.page='Overview';self.query=tk.StringVar();self.nav={};self.overlay_group=tk.StringVar(value=tr('Favorites'))
        rail=box(r,PANEL,width=184);rail.pack(side='left',fill='y');rail.pack_propagate(False)
        logo=tk.Canvas(rail,bg=PANEL,height=76,highlightthickness=0);logo.pack(fill='x')
        for y in (14,24):logo.create_polygon(16,y+9,31,y,46,y+9,46,y+15,31,y+6,16,y+15,fill=GREEN)
        logo.create_text(56,27,text='OVERCOMMAND',fill=FG,font=('Segoe UI',10,'bold'),anchor='w')
        logo.create_text(17,56,text='0.6.3    /    OFFLINE ALPHA',fill=MUT,font=('Consolas',10),anchor='w')
        _,menu=scroll(rail);self.railcanvas=_
        for i,n in enumerate(PAGES):
            b=btn(menu,f'{i+1:02}   '+tr(n),lambda n=n:self.go(n),PANEL,MUT,anchor='w')
            b.pack(fill='x',padx=5,pady=2);self.nav[n]=b
        main=box(r);main.pack(fill='both',expand=True,padx=18,pady=14)
        row=box(main);row.pack(fill='x')
        self.badge=label(row,'',10,GREEN,True);self.badge.pack(side='left')
        for n in ['All off','Command menu','Connect']:
            btn(row,{'Command menu':'Overlay'}.get(n,n),lambda n=n:self.dispatch_shortcut(n),GREEN if n=='Connect' else CARD,BG if n=='Connect' else GOLD if n=='All off' else FG).pack(side='right',padx=3)
        foot=box(main,PANEL);foot.pack(side='bottom',fill='x',pady=(8,0))
        label(foot,'LOG',9,GREEN,True).pack(side='left',padx=10)
        msg=label(foot,'',10,FG,textvariable=self.status,justify='left',anchor='w');msg.pack(fill='x',pady=9)
        msg.bind('<Configure>',lambda e:msg.configure(wraplength=max(250,e.width-10)))
        self.build=label(main,'Scanning...',10,GREEN,True,anchor='w',justify='left',wraplength=500)
        self.build.pack(fill='x',pady=(6,0))
        self.title=label(main,'Overview',22,FG,True);self.title.pack(anchor='w',pady=(12,2))
        search=box(main,PANEL);search.pack(fill='x',pady=(4,10))
        label(search,'Search   Ctrl+K',9,MUT).pack(side='left',padx=10)
        self.entry=tk.Entry(search,textvariable=self.query,bg=PANEL,fg=FG,insertbackground=GREEN,relief='flat',font=('Segoe UI',12))
        self.entry.pack(side='left',fill='x',expand=True)
        btn(search,'Clear',lambda:self.query.set(''),PANEL,MUT).pack(side='right')
        self.canvas,self.body=scroll(main)
        self.query.trace_add('write',lambda *_:self.draw())
        r.bind('<Control-k>',lambda e:self.entry.focus_set());r.bind('<Escape>',lambda e:self.query.set(''))
        self.overlay=o=tk.Toplevel(r);o.withdraw();o.title('Overcommand   /   Quick controls');o.configure(bg=BG);o.attributes('-topmost',self.opts['top'])
        o.geometry('385x495+42+70');o.minsize(330,320);o.protocol('WM_DELETE_WINDOW',o.withdraw);o.bind('<Escape>',lambda e:o.withdraw())
        line=box(o);line.pack(fill='x',padx=8,pady=8)
        self.combo=combo=ttk.Combobox(line,values=[tr(n) for n in ['Favorites',*GROUPS]],textvariable=self.overlay_group,state='readonly',width=15)
        combo.pack(side='left');combo.bind('<<ComboboxSelected>>',lambda e:self.quick())
        btn(line,'Hide',o.withdraw).pack(side='right');btn(line,'All off',self.all_off,CARD,GOLD).pack(side='right',padx=4)
        label(o,'',9,MUT,textvariable=self.status,wraplength=315).pack(side='bottom',pady=6)
        tk.Scale(o,from_=60,to=100,orient='horizontal',showvalue=False,bg=BG,troughcolor=CARD,highlightthickness=0,command=lambda v:o.attributes('-alpha',int(v)/100)).pack(side='bottom',fill='x')
        self.scale=o.winfo_children()[-1];self.scale.set(self.opts['opacity']);o.attributes('-alpha',self.opts['opacity']/100)
        self.oc,self.ob=scroll(o)
        r.bind_all('<MouseWheel>',self.wheel)
        self.compact=False;self.body.bind('<Configure>',self.resize,add='+')
        self.toast=label(r,'',12,BG,True,padx=18,pady=10);self.fade=None
        self.go('Overview');self.quick()
        self.sidebar_orders=SidebarOrders();self.hotkeys_stop=threading.Event();self.startkeys()
        for ms,fn in [(10,self.poll_sidebar),(25,self.poll_field),(40,self.poll_events),(50,self.monitor),(200,self.fast_monitor),(800,self.assist),(250,self.refresh)]:r.after(ms,fn)
        r.protocol('WM_DELETE_WINDOW',self.quit)
    def settings(self,p):
        vals={}
        for title,key,choices in [('Theme','theme',list(THEMES)),('Language','language',['עברית','English']),('Keyboard','mode',['Alt','Ctrl+Shift'])]:
            row=box(p,CARD);row.pack(fill='x',pady=4)
            label(row,title,11,FG,True).pack(side='left',padx=15,pady=9)
            cb=ttk.Combobox(row,values=choices,state='readonly');cb.set(self.opts[key]);cb.pack(side='right',padx=10);vals[key]=cb
        for title,key in [('Sound','sound'),('Visual feedback','flash'),('Keep overlay on top','top')]:
            vals[key]=tk.BooleanVar(value=self.opts[key])
            tk.Checkbutton(p,text=tr(title),variable=vals[key],font=('Segoe UI',11),bg=BG,fg=FG,activebackground=PANEL,activeforeground=GREEN,selectcolor=CARD).pack(anchor='w',pady=4)
        label(p,'Opacity').pack(anchor='w')
        vals['opacity']=tk.Scale(p,from_=60,to=100,orient='horizontal',bg=BG,fg=FG,highlightthickness=0,troughcolor=CARD)
        vals['opacity'].set(self.opts['opacity']);vals['opacity'].pack(fill='x')
        def apply():
            global LANG,BG,PANEL,CARD,GREEN
            old=(BG,PANEL,CARD,GREEN);was=LANG
            values={k:v.get() for k,v in vals.items()}
            if self.opts['mode']!=values['mode']:
                self.opts['custom'+self.opts['mode']]=SHORTCUTS.copy()
                self.hotkeys_stop.set();self.worker.join()
                SHORTCUTS.update(self.opts.get('custom'+values['mode'],SIMPLE if values['mode']=='Alt' else CLASSIC))
            self.opts.update(values)
            LANG=self.opts['language'];BG,PANEL,CARD,GREEN=THEMES[self.opts['theme']]
            palette=dict(zip(old,(BG,PANEL,CARD,GREEN)))
            def paint(w):
                for k in ('bg','fg','activeforeground','activebackground','highlightbackground','troughcolor','insertbackground'):
                    if not isinstance(w,ttk.Widget) and k in w.keys() and str(w[k]) in palette:w.configure(**{k:palette[str(w[k])]})
                if isinstance(w,tk.Canvas):
                    for i in w.find_all():
                        if w.type(i) in ('polygon','text'):
                            col=w.itemcget(i,'fill')
                            if col in palette:w.itemconfigure(i,fill=palette[col])
                if isinstance(w,(tk.Label,tk.Button)) and not str(w.cget('textvariable')):
                    s=w['text'];w.configure(text=tr(next((a for a,b in HE.items() if b==s),s) if was=='עברית' else s))
                for child in w.winfo_children():paint(child)
            paint(self.root)
            for i,(n,b) in enumerate(self.nav.items()):b.configure(text=f'{i+1:02}   '+tr(n))
            self.overlay.attributes('-topmost',self.opts['top']);self.scale.set(self.opts['opacity'])
            self.combo.configure(values=[tr(n) for n in ['Favorites',*GROUPS]])
            self.combo.current(0)
            if self.hotkeys_stop.is_set():self.hotkeys_stop.clear();self.startkeys()
            self.save();self.quick();self.go('Settings');self.status.set(tr('Settings saved'))
        btn(p,'Save settings',apply,GREEN,BG).pack(fill='x',pady=10)
    def profiles_page(self,p):
        label(p,'Only selected switches turn on. Others stay unchanged.',10,MUT,wraplength=470).pack(anchor='w')
        def remove(n):
            if messagebox.askyesno(tr('Delete'),n+'?'):
                del self.profiles[n];self.save();self.draw()
        for n in self.profiles:
            row=box(p,CARD);row.pack(fill='x',pady=3)
            btn(row,'Apply',lambda n=n:self.activate(n),GREEN,BG).pack(side='right')
            btn(row,'Delete',lambda n=n:remove(n),CARD,GOLD).pack(side='right')
            label(row,n,11,FG,True).pack(side='left',padx=6)
            label(p,' · '.join(tr(k) for k in self.profiles[n]),9,MUT,wraplength=470).pack(anchor='w')
        label(p,'Profile name',10,GREEN,True).pack(anchor='w',pady=6)
        name=tk.Entry(p,font=('Segoe UI',12),bg=CARD,fg=FG,insertbackground=GREEN);name.pack(fill='x')
        grid=box(p);grid.pack(fill='x',pady=6)
        flags={}
        for i,n in enumerate(self.flags):
            flags[n]=tk.BooleanVar(value=self.flags[n].get())
            tk.Checkbutton(grid,text=tr(n),variable=flags[n],bg=BG,fg=FG,activeforeground=GREEN,activebackground=CARD,selectcolor=PANEL,font=('Segoe UI',10)).grid(row=i//2,column=i%2,sticky='w',pady=4,padx=8)
        def add():
            n=name.get().strip()[:32];keys=[k for k,v in flags.items() if v.get()]
            if not n or not keys:self.status.set(tr('Select switches and enter a name'));return
            if n in self.profiles and not messagebox.askyesno(tr('Save'),n+'?'):return
            self.profiles[n]=keys;self.save();self.draw();self.status.set(tr('Profile saved'))
        btn(p,'Save profile',add,GREEN,BG).pack(fill='x')
    def activate(self,n):
        if not self.target:self.status.set(self.yuri_notice() if self.yuri else tr('Connect to the game first.'));return
        errors=[]
        for k in self.profiles[n]:
            if not self.flags[k].get():self.dispatch_shortcut(k)
            if not self.flags[k].get():errors.append(tr(k))
        self.status.set((tr('Profile incomplete')+' / '+', '.join(errors)) if errors else tr('Profile applied')+' / '+n)
    def feedback(self,n):
        on=self.flags[n].get()
        if self.opts['sound']:
            winsound.PlaySound('SystemAsterisk' if on else 'SystemDefault',winsound.SND_ALIAS|winsound.SND_ASYNC|winsound.SND_NODEFAULT)
        if self.opts['flash']:
            self.toast.configure(text=tr(n)+'   '+tr('ON' if on else 'OFF'),bg=GREEN if on else GOLD,fg=BG)
            self.toast.place(relx=.5,rely=.88,anchor='center');self.toast.lift()
            if self.fade:self.root.after_cancel(self.fade)
            self.fade=self.root.after(1200,self.toast.place_forget)


    def resize(self,e):
        if (e.width<690)!=self.compact:
            self.compact=e.width<690;self.root.after_idle(self.draw)
    def wheel(self,e):
        c=self.oc if e.widget.winfo_toplevel()==self.overlay else self.railcanvas if e.x_root<self.root.winfo_rootx()+184 else self.canvas
        if c.bbox('all')[3]>c.winfo_height(): c.yview_scroll(-int(e.delta/120),'units')
    def record(self,*_):
        self.history.insert(0,time.strftime('%H:%M:%S')+'    '+self.status.get());del self.history[80:]
        if getattr(self,'page','')=='History':self.root.after_idle(self.draw)
    def save(self):
        try:
            self.config.parent.mkdir(exist_ok=True,parents=True)
            temp=self.config.with_suffix('.tmp');temp.write_text(json.dumps(dict(keys=SHORTCUTS,favorites=self.favs,opts=self.opts,profiles=self.profiles)));temp.replace(self.config)
        except OSError as exc:self.status.set(str(exc))
    def startkeys(self):
        self.worker=threading.Thread(target=self.hotkey_worker,daemon=True);self.worker.start()
    def remap(self,n=None,key=None):
        position=self.canvas.yview()[0];self.hotkeys_stop.set();self.worker.join()
        if n:
            for other,v in SHORTCUTS.items():
                if v==key:SHORTCUTS[other]=SHORTCUTS[n];break
            SHORTCUTS[n]=key
        else:SHORTCUTS.update(SIMPLE if self.opts['mode']=='Alt' else CLASSIC)
        self.hotkeys_stop.clear();self.startkeys();self.save();self.draw();self.quick();self.status.set('Shortcuts updated.');self.root.after_idle(lambda:self.canvas.yview_moveto(position))
    def favorite(self,n):
        if n in self.favs:self.favs.remove(n)
        else:self.favs.append(n)
        self.save();self.draw();self.quick()
    def go(self,n):
        self.page=n;self.query.set('');self.canvas.yview_moveto(0)
        for k,b in self.nav.items():b.configure(bg='#204139' if k==n else PANEL,fg=GREEN if n==k else MUT)
    def refresh(self):
        self.badge.configure(text=(('מחובר' if self.target else 'מנותק')+'  /  פעילים '+str(sum(v.get() for v in self.flags.values()))) if LANG=='עברית' else ('Connected' if self.target else 'Offline')+'  /  '+str(sum(v.get() for v in self.flags.values()))+' active',fg=GREEN if self.target else MUT)
        if self.yuri and not self.target:
            self.badge.configure(text=('יורי זוהה • קרב מקומי' if LANG=='עברית' else 'Yuri • Skirmish'),fg=GOLD)
        for n,b in self.indicators+self.quickbuttons:
            if b.winfo_exists():
                state='disabled' if self.mode=='mo_live' and n not in omega.ALLOWED else 'disabled' if self.mode in ('blocked','unsupported','omega') and n not in ('Command menu','Connect','Selection menu') else 'normal'
                if str(b['state'])!=state:b.configure(state=state)
            if n in self.flags and b.winfo_exists():
                on=self.flags[n].get()
                b.configure(text=tr('ON' if on else 'OFF'),bg=GREEN if on else '#26374c',fg=BG if on else MUT)
        self.root.after(180,self.refresh)
    def card(self,p,n,small=False):
        line=box(p,CARD);line.pack(fill='x',pady=3,padx=3) if small else None
        if not small:btn(line,'★' if n in self.favs else '☆',lambda:self.favorite(n),CARD,GOLD if n in self.favs else MUT).pack(side='right')
        action=btn(line,'OFF' if n in self.flags else 'Run',lambda:self.dispatch_shortcut(n),'#26374c',GREEN,width=4)
        action.pack(side='right',padx=5,pady=6)
        (self.quickbuttons if small else self.indicators).append((n,action))
        label(line,('Alt+' if self.opts['mode']=='Alt' else 'C+S+')+SHORTCUTS[n],9,MUT,True).pack(side='right',padx=4)
        icon=art(line,n,25 if small else 38);icon.pack(side='left',padx=8)
        name=label(line,n,9 if small else 10,FG,True,anchor='w',justify='left',wraplength=150 if small else 178);name.pack(fill='x',pady=(6,2))
        targets=[icon,line,name]
        if not small:
            yr_hints={'All factions':'For a new match only. Opens the Yuri tab.','Start all-factions Skirmish':'Choose All factions before launch.','Free spending':'Refills spent credits periodically.','Instant units':'Advances active unit queues to the final step.','Protect selection':'Large armor boost for selected objects.','Build beyond base':'Raises placement range. May affect AI.','Reveal map':'Requires a deployed construction yard. May affect AI.','Radar always on':'Requires a deployed construction yard. May affect AI.','Veteran factory':'Select a barracks or war factory. Affects its category.'}
            hint=label(line,yr_hints.get(n,HINT[n]) if isinstance(self.target,Yuri) and LANG=='English' else HINT[n],9,MUT,anchor='nw',justify='left',wraplength=180)
            hint.pack(fill='both',expand=True,pady=(0,8));hint.bind('<Configure>',lambda e:hint.configure(wraplength=max(115,e.width-3)));targets.append(hint)
        for t in targets:
            t.configure(cursor='hand2');t.bind('<Button-1>',lambda e:self.dispatch_shortcut(n))
        return line
    def quick(self):
        for w in self.ob.winfo_children():w.destroy()
        self.quickbuttons=[]
        for n in GROUPS.get(['Favorites',*GROUPS][self.combo.current()],self.favs):self.card(self.ob,n,True)
        if not self.quickbuttons:label(self.ob,'Star a command in the main window.',10,MUT).pack()
        self.oc.yview_moveto(0)
    def selection_menu(self):
        self.combo.current(3);self.quick();self.show_overlay()
    def omega_panel(self,p):
        d=omega.root()
        he=LANG=='עברית'
        def t(a,b):return b if he else a
        def line(text,color=MUT):
            label(p,text,10,color,justify='left',wraplength=520).pack(anchor='w',pady=5)
        line('MENTAL OMEGA   /   '+omega.version(d)+'   /   SKIRMISH',GREEN)
        line(t('Player only. Start an offline Skirmish with a single human. No shared lobby changes.','רק לשחקן שלך. התחל קרב מקומי עם שחקן אנושי יחיד. הגדרות הלובי נשארות ללא שינוי.'))
        line(t('Experimental. Commands require verified ownership.','ניסיוני. הפקודות דורשות אימות בעלות.'),GOLD)
        if self.mode=='mo_live' and isinstance(self.target,omega.Omega):
            line(t('Select your units before using speed, protection or rapid fire. Veteran production covers infantry and vehicles. Alt+M scans once. Explored terrain can persist.','בחר יחידות שלך לפני הפעלת מהירות, הגנה או ירי מהיר. ייצור ותיקים חל על חי״ר וכלי רכב. חשיפת מפה ניסיונית ושטח שהתגלה עשוי להישאר גלוי.'))
            for name in omega.ACTIONS:
                self.card(p,name,True)
                self.indicators.append(self.quickbuttons.pop())
        else:line(t('Waiting for Mental Omega 3.3.6','ממתין למנטל אומגה 3.3.6'))
        if (d/'MentalOmegaClient.exe').is_file():btn(p,t('Open folder','פתח תיקייה'),lambda:__import__('os').startfile(str(d))).pack(anchor='w')
    def draw(self):
        p=self.body
        for w in p.winfo_children():w.destroy()
        self.indicators=[];q=self.query.get().strip().lower();page=self.page
        self.title.configure(text=tr('Search results' if q else page))
        def note(t):label(p,t,10,MUT,justify='left',wraplength=490).pack(anchor='w',pady=6)
        if not q and page=='Mental Omega':return self.omega_panel(p)
        if not q and page=='Settings':return self.settings(p)
        if not q and page=='Profiles':return self.profiles_page(p)
        if not q and page=='History':
            for h in self.history or ['No events this session.']:note(h)
            return
        if not q and page=='Yuri':
            note('הגדרות למשחק חדש. לפקודות בזמן משחק עבור לסקירה.' if LANG=='עברית' else 'Optional rules for new matches. Live commands are in Overview.')
            note('ניסיוני למשחק מקומי. השינויים חלים גם על המחשב. בכל הפעלה נוצר עותק חדש מקבצי המשחק שלך.' if LANG=='עברית' else 'Experimental offline Skirmish. Rules affect AI too. Choose your own game and rules files when launching. Each launch creates a separate local copy.')
            for i,(k,(title,_)) in enumerate(MODS.items()):
                tk.Checkbutton(p,text=['»','★','✚','↶','⚑'][i]+'    '+tr(title),variable=self.mods[k],bg=CARD,fg=FG,activebackground=PANEL,activeforeground=GREEN,selectcolor=BG,font=('Segoe UI',12),anchor='w',pady=12).pack(fill='x',pady=4)
            btn(p,'Launch Yuri',self.launch_yr,GREEN,BG).pack(anchor='w',pady=10);btn(p,'Reset rules',lambda:[v.set(False) for v in self.mods.values()]).pack(anchor='w')
            return
        if not q and page=='Shortcuts':
            note(self.opts['mode']+'   /   '+tr('Swaps occupied keys automatically'))
            btn(p,'Restore defaults',self.remap).pack(anchor='w')
            for n,k in SHORTCUTS.items():
                row=box(p,CARD);row.pack(fill='x',pady=2)
                label(row,n,10,FG,True).pack(side='left',padx=12)
                cb=ttk.Combobox(row,state='readonly',width=6,values=list('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')+([] if self.opts['mode']=='Alt' else ['F'+str(i) for i in range(1,12)]))
                cb.bind('<MouseWheel>',lambda e:(self.wheel(e),'break')[1]);cb.set(k);cb.pack(side='right',padx=10,pady=7);cb.bind('<<ComboboxSelected>>',lambda e,n=n:self.remap(n,e.widget.get()))
                label(row,self.opts['mode']+' +',9,MUT).pack(side='right')
            return
        note(self.opts['mode']+'   /   '+tr('Single player only')+'     ★  '+tr('Favorites'))
        groups={'Matches':[n for n in DEFAULTS if q in (n+' '+HINT[n]+' '+HE[n]+' '+HE[HINT[n]]).lower()]} if q else GROUPS if page=='Overview' else {page:GROUPS.get(page,self.favs)}
        for i,(g,names) in enumerate(groups.items()):
            label(p,tr(g) if LANG=='עברית' else g.upper(),9,[GREEN,'#85baff',GOLD,'#c0a6ff'][i%4],True).pack(anchor='w',pady=(10,3))
            if not names:note('No matches.' if q else 'Use the star on a command to add it here.')
            grid=box(p);grid.pack(fill='x')
            cols=1 if self.compact else 2
            for j in range(cols):grid.columnconfigure(j,weight=1,uniform='cards')
            for j,n in enumerate(names):self.card(grid,n).grid(row=j//cols,column=j%cols,padx=3,pady=3,sticky='nsew')

    def check_connection(self):
        if not self.target:
            self.auto.set(False); self.reserve.set(False); self.status.set('Connect to RA2 first.')
    def assist(self):
        try:
            if self.target and self.target.alive():
                if self.reserve.get():
                    h=self.target.player_house()
                    money=struct.unpack('<i',self.target.read(h+(0x30c if isinstance(self.target,Yuri) else 0x24c),4))[0]
                    if 0<=money<100000: self.target.add_credits(100000-money)
                if self.auto.get(): self.target.finish_construction()
        except Exception as exc:
            self.auto.set(False); self.reserve.set(False); self.status.set(str(exc))
        finally: self.root.after(800,self.assist)
    def launch_yr(self):
        try:
            if yuri_ids():
                self.status.set(('צא מיורי לפני הפעלה עם חוקים חדשים' if LANG=='עברית' else 'Exit Yuri before launching with new rules.'));return
        except OSError as exc:
            self.status.set(str(exc));return
        if self.yrproc and self.yrproc.poll() is None:
            self.status.set('Yuri is already running.'); return
        if self.target:
            self.status.set('Exit RA2 before launching Yuri.'); return
        try:
            local=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
            home=next((p for p in [local,*list(local.parents)[:2]] if (p/'R2P-Test/Game/gamemd.exe').exists() and (p/'yr.ini').exists()),None)
            path=str(home/'R2P-Test/Game/gamemd.exe') if home else filedialog.askopenfilename(title='Select gamemd.exe from your own installation',filetypes=[('Yuri','gamemd.exe')])
            if not path: return
            game=Path(path).resolve()
            if game.name.lower()!='gamemd.exe': raise ValueError('Select gamemd.exe')
            ini=str(home/'yr.ini') if home else filedialog.askopenfilename(title='Select your own original rulesmd.ini',filetypes=[('Rules','*.ini')])
            if not ini: return
            if hashlib.sha256(game.read_bytes()).hexdigest()!=__import__('yuri').YR_HASH:raise ValueError('Yuri executable not recognized')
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
            self.status.set('Start Skirmish and build a production building before enabling All factions.')
            self.root.after(2000,self.connect)
        except OSError as exc:
            self.status.set('Optional All-Factions profile missing or unavailable. Profile not bundled.')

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
                    wanted = {i for i, action in keys.items() if active or (self.opts['mode']!='Alt' and action == 'Command menu')}
                    for i in registered - wanted:
                        user.UnregisterHotKey(None, i)
                        registered.remove(i)
                    for i in wanted - registered:
                        if user.RegisterHotKey(None, i, 0x4001 if self.opts['mode']=='Alt' else 0x4006, shortcut_vk(SHORTCUTS[keys[i]])):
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

    def dispatch_shortcut(self,name):
        if self.mode=='mo_live' and name not in omega.ALLOWED:self.status.set('MO: player-only commands');return
        if self.mode in ('blocked','unsupported','omega') and name not in ('Command menu','Connect','Selection menu'):
            self.status.set(self.yuri_notice() if self.mode=='rules' else self.build['text']);return
        before=self.flags[name].get() if name in self.flags else None
        self.execute(name)
        if name in self.flags and before!=self.flags[name].get():self.feedback(name)
    def execute(self, name):
        if self.mode=='mo_live' and name not in omega.ALLOWED:self.status.set('MO: player-only commands');return
        if (isinstance(self.target,Yuri) or self.page=='Yuri') and name in ('Start all-factions Skirmish','All factions'):
            self.mods['AllFactions'].set(True);self.go('Yuri')
            self.status.set('Exit Yuri, then use Launch Yuri for a new all-factions Skirmish.');return
        if name=='+ $500,000':return self.add_credits(500000)
        if name in ('Credit floor','Auto finish'):
            if isinstance(self.target,Yuri):
                try:self.target.check()
                except (ValueError,OSError) as exc:self.status.set(str(exc));return
            v=self.flags[name];v.set(not v.get());self.check_connection()
            if self.target:self.status.set(tr(name)+' / '+tr('ON' if v.get() else 'OFF'))
            return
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
    def detect_yuri(self):
        self.yuri=tuple(yuri_ids())
        return bool(self.yuri)
    def yuri_notice(self):
        return ('יורי זוהה. יש להתחיל קרב מקומי.' if LANG=='עברית' else 'Yuri detected. Waiting for offline Skirmish.')
    def detach(self):
        if self.target:
            if self.target.alive():
                for n in list(self.owned_patches):
                    try:self.target.set(n,False)
                    except Exception:pass
            self.target.close()
        self.target=None;self.game_pid=None;self.owned_patches.clear();self.draw()
        for v in self.flags.values():v.set(False)
    def scan(self,manual=False):
        try:
            items=[(pid,process_path(pid)) for pid in processes(NAMES)]
            current=choose(items)
            if not items:
                for cid in processes(('clientdx.exe','clientogl.exe','clientxna.exe')):
                    folder=Path(process_path(cid)).parent.parent
                    if (folder/'MentalOmegaClient.exe').is_file():
                        current=('Mental Omega '+omega.version(folder),'omega',cid)
                        break
        except OSError as e:
            current=('Scan error '+str(e),'blocked',None)
        if not manual and current==self.identity and (not self.target or self.target.alive()):return
        title,self.mode,pid=current
        self.identity=current
        if self.target and (pid!=self.game_pid or not self.target.alive() or self.mode not in ('live','rules','mo_live')):self.detach()
        self.yuri=(pid,) if self.mode=='rules' else ()
        he=LANG=='עברית'
        descriptions={'mo_live':'Player only','omega':'Waiting for Skirmish','live':'RA2','idle':'ממתין למשחק' if he else 'Waiting for game','blocked':'חסום' if he else 'Blocked','unsupported':'גרסה לא נתמכת' if he else 'Unsupported build','rules':'קרב מקומי' if he else 'Skirmish'}
        self.build.configure(text=(title+'   •   ' if title else '')+descriptions[self.mode],fg=GREEN if self.mode=='live' else GOLD)
        if self.mode in ('live','rules','mo_live'):
            if self.mode=='mo_live':self.go('Mental Omega')
            elif self.page=='Yuri':self.go('Overview')
            if not self.target:self.attach(pid)
        
        elif self.mode=='omega':
            self.go('Mental Omega');self.status.set(descriptions[self.mode])
        else:self.status.set(descriptions[self.mode])
    def monitor(self):
        try:
            self.scan()
            if isinstance(self.target,Yuri):
                t=self.target
                try:
                    h=t.check()
                    desc=('Mental Omega 3.3.6' if isinstance(t,omega.Omega) else 'Yuri 1.001')+f'   /   Skirmish   /   ${t.cash(h):,}   /   {len(t.vec(0xA8ECB8))} selected'
                    if isinstance(t,omega.Omega) and t.reveal:
                        r=t.reveal
                        desc+=f' / Map {100*r.done//len(r.cells)}% / {r.updated} updated'
                        if r.done==len(r.cells):
                            t.set('Reveal map',False)
                            self.flags['Reveal map'].set(False)
                            self.owned_patches.discard('Reveal map')
                            self.status.set(f'Map scan complete / {r.updated} updated')
                    self.build.configure(text=desc,fg=GREEN)
                except (ValueError,OSError) as e:
                    self.build.configure(text=('Mental Omega / ' if isinstance(t,omega.Omega) else 'Yuri 1.001 / ')+str(e),fg=GOLD)
                    t.clear()
                    self.owned_patches.clear()
                    for v in self.flags.values():v.set(False)
        finally:self.root.after(1000,self.monitor)
    def fast_monitor(self):
        if isinstance(self.target,Yuri):
            try:self.target.tick()
            except (ValueError,OSError) as e:
                self.status.set(str(e))
                try:self.target.reset()
                except (ValueError,OSError):self.target.clear()
                self.owned_patches.clear()
                for v in self.flags.values():v.set(False)
            self.root.after(5 if getattr(self.target,'reveal',None) else 40,self.fast_monitor);return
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
        self.scan(True)
    def attach(self,pid):
        try:
            ids=[pid]
            self.target=omega.Omega(pid,sys.modules[__name__]) if self.mode=="mo_live" else Yuri(pid,sys.modules[__name__]) if self.mode=='rules' else Target(pid)
            for name,var in self.toggles.items(): var.set(self.target.state(name))
            self.game_pid = ids[0]
            self.draw()
            if self.mode=='mo_live':self.status.set('Mental Omega / Checking offline player');return
            self.status.set('Yuri 1.001 • Offline Skirmish' if isinstance(self.target,Yuri) else f'Connected • Red Alert 2 1.006 • PID {ids[0]}')
        except Exception as exc:
            if self.target: self.target.close(); self.target=None
            self.status.set(str(exc))
    def toggle(self,name):
        try:
            if not self.target: raise ValueError('Connect to the game first.')
            self.target.set(name,self.toggles[name].get())
            if self.toggles[name].get(): self.owned_patches.add(name)
            else: self.owned_patches.discard(name)
            self.status.set(tr(name)+' / '+tr('ON' if self.toggles[name].get() else 'OFF'))
        except Exception as exc:
            try: self.toggles[name].set(self.target.state(name) if self.target else False)
            except Exception: self.toggles[name].set(False)
            self.status.set(str(exc))
    def add_credits(self,amount):
        try:
            if not self.target: raise ValueError('Connect to the game first.')
            balance=self.target.add_credits(amount)
            self.status.set(f'נוספו ${amount:,}  /  יתרה ${balance:,}' if LANG=='עברית' else f'Added ${amount:,}. Player credits: ${balance:,}')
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
        if isinstance(self.target,Yuri):
            try:
                for n in list(self.target.enabled):self.target.set(n,False)
                self.target.reset()
                for v in self.flags.values():v.set(False)
                self.owned_patches.clear();self.status.set('All cheats off.')
            except (ValueError,OSError) as exc:self.status.set(str(exc))
            return
        self.target.field.rapid.clear()
        self.target.field.factories.clear()
        for name,var in self.toggles.items():
            try: self.target.set(name,False); var.set(False); self.owned_patches.discard(name)
            except Exception as exc: errors.append(f'{name}: {exc}')
        self.status.set('All cheats off.' if not errors else 'Could not turn off: ' + '; '.join(errors))
    def quit(self):
        self.opts['opacity']=self.scale.get();self.save()
        self.hotkeys_stop.set()
        if self.target:
            for name in self.owned_patches:
                try: self.target.set(name,False)
                except Exception: pass
            self.target.close()
        self.worker.join(timeout=1)
        for event in self.root.tk.call('after','info'):
            self.root.after_cancel(event)
        self.root.destroy()
    def run(self): self.root.mainloop()
if __name__ == '__main__': App().run()


