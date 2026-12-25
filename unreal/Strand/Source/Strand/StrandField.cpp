#include "StrandField.h"
#include "StrandRanges.h"
#include "Core/StrandGround.h"
#include "Core/StrandSim.h"
#include "StrandAssets.h"
#include "StrandMeadow.h"
#include "StrandTownKit.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "StaticMeshResources.h"

namespace StrandField
{
using namespace Strand;
using Ground::EKind;
using Meadow::EStand;

namespace
{
struct FForm
{
	const TCHAR* File;
	const TCHAR* Surface;
	float Range, Mid, Far;
	bool Shadow;
	int Levels = 3;
};

// Metres to cull, then projected diameters for each LOD transition.
constexpr FForm Forms[] = {
	{TEXT("pine"), TEXT("M_FieldPine"), 1450, .18f, .054f, true},
	{TEXT("lean"), TEXT("M_FieldPine"), 1450, .18f, .054f, true},
	{TEXT("snag"), TEXT("M_FieldPine"), 950, .16f, .04f, true},
	{TEXT("tor"), TEXT("M_FieldSlate"), 950, .061f, .019f, true},
	{TEXT("slab"), TEXT("M_FieldSlate"), 740, .055f, .019f, true},
	{TEXT("shingle"), TEXT("M_FieldSlate"), 57, .28f, .092f, false},
	{TEXT("marram"), TEXT("M_FieldMarram"), 170, .11f, .042f, false},
	{TEXT("gorse"), TEXT("M_FieldGorse"), 240, .12f, .038f, true},
	{TEXT("sward"), TEXT("M_FieldMarram"), 460, .21f, .083f, false},
	{TEXT("heather"), TEXT("M_FieldHeather"), 290, .16f, .059f, false},
	{TEXT("fern"), TEXT("M_FieldFern"), 42, .088f, 0, true, 2},
	{TEXT("bramble"), TEXT("M_FieldBramble"), 63, 0, 0, true, 1},
	{TEXT("fescue"), TEXT("M_FieldMarram"), 70, .17f, .092f, false},
	{TEXT("oats"), TEXT("M_FieldMarram"), 110, .15f, .066f, false},
	{TEXT("daisies"), TEXT("M_FieldMarram"), 44, .18f, .083f, false},
};
static_assert(UE_ARRAY_COUNT(Forms) == int(EKind::Count) + int(EStand::Count));

float RoadDistance(float X, float Z)
{
	// The road fans out into the pasture beyond the armies.
	return FMath::Abs(Z-Ground::CartTrack(X)) + 6.f*FMath::SmoothStep(380.f,430.f,FMath::Abs(X));
}

// The three piers beside the foot crossing share a single instanced mesh.
// Model the joints and worn arrises in relief so grazing light catches them.
// All dimensions are in the same space as the piers in battlekit/props.py.
void BridgeStone(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
{
	TArray<TArray<FStrandVertex>> Vertices;
	TArray<TArray<uint32>> Triangles;
	auto& V = Vertices.AddDefaulted_GetRef();
	auto& I = Triangles.AddDefaulted_GetRef();
	FRandomStream R(4676);
	const FVector3f Up(0,1,0);
	// Unequal beds, shared by all the faces meeting at a corner.
	float Beds[15] = {1.09f};
	for (int K=1; K<=14; ++K)
		Beds[K]=1.09f+K*.39f+(K==14 ? 0.f : R.FRandRange(-.059f,.059f));
	auto Course = [&](FVector3f Base, FVector3f Normal, float Length, int Row)
	{
		const FVector3f Across(Normal.Z,0,-Normal.X);
		const float Bottom = Beds[Row];
		const bool Binding = Row == 4 || Row == 12;
		float Left = -.5f*Length;
		while (Left < .5f*Length)
		{
			float Right = Left+R.FRandRange(.57f,Binding ? 1.42f : 1.08f);
			if (Right > .5f*Length-.44f) Right=.5f*Length;
			const float W=(Right-Left)*.5f, H=(Beds[Row+1]-Bottom)*.5f;
			const FVector3f Centre=Base+Across*(Left+W)+Up*(Bottom+H);
			Left=Right;
			const float Relief=R.FRandRange(.039f,.074f)+(Binding ? .044f : 0.f);
			const float Value=R.FRandRange(.64f,1.f);
			const float Weather=R.FRandRange(.0f,.26f);
			const FVector2f Shift(R.FRand(),R.FRand());
			auto Point = [&](float U, float Y, float D, FVector3f N, float Light)
			{
				FStrandVertex Q{};
				Q.P=Centre+Across*U+Up*Y+Normal*D;
				Q.N=N.GetSafeNormal();
				Q.UV=Shift+FVector2f(U,-Y)*.51f;
				Q.Joint.Y=Light;
				Q.Joint.Z=Shift.X;
				Q.Joint.W=Shift.Y;
				const float Stain=FMath::PerlinNoise2D(FVector2D(Q.P.X*1.73f+Q.P.Z, Q.P.Y*.76f));
				const float Damp=1.f-FMath::SmoothStep(1.1f,3.8f,Q.P.Y+.9f*Stain);
				Q.Joint.X=FMath::Clamp(Weather+.21f*Stain+Damp*.62f,0.f,.83f);
				Q.Shade=Value*Light*(1.f-.23f*Damp);
				V.Add(Q);
			};
			const uint32 First=V.Num();
			Point(0,0,Relief+.006f,Normal,1.f);
			// Subdivide each long edge to break up its silhouette. The
			// mortar bed stays continuous even where a large chip is missing.
			constexpr float DU[]={-1,-.76f,-.28f,.33f,.79f,1,1,1,1,.76f,.26f,-.29f,-.77f,-1,-1,-1};
			constexpr float DY[]={-1,-1,-1,-1,-1,-1,-.5f,.43f,1,1,1,1,1,1,.54f,-.47f};
			constexpr uint32 Count=UE_ARRAY_COUNT(DU);
			for (uint32 K=0; K<Count; ++K)
			{
				const float A=DU[K], B=DY[K];
				const float U=A*W, Y=B*H;
				const float XEdge=FMath::Abs(A)==1.f ? A : 0.f;
				const float YEdge=FMath::Abs(B)==1.f ? B : 0.f;
				const FVector3f Edge=Across*XEdge+Up*YEdge;
				const float Chip=R.FRandRange(.009f,.038f)+(R.FRand()<.14f ? .043f : 0.f);
				const float D=Relief+R.FRandRange(-.009f,.009f);
				const float Gap=R.FRandRange(.005f,.013f);
				Point(U,Y,.019f,Normal,.52f);
				Point(U-XEdge*Gap,Y-YEdge*Gap,D-.017f,Edge+Normal*.66f,.76f);
				Point(U-A*(Gap+Chip),Y-B*(Gap+Chip),D,Normal+.17f*Edge,.98f);
			}
			for (uint32 K=0; K<Count; ++K)
			{
				const uint32 A=First+1+K*3, B=First+1+((K+1)%Count)*3;
				I.Append({A,B,A+1, B,B+1,A+1, A+1,B+1,A+2, B+1,B+2,A+2, First,A+2,B+2});
			}
		}
	};
	for (int S : {-1,1})
	for (int Row=0; Row<14; ++Row)
	{
		Course(FVector3f(0,0,S*2.1f),FVector3f(0,0,float(S)),8.f,Row);
		for (int End : {-1,1})
		{
			// The triangular cutwaters turn at 45 degrees on each side.
			const FVector3f N(End*.707107f,0,S*.707107f);
			Course(FVector3f(End*4.f,0,0)+N*1.5f,N,2.96f,Row);
		}
	}
	auto PlacePiers = [&](const TCHAR* Surface, int32 Range)
	{
		auto* Mesh=StrandAssets::BuildMesh(Owner,Vertices,Triangles,StrandAssets::Material(Surface));
		if (!Mesh) return;
		Keep.Add(Mesh);
		auto* C=NewObject<UInstancedStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCullDistances(Range-1200,Range);
		for (int Bay=-1; Bay<=1; ++Bay)
			C->AddInstance(FTransform(ToUnreal(0,0,Bay*BridgeStep)),true);
		C->RegisterComponent();
	};
	PlacePiers(TEXT("M_FieldBridge"),11500);

	// Trails of ivy rooted under the projecting course. Model the leaves as
	// folded fans so that even their shadows have a lobed outline.
	V.Reset();
	I.Reset();
	auto Vine = [&](FVector3f Root, FVector3f N, float Length)
	{
		const FVector3f Across(N.Z,0,-N.X);
		const float Phase=R.FRandRange(0.f,6.28f);
		const float Drift=R.FRandRange(-.13f,.13f);
		FVector3f Prev=Root;
		auto PlantPoint = [&](FVector3f P, FVector3f Normal, float U, float Y, float Hue, float Bark, float Shade)
		{
			FStrandVertex Q{};
			Q.P=P; Q.N=Normal.GetSafeNormal(); Q.UV=FVector2f(U,Y);
			Q.Joint=FVector4f(Hue,Bark,0,0); Q.Shade=Shade;
			V.Add(Q);
		};
		int Side=1;
		for (float T=.046f; T<Length; T+=R.FRandRange(.044f,.087f))
		{
			const float Offset=Drift*T+.088f*FMath::Sin(4*T+Phase)+.032f*FMath::Sin(13*T+Phase);
			const FVector3f Bud=Root-Up*T+Across*Offset+N*(.098f+.023f*FMath::Sin(T*9.f));
			const FVector3f Radius=Across*(.006f-.004f*T/Length);
			uint32 Base=V.Num();
			for (FVector3f Point : {Prev,Bud})
			{
				PlantPoint(Point-Radius,N,0,0,0,1,.7f);
				PlantPoint(Point+Radius,N,1,0,0,1,.7f);
			}
			I.Append({Base,Base+2,Base+1,Base+1,Base+2,Base+3});
			Prev=Bud;
			if (R.FRand()<.08f) continue;
			Side=-Side;
			const float Size=R.FRandRange(.056f,.102f)*(1.f-.42f*T/Length);
			const float Angle=Side*R.FRandRange(.26f,1.44f);
			const FVector3f Axis=Across*FMath::Sin(Angle)-Up*FMath::Cos(Angle);
			const FVector3f Cross=Across*FMath::Cos(Angle)+Up*FMath::Sin(Angle);
			const FVector3f Face=(N+Cross*R.FRandRange(-.73f,.73f)+Up*R.FRandRange(-.3f,.75f)).GetSafeNormal();
			const FVector3f Centre=Bud+(Axis*.51f+N*.42f)*Size;
			const float Hue=R.FRandRange(.05f,.96f);
			Base=V.Num();
			PlantPoint(Centre,Face,.5f,.5f,Hue,0,.73f);
			constexpr float X[]={0,-.47f,-.39f,-.91f,-.38f,0,.38f,.91f,.39f,.47f};
			constexpr float Y[]={-.51f,-.69f,-.31f,.29f,.16f,1.13f,.16f,.29f,-.31f,-.69f};
			for (uint32 K=0; K<UE_ARRAY_COUNT(X); ++K)
			{
				const FVector3f Tip=Centre+Size*(Cross*X[K]+Axis*Y[K]-N*(.14f+.28f*FMath::Abs(X[K])));
				PlantPoint(Tip,Face+Cross*X[K]*.42f,.5f+.5f*X[K],.5f+.43f*Y[K],Hue,0,1.f);
				I.Append({Base,Base+1+K,Base+1+(K+1)%uint32(UE_ARRAY_COUNT(X))});
			}
		}
	};
	for (int S : {-1,1})
	{
		const FVector3f N(0,0,float(S));
		for (float X : {-3.32f,-1.37f,1.94f,3.29f})
		{
			const float Drop=R.FRandRange(1.7f,4.2f);
			for (int K=-4; K<=4; ++K)
			{
				const float Span=Drop*(1.f-.155f*FMath::Abs(K))*R.FRandRange(.68f,1.16f);
				Vine(FVector3f(X+.079f*K,Beds[13],2.1f*S),N,Span);
			}
		}
	}
	PlacePiers(TEXT("M_FieldIvy"),5400);
}

std::vector<FHouse> Houses;      // what Homes gives

// The far end of the crossing is scenery beyond the foot player's boundary.
// Keep the bridge approach, market square and hill spur clear of housing.
// Everything stands where Town::Pieces() says, because the same list stops men and arrows.
void MarketTown(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, StrandField::FGates& Gates)
{
	const TCHAR* Kit[] = {TEXT("home0"), TEXT("home1"), TEXT("home2"), TEXT("home3"),
		TEXT("home4"), TEXT("home5"), TEXT("keep"), TEXT("gate"), TEXT("wall"),
		TEXT("tower"), TEXT("redstall"), TEXT("bluestall")};
	static_assert(int(UE_ARRAY_COUNT(Kit)) == int(Town::GateDoors), "One mesh for each kind of building");
	auto* Material = StrandAssets::Material(TEXT("M_FieldTown"));
	auto Load = [&](const TCHAR* Name)
	{
		auto* Mesh = StrandAssets::LoadMesh(Owner,{FString::Printf(TEXT("field_%s_lod0.smesh"),Name)},Material);
		if (Mesh) Keep.Add(Mesh);
		return Mesh;
	};
	auto Ready = [&](UStaticMeshComponent* C, UStaticMesh* Mesh)
	{
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCanEverAffectNavigation(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetAffectDynamicIndirectLighting(false);
	};
	auto Single = [&](UStaticMesh* Mesh, const FTransform& At, bool bShow) -> USceneComponent*
	{
		if (!Mesh) return nullptr;
		auto* C = NewObject<UStaticMeshComponent>(Owner);
		Ready(C,Mesh);
		C->RegisterComponent();
		C->SetWorldTransform(At);
		C->SetVisibility(bShow);
		return C;
	};
	TArray<FTransform> Layout[UE_ARRAY_COUNT(Kit)];
	Gates.Doors.Reset();
	Gates.Doors.SetNum(Town::Portals);
	UStaticMesh* const Wall = Load(TEXT("wall"));
	UStaticMesh* const Breach = Load(TEXT("breach"));
	UStaticMesh* const Wreck = Load(TEXT("wreck"));
	Houses.clear();
	for (const Town::FPiece& P : Town::Pieces())
	{
		if (P.Kind <= Town::Home5)
		{
			// Eaves and ridge of home0 to home5. The ridge runs along the model's z.
			constexpr float Eaves[] = {6.4f,3.5f,6.4f,9.4f,6.4f,3.5f}, Ridge[] = {10.9f,8.6f,10.f,14.4f,9.9f,8.3f};
			const float Turn = FMath::DegreesToRadians(P.Yaw);
			Houses.push_back({FVec{P.X,P.Y,P.Z}, 5.6f*P.Scale, 3.8f*P.Scale, FMath::Atan2(-FMath::Cos(Turn),-FMath::Sin(Turn)), Eaves[P.Kind]*P.Scale, Ridge[P.Kind]*P.Scale});
		}
		const FTransform At(FRotator(0,P.Yaw,0),ToUnreal(P.X,P.Y,P.Z),FVector(P.Scale));
		if (P.Kind >= Town::Cart) continue;
		if (P.Portal < 0) { Layout[P.Kind].Add(At); continue; }
		auto& Door = Gates.Doors[P.Portal];
		if (P.Kind == Town::Wall)
		{
			Door.Whole.Add(Single(Wall,At,true));
			Door.Broken.Add(Single(Breach,At,false));
			continue;
		}
		// Two leaves hung on the sides of the passage. They swing inward, toward the piece's own -Z.
		const bool bKeep = P.Kind == Town::KeepDoors;
		UStaticMesh* const Leaf = Load(bKeep ? TEXT("keepleaf") : TEXT("gateleaf"));
		const float Half = bKeep ? 2.9f : 3.14f, Along = bKeep ? 20.f : 0.f;
		for (int Side = 0; Side < 2; ++Side)
		{
			const FTransform Hinge(FRotator(0,Side ? 180.f : 0.f,0),ToUnreal(Side ? Half : -Half,0,Along));
			const FTransform Hung = Hinge*At;
			Door.Shut[Side] = Hung.Rotator();
			USceneComponent* const C = Single(Leaf,Hung,true);
			Door.Leaf[Side] = C;
			Door.Whole.Add(C);
		}
		Door.Broken.Add(Single(Wreck,FTransform(ToUnreal(0,.02f,Along-2.6f))*At,false));
	}
	for (int I=0; I<int(UE_ARRAY_COUNT(Kit)); ++I)
	{
		auto* Mesh = I == Town::Wall ? Wall : Load(Kit[I]);
		if (!Mesh) continue;
		auto* C = NewObject<UInstancedStaticMeshComponent>(Owner);
		Ready(C,Mesh);
		C->AddInstances(Layout[I],false,true);
		C->RegisterComponent();
		UE_LOG(LogTemp, Display, TEXT("StrandField: %d %s"), Layout[I].Num(), Kit[I]);
	}
}
}

const std::vector<FHouse>& Homes() { return Houses; }

void FGates::Show(const FBattle& Battle, float Dt)
{
	for (int P = 0; P < Doors.Num(); ++P)
	{
		FDoor& Door = Doors[P];
		const bool bStands = Battle.Portal[P] > 0.f;
		for (const auto& C : Door.Whole) if (C.IsValid() && C->GetVisibleFlag() != bStands) C->SetVisibility(bStands);
		for (const auto& C : Door.Broken) if (C.IsValid() && C->GetVisibleFlag() == bStands) C->SetVisibility(!bStands);
		const float Want = Battle.Open() >> P & 1u ? 1.f : 0.f;
		if (!bStands || !Door.Leaf[0].IsValid()) { Door.Swing = 1.f; continue; }
		const float Next = Battle.Time < .2f ? Want : FMath::FInterpConstantTo(Door.Swing,Want,Dt,.4f);
		if (Next == Door.Swing && Battle.Time >= .2f) continue;
		Door.Swing = Next;
		for (int Side = 0; Side < 2; ++Side) if (Door.Leaf[Side].IsValid())
			Door.Leaf[Side]->SetWorldRotation(Door.Shut[Side]+FRotator(0,(Side ? 84.f : -84.f)*FMath::SmoothStep(0.f,1.f,Next),0));
	}
}

void Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates)
{
    StoneTown(Owner,Keep,Gates,Houses);
}
}
