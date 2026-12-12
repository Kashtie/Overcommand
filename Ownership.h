#pragma once
namespace Overcommand {
template<class T,class H>
constexpr bool eligible(const T* source,const H* owner) {
    return owner && source && source->Owner==owner && source->IsAlive &&
           source->IsOnMap && !source->InLimbo && !source->Transporter &&
           !source->MindControlledBy && !source->MindControlledByHouse &&
           !source->OnBridge && source->Health>0;
}
}
