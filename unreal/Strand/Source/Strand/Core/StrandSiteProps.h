#pragma once
#include <cmath>

// Footprints are in mesh-local metres. The survey reverses north relative to
// the battle. Share the solids with the walker, siege navigation and renderer.
namespace Strand::Furnishing
{
struct FItem
{
    const char* Name;
    float X,Z,Yaw,HalfWidth,HalfDepth,Top,Scale=1,Lift=-.025f;
};
inline constexpr FItem Survey[]={
    {"market_bell",-50,44,0,1.74f,1.74f,6},
    {"bakehouse",-60,-49,180,2.22f,2,5},
    {"dovecote",-263,199,0,2.45f,2.45f,8.5f},
    {"cellar_hatch",-63,-46,90,.97f,.73f,.88f},
    {"threshold_kit",-70,-53.04f,0,1,.35f,2.6f,1,.85f},
    {"fire_buckets",80,-28,180,1.35f,.42f,2},
    {"wash_trough",8,-144,90,.96f,.66f,1},
    {"merchant_scales",-19.9f,7,0,1,.4f,1.55f},
    {"cloth_rack",-27.7f,6.8f,0,.95f,.68f,1.8f},
    {"bread_counter",-10,-7,180,1.1f,.44f,1.3f},
    {"pottery_shelf",9.6f,6.6f,0,1,.29f,1.7f},
    {"trout_sign",-23,-7,0,.1f,.1f,2.4f},
    {"dock_crane",-285.4f,157,90,1.16f,1.16f,4},
    {"net_rack",-284,152,90,1.35f,.55f,2},
    {"supply_bench",130,560,0,1.3f,.53f,.86f}
};
struct FLoad { const char* Name; float X,Z; };
inline constexpr FLoad Tools[]={{"hand_axe",.77f,-.39f},{"signal_horn",0,0},{"linen_roll",-.79f,-.17f}};
struct FPanel {float Left,Right,Back,Front;};
inline constexpr FPanel Stable[]={
    {-5.6f,5.6f,-5.75f,-5.1f}, {-5.75f,-5,-5.75f,5.05f}, {5,5.75f,-5.75f,5.05f},
    {-5.75f,-1.93f,4.35f,5.05f}, {1.93f,5.75f,4.35f,5.05f},
    {-5.4f,-1.93f,-5.4f,2.95f}, {1.93f,5.4f,-5.4f,2.95f},
    {-5.4f,-3.3f,2.6f,4.7f}, {3,5.4f,2.6f,4.7f},
    {-2.3f,-1.93f,2.5f,3}, {1.93f,3.05f,2.6f,3.6f},
    {-5.55f,-2.45f,5.5f,5.92f}, {2.45f,5.55f,5.1f,5.95f}
};
inline bool Blocks(float X,float Z)
{
    for(const auto& P:Survey)
    {
        const float DX=X-P.X,DZ=Z-P.Z;
        if(std::abs(DX)>3 || std::abs(DZ)>3) continue;
        const float A=.017453293f*P.Yaw,C=std::cos(A),S=std::sin(A);
        if(std::abs(DX*C-DZ*S)<P.HalfWidth*P.Scale+.21f &&
           std::abs(DX*S+DZ*C)<P.HalfDepth*P.Scale+.21f) return true;
    }
    return false;
}
}
