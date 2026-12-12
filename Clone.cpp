#include "Ownership.h"
#include "Placement.h"
/* Overcommand - register once during command initialization in an offline
   Mental Omega 3.3.6 YRpp extension. The game owns command lifetime.
   Use the Keyboard menu to bind OvercommandClone. No worker thread. */
#include <CommandClass.h>
#include <SessionClass.h>
#include <HouseClass.h>
#include <MapClass.h>
#include <TechnoClass.h>
#include <TechnoTypeClass.h>
#include <Memory.h>
#include <vector>
#include <cstdio>

namespace Overcommand {
static void report(const char* event,int value) {
    FILE* out=nullptr;
    if (!fopen_s(&out,"OvercommandClone.log","a")) {
        fprintf(out,"%s %d\n",event,value);
        fclose(out);
    }
}
static bool local(HouseClass* owner) {
    if (!SessionClass::IsSingleplayer() || !owner || owner != HouseClass::CurrentPlayer ||
        HouseClass::IsCurrentPlayerObserver() || !owner->IsHumanPlayer ||
        !owner->IsInPlayerControl) return false;
    int humans = 0;
    for (auto* h : HouseClass::Array) {
        if (h && h->IsHumanPlayer) {
            if (h != owner) return false;
            ++humans;
        }
    }
    return humans == 1;
}

static bool place(TechnoTypeClass* type, HouseClass* owner, CellStruct origin) {
    auto& map = MapClass::Instance;
    return nearby(origin,[&](CellStruct pos) {
        auto* c=map.TryGetCellAt(pos);
        return c && (!type->Naval || c->LandType==LandType::Water) && map.IsWithinUsableArea(c,true) && !c->ContainsBridge() &&
            !c->FirstObject && !c->AltObject &&
            c->IsClearToMove(type->SpeedType,false,false,-1,type->MovementZone,-1,false);
    },[&](CellStruct pos) {
        return local(owner) && type->SpawnAtMapCoords(&pos,owner);
    });
}

class Clone final : public CommandClass {
public:
    const char* GetName() const override { return "OvercommandClone"; }
    const wchar_t* GetUIName() const override { return L"Clone selection"; }
    const wchar_t* GetUICategory() const override { return L"Overcommand"; }
    const wchar_t* GetUIDescription() const override {
        return L"Offline: create one new unit near each selected unit you own.";
    }
    void Execute(WWKey) const override {
        auto* owner = HouseClass::CurrentPlayer;
        report("local",local(owner));
        if (!local(owner)) return;
        // Snapshot IDs so spawning cannot extend or invalidate our selection iterator.
        std::vector<DWORD> ids;
        for (auto* obj : ObjectClass::CurrentObjects) {
            if (obj && (obj->WhatAmI()==AbstractType::Unit ||
                        obj->WhatAmI()==AbstractType::Infantry))
                ids.push_back(obj->UniqueID);
        }
        report("candidates",int(ids.size()));
        for (auto id : ids) {
            if (!local(owner)) return;
            TechnoClass* source = nullptr;
            for (auto* t : TechnoClass::Array)
                if (t && t->UniqueID==id) { source=t; break; }
            if (!eligible(source,owner)) continue;
            auto* type = source->GetTechnoType();
            auto* cell = source->GetCell();
            if (!type || !cell || type->Spawned) continue;
            int before=TechnoClass::Array.Count;
            bool success=place(type,owner,cell->MapCoords);
            report("spawn",success);
            report("change",TechnoClass::Array.Count-before);
        }
    }
};

bool RegisterClone() {
    auto* cmd = GameCreate<Clone>();
    if (!cmd) return false;
    if (CommandClass::Array.AddItem(cmd)) return true;
    GameDelete(cmd);
    return false;
}
}

#include "Range.inc"
#include "Motion.inc"
// YRpp game command registration event, as used by Phobos Commands/Commands.cpp.
// Registration only. Execution separately checks offline mode and ownership.
DEFINE_HOOK(0x533066, OvercommandRegisterCommands, 0x6)
{
    using namespace Overcommand;
    if(addCommand<Motion<1,true>>() && addCommand<Motion<2,true>>() && addCommand<Motion<1>>() && addCommand<Motion<2>>() && addCommand<Motion<3>>() && addCommand<PhoneClone>())
        report("motion",1);
    Overcommand::announceRange();
    Overcommand::report("registered",Overcommand::RegisterClone());
    return 0;
}

