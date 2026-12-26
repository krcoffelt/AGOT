// The fields of the valley round the town: where each lies and what grows on it.
#pragma once
#include "StrandPlanPlots.h"

namespace Strand::Plan
{
// Plots follow the Mander's terraces and the curves of the four approach roads.
// Tint runs from young green grain through ripe wheat to turned soil.
struct FCroft
{
    float Tint;
    FRoad Boundary;
};
// None lies in the north field: the Blacks' army has fed its horses there for days.
inline const FCroft Farms[]={
    // South gate and the high path from Bitterbridge.
    {.62f,{{-84,-228},{-185,-205},{-227,-260},{-137,-316},{-100,-286}}},
    {.21f,{{-132,-331},{-245,-271},{-300,-309},{-275,-361},{-175,-390}}},
    {.89f,{{-299,-384},{-182,-411},{-222,-471},{-327,-438}}},
    {.54f,{{-20,-249},{84,-230},{143,-262},{119,-320},{43,-307},{-43,-318}}},
    {.16f,{{170,-226},{289,-203},{304,-249},{176,-291},{144,-259}}},
    {.73f,{{323,-209},{456,-171},{475,-261},{343,-280}}},
    {.37f,{{-44,-367},{35,-347},{75,-417},{-66,-448}}},
    {.69f,{{-380,-496},{-270,-523},{-304,-600},{-436,-571}}},
    // The eastern farm terraces leave a grass apron around the curtain.
    {.12f,{{288,-83},{375,-92},{427,-63},{400,-9},{293,-21}}},
    {.74f,{{296,7},{385,18},{368,105},{272,133}}},
    {.39f,{{265,150},{398,122},{435,204},{265,213}}},
    // Bridge road, mill meadows and the west ford.
    {.51f,{{-434,191},{-486,199},{-632,261},{-589,330},{-446,300}}},
    {.83f,{{-466,104},{-544,71},{-605,169},{-524,182}}},
    {.25f,{{-440,352},{-555,369},{-501,391},{-362,443},{-347,395}}},
    {.66f,{{-525,-128},{-666,-122},{-721,-210},{-571,-229}}},
    {.46f,{{-485,-237},{-391,-228},{-327,-273},{-405,-341},{-503,-334}}},
    {.93f,{{-446,-431},{-583,-407},{-611,-504},{-507,-528}}},
    {.22f,{{-735,175},{-936,117},{-954,213},{-747,232}}},
    {.8f,{{-856,41},{-727,80},{-698,-15},{-811,-55}}},
    {.45f,{{302,-490},{524,-395},{532,-527},{344,-568}}}
};
// How far inside a field a place is, 0 on open ground to 1 past the headland, and the tint of what grows there.
struct FCrop { float In=0,Tint=0; };
inline FCrop Crops(float X,float Z)
{
    for(const FCroft& Plot:Farms)
    {
        const auto& B=Plot.Boundary;
        if(std::abs(X-B[0].X)>275 || std::abs(Z-B[0].Z)>185) continue;
        bool Inside=false;
        float D=100.f;
        for(size_t I=0;I<B.size();++I)
        {
            auto A=B[I],C=B[(I+1)%B.size()];
            if((A.Z>Z)!=(C.Z>Z) && X<A.X+(C.X-A.X)*(Z-A.Z)/(C.Z-A.Z)) Inside=!Inside;
            D=std::min(D,PlotDetail::SegmentSq(X,Z,A,C));
        }
        if(Inside) return {Landform::Ease(.4f,4.4f,std::sqrt(D)),Plot.Tint};
    }
    return {};
}
// The three farmsteads: where the barn of each stands
inline constexpr FPoint Steads[]={{-258,-391},{326,-129},{-528,343}};
}
