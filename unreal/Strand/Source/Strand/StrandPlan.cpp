#include "StrandPlan.h"
#include "Core/StrandTown.h"
#include "Core/StrandGround.h"
#include "StrandMeadow.h"
#include "Core/StrandPlanStreets.h"
#include "StrandAssets.h"
#include "StrandTownKit.h"
#include "StrandRanges.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Core/StrandPlanGround.h"
#include "Core/StrandPlanPlots.h"
#include "Core/StrandPlanVerges.h"
#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "UnrealClient.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"

// The plan's north is -Y in Unreal, so an observer facing north has east on the right.
// This scene shares art and lighting with the siege but never instantiates its simulation.
namespace StrandField
{
namespace Survey
{
using namespace Strand::Plan;
FVector World(float X,float Z,float H) { return ToUnreal(X,H,-Z); }
// Plots follow the Mander's terraces and the curves of the four approach roads.
// Tint runs from young green grain through ripe wheat to turned soil.
struct FCroft
{
    float Tint;
    FRoad Boundary;
};
// None lies in the north field: the Blacks' army has fed its horses there for days.
const FCroft Farms[]={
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
FVector2f Crops(float X,float Z)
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
            D=FMath::Min(D,PlotDetail::SegmentSq(X,Z,A,C));
        }
        if(Inside) return FVector2f(Landform::Ease(.4f,4.4f,std::sqrt(D)),Plot.Tint);
    }
    return FVector2f::ZeroVector;
}
void Land(AActor* Owner,TArray<TObjectPtr<UObject>>& Keep)
{
    auto Place=[&](UStaticMesh* Mesh, FTransform Transform)
    {
        auto* C=NewObject<UStaticMeshComponent>(Owner);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetStaticMesh(Mesh);
        C->SetWorldTransform(Transform);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->RegisterComponent();
        return C;
    };
    auto* M=StrandAssets::Material(TEXT("M_FieldPlanGround"));
    Keep.Add(M);
    // Two-metre sampling through the inhabited valley, four in the hills.
    // Hold the common borders at the coarser sampling interval.
    for(int A=-1200;A<1200;A+=200) for(int B=-800;B<800;B+=200)
    {
        const bool Inner=(A==-200 || A==0) && (B==-200 || B==0);
        const int Step=Inner?1:A>=-600 && A<400 && B>=-400 && B<600?2:4;
        const int N=200/Step;
        TArray<TArray<FStrandVertex>> V; auto& Out=V.AddDefaulted_GetRef(); Out.Reserve((N+1)*(N+1));
        TArray<TArray<uint32>> I; auto& Idx=I.AddDefaulted_GetRef(); Idx.Reserve(N*N*6);
        for(int J=0;J<=N;++J) for(int K=0;K<=N;++K)
        {
            const int X=A+Step*K,Z=B+200-Step*J;
            const float L=Surface(X-2,Z),R=Surface(X+2,Z),S=Surface(X,Z-2),T=Surface(X,Z+2);
            float H=Surface(X,Z);
            if(Inner && std::abs(X)==200 && Z%2) H=(Surface(X,Z-1)+Surface(X,Z+1))*.5f;
            if(Inner && std::abs(Z)==200 && X%2) H=(Surface(X-1,Z)+Surface(X+1,Z))*.5f;
            if((X==-600 || X==400) && Z%4) H=(S+T)*.5f;
            if((Z==-400 || Z==600) && X%4) H=(L+R)*.5f;
            const float Ring=FMath::Square(X/240.f)+FMath::Square(Z/192.5f);
            float D=Ring>1.04f?Road(X,Z):Street(X,Z);
            if(Ring>.90f && Ring<=1.12f) D=FMath::Min(D,Road(X,Z));
            FStrandVertex Q{};
            Q.P=FVector3f(X,H,-Z); Q.N=FVector3f(L-R,4,T-S).GetSafeNormal();
            Q.Shade=1;
            auto Crop=Ring>1.1f?Crops(X,Z):FVector2f::ZeroVector;
            Q.Joint=FVector4f(FMath::Min(D,12.f),FMath::Clamp((1.04f-Ring)*12.f,0.f,1.f),Crop.X,Crop.Y);
            auto Ways=Lanes(X,Z);
            Q.Weight=FVector4f(Ways.High,Ways.Cart,Ways.Foot,Ways.Square);
            // The ground takes its texture coordinates from its place in the world.
            Q.UV=FVector2f(FMath::Clamp(Ring>1.04f?RoadSide(X,Z):Ways.Side,-12.f,12.f),CampWear(X,Z));
            Out.Add(Q);
            if(K<N && J<N)
            {
                uint32 U=J*(N+1)+K,W=U+N+1;
                Idx.Append({U,W,U+1,U+1,W,W+1});
            }
        }
        auto* Tile=StrandAssets::BuildMesh(Owner,V,I,M); Keep.Add(Tile);
        Place(Tile,FTransform::Identity)->bUseAsOccluder=false;
    }
    auto* Sheet=LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Plane.Plane"));
    auto* River=Place(Sheet,FTransform(FQuat::Identity,FVector::ZeroVector,FVector(4400,3200,1)));
    River->SetMaterial(0,StrandAssets::Material(TEXT("M_FieldRiver")));
    River->SetCastShadow(false);
}
// Woven layer at shoe height. Keep the leaves broad close to the soil
// and let individual blades arch out beyond the edge of the clump.
UStaticMesh* LowGrass(AActor* Owner,UMaterialInterface* Material)
{
    TArray<TArray<FStrandVertex>> V;
    TArray<TArray<uint32>> I;
    for(int L=0;L<3;++L)
    {
        Meadow::FPatch Patch{V.AddDefaulted_GetRef(),I.AddDefaulted_GetRef()};
        FRandomStream R(375);
        for(int J=0;J<54;++J)
        {
            float A=2.39996f*J,Radius=.77f*std::sqrt((J+.5f)/54.f);
            auto Base=Patch.Direction(A)*Radius-Patch.Up*.061f;
            float H=R.FRandRange(.082,.192)*(.96f-.4f*Radius);
            for(int B=0;B<13;++B)
            {
                float Yaw=A+B*2.4f,Spread=R.FRandRange(.01,.106);
                if(B>=(L==0?13:L==1?7:2)) continue;
                Patch.Blade(Base+Patch.Direction(Yaw)*Spread,Yaw,H+Spread*.27f,
                    .065f+Spread,L==0?.0065f:L==1?.012f:.028f,3-L);
            }
            if(J%6==0 && L<2) for(int K=0;K<6;++K)
            {
                const auto D=Patch.Direction(A+K*1.05f);
                const auto Side=FVector3f(-D.Z,0,D.X)*.024f;
                const auto N=(Patch.Up-D*.54f).GetSafeNormal();
                const auto Stalk=Base+Patch.Up*H;
                Patch.Pair(Stalk,Side*.22f,N,.51f,0,1);
                Patch.Pair(Stalk+D*.068f+Patch.Up*.058f,Side,N,.85f,.08f,.6f);
                Patch.Stitch();
                Patch.Pair(Stalk+D*.106f+Patch.Up*.061f,Side*.23f,N,.95f,.12f,0);
                Patch.Stitch();
            }
        }
    }
    auto* Mesh=StrandAssets::BuildMesh(Owner,V,I,Material);
    if(auto* Data=Mesh->GetRenderData())
    {
        Data->ScreenSize[1].Default=.21f;
        Data->ScreenSize[2].Default=.087f;
    }
    return Mesh;
}
// Grow short turf to the lip of each rut. The tallest seed heads and flowers
// are confined to banks and pockets beyond the reach of carts.
void StreetGrass(AActor* Owner,TArray<TObjectPtr<UObject>>& Keep)
{
    auto* Material=StrandAssets::Material(TEXT("M_FieldPlanGrass"));
    TArray<FTransform> Plants[4];
    FRandomStream R(75382);
    for(int I=0;I<571000;++I)
    {
        const float X=R.FRandRange(-291,291),Z=R.FRandRange(-262,262);
        const float Wall=PlotDetail::Wall(X,Z);
        if(std::abs(Wall)<2 || std::hypot(X-192,Z-48)<26) continue;
        const float D=Wall>0?Lanes(X,Z).Verge():Road(X,Z)-3.35f;
        const float Wet=.5f+.25f*std::sin(.48f*X+.29f*Z)+.25f*std::cos(.36f*Z-.15f*X);
        if(AtSteps(X,Z) || StableSite.Margin(X,Z)<.56f || D<-.22f || (D>3 && R.FRand()>.18f+.51f*Wet) || !Walkable(X,Z)) continue;
        const float Trim=TurfScale(X,Z);
        const float S=Trim*R.FRandRange(.47f,.96f)*FMath::Clamp(.69f+D*.52f,.35f,1.42f);
        const float H=X>-198 && X<-56 && Z>3 && Z<98?StreetBed(X,Z).H:Surface(X,Z);
        // Low, compact cushions at the edge, interleaved with taller stands.
        if(D<2.6f || Wet>.38f)
        {
            const float Size=Trim*FMath::Clamp(.64f+.65f*D,.38f,1.23f);
            const auto Up=FVector(Surface(X-.5f,Z)-Surface(X+.5f,Z),Surface(X,Z+.5f)-Surface(X,Z-.5f),1).GetSafeNormal();
            auto Turn=FQuat::FindBetweenNormals(FVector::UpVector,Up)*FRotator(0,R.FRand()*360,0).Quaternion();
            if(Size>.1f) Plants[3].Emplace(Turn,World(X,Z,H+.012f),FVector(Size,Size,Size*(.71f+Wet*.74f)));
        }
        const float K=R.FRand();
        int Kind=D<.39f?0:K<.1f+Wet*.12f?2:K<.38f?1:0;
        const float Yaw=R.FRand()*360;
        if(S>.1f) Plants[Kind].Emplace(FRotator(0,Yaw,0),World(X,Z,H+.005f),
            FVector(S,S,S*(.52f+.75f*Wet)));
    }
    // Break up the camp lawn. Scuffed areas keep short tufts at their
    // edges while the shoulders and fence lines retain thicker grass.
    for(int I=0;I<37700;++I)
    {
        const float X=R.FRandRange(54,249),Z=R.FRandRange(498,620);
        const float Tread=FMath::Max(CampWear(X,Z),Landform::Ease(4.8f,2.55f,Road(X,Z)));
        if(Tread>.64f || R.FRand()<Tread) continue;
        const float S=R.FRandRange(.58f,1.3f)*(1-.81f*Tread);
        const float H=Surface(X,Z);
        const int Kind=R.FRand()<.63f ? 3 : R.FRand()<.77f ? 0 : 1;
        Plants[Kind].Emplace(FRotator(0,R.FRand()*360,0),World(X,Z,H+.007f),
            FVector(S,S,S*(.71f+.3f*std::sin(.94f*X+.73f*Z))));
    }
    for(int K=0;K<4;++K)
    {
        auto* Mesh=K==3?LowGrass(Owner,Material):Meadow::Build(Owner,Material,Meadow::EStand(K));
        Keep.Add(Mesh);
        auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(false);
        C->SetAffectDynamicIndirectLighting(false);
        C->SetCullDistances(K==3?1650:3700,K==3?2500:5200);
        C->AddInstances(Plants[K],false,true);
        C->RegisterComponent();
        UE_LOG(LogTemp,Display,TEXT("PLAN grass %d stands=%d"),K,Plants[K].Num());
    }
}
void MeadowCover(AActor* Owner,TArray<TObjectPtr<UObject>>& Keep)
{
    auto* Material=StrandAssets::Material(TEXT("M_FieldMarram"));
    auto* Mesh=StrandAssets::LoadMesh(Owner,{TEXT("field_sward_lod0.smesh"),TEXT("field_sward_lod1.smesh"),TEXT("field_sward_lod2.smesh")},Material);
    if(!Mesh) return;
    Keep.Add(Mesh);
    FRandomStream R(4591);
    for(int I=-3;I<3;++I) for(int J=-4;J<4;++J)
    {
        TArray<FTransform> Patches;
        for(int N=0;N<4200;++N)
        {
            float X=200*I+R.FRand()*200,Z=200*J+R.FRand()*200;
            if (FMath::Square(X/241)+FMath::Square(Z/194)<1 || Height(X,Z)<.4f || Road(X,Z)<4.3f) continue;
            float S=R.FRandRange(.62f,1.57f);
            Patches.Emplace(FRotator(0,R.FRand()*360,0),World(X,Z,Height(X,Z)-.055f),FVector(S,S,S*.72f));
        }
        if(Patches.IsEmpty()) continue;
        auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(false);
        C->SetAffectDynamicIndirectLighting(false);
        C->SetCullDistances(7500,11000);
        C->AddInstances(Patches,false,true);
        C->RegisterComponent();
    }
}
// The same road mask also cuts the grass out of wheel tracks. Grasses grow in
// long ribbons on the ditch banks, in house yards and along the water's edge.
void Verge(AActor* Owner,TArray<TObjectPtr<UObject>>& Keep)
{
    struct FSpecies {const TCHAR* File; const TCHAR* Surface; int Range;};
    constexpr FSpecies Flora[]={{TEXT("marram"),TEXT("M_FieldMarram"),84},
        {TEXT("gorse"),TEXT("M_FieldGorse"),182},{TEXT("heather"),TEXT("M_FieldHeather"),116}};
    TArray<FTransform> Groups[3];
    FRandomStream R(336);
    auto Clump=[&](float X,float Z,float S,int K)
    {
        const float H=X>-198 && X<-56 && Z>3 && Z<98?StreetBed(X,Z).H:Surface(X,Z);
        if(H<.04f) return;
        const FVector Up(Surface(X-.6f,Z)-Surface(X+.6f,Z),Surface(X,Z+.6f)-Surface(X,Z-.6f),1.2);
        auto Turn=FQuat::FindBetweenNormals(FVector::UpVector,Up.GetSafeNormal())*FRotator(0,R.FRand()*360,0).Quaternion();
        Groups[K].Emplace(Turn,World(X,Z,H-.045f),FVector(S,S,S*.92f));
    };
    for(int J=0;J<12500;++J)
    {
        const float A=J*.00793f;
        const float D=4.9f+4.2f*std::sin(A*11)+R.FRandRange(1.4,10);
        const float X=(240+D)*FMath::Cos(A),Z=(192.5f+D)*FMath::Sin(A);
        if (Road(X,Z)>4.4f) Clump(X,Z,R.FRandRange(.61,1.44),J%15==0?1:J%8==0?2:0);
    }
    for(int J=0;J<14500;++J)
    {
        const float Z=R.FRandRange(-215,775),X=RiverX(Z)+(RiverWidth(Z)+R.FRandRange(.85,14))*(J%2?-1:1);
        if(Road(X,Z)>4 && Height(X,Z)<4) Clump(X,Z,R.FRandRange(.73,1.63),J%7==1?1:J%6==2?2:0);
    }
    for(int J=0;J<38200;++J)
    {
        float X=R.FRandRange(-240,240),Z=R.FRandRange(-192,192);
        if(PlotDetail::Wall(X,Z)<4 || Lanes(X,Z).Verge()<.7f || !Walkable(X,Z) || std::hypot(X-192,Z-48)<32)continue;
        if(AtSteps(X,Z) || StableSite.Margin(X,Z)<1) continue;
        if(TurfScale(X,Z)<.92f) continue;
        const float Bank=RiverBank(X,Z);
        if(Bank>.035f) Clump(X,Z,.64f+2.35f*Bank,J%4==0?2:0);
        else if(Lanes(X,Z).Verge()>1.38f || J%3==0)
            Clump(X,Z,R.FRandRange(.4,.91),J%17==0?1:J%9==0?2:0);
    }
    for(int I=0;I<3;++I)
    {
        TArray<FString> Files;
        for (int L=0;L<3;++L) Files.Add(FString::Printf(TEXT("field_%s_lod%d.smesh"),Flora[I].File,L));
        auto* Mesh=StrandAssets::LoadMesh(Owner,Files,StrandAssets::Material(Flora[I].Surface));
        if(!Mesh) continue;
        Keep.Add(Mesh);
        auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
        C->SetupAttachment(Owner->GetRootComponent());
        C->SetStaticMesh(Mesh);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCastShadow(false);
        C->SetAffectDynamicIndirectLighting(false);
        C->SetCullDistances(Flora[I].Range*76,Flora[I].Range*100);
        C->AddInstances(Groups[I],false,true);
        C->RegisterComponent();
    }
}
struct FSite
{
    FKit Kit;
    FRandomStream Rand{1537};
    void Add(const TCHAR* Name,float X,float Z,float Yaw=0,float Scale=1,float Lift=0)
    {
        const float H=Surface(X,Z)+Lift;
        Kit.Add(Name,FTransform(FRotator(0,Yaw,0),World(X,Z,H),FVector(Scale)));
        const bool Tent=!FCString::Strncmp(Name,TEXT("tent_"),5) || !FCString::Strcmp(Name,TEXT("ridge_canvas"))
            || !FCString::Strcmp(Name,TEXT("striped_pavilion"));
        const bool Tree=!FCString::Strcmp(Name,TEXT("valley_elm")) || !FCString::Strcmp(Name,TEXT("orchard_oak"))
            || !FCString::Strncmp(Name,TEXT("olive_"),6);
        const bool Fire=!FCString::Strcmp(Name,TEXT("campfire"));
        if(Tree || Tent || Fire)
            Strand::Ground::SurveyProp(X+Strand::Town::MarketX,Strand::Town::North(Z),Scale*(Tree?.42f:2.f),H+Strand::Town::WaterY+Scale*(Tree?14.f:4.f),Fire);
    }
    void Building(const TCHAR* Name,const FSitePlan& P)
    {
        Add(Name,P.X,P.Z,P.Yaw,P.Scale);
    }
    void Walls()
    {
        // Four distinct openings. Fit complete wall sections to the arc between jambs.
        for(const auto& T:WatchTowers())
            Kit.Add(T.Roof?TEXT("tower_a"):TEXT("tower_b"),FTransform(FRotator(0,T.Yaw,0),
                World(T.X,T.Z,Height(T.X,T.Z)-.28f),FVector(1.1,1.1,1.21)));
        auto Edge=[](float A){float X=240*FMath::Cos(A);
            return FVector2D(X,Strand::Town::North(Strand::Town::WallZ(X-20))*(FMath::Sin(A)>0?1:-1));};
        for(int G=0;G<4;++G)
        {
            const auto& Gate=CurtainGates[G];
            const FWallArc Arc(G);
            float A=GateAngle(Gate);
            FVector2D P=Edge(A);
            const float Turn=G==0?0.f:FMath::RadiansToDegrees(FMath::Atan2(192.5f*FMath::Cos(A),240.f*FMath::Sin(A)));
            if(G!=2)
            {
                const float Scale=Gate.Half/11.7f;
                const FTransform GateAt(FRotator(0,Turn+180,0),World(P.X,P.Y,Height(P.X,P.Y)-.08f),FVector(Scale,Scale,1.12f*Scale));
                Kit.Add(TEXT("gate"),GateAt);
                Kit.Add(TEXT("gate_gallery"),GateAt);
            }
            else
            {
                Kit.Add(TEXT("wall_a"),FTransform(FRotator(0,Turn,0),World(P.X,P.Y,Height(P.X,P.Y)+5.7f),FVector(.46,1,.47)));
            }
            int Count=Arc.Count;
            for(int J=0;J<Count;++J)
            {
                const auto U=Edge(Arc.Angle(J)),V=Edge(Arc.Angle(J+1));
                auto C=(U+V)*.5;
                const FVector Along(V.X-U.X,U.Y-V.Y,Height(V.X,V.Y)-Height(U.X,U.Y));
                auto T=Along.Rotation();
                if(C.Y>180 && FMath::Abs(C.X-2)<6) {
                    // Leave a small, lintelled wicket at the west shoulder of the gate.
                    for(int Sign:{-1,1}) {
                        double Outer=Sign<0?FMath::Min(U.X,V.X):FMath::Max(U.X,V.X);
                        double Inner=2.+Sign*1.8;
                        if((Outer-Inner)*Sign>.1)
                            Kit.Add(TEXT("wall_a"),FTransform(T,World((Outer+Inner)*.5,C.Y,5.88f),FVector(FMath::Abs(Outer-Inner)/11.8,1,1.17)));
                    }
                    Kit.Add(TEXT("wall_a"),FTransform(T,World(2,C.Y,11),FVector(.34,1,.5)));
                    continue;
                }
                const bool Works=C.X>100 && C.X<141 && C.Y<0;
                const FRotator Facing=Works ? FRotator(-T.Pitch,T.Yaw+180,0) : T;
                Kit.Add(Works?TEXT("wall_works"):J%2?TEXT("wall_a"):TEXT("wall_b"),FTransform(Facing,World(C.X,C.Y,(Height(U.X,U.Y)+Height(V.X,V.Y))*.5f-.12f),FVector(Along.Size()/11.80,1.075,1.17)));
                if(J%2==0)
                {
                    for(int K=0;K<5;++K)
                    {
                        const auto Foot=FMath::Lerp(U,V,.12+K*.19)*1.014;
                        if(Road(Foot.X,Foot.Y)>6) Add(TEXT("briar"),Foot.X,Foot.Y,J*57+K*71,.66f+.13f*(K%3),-.13f);
                    }
                }
                if(Works)
                {
                    // Leave the round tower's entire footprint free on either
                    // end. The scaffold is 11.48 m along its local X axis.
                    const double Start=J%4==2?5.36:0.14;
                    const double End=J%4==1?5.36:0.14;
                    const double Len=Along.Size();
                    const auto Centre=FMath::Lerp(U,V,.5+(Start-End)/(2*Len));
                    Kit.Add(TEXT("works"),FTransform(FRotator(-T.Pitch,T.Yaw+180,0),
                        World(Centre.X,Centre.Y,Height(Centre.X,Centre.Y)),FVector((Len-Start-End)/11.48,1,1.15)));
                }
            }
        }
    }
    // Line up each module with both the plan and the terrain. The hedge and
    // fence meshes run along local +Z. The masonry runs along local +X.
    void Line(const TCHAR* Mesh,FPoint A,FPoint B,float Length,float Size,bool Masonry=false,float Lift=0.f)
    {
        const float U=A.X-B.X,V=A.Z-B.Z;
        const int Steps=FMath::Max(1,FMath::RoundToInt(std::hypot(U,V)/Length));
        for(int J=0;J<Steps;++J)
        {
            const float X=B.X+U*(J+.5f)/Steps,Z=B.Z+V*(J+.5f)/Steps;
            const float HX=U/(2*Steps),HZ=V/(2*Steps);
            if(!Masonry && (Road(X,Z)<4.7f || Height(X,Z)<1.f)) continue;
            const float L=Surface(X-HX,Z-HZ),R=Surface(X+HX,Z+HZ);
            FVector Tangent(2*HX,-2*HZ,R-L);
            const float Stretch=Tangent.Size()/Length;
            const FVector S=Masonry?FVector(Stretch*1.015,Size,Size):FVector(Size,Stretch*1.04,Size);
            const FQuat Rot=Masonry?Tangent.Rotation().Quaternion():FRotationMatrix::MakeFromYZ(Tangent,FVector::UpVector).ToQuat();
            Kit.Add(Mesh,FTransform(Rot,World(X,Z,(L+R)*.5f+Lift),S));
        }
    }
    void GateRoads()
    {
        // Leave a gap in the fences at the field tracks and at the ford
        // junction. The trees stand beyond the ditch on the farm side.
        Line(TEXT("fence"),{-61,-226},{-73,-262},7.6f,.87f,false,-.06f);
        Line(TEXT("fence"),{-77,-273},{-89,-316},7.6f,.87f,false,-.06f);
        Line(TEXT("hawthorn"),{-58,-291},{-47,-245},12,.79f,false,-.15f);
        Line(TEXT("fence"),{-250,116},{-224,95},7.6f,.8f,false,-.1f);
        Line(TEXT("hawthorn"),{-251,144},{-223,128},12,.76f,false,-.15f);
        for (int I=0; I<64; ++I)
        {
            const float South=-221-I*1.79f;
            const float B=-40+.27f*(South+190);
            const float S=I%5<2?-1.f:1.f;
            const float K=.4f+.39f*std::sin(I*.15f)*std::sin(I*.15f);
            if (I%6!=0) Add(TEXT("briar"),B-S*(11.f+3*std::sin(.23f*I)),South,I*79,.88f*K,-.13f);
        }
        // A small orchard in the shelter of the north wall, and a wagon
        // unloading by the mill. Neither occupies an approach.
        for(int J=0;J<3;++J) for(int I=0;I<5;++I)
        {
            const float X=-152+I*9.5f+J*1.5f,Z=171+J*9.1f+I*.8f;
            if(PlotDetail::Wall(X,Z)<-12 && (I!=2 || J!=2))
                Add((I+J)%3?TEXT("orchard_oak"):TEXT("valley_elm"),X,Z,I*109+J*51,.63f+.09f*J,-.17f);
        }
        Add(TEXT("wagon"),-242,106,-43,.86f,-.12f);
        Add(TEXT("rick"),-94,-271,-16,.85f,-.17f);
        Add(TEXT("rick"),-101,-276,31,.68f,-.14f);
    }
    void Parish()
    {
        int Id=0;
        for(const FCroft& P:Farms)
        {
            const FRoad& B=P.Boundary;
            for(size_t I=0;I<B.size();++I)
            {
                const auto A=B[I],C=B[(I+1)%B.size()];
                if((I+Id)%5==1) continue; // headland for wagons
                const bool Rail=(I+Id)%4==2;
                Line(Rail?TEXT("fence"):TEXT("hawthorn"),A,C,Rail?7.6f:12.f,Rail?.9f:1.07f,false,-.12f);
                if(Road(A.X,A.Z)>10 && Height(A.X,A.Z)>2 && (I+Id)%3!=0)
                    Add((I+Id)%5?TEXT("orchard_oak"):TEXT("valley_elm"),A.X,A.Z,Id*66,.74f+.25f*Rand.FRand(),-.27f);
            }
            ++Id;
        }
        struct FStead{float X,Z,Yaw;};
        for(auto P:{FStead{-258,-391,16},FStead{326,-129,107},FStead{-528,343,33}})
        {
            Add(TEXT("barn"),P.X,P.Z,P.Yaw,.86f,-.22f);
            Add(TEXT("home0b"),P.X+15,P.Z-3,P.Yaw+18,.9f,-.25f);
            Add(TEXT("rick"),P.X-11,P.Z+1,P.Yaw,.78f,-.15f);
            Add(TEXT("cart"),P.X+6,P.Z-7,P.Yaw+15);
            Add(TEXT("orchard_oak"),P.X+11,P.Z+9,15,.96f,-.21f);
        }
        // Copses follow the folds around the valley. Preserve the south landing
        // field, banner rise, the camp, and uninterrupted lines through both fords.
        struct FGrove{float X,Z,W,D; int Count;};
        constexpr FGrove Woods[]={
            {-370,-329,86,52,41},{-510,-392,93,53,58},{-312,-540,84,93,64},
            {342,-351,65,95,66},{534,-168,108,201,180},{479,156,61,191,126},
            {-492,232,111,96,60},{-684,70,84,120,59},{-48,741,206,63,117}};
        for(const auto& G:Woods) for(int I=0;I<G.Count;++I)
        {
            float Angle=I*2.39996f;
            float Radius=FMath::Sqrt((I+.45f)/G.Count)*(.9f+.16f*FMath::Sin(Angle*3.f));
            float X=G.X+G.W*Radius*FMath::Cos(Angle),Z=G.Z+G.D*Radius*FMath::Sin(Angle);
            if(Road(X,Z)<10 || Crops(X,Z).X>.12f || Height(X,Z)<2 || PlotDetail::Wall(X,Z)>-65) continue;
            Add(I%6==0?TEXT("valley_elm"):I%3?TEXT("orchard_oak"):TEXT("olive_b"),X,Z,I*139,Rand.FRandRange(.72,1.25),-.32f);
        }
    }
    void Frontages(const FPlot& P)
    {
        // A house's local +Z faces its street. Leave the central door clear.
        const PlotDetail::FBounds B(P);
        auto Place=[&](const TCHAR* Name,float X,float Z,float S,float Lift)
        {
            float A=P.X+B.C*X-B.S*Z,D=P.Z-B.S*X-B.C*Z;
            if(!AtSteps(A,D) && Lanes(A,D).Verge()>(Z>B.D+.3f?.6f:-.24f) && std::hypot(A-192,D-48)>33)
                Add(Name,A,D,P.Yaw,S,Lift);
        };
        const int N=FMath::Abs(FMath::RoundToInt(P.X*31+P.Z*13));
        if(N%7<3) Place(N%7==0?TEXT("door_vines"):TEXT("door_herbs"),B.W*.61f,B.D+.06f,.74f+.07f*(N%4),-.03f);
        else if(N%5!=0) Place(N%3?TEXT("briar"):TEXT("logs"),.66f*B.W,B.D+.63f,.52f+.08f*(N%4),-.12f);
        if(N%8==1) Place(TEXT("door_vines"),-.64f*B.W,B.D+.055f,.81f,-.035f);
        else if(N%4!=1) Place(N%3?TEXT("heap_a"):TEXT("heap_b"),-.65f*B.W,B.D+.74f,.48f,-.05f);
        if(N%5==0) Place(TEXT("olive_a"),-B.W*.7f,-B.D-1.92f,.75f,-.12f);
        if(N%7==0) Place(TEXT("briar"),-B.W*.48f,-B.D-.65f,.94f,-.1f);
    }
    void ApproachSteps()
    {
        int Shelf=0;
        for(const auto& P:Scarps)
            Add(Shelf++%2?TEXT("keep_scarp_a"):TEXT("keep_scarp_b"),P.X,P.Z,P.Yaw,P.Scale,-.14f);
        Kit.Add(TEXT("keep_apron"),FTransform(FRotator(0,79.976f,0),
            World(Apron::TopX,Apron::TopZ,KeepLevel)));
        for(const auto& T:Footway())
        {
            const float DX=T.B.X-T.A.X,DZ=T.B.Z-T.A.Z;
            const float H=Height(T.A.X,T.A.Z),Top=Height(T.B.X,T.B.Z);
            const float X=(T.A.X+T.B.X)*.5f,Z=(T.A.Z+T.B.Z)*.5f;
            Kit.Add(TEXT("footway"),FTransform(FRotator(0,FMath::RadiansToDegrees(FMath::Atan2(DX,DZ)),0),
                World(X,Z,H+.135f),FVector(.86f,(Top-H)/.9f,std::hypot(DX,DZ)/5.92f)));
        }
        // Long wall returns stop short of the outer house thresholds.
        for(const auto& R:RetainingWalls())
            Line(R.End?TEXT("terrace_end"):TEXT("terrace"),R.A,R.B,6,R.Size,true,R.Lift);
        for(int I=0;I<9;++I)
            Add(TEXT("briar"),112+I*3.5f,7.f+I*2.27f,30*I,.59f,-.12f);
    }
    void UpperTown()
    {
        // Leave a central wagon lane with stalls along both sides. The gaps
        // align with the north and south streets and the market cross.
        for(auto P:Booths)
            Add((P.X>15)==(P.Z>0)?TEXT("market_bay"):TEXT("market_cloth"),P.X,P.Z,P.Z>0?0:180,.86f,-.07f);
        for(int S:{-1,1}) Add(TEXT("cart"),S*21,5*S,67*S,.8f);
        // The twin low walls return around the castle apron. Shorter walls
        // line the bend where carts meet the frontages of the upper quarter.
        for(int S:{-1,1})
        {
            for(int K=0;K<3;++K)
                Add(K==1?TEXT("orchard_oak"):TEXT("olive_b"),150+K*6-S*2,42+S*(10+K*.75f),K*73,.77f,-.11f);
        }
        for(auto Tree : {FPoint{92,39},FPoint{104,48},FPoint{121,51},FPoint{137,55},FPoint{147,60},
                         FPoint{94,-4},FPoint{110,-16},FPoint{135,-9},FPoint{124,-23},FPoint{153,9},FPoint{167,-1}})
        {
            if(!Walkable(Tree.X,Tree.Z) || Street(Tree.X,Tree.Z)<5) continue;
            Add(Tree.X>117?TEXT("valley_elm"):TEXT("orchard_oak"),Tree.X,Tree.Z,Tree.X*27,.73f,-.24f);
            Add(TEXT("briar"),Tree.X+1,Tree.Z,25,.71f,-.15f);
        }
        Building(TEXT("market_forge"),ForgeSite);
        Add(TEXT("logs"),154,75,13,.77f,-.08f);
        Building(TEXT("wagon"),ForgeWagon);
        Add(TEXT("yard_b"),159,78,0);
        // Back gardens take the largest unbuilt parcels first. Respect roofs,
        // yards already claimed, each landmark, street margins and the hill walk.
        FRandomStream Lots(2265);
        TArray<FPoint> Taken;
        for(int N=0;N<4600;++N)
        {
            const float X=Lots.FRandRange(-217,217),Z=Lots.FRandRange(-167,167);
            if(PlotDetail::Wall(X,Z)<17 || Lanes(X,Z).Verge()<5.8f || (X>95 && Z>12 && Z<90)
                || std::hypot(X+42,Z-46)<16 || std::hypot(X+70,Z+48)<15 ||
                   std::hypot(X-80,Z+35)<15 || std::hypot(X,Z+146)<15 ||
                   std::hypot(X-192,Z-48)<37) continue;
            bool Free=true;
            for(auto G:PlotDetail::Greens) if(std::hypot(X-G.X,Z-G.Z)<6.f) Free=false;
            for(const auto& B:WalkDetail::Houses())
                if(std::hypot(X-B.X,Z-B.Z)<std::hypot(B.W,B.D)+4.9f){ Free=false;break; }
            for(auto P:Taken) if(std::hypot(X-P.X,Z-P.Z)<11){Free=false;break;}
            if(!Free) continue;
            // Face each wattle gate toward the nearest cottage.
            float Nearest=1.e9f,Face=0;
            for(const auto& B:WalkDetail::Houses())
            {
                float D=FMath::Square(B.X-X)+FMath::Square(B.Z-Z);
                if(D<Nearest) {Nearest=D;Face=FMath::RadiansToDegrees(FMath::Atan2(X-B.X,Z-B.Z));}
            }
            Taken.Add({X,Z});
            if(Taken.Num()%3==0 || (Nearest>20*20 && Taken.Num()%2==0))
            {
                Add(TEXT("orchard_oak"),X,Z,N*12,.65f,-.19f);
                Add(TEXT("olive_b"),X+3,Z+3,N*30,.82f,-.08f);
            }
            else
            {
                auto Up=FVector(Height(X-2,Z)-Height(X+2,Z),Height(X,Z+2)-Height(X,Z-2),4).GetSafeNormal();
                auto Rot=FQuat::FindBetweenNormals(FVector::UpVector,Up)*FRotator(0,Face,0).Quaternion();
                const bool Wash=Nearest<19*19 && Taken.Num()%4==1;
                const TCHAR* Yard=Wash ? (N%2?TEXT("clothes_a"):TEXT("clothes_b")) :
                    Nearest>18*18 || Taken.Num()%4==2 ? (N%2?TEXT("garden_a"):TEXT("garden_b")) :
                    (N%2?TEXT("yard_a"):TEXT("yard_b"));
                Kit.Add(Yard,FTransform(Rot,World(X,Z,Surface(X,Z)-.04f),FVector(Wash?1.:.96)));
                Add(TEXT("briar"),X+3.9f*FMath::Sin(FMath::DegreesToRadians(Face)),Z+3.9f*FMath::Cos(FMath::DegreesToRadians(Face)),Face,.79f,-.12f);
            }
        }
        UE_LOG(LogTemp,Display,TEXT("PLAN rear yards and orchards=%d"),Taken.Num());
    }
    void Paving()
    {
        // Bed each stone in the actual triangle under its centre. All paving
        // lives inside the one-metre part of the terrain mesh.
        constexpr const TCHAR* Types[]={TEXT("sett_a"),TEXT("sett_b"),TEXT("sett_c"),TEXT("sett_d"),TEXT("sett_e"),
            TEXT("sett_f"),TEXT("sett_g"),TEXT("sett_h"),TEXT("sett_i")};
        FRandomStream R(21543);
        int Count=0;
        // The market is laid in broad courses. Narrow courses run across
        // the north and south road, with occasional long replacement blocks.
        for(float Row=-192;Row<192;)
        {
            const bool Square=std::abs(Row)<10;
            const float Depth=Square?R.FRandRange(.223,.364):R.FRandRange(.189,.301);
            float X0=(Row<-14?-46.f:Row>14?-7.f:-49.f)+R.FRand()*.32f;
            const float End=Row<-14?0.f:Row>48?26.f:178.f;
            for(float At=X0;At<End;)
            {
                const float W=R.FRandRange(.218,.418)*(R.FRand()<.1f?1.42f:1.f);
                const float X=At+.5f*W;
                At+=W;
                // The course bends gently around the square and at repairs.
                const float Phase=.38f*X+.16f*Row;
                const float Z=Row+.5f*Depth+.16f*std::sin(Phase)+.07f*std::sin(.87f*X-.13f*Row);
                auto D=Lanes(X,Z);
                // Courses fray into grit at the market's loading bays. The
                // raised castle road has a narrower, better maintained spine.
                const float Hill=Landform::Ease(62,119,X);
                float Edge=FMath::Min(D.High-1.87f+.18f*Hill,D.Square+2.4f);
                // Taper the courses where the two western roads meet.
                if(X<-35 && X>-49 && Square)
                {
                    const float Fan=(std::abs(Z)-4.2f)*.47f+(-43-X)*.56f;
                    Edge=FMath::Min(Edge,Fan+.24f*std::cos(1.6f*Z));
                }
                if(Edge>.82f || Apron::Covers(X,Z,.12f)) continue;
                float Wear=.26f*std::sin(1.23f*X+.44f*Z)+.19f*std::cos(.62f*X-1.54f*Z);
                Edge+=Wear+.19f*std::sin(.53f*Z-.24f*X)+R.FRandRange(-.22f,.22f);
                if(Edge>0 || PlotDetail::Wall(X,Z)<.25f) continue;
                float Scar=std::sin(2.7f*X+.82f*Z)+std::sin(1.8f*Z-.44f*X)+.62f*std::sin(.3f*X+.4f*Z);
                // Hooves polish two troughs through the long streets. On
                // the square, traffic fans around the well and parked carts.
                const float Track=Landform::Ease(.36f,.04f,std::abs(D.High-.86f+.12f*Wear));
                float Scuff=Landform::Ease(-39,-46,X)*Landform::Ease(11,5,std::abs(Z));
                if(std::abs(X)<43 && Square)
                    for(auto P:{FPoint{6,-7},FPoint{21,5},FPoint{-21,-5},FPoint{-37,6}})
                        Scuff=FMath::Max(Scuff,Landform::Ease(4,1,std::hypot(X-P.X,Z-P.Z)+Wear));
                const auto Bed=StreetBed(X,Z);
                const auto Up=FVector(-Bed.DX,Bed.DZ,1).GetSafeNormal();
                const float Sink=FMath::Max(0.f,Scar-1.24f)*.033f+FMath::Max(0.f,Edge+.38f)*.049f+
                    .013f*Track+Scuff*(.024f+Wear*.052f);
                if(Sink>.03f || R.FRand()<.008f+Scuff*.2f)
                {
                    if(R.FRand()<.29f) Add(TEXT("grit_b"),X,Z,73*Count,.36f,-.002f);
                    continue;
                }
                float Yaw=-3.48f*std::cos(Phase)-3.49f*std::cos(.87f*X-.13f*Row)+R.FRandRange(-6,6);
                bool Cross=R.FRand()<.16f+Scuff*.29f;
                auto Turn=FQuat::FindBetweenNormals(FVector::UpVector,Up)*
                    FRotator(R.FRandRange(-1.8,1.8),Yaw+180*R.RandRange(0,1)+(Cross?90:0),R.FRandRange(-2,2)).Quaternion();
                FVector Scale((Cross?Depth:W)/.31f,(Cross?W:Depth)/.27f,R.FRandRange(.82,1.23));
                float Rise=R.FRandRange(-.009f,.005f)-Sink;
                // Concentrate chipped stones at the wheel tracks and loading bays.
                const float Damage=.13f+.20f*Track+.30f*Scuff+.19f*Landform::Ease(-.74f,0,Edge);
                const int Shape=R.FRand()<Damage?R.RandRange(5,8):R.RandRange(0,4);
                Kit.Add(Types[Shape],FTransform(Turn,World(X,Z,Bed.H+Rise),Scale));
                ++Count;
            }
            Row+=Depth;
        }
        UE_LOG(LogTemp,Display,TEXT("PLAN bedded stones=%d"),Count);
    }
    void StreetLife()
    {
        for(const auto& P:Strand::Furnishing::Survey)
        {
            Add(ANSI_TO_TCHAR(P.Name),P.X,P.Z,P.Yaw,P.Scale,P.Lift);
            const float X=P.X+Strand::Town::MarketX,Z=Strand::Town::North(P.Z);
            if(!Strand::Town::Near(X,Z))
                Strand::Ground::SurveyProp(X,Z,P.Scale*FMath::Min(P.HalfWidth,P.HalfDepth),
                    Surface(P.X,P.Z)+Strand::Town::WaterY+P.Lift+P.Scale*P.Top);
        }
        for(auto Tool:Strand::Furnishing::Tools)
            Kit.Add(ANSI_TO_TCHAR(Tool.Name),FTransform(World(130+Tool.X,560-Tool.Z,Surface(130,560)+.835f)));
        Kit.Add(TEXT("river_skiff"),FTransform(FRotator(0,5,0),World(-294,157,0)));
        Add(TEXT("market_well"),6,-7,180,.94f,-.045f);
        Add(TEXT("inn_badger"),BadgerSign.X,BadgerSign.Z,0,.98f,-.045f);
        Add(TEXT("inn_caltrop"),CaltropsSign.X,CaltropsSign.Z,84,.96f,-.045f);
        Add(TEXT("door_vines"),-73,-42.96f,180,1.08f);
        Add(TEXT("door_herbs"),-67,-42.9f,180);
        Add(TEXT("door_herbs"),-45,41.9f);
        Add(TEXT("door_vines"),74.8f,-36.8f,105,.94f);
        FRandomStream R(9457);
        int K=0;
        for(auto P:PlotDetail::Greens)
        {
            if(!StreetTree(P)) continue;
            Add(K%5==1?TEXT("forked_tree"):K%3?TEXT("shade_tree"):TEXT("wind_tree"),P.X,P.Z,R.FRandRange(-44,49),R.FRandRange(.72,1.08),-.075f);
            const float Bearing=R.FRand()*360;
            if(TurfScale(P.X,P.Z)>.5f) Add(TEXT("briar"),P.X+.7f,P.Z-.7f,Bearing,.65f,-.15f);
            ++K;
        }
        // Weathered fragments collect on the shoulders. Only isolated small
        // stones make it into the worn part of the path.
        for(int I=0;I<41000;++I)
        {
            const float X=R.FRandRange(-270,270),Z=R.FRandRange(-234,234);
            float D=PlotDetail::Wall(X,Z)>0?Lanes(X,Z).Verge():Road(X,Z)-3.4f;
            if(AtSteps(X,Z) || StableSite.Margin(X,Z)<.8f || D<-.44f || D>1.1f || !Walkable(X,Z)) continue;
            const float S=R.FRandRange(.39f,1.03f)*(D<-.35f?.63f:1.f);
            auto Up=FVector(Surface(X-.5f,Z)-Surface(X+.5f,Z),Surface(X,Z+.5f)-Surface(X,Z-.5f),1).GetSafeNormal();
            auto Turn=FQuat::FindBetweenNormals(FVector::UpVector,Up)*FRotator(0,R.FRand()*360,0).Quaternion();
            Kit.Add(I%3?TEXT("grit_b"):TEXT("grit_a"),FTransform(Turn,World(X,Z,(std::abs(X)<199 && std::abs(Z)<199?StreetBed(X,Z).H:Surface(X,Z))-.006f),FVector(S)));
        }
    }
    void Verges()
    {
        constexpr const TCHAR* Types[]={TEXT("bank_low_a"),TEXT("bank_low_b"),TEXT("ditch_tuft"),
            TEXT("thorn_gap"),TEXT("root_skirt"),TEXT("yard_weeds")};
        static_assert(UE_ARRAY_COUNT(Types)==int(EVerge::Count));
        int Counts[UE_ARRAY_COUNT(Types)]={};
        for(const auto& M:Roadside())
        {
            const auto Up=FVector(-M.Base.DX,M.Base.DZ,1).GetSafeNormal();
            const auto Rot=FQuat::FindBetweenNormals(FVector::UpVector,Up)*FRotator(0,M.Yaw,0).Quaternion();
            Kit.Add(Types[int(M.Kind)],FTransform(Rot,World(M.P.X,M.P.Z,M.Base.H),FVector(M.Scale)));
            ++Counts[int(M.Kind)];
        }
        for(int I=0;I<int(EVerge::Count);++I)
            UE_LOG(LogTemp,Display,TEXT("PLAN verge %s instances=%d"),Types[I],Counts[I]);
    }
    void Town()
    {
        Walls();
        const auto Lots=Plots();
        for(const auto& P:Lots)
        {
            if(const auto* Form=DistrictHouse(P.Kind,P.Look,P.X,P.Z))
            {
                Add(ANSI_TO_TCHAR(Form->Mesh),P.X,P.Z,P.Yaw,P.Scale,-.11f);
                continue;
            }
            const FString Name=FString::Printf(TEXT("home%d%c"),P.Kind,P.Look?'b':'a');
            Add(*Name,P.X,P.Z,P.Yaw,P.Scale,-.11f);
            const int Picking = FMath::Abs(FMath::RoundToInt(P.X*31 + P.Z*13));
            if ((P.Kind != 5 || P.Look) && (P.Kind != 0 || P.Look) && Picking % 3 != 0)
            {
                const FString Frame = FString::Printf(TEXT("frame%d%c"),P.Kind,P.Look?'b':'a');
                Add(*Frame,P.X,P.Z,P.Yaw,P.Scale,-.11f);
            }
            bool Workshop=false;
            for(const auto& Shop:Porches()) if(&P==&Lots[Shop.House]) { Workshop=true; break; }
            if(!Workshop && (P.Kind!=0 || P.Look)) Frontages(P);
        }
        const TCHAR* Trades[]={TEXT("porch_weaver"),TEXT("porch_cooper"),TEXT("porch_mender")};
        for(const auto& Shop:Porches())
        {
            Add(Trades[Shop.Kind],Shop.X,Shop.Z,Shop.Yaw,Shop.Scale);
        }
        Building(TEXT("market_sept"),SeptSite);
        Building(TEXT("badger_house"),BadgerSite);
        Building(TEXT("caltrops_house"),CaltropsSite);
        Building(TEXT("south_stable"),StableSite);
        Add(TEXT("cross"),-7,6);
        Paving();
        StreetLife();
        Verges();
        UpperTown();
        ApproachSteps();
        for(auto P:Stalls) Add(P.X<0?TEXT("stall_a"):TEXT("stall_b"),P.X,P.Z,P.Z<0?180:0,.87f);
        Add(TEXT("wind_tree"),MarketTrees[0].X,MarketTrees[0].Z,15,.81f,-.1f);
        Add(TEXT("shade_tree"),MarketTrees[1].X,MarketTrees[1].Z,-12,.84f,-.1f);
        Add(TEXT("forked_tree"),MarketTrees[2].X,MarketTrees[2].Z,28,.97f,-.1f);
        Add(TEXT("wind_tree"),MarketTrees[3].X,MarketTrees[3].Z,19,.77f,-.12f);
        UE_LOG(LogTemp,Display,TEXT("PLAN homes=%d gross area=%.2f ha"),int(Lots.size()),PI*240*192.5/10000.);
    }
    void Country()
    {
        Add(TEXT("mill"),-272,190);
        for(int J=0;J<=5;++J)
        {
            float X=-378+J*24;
            Add(TEXT("pier"),X,131,-90,1,-7-Height(X,131));
            if(J==5) break;
            Add(J==2?TEXT("span_broken"):TEXT("span"),X+12,131,-90,1,-7-Height(X+12,131));
        }
        for(int J=0;J<8;++J)
            Add(TEXT("rubble_b"),Rand.FRandRange(-329,-308),131+Rand.FRandRange(-6,6),47*J,.83f);
        for(int J=0;J<1900;++J)
        {
            float Z=Rand.FRandRange(-230,790);
            float X=RiverX(Z)+(J%2?1:-1)*(RiverWidth(Z)+Rand.FRandRange(-1.5,3));
            if(X>-1195 && Road(X,Z)>5 && FMath::Abs(Z-131)>8 && Height(X,Z)<1.25f)
                Add(TEXT("reeds"),X,Z,Rand.FRandRange(0,360),Rand.FRandRange(.65,1.3));
        }
        for(int J=0;J<29500;++J)
        {
            const float X=Rand.FRandRange(-1195,1195),Z=Rand.FRandRange(-796,796);
            float Patch=FMath::Sin(.03f*X+.019f*Z)+FMath::Cos(.023f*Z-.008f*X)+.6f*FMath::Cos(.067f*X+.041f*Z);
            if(Height(X,Z)<16.f || Road(X,Z)<10 || (X<480 && Z<455) || Patch<.06f || Crops(X,Z).X>.1f || std::hypot(X-130,Z-560)<110) continue;
            Add(J%6==0?TEXT("olive_a"):J%3?TEXT("valley_elm"):TEXT("orchard_oak"),X,Z,J*37.f,Rand.FRandRange(.61,1.4),-.24f);
        }
        Parish();
        GateRoads();
        // A thin, irregular line of pollards follows the banks beyond bow range.
        for(int J=0;J<1380;++J)
        {
            const float Z=Rand.FRandRange(-248,796);
            const float X=RiverX(Z)+(J%2?1:-1)*(RiverWidth(Z)+Rand.FRandRange(5,22));
            if(X<-1190 || Height(X,Z)<1 || Road(X,Z)<12 || (Z<207 && Z>104 && X>-339) ||
                FMath::Sin(.044f*Z+.031f*X)<-.14f) continue;
            Add(J%5==1?TEXT("willow"):J%2?TEXT("valley_elm"):TEXT("orchard_oak"),X,Z,27*J,Rand.FRandRange(.6,1.07),-.19f);
            Add(TEXT("briar"),X+1.4f,Z+1.7f,J*55,.95f,-.12f);
        }
        for(const auto& Item:CampSpots())
        {
            Add(ANSI_TO_TCHAR(Item.Mesh),Item.X,Item.Z,Item.Yaw,Item.Scale);
            if(FCStringAnsi::Strncmp(Item.Mesh,"tent_",5) && FCStringAnsi::Strcmp(Item.Mesh,"ridge_canvas")
                && FCStringAnsi::Strcmp(Item.Mesh,"striped_pavilion"))
                Strand::Ground::SurveyProp(Item.X+Strand::Town::MarketX,Strand::Town::North(Item.Z),
                    FMath::Min(Item.Radius,2.f),Surface(Item.X,Item.Z)+Strand::Town::WaterY+2.f);
        }
        FRandomStream Churn(8022);
        for(int I=0;I<2600;++I)
        {
            const float X=Churn.FRandRange(58,241),Z=Churn.FRandRange(507,614);
            const float Side=Road(X,Z);
            if(Side<1.8f || (Side>4.36f && CampWear(X,Z)<.33f) || CampBlocks(X,Z)) continue;
            const float Angle=Churn.FRandRange(0,360),Size=Churn.FRandRange(.29f,.83f);
            Add(I%3?TEXT("grit_b"):TEXT("grit_a"),X,Z,Angle,Size,-.007f);
        }
        Line(TEXT("fence"),{151,572},{171,575},7.6f,1,false,-.12f);
        Line(TEXT("fence"),{132,551},{151,554},7.6f,1,false,-.12f);
        Line(TEXT("fence"),{-257,190},{-251,163},7.6f,1,false,-.05f);
        Add(TEXT("cart"),-266,181,13);
        Add(TEXT("logs"),-265,193,90);
        Add(TEXT("heap_b"),-270,183,27);
        for(int I=0;I<14;++I) {
            const float X=-265+I*2.9f, Z=201+12*std::sin(.19f*I);
            Add(I%4==0?TEXT("valley_elm"):TEXT("briar"),X,Z,35*I,.91f,-.15f);
        }
    }
};
// Launch with -TownWalkCheck to exercise the actual input bindings and
// follow the mapped routes in a separate game process. Never move the
// camera of a running interactive session.
void CheckWalk(APlayerController* PC,UCameraComponent* Cam,int Frame,bool Walking)
{
    static const FKey Keys[]={EKeys::H,EKeys::L,EKeys::M,EKeys::C};
    if(Frame<125)
    {
        if(Frame>=20 && Frame<120)
        {
            const int I=(Frame-20)/25,Tick=(Frame-20)%25;
            if(Tick==0 || Tick==1)
                PC->InputKey(FInputKeyEventArgs::CreateSimulated(Keys[I],Tick?IE_Released:IE_Pressed,Tick?0.f:1.f));
        }
        if(Frame==17 || Frame==37 || Frame==62 || Frame==87 || Frame==112)
        {
            const FVector P=Cam->GetComponentLocation()*.01;
            UE_LOG(LogTemp,Display,TEXT("WALK_KEY frame=%d position=%.2f,%.2f walking=%d clear=%d"),
                Frame,P.X,-P.Y,int(Walking),int(Walkable(P.X,-P.Y)));
        }
        return;
    }
    struct FTrip {const TCHAR* Name; FRoad Line;};
    static const FTrip Trips[]={
        {TEXT("High"),Roads()[0]}, {TEXT("Castle"),[]{auto R=Roads()[4]; R.push_back({180,45.7f}); return R;}()},
        {TEXT("Badger"),CourtWays()[1]}, {TEXT("Caltrops"),[]{auto R=CourtWays()[2]; R.push_back({76.25f,-34}); return R;}()},
        {TEXT("Sept"),CourtWays()[0]}, {TEXT("Stable"),[]{auto R=CourtWays()[3]; R.push_back({0,-146}); return R;}()},
        {TEXT("River"),Roads()[2]}, {TEXT("BadgerLane"),CourtWays()[5]},
        {TEXT("CaltropsLane"),CourtWays()[6]}, {TEXT("Forge"),CourtWays()[7]},
        {TEXT("StableReturn"),CourtWays()[4]},
        {TEXT("BankEdge"),{{-187,85.8f},{-185.9f,88.1f}}},
        {TEXT("RootEdge"),{{18.5f,126.6f},{20.35f,128.4f}}},
        {TEXT("GardenEdge"),{{-44,34},{-46,35.4f}}},
        {TEXT("WeedEdge"),[]{
            // Follow the foundation of a real occupied plot after re-parcelling.
            for(const auto& M:Roadside()) if(M.Kind==EVerge::Weeds)
            {
                bool Free=true;
                for(int J=-10;J<=10;++J)
                {
                    auto P=M.At(.09f*J,.24f);
                    if(!Walkable(P.X,P.Z)) Free=false;
                }
                if(Free) return FRoad{M.At(-.9f,.24f),M.At(.9f,.24f)};
            }
            checkNoEntry();
            return FRoad{};
        }()}
    };
    static int Trip=0,Leg=1,Tick=0,Blocked=0;
    if(Trip>=int(UE_ARRAY_COUNT(Trips)))
    {
        UE_LOG(LogTemp,Display,TEXT("WALK_DONE blocked=%d"),Blocked);
        FPlatformMisc::RequestExit(false);
        return;
    }
    const auto& T=Trips[Trip];
    const FPoint A=T.Line[Leg-1],B=T.Line[Leg];
    const float U=B.X-A.X,V=B.Z-A.Z,L=std::hypot(U,V);
    const int Steps=FMath::CeilToInt(L/.48f);
    float Mix=FMath::Clamp((Tick-12.f)/Steps,0.f,1.f);
    const FPoint Target{A.X+U*Mix,A.Z+V*Mix};
    static FPoint P{};
    if(!Tick) P=A;
    else if(Tick>12) P=WalkStep(P,{U/Steps,V/Steps});
    if(!Walkable(P.X,P.Z) || std::hypot(Target.X-P.X,Target.Z-P.Z)>.015f)
    {
        UE_LOG(LogTemp,Warning,TEXT("WALK_BLOCKED %s %.2f %.2f"),T.Name,P.X,P.Z);
        ++Blocked;
    }
    FVector Eye=World(P.X,P.Z,WalkHeight(P.X,P.Z)+1.72f);
    const float H=WalkHeight(P.X+U*8/L,P.Z+V*8/L);
    Cam->SetWorldLocationAndRotation(Eye,(World(P.X+U*8/L,P.Z+V*8/L,H+1.15f)-Eye).Rotation());
    if(FCString::Strstr(T.Name,TEXT("Edge")))
        Cam->SetWorldRotation((World(B.X,B.Z,WalkHeight(B.X,B.Z)+.08f)-Eye).Rotation());
    Cam->SetFieldOfView(74);
    if(Tick==11)
        FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Route_%s_%02d.png"),T.Name,Leg),false,false);
    if(++Tick>Steps+12)
    {
        Tick=0;
        if(++Leg>=int(T.Line.size()))
        {
            UE_LOG(LogTemp,Display,TEXT("WALK_END %s %.2f %.2f"),T.Name,P.X,P.Z);
            ++Trip;Leg=1;
        }
    }
}
constexpr FLookout Stops[]={
    {TEXT("Town"),-135,-461,228,-55,2,5,72},
    {TEXT("Market"),-48,-3,7.74f,187,40,27,76},
    {TEXT("Mill"),-312,163,14,-273,190,5,51},
    {TEXT("North"),22,288,14,20,192,14,63},
    {TEXT("Keep"),113,-49,55,180,47,21,66},
    {TEXT("Ford"),-599,64,29,-528,-61,0,64},
    {TEXT("Camp"),119,594,15.5f,134,525,10,70},
    {TEXT("RiverGate"),-412,215,83,-210,98,6,64},
    {TEXT("South"),-258,-549,72,-24,15,16,57},
    {TEXT("Plan"),-38,-1,626,-38,0,0,68},
    {TEXT("Ascent"),116,17.1f,0,172,45,24,74},
    {TEXT("CastleStreet"),142,35.5f,0,179,45,24,72},
    {TEXT("Vale"),-445,-544,72,-54,9,10,60},
    {TEXT("Lane"),-75,-311,0,-35,-174,11,57},
    {TEXT("GateWalk"),21,232,0,19,183,15,70},
    {TEXT("Orchards"),-122,187,54,-90,70,7,67},
    {TEXT("HighStreet"),14,124,0,6,48,7,73},
    {TEXT("CartLane"),-57,97,0,4,97,6,73},
    {TEXT("Doorway"),27,57.6f,0,59,62,7,72},
    {TEXT("Badger"),-67,-26,0,-70,-43,8,72},
    {TEXT("Well"),-4,-3,0,8,-8,7.4f,70},
    {TEXT("Sept"),-36,15,0,-42,44,10,65},
    {TEXT("Caltrops"),64,-22,0,79,-35,10,70},
    {TEXT("Streets"),18,142,66,0,-32,4,65},
    {TEXT("Turf"),-40,96.4f,0,-43,99,5.85f,69},
    {TEXT("Setts"),12,102,0,10,99,5.9f,70},
    {TEXT("Elm"),14,114,0,21,129,10.3f,68},
    {TEXT("Verge"),-39,30,0,-42,27,5.9f,68},
    {TEXT("Alley"),39,-109,0,42,-86,7,68},
    {TEXT("WestLane"),-85,24,0,-143,67,7,68},
    {TEXT("Landing"),-298,148,4,-286,157,1,61},
    {TEXT("Bakehouse"),-56,-39,0,-61,-48,7.5f,64},
    {TEXT("Belfry"),-46,35,0,-49,44,9,66},
    {TEXT("Doves"),-254,189,8,-263,199,6,57},
    {TEXT("Wares"),-31,3,0,-27,7,6.95f,59},
    {TEXT("Trough"),5,-139,0,8,-144,9,54},
    {TEXT("Sutler"),130,558.35f,0,130,560,12.4f,68},
    {TEXT("Workbench"),130.5f,558.24f,13.92f,130,560,12.44f,70},
    {TEXT("Silks"),112,551,16,111,537,13,64},
    {TEXT("Green"),26,1,0,33,-8,10,66},
    {TEXT("Herbs"),-71,-56,0,-70,-53,7.3f,61},
    {TEXT("Scales"),-18,4,0,-20,7,6.95f,53},
    {TEXT("Skiff"),-300,154,3.1f,-294,157,0.19f,54},
    {TEXT("Netting"),-288.8f,153.6f,2.9f,-284,152,1.79f,63},
    {TEXT("Trout"),-23.35f,-4.5f,8.2f,-22.32f,-7,8.34f,53},
    {TEXT("Hatch"),-64.1f,-42.95f,8.5f,-63,-46,6.07f,65},
    {TEXT("Buckets"),78.6f,-23.7f,11.76f,80,-28,10.46f,63},
    {TEXT("Loaves"),-8.75f,-4,7.75f,-10,-7,6.59f,59},
    {TEXT("Handcart"),19.2f,0.8f,7.92f,20.68f,4.9f,6.65f,53},
    {TEXT("Masonry"),108,-196,17,109,-172,11.1f,60},
    {TEXT("Weaver"),-30.74f,10.47f,0,-30.81f,15.47f,7.34f,59},
    {TEXT("Cooper"),3.89f,-10.33f,0,4,-15.33f,7.32f,60},
    {TEXT("Mender"),22.56f,10.37f,0,22.51f,15.37f,7.4f,58},
    {TEXT("Bakers"),-13.75f,-2.7f,0,-10,-5.78f,7.2f,55},
    {TEXT("Borough"),-60,8,34,-17,0,6,72},
    {TEXT("Pedestrians"),2,15,0,-3,-4,6.99f,60},
    {TEXT("E01"),-146.47f,57.13f,8.15f,-146.9f,73.08f,9.05f,66},
    {TEXT("Gable"),1.74f,6.05f,10.3f,-6.3f,19.8f,10.3f,64},
    {TEXT("E08"),128.4f,20,38.8f,177.6f,46.6f,27.6f,64},
    {TEXT("E09"),-129.9f,200.2f,15.8f,-111.64f,170.4f,18.25f,72},
    {TEXT("Apron"),146.48f,37.15f,0,172.3f,45.1f,23.5f,73},
    {TEXT("Footly"),156,41.38f,0,178,45.21f,24.75f,74},
    {TEXT("Parapet"),-245,35,20,-238.44f,21.94f,15.1f,76},
    {TEXT("E21"),-114,-21,46,64,10,10,42},
    {TEXT("Cones"),91,3.4f,28,130,29,20,63},
    {TEXT("Shopfront"),-11.82f,10.95f,8.68f,-12.7f,16.23f,8.65f,87},
    {TEXT("Lodging"),108.52f,15.8f,17.77f,113.8f,27.12f,18.19f,72},
    {TEXT("Pots"),8,4,0,9.6f,6.6f,6.95f,55}
};
}
const FLookout* Lookout(int32 Index)
{
    return Index>=0 && Index<int32(UE_ARRAY_COUNT(Survey::Stops)) ? &Survey::Stops[Index] : nullptr;
}
void BuildPlan(AActor* Owner,TArray<TObjectPtr<UObject>>& Keep)
{
    Strand::Ground::BeginSurvey();
    Survey::Land(Owner,Keep);
    BuildRanges(Owner,Keep,true);
    Survey::MeadowCover(Owner,Keep);
    Survey::Verge(Owner,Keep);
    Survey::StreetGrass(Owner,Keep);
    Survey::FSite Site;
    Site.Town(); Site.Country(); Site.Kit.Build(Owner,Keep);
    PlanKeep(Owner,Keep);
}

void SurveyPlan(AActor* Owner,UCameraComponent* Cam,float Dt,int32& Frame,bool& Walking)
{
    using namespace Strand::Plan;
    auto* PC=UGameplayStatics::GetPlayerController(Owner,0);
    if(!PC) return;
    static const bool Auto=FParse::Param(FCommandLine::Get(),TEXT("PlanPhotos"));
    static const bool RunCheck=FParse::Param(FCommandLine::Get(),TEXT("TownWalkCheck"));
    if(RunCheck && !Auto)
    {
        Survey::CheckWalk(PC,Cam,Frame,Walking);
        if(Frame>=125) return;
    }
    const FKey Keys[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::Nine,EKeys::Zero};
    constexpr int Hold=65;
    auto StopIndex=[](const TCHAR* Name){
        for(int I=0;I<int(UE_ARRAY_COUNT(Survey::Stops));++I)
            if(FCString::Strcmp(Name,Survey::Stops[I].Title)==0) return I;
        return 0;
    };
    const bool Test=!Auto && FParse::Param(FCommandLine::Get(),TEXT("TownWalk"));
    int Jump=Frame==0?(Test?StopIndex(TEXT("HighStreet")):0):-1;
    if(!Auto)
    {
        if(PC->WasInputKeyJustPressed(EKeys::H) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Up)) Jump=StopIndex(TEXT("HighStreet"));
        if(PC->WasInputKeyJustPressed(EKeys::M) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Down)) Jump=1;
        if(PC->WasInputKeyJustPressed(EKeys::C) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Right)) Jump=StopIndex(TEXT("Ascent"));
        if(PC->WasInputKeyJustPressed(EKeys::L) || PC->WasInputKeyJustPressed(EKeys::Gamepad_DPad_Left)) Jump=StopIndex(TEXT("CartLane"));
    }
    for(int I=0;I<int(UE_ARRAY_COUNT(Keys));++I) if(PC->WasInputKeyJustPressed(Keys[I])) Jump=I;
    if(!Auto && (PC->WasInputKeyJustPressed(EKeys::Tab) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top))) { static int Next=10; Jump=Next; if(++Next>=int(UE_ARRAY_COUNT(Survey::Stops))) Next=10; }
    if(Auto)
    {
        const int I=Frame/Hold;
        if(I>=int(UE_ARRAY_COUNT(Survey::Stops))) { FPlatformMisc::RequestExit(false); return; }
        static double Previous=0;
        static TArray<float> Times;
        const double Now=FPlatformTime::Seconds();
        if(Frame%Hold==0) {Jump=I;Times.Reset();}
        if(Frame%Hold>=24 && Frame%Hold<Hold-5) Times.Add(float(1000*(Now-Previous)));
        Previous=Now;
        if(Frame%Hold==Hold-5 && Times.Num())
        {
            Times.Sort();
            UE_LOG(LogTemp,Display,TEXT("PLAN_TIMING %s samples=%d median=%.2f p95=%.2f ms"),
                Survey::Stops[I].Title,Times.Num(),Times[Times.Num()/2],Times[Times.Num()*95/100]);
        }
        if(Frame%Hold==Hold-4) FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Plan_%s.png"),Survey::Stops[I].Title),false,false);
    }
    ++Frame;
    if(Jump>=0)
    {
        auto P=Survey::Stops[Jump]; auto Eye=Survey::World(P.X,P.Z,P.Y==0?WalkHeight(P.X,P.Z)+1.72f:P.Y);
        Cam->SetWorldLocationAndRotation(Eye,(Survey::World(P.TX,P.TZ,P.TY)-Eye).Rotation());
        Cam->SetFieldOfView(P.Fov);
        Walking=Jump==1 || P.Y==0;
        if(!Auto) UE_LOG(LogTemp,Display,TEXT("TOWN TEST ready at %s walking=%d clear=%d"),P.Title,int(Walking),int(Walkable(P.X,P.Z)));
        return;
    }
    if(Auto) return;
    if(PC->WasInputKeyJustPressed(EKeys::Escape)) {FPlatformMisc::RequestExit(false);return;}
    auto Pos=Cam->GetComponentLocation()*.01;
    auto View=Cam->GetComponentRotation();
    if((PC->WasInputKeyJustPressed(EKeys::F) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Bottom)) && (Walking || Walkable(Pos.X,-Pos.Y))) Walking=!Walking;
    auto Axis=[&](FKey A,FKey B){return float(PC->IsInputKeyDown(A))-float(PC->IsInputKeyDown(B));};
    auto Stick=[&](FKey Key){
        float Value=PC->GetInputAnalogKeyState(Key);
        return FMath::Sign(Value)*FMath::Max(0.f,(FMath::Abs(Value)-.16f)/.84f);
    };
    float DX=0,DY=0; PC->GetInputMouseDelta(DX,DY);
    View.Yaw+=DX*.18f+(Axis(EKeys::Right,EKeys::Left)+Stick(EKeys::Gamepad_RightX)*1.7f)*Dt*77;
    View.Pitch=FMath::Clamp(View.Pitch+DY*.18+(Axis(EKeys::Up,EKeys::Down)+Stick(EKeys::Gamepad_RightY)*1.47f)*Dt*65,-89.,89.);
    FRotator Facing=View; if(Walking) Facing.Pitch=0;
    FVector Delta=Facing.Vector()*(Axis(EKeys::W,EKeys::S)+Stick(EKeys::Gamepad_LeftY))+
        FRotationMatrix(Facing).GetUnitAxis(EAxis::Y)*(Axis(EKeys::D,EKeys::A)+Stick(EKeys::Gamepad_LeftX));
    if(!Walking) Delta.Z+=Axis(EKeys::E,EKeys::Q)+Axis(EKeys::Gamepad_RightShoulder,EKeys::Gamepad_LeftShoulder);
    Delta=Delta.GetClampedToMaxSize(1)*FMath::Min(.08f,Dt)*(Walking?4.f:26.f)*((PC->IsInputKeyDown(EKeys::LeftShift) || PC->IsInputKeyDown(EKeys::Gamepad_LeftThumbstick))?(Walking?2.f:4.f):1.f);
    const auto Next=Pos+Delta;
    if(Walking)
    {
        const auto P=WalkStep({float(Pos.X),float(-Pos.Y)},{float(Delta.X),float(-Delta.Y)});
        Pos.X=P.X; Pos.Y=-P.Z;
    }
    else { Pos.X=Next.X; Pos.Y=Next.Y; }
    Pos.X=FMath::Clamp(Pos.X,-1190.,1190.);
    Pos.Y=FMath::Clamp(Pos.Y,-790.,790.);
    double Floor=WalkHeight(Pos.X,-Pos.Y)+1.72;
    Pos.Z=Walking?Floor:FMath::Clamp(Next.Z,Floor,730.);
    Cam->SetWorldLocationAndRotation(Pos*100,View);
}
}

