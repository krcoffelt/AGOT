#pragma once

#include <algorithm>
#include <cmath>

// Metres relative to market square. X east, Z north, water level zero.
namespace Strand::Plan
{
namespace Landform
{
inline float Sat(float T) { return T < 0.f ? 0.f : T > 1.f ? 1.f : T; }
inline float Blend(float A, float B, float T) { return A + (B - A) * T; }
inline float Ease(float A, float B, float V)
{
    const float T = Sat((V - A) / (B - A));
    return T * T * (3.f - 2.f * T);
}
inline float Radius(float X, float Z) { return std::sqrt(X * X + Z * Z); }
inline float Mound(float X, float Z) { return Ease(1.f, 0.f, Radius(X, Z)); }

// Hermite knots keep opposite banks parallel through the tight turn below the bridge.
inline float Channel(float Z)
{
    struct Knot { float North, East, Slope; };
    constexpr Knot Bend[] = {
        {-800,-2400,2}, {-280,-1200,2.05f}, {-165,-975,2.2f}, {-110,-810,3.35f},
        {-25,-560,2.5f}, {32,-405,2.2f}, {85,-336,.63f}, {131,-318,0},
        {190,-326,0}, {266,-342,0}, {380,-287,.63f}, {520,-205,.51f},
        {650,-140,.35f}, {800,-102,.3f}
    };
    for (int I = 1; I < int(sizeof Bend / sizeof Bend[0]); ++I)
    {
        const Knot A = Bend[I-1], B = Bend[I];
        if (Z > B.North) continue;
        const float D = B.North - A.North;
        const float T = Sat((Z - A.North) / D);
        return Blend(A.East, B.East, T*T*(3-2*T))
            + D*T*(1-T)*((1-T)*A.Slope - T*B.Slope);
    }
    const float T=Z-800.f;
    return -102.f+.3f*T+96.f*(1.f-std::cos(T*.0105f));
}
}

// The town wall is an oval of 480 by 385 m, except before the north gate. There it runs dead straight for 158 m, between
// two corner towers, and joins the oval by one straight length on either side.
struct FRimLine { float NX, NZ, D; };      // outward normal, and its distance from the market
inline constexpr float FrontZ = 192.f, FrontWest = -59.f, FrontEast = 99.f;
inline constexpr float JoinWestX = -109.2297f, JoinWestZ = 171.4074f, JoinEastX = 168.4388f, JoinEastZ = 137.1266f;      // where the straight lengths touch the oval
inline bool BeforeFront(float X, float Z) { return Z>100.f && X*JoinWestZ>JoinWestX*Z && X*JoinEastZ<JoinEastX*Z; }
inline const FRimLine* RimLines()
{
    static const auto Lines=[]{
        struct { FRimLine L[3]; } R;
        auto Make=[](float AX,float AZ,float BX,float BZ){
            const float U=BX-AX,V=BZ-AZ,L=std::sqrt(U*U+V*V);
            FRimLine N{-V/L,U/L,0}; N.D=N.NX*AX+N.NZ*AZ; return N;
        };
        R.L[0]={0,1,FrontZ};
        R.L[1]=Make(JoinWestX,JoinWestZ,FrontWest,FrontZ);
        R.L[2]=Make(FrontEast,FrontZ,JoinEastX,JoinEastZ);
        return R;
    }();
    return Lines.L;
}
// 0 at the market, 1 on the wall, more outside it.
inline float Rim(float X, float Z)
{
    const float Oval=Landform::Radius(X/240.f,Z/192.5f);
    if (!BeforeFront(X,Z)) return Oval;
    const FRimLine* L=RimLines();
    float Front=0;
    for (int I=0;I<3;++I) Front=std::max(Front,(L[I].NX*X+L[I].NZ*Z)/L[I].D);
    return std::min(Oval,Front);
}
// Metres from the middle of the wall, positive inside the town. Exact beside it.
inline float WallGap(float X, float Z)
{
    const float U=X/240.f, V=Z/192.5f, Oval=Landform::Radius(U,V);
    if (BeforeFront(X,Z))
    {
        const FRimLine* L=RimLines();
        float Front=0, Gap=0;
        for (int I=0;I<3;++I)
        {
            const float Along=L[I].NX*X+L[I].NZ*Z;
            if (Along/L[I].D>Front) { Front=Along/L[I].D; Gap=L[I].D-Along; }
        }
        if (Front<Oval) return Gap;
    }
    if (Oval<.05f) return 192.5f;      // at the market the formula below has no direction to measure along
    return (1.f-Oval)*Oval/std::max(1e-6f,Landform::Radius(U/240.f,V/192.5f));
}

inline float RiverX(float Z) { return Landform::Channel(Z); }

// Horizontal half-width, including the apparent widening where the river turns west.
inline float RiverWidth(float Z)
{
    using namespace Landform;
    const float West = Ease(98, -28, Z);
    const float Pond = Ease(131, 190, Z) * Ease(292, 190, Z);
    return 24.f + 24.f * Pond + 43.f * West
        + (1.f - Pond) * (1.f + West) * 2.f * std::sin((Z - 131.f) * .033f);
}

// The castle occupies a shelf on a spur extending west from the eastern ridge.
// Castle Street gains elevation across the entire approach with gentle landings.
constexpr float KeepLevel=21.f, GateLevel=6.f;
// Local +Z points downhill along the last straight of Castle Street.
// Keep the centre ramp continuous for wheels and put steps to either side.
namespace Apron
{
constexpr float C=.1740653f,S=.9847341f,Run=16.8f,Step=1.12f,Rise=.13f;
constexpr float TopX=148+S*Run,TopZ=40+C*Run;
inline float Down(float X,float Z){ return (TopX-X)*S+(TopZ-Z)*C; }
inline float Across(float X,float Z){ return (X-TopX)*C-(Z-TopZ)*S; }
inline bool Covers(float X,float Z,float Pad=0)
{
    if(X<146-Pad || X>176+Pad) return false;
    const float D=Down(X,Z);
    const float Width=5.9f-.41f*std::max(0.f,std::floor(-D/.74f)-5);
    return D>=-9.62f-Pad && D<=Run+Pad && std::abs(Across(X,Z))<Width+Pad;
}
inline float Tread(float X,float Z)
{
    const float D=std::clamp(Down(X,Z),0.f,Run);
    return KeepLevel+.032f-Rise*(std::abs(Across(X,Z))<1.67f ? D/Step : std::floor(D/Step));
}
}
inline float Approach(float X)
{
    const float T=Landform::Sat((X-38.f)/110.f);
    const float Rise=T<.2f ? 2.5f*T*T : T-.1f;
    return Landform::Blend(6.f,19.05f,Rise/.9f)+Landform::Sat((X-148.f)/16.54f)*1.95f;
}

inline float Height(float X, float Z)
{
    using namespace Landform;
    const float Town = Rim(X, Z);
    const float Fields = Ease(1.f, 2.25f, Town);
    const float East = Ease(390, 1000, X);
    const float North = Ease(387, 810, Z) * Ease(150, 590, std::abs(X));
    const float Ridges = East + (1.f - East) * North;
    const float Roll = std::sin(X * .009f + Z * .008f) + .53f * std::cos(Z * .015f - X * .011f);
    const float Soil = 6.f + .31f * std::sin(X * .019f) * std::cos(Z * .023f)
        + Fields * (2.6f + 1.9f * Roll) + Ridges * (40.f + 18.f * Roll + 6.f * std::cos(X * .022f));
    // Open water meadows give way to the western orchards, southern downs
    // and a paired wooded ridge beyond the east gate. The two saddle lines
    // stay low enough to see the camp and the castle from the main roads.
    float H=Soil;
    const float Uplands=Ease(1.04f,1.83f,Town);
    const float Fold=3.6f*std::sin(X*.017f+.75f*std::sin(Z*.021f))+
        2.1f*std::cos(.026f*Z-.007f*X)+.68f*std::sin(.061f*X-.033f*Z);
    H+=Uplands*(4.1f+Fold+1.35f*std::sin(.037f*Z+.022f*X));
    H+=13*Mound((X-304)/197,(Z+265)/144)+16*Mound((X+411)/200,(Z+388)/175)
       +19*Mound((X-348)/202,(Z-312)/167)+12*Mound((X+118)/132,(Z-364)/148)
       +24*Mound((X+594)/256,(Z-222)/130)+14*Mound((X-30)/220,(Z+712)/165);
    // A gradual fall toward the river, and smaller rises under the sept and the
    // south quarter. Keep the stalls, towers and gate thresholds on firm ground.
    H-=2.15f*Ease(-42,-230,X)*Ease(256,106,std::abs(Z));
    H+=2.15f*Mound((X+71)/108,(Z-100)/89)+2.8f*Mound((X-24)/164,(Z+130)/88)
       +1.3f*Mound((X+121)/76,(Z+87)/69);
    H=Blend(H,6.f,Ease(40,17,std::abs(Z))*Ease(82,42,std::abs(X)));
    const float Axis=41.f+11.f*std::sin(.017f*(X-159.f));
    float WestFace=Approach(X);
    const float Flank=Ease(148,39,std::abs(Z-Axis))*Ease(431,230,X)*Ease(10,45,X);
    H=Blend(H,WestFace,Flank);
    // Preserve the flat castle foundation, while the outer hillside continues
    // across the curtain instead of forming a circular mound at the last house.
    H=Blend(H,KeepLevel,Ease(44,31,Radius(X-192,Z-48)));
    if(X>140 && X<170 && std::abs(Z-42)<16)
    {
        const float D=Apron::Down(X,Z);
        const float Shelf=KeepLevel-std::max(0.f,D)*Apron::Rise/Apron::Step;
        H=Blend(H,Shelf,Ease(14,6.5f,std::abs(Apron::Across(X,Z)))*Ease(23,17,D));
    }
    // Fold the upper river into wooded foothills beyond the northern ford.
    H += Ease(575,840,Z)*Ease(530,220,std::abs(X))*
        (36.f+10.f*std::cos(.018f*X+.007f*Z)+7.f*std::sin(.016f*Z-.021f*X));
    H += 8.f * Mound((X+150)/126, (Z+560)/99);
    H = Blend(H, 8.f, Ease(199, 70, Radius(X-200, Z+440)));
    H = Blend(H, 11.5f, Ease(164, 86, Radius(X-130, Z-560)));
    H = Blend(H, 6.f, Ease(121, 57, Radius(X+400, Z+160)));

    // The north field, where the armies meet: one even slope from the ditch up
    // to the camp, so that nothing between them hides the gate.
    if (Z>110.f && Z<660.f && Town>1.02f)
    {
        const float Out=192.5f*(Town-1.f);
        const float Even=5.6f+5.4f*Sat(Out/335.f)+.22f*std::sin(.031f*X+.017f*Z)+.16f*std::sin(.047f*Z-.019f*X);
        H=Blend(H,Even,Ease(3.f,26.f,Out)*Ease(110,165,Z)*Ease(660,585,Z)*Ease(-262,-205,X)*Ease(425,330,X));
    }
    // The curtain beside the north gate stands level: its walk is one long deck.
    H=Blend(H,GateLevel,Ease(27,15,std::abs(192.5f*(Town-1.f)))*Ease(0,60,Z)*Ease(-96,-64,X)*Ease(136,104,X));
    if(Z>155 && Z<196 && std::abs(X-20)<36)
        H=Blend(H,GateLevel,Ease(155,164,Z)*Ease(36,31,std::abs(X-20)));
    // Older field banks at the margins of the south road. Keep their crowns
    // away from the cart ruts and taper the ends into the pasture.
    if (Z<-210 && Z>-360)
    {
        const float RoadX=-40+.27f*(Z+190);
        H+=Ease(-210,-248,Z)*Ease(-360,-326,Z)*(.93f*Ease(10,0,std::abs(X-RoadX-10))
          +1.6f*Ease(16,0,std::abs(X-RoadX+22+3*std::sin(.059f*Z))));
    }
    // A shallow dry ditch follows the outer curtain. Keep the gate approaches level.
    if (Town>1.025f && Town<1.105f)
    {
        const float RoadGap=Z>165 ? std::abs(X-21) : Z<-168 ? std::abs(X+43) :
            X<-180 ? std::min(std::abs(Z-103),std::abs(Z+20)) : 99.f;
        H-=.88f*Ease(.033f,0,std::abs(Town-1.064f))*Ease(6,15,RoadGap);
    }
    const float West = Ease(98, -28, Z);
    const float Margin = (std::abs(X - RiverX(Z)) - RiverWidth(Z)) / (1.f + 1.62f * West);
    if (Margin > 96.f) return H;
    // Fords follow the road across the current, not along its valley.
    // Shoals of gravel, so their edges wander and the bed is uneven.
    auto Shoal = [](float Off, float Along)
    {
        Off += 3.7f*std::sin(.083f*Along) + 2.1f*std::sin(.19f*Along+1.7f) + .8f*std::sin(.47f*Along+.09f*Off);
        return Ease(25,5,std::abs(Off)) * Ease(104,42,std::abs(Along)) * (1.f+.07f*std::sin(.31f*Along+.23f*Off)*std::sin(.27f*Off-.12f*Along)-.07f);
    };
    const float FordWest = Shoal(.92f*(X+560) + .39f*(Z+25), .92f*(Z+25) - .39f*(X+560));
    const float FordNorth = Shoal(.45f*(X+205) + .89f*(Z-520), .89f*(X+205) - .45f*(Z-520));
    const float Ford = FordWest + FordNorth;
    if (Margin < 0.f)
    {
        const float Depth = Blend(4.5f, 3.f, Ease(78, 28, std::abs(Z-190)));
        return -Blend(Depth, .44f, Ford) * Ease(0, 17 - Ford*12, -Margin);
    }

    const float Bank = Blend(.2f, .085f, Ford) * Margin;
    H = Blend(Bank, H, Ease(7, 58 + Ford*38, Margin));
    // Leave a low mill yard and bring both bridge abutments to the deck.
    H = Blend(H, 1.2f, Ease(22, 6, Radius(X+272, Z-190)) * Ease(0, 3, Margin));
    H = Blend(H, 4.f, Ease(29, 6, std::abs(Z-131)) * Ease(92, 65, std::abs(X+318)) * Ease(0, 23, Margin));
    return H;
}

struct FWayPoint { float X, Z; };
// Where the Blacks bring their ram: a new track from the yard where they built it,
// outside the ditch and past the River Gate, that ends square to the side gate.
inline constexpr FWayPoint RamRoad[] = {
    {-160,335},{-172,300},{-182,266},{-189,228},{-198,196},{-207,172},{-218,150},{-238,128},
    {-250,108},{-258,88},{-263,62},{-267,38},{-271,8},{-268,-6},{-258,-13.5f},{-239,-14}
};

// How far off the middle of the nearest road, and on which side of it: the wheel
// ruts need the side, since a plain distance has a crease that the ground mesh
// is too coarse to follow.
inline float RoadSide(float X, float Z)
{
    using Point = FWayPoint;
    float Best = 10000.f, Side = 1.f;
    auto Path = [&](const auto& Points)
    {
        Point A = Points[0];
        for (const Point B : Points)
        {
            const float DX = B.X-A.X, DZ = B.Z-A.Z;
            const float L = DX*DX + DZ*DZ;
            if (L == 0) continue;
            const float T = Landform::Sat(((X-A.X)*DX + (Z-A.Z)*DZ) / L);
            const float U = X-A.X-DX*T, V = Z-A.Z-DZ*T;
            if (U*U + V*V < Best)
            {
                Best = U*U + V*V;
                Side = (X-A.X)*DZ - (Z-A.Z)*DX < 0.f ? -1.f : 1.f;
            }
            A = B;
        }
    };
    constexpr Point Kings[] = {{20,192},{34,263},{68,341},{78,414},{112,451},{258,555},{465,700},{538,810}};
    constexpr Point Ridge[] = {{78,414},{282,423},{419,398},{648,335},{804,318},{1210,358}};
    constexpr Point North[] = {{78,414},{58,532},{11,663},{22,810}};
    constexpr Point West[] = {{-208,95},{-258,131},{-378,131},{-495,187},{-702,265},{-937,302},{-1210,326}};
    constexpr Point Mill[] = {{-258,131},{-260,162},{-272,190}};
    constexpr Point South[] = {{-40,-190},{-77,-327},{-123,-427},{-226,-532},{-313,-644},{-410,-810}};
    constexpr Point Ford[] = {{-702,265},{-640,137},{-582,27},{-538,-77},{-400,-160},{-267,-264},{-95,-366}};
    constexpr Point High[] = {{-702,265},{-511,407},{-368,492},{-265,550},{-145,490},{58,532},{130,560}};
    constexpr Point Sally[] = {{-239,-14},{-273,-79},{-400,-160}};
    if (Z>391 && Z<678 && X>0 && X<301)
    {
        constexpr Point Spur[]={{78,414},{93,476},{121,512},{128,557},{113,609},{67,633},{27,620}};
        constexpr Point Train[]={{50,554},{81,564},{128,557},{173,566},{220,557},{258,555}};
        Path(Spur); Path(Train);
    }
    if (X<-146 && X>-285 && Z>-28 && Z<349) Path(RamRoad);
    Path(Kings); Path(Ridge); Path(North); Path(West); Path(Mill);
    Path(South); Path(Ford); Path(High); Path(Sally);
    return Side*std::sqrt(Best);
}
inline float Road(float X, float Z) { return std::abs(RoadSide(X, Z)); }
}

