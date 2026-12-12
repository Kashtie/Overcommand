#include "Placement.h"
struct Cell {short X,Y;};
constexpr int testPlacement(){
    using Overcommand::nearby;
    int calls=0;
    auto all=[](Cell){return true;};
    auto blocked=[&](Cell){++calls;return false;};
    auto ok=[&](Cell){++calls;return true;};
    if(nearby(Cell{50,50},blocked,ok)||calls!=48)return 1;
    calls=0;
    if(nearby(Cell{0,0},blocked,ok)||calls!=15)return 2;
    calls=0;
    if(!nearby(Cell{50,50},all,ok)||calls!=1)return 3;
    calls=0;
    if(!nearby(Cell{50,50},all,[&](Cell){return ++calls==3;})||calls!=3)return 4;
    calls=0;
    if(!nearby(Cell{50,50},[](Cell p){return p.X==53;},ok)||calls!=1)return 5;
    calls=0;
    if(nearby(Cell{511,511},blocked,ok)||calls!=15)return 6;
    return 0;
}

static_assert(testPlacement()==0);
