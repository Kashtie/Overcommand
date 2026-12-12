#include "Ownership.h"
struct House {int index;};
struct Unit {
 House* Owner;
 bool IsAlive=true, IsOnMap=true, InLimbo=false, Transporter=false;
 bool MindControlledBy=false,MindControlledByHouse=false,OnBridge=false;
 int Health=100;
};
constexpr bool testOwnership(){
 using Overcommand::eligible;
 House me{1}, enemy{2}, ally{3};
 Unit u{&me};
 if(!eligible(&u,&me)||eligible(&u,&ally)||eligible(&u,&enemy))return false;
 u.MindControlledBy=true;
 if(eligible(&u,&me))return false;
 u.MindControlledBy=false;u.Health=0;
 if(eligible(&u,&me))return false;
 u.Health=100;u.Transporter=true;
 return !eligible(&u,&me);
}
static_assert(testOwnership());
