#include <LocomotionClass.h>
#include <ScenarioClass.h>
#include <set>
namespace Overcommand {
using Modes=LocomotionClass::CLSIDs;
static std::set<DWORD> changed;
static ScenarioClass* scenario=nullptr;
static bool changeMotion(FootClass* f,HouseClass* owner,bool enable) {
    if(!eligible(f,owner) || f->BeingWarpedOut || f->WarpingOut || f->IsImmobilized ||
       f->IsAttackedByLocomotor || f->Destination || !f->Locomotor ||
       f->Locomotor->Is_Moving() || f->Locomotor->Is_Moving_Now())return false;
    auto* type=f->GetTechnoType();
    if(!type || type->Naval || type->Spawned)return false;
    if(!enable && !changed.count(f->UniqueID))return false;
    auto original=type->Locomotor;
    if(original!=Modes::Drive && original!=Modes::Walk && original!=Modes::Mech)return false;
    IPersist* persist=nullptr;
    if(FAILED(f->Locomotor->QueryInterface(__uuidof(IPersist),reinterpret_cast<void**>(&persist))) || !persist)return false;
    CLSID current{};
    auto result=persist->GetClassID(&current);
    persist->Release();
    if(FAILED(result) || current!=(enable?original:Modes::Teleport))return false;
    IPiggyback* pig=nullptr;
    if(SUCCEEDED(f->Locomotor->QueryInterface(__uuidof(IPiggyback),reinterpret_cast<void**>(&pig))) && pig){
        bool busy=pig->Is_Piggybacking();pig->Release();
        if(busy)return false;
    }
    auto next=LocomotionClass::CreateInstance(enable?Modes::Teleport:original);
    if(!next || FAILED(next->Link_To_Object(f)))return false;
    f->Locomotor=next;
    if(enable)changed.insert(f->UniqueID);else changed.erase(f->UniqueID);
    return true;
}
template<int Mode,bool keyboard=false> class Motion final: public CommandClass {
public:
    const char* GetName() const override {if(keyboard)return Mode==1?"OCChronoKey":"OCRestoreKey";return Mode==1?"OCChrono":Mode==2?"OCRestore":"OCRestoreAll";}
    const wchar_t* GetUIName() const override {return Mode==1?L"Chrono selection":Mode==2?L"Normal movement":L"Restore all movement";}
    const wchar_t* GetUICategory() const override {return L"Overcommand";}
    const wchar_t* GetUIDescription() const override {return L"Offline only. Stop ground units before changing movement.";}
    void Execute(WWKey) const override {
        auto* h=HouseClass::CurrentPlayer;
        if(!local(h))return;
        if(scenario!=ScenarioClass::Instance){changed.clear();scenario=ScenarioClass::Instance;}
        int count=0;
        auto change=[&](ObjectClass* obj) {
            if(!obj || (obj->WhatAmI()!=AbstractType::Infantry && obj->WhatAmI()!=AbstractType::Unit))return;
            try{if(changeMotion(static_cast<FootClass*>(obj),h,Mode==1))++count;}
            catch(const _com_error&){return;}
        };
        if constexpr(Mode==3){for(auto* t:TechnoClass::Array)change(t);}
        else {for(auto* t:ObjectClass::CurrentObjects)change(t);}
        report(Mode==1?"chrono":"normal",count);
    }
};
class PhoneClone final:public CommandClass {
public:
    const char* GetName() const override{return "OCPhoneClone";}
    const wchar_t* GetUIName() const override{return L"Remote clone";}
    const wchar_t* GetUICategory() const override{return L"Overcommand";}
    const wchar_t* GetUIDescription() const override{return L"Offline clone button";}
    void Execute(WWKey k)const override{Clone().Execute(k);}
};
template<class T> bool addCommand(){
    auto* c=GameCreate<T>();
    if(c && CommandClass::Array.AddItem(c))return true;
    if(c)GameDelete(c);
    return false;
}
}
