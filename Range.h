#pragma once
constexpr bool extendRange(bool offlinePlayer,int playerIndex,int builderIndex,bool requested) {
    return offlinePlayer && playerIndex>=0 && playerIndex==builderIndex && requested;
}
static_assert(extendRange(true,1,1,true));
static_assert(!extendRange(true,1,2,true));
static_assert(!extendRange(false,1,1,true));
static_assert(!extendRange(true,1,1,false));
static_assert(!extendRange(true,-1,-1,true));
