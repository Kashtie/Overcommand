#pragma once
namespace Overcommand {
template<class Cell,class Allowed,class Spawn>
constexpr bool nearby(Cell origin, Allowed allowed, Spawn spawn) {
    for (int r=1;r<=3;++r)
        for (int y=-r;y<=r;++y) for (int x=-r;x<=r;++x) {
            if (x!=-r && x!=r && y!=-r && y!=r) continue;
            Cell pos=origin;
            pos.X+=x; pos.Y+=y;
            if (pos.X<0 || pos.Y<0 || pos.X>=512 || pos.Y>=512) continue;
            if (allowed(pos) && spawn(pos)) return true;
        }
    return false;
}
}

