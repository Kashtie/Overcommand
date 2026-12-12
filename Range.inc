#include "Range.h"
#include <ScenarioClass.h>
#include <BuildingTypeClass.h>
namespace Overcommand {
static void announceRange() {
    FILE* out=nullptr;
    if(!fopen_s(&out,"OvercommandRange.ready","w")) {
        fprintf(out,"%lu",GetCurrentProcessId());
        fclose(out);
    }
}
static bool requested(HouseClass* h) {
    FILE* in=nullptr;
    if(fopen_s(&in,"OvercommandRange.state","r"))return false;
    unsigned long pid=0,owner=0,uid=0,scenario=0;
    unsigned long long stamp=0;
    int n=fscanf_s(in,"%lu %lu %lu %lu %llu",&pid,&owner,&uid,&scenario,&stamp);
    fclose(in);
    return n==5 && pid==GetCurrentProcessId() && owner==reinterpret_cast<DWORD>(h)
        && uid==h->UniqueID && scenario==reinterpret_cast<DWORD>(ScenarioClass::Instance)
        && GetTickCount64()-stamp<3500;
}
}
// YRpp building proximity event used by Phobos Ext/BuildingType/Hooks.cpp.
// Only vary this player's distance calculation. Retain normal terrain checks.
DEFINE_HOOK(0x4A8F3E, OvercommandLocalBuildRange, 0x6) {
    auto* h=HouseClass::CurrentPlayer;
    if(!h || !Overcommand::local(h))return 0;
    const int builder=R->Stack<int>(0x38);
    if(builder!=h->ArrayIndex || !extendRange(true,h->ArrayIndex,builder,Overcommand::requested(h)))return 0;
    auto* type=R->ESI<BuildingTypeClass*>();
    if(!type || type->Adjacent<0 || type->Adjacent>=120)return 0;
    R->EAX(120);
    return 0x4A8F44;
}
