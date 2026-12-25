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
	BuildRanges(Owner, Keep);
	if (!StoneTown(Owner, Keep, Gates, Houses)) MarketTown(Owner, Keep, Gates);
	if (!StoneBridge(Owner, Keep)) BridgeStone(Owner, Keep);
	WarCamp(Owner, Keep);
	TArray<FTransform> Groups[UE_ARRAY_COUNT(Forms)];
	FRandomStream Rand(8512);
	auto Plant = [&](EKind Kind, float X, float Z, float Scale, float Yaw,
		float HeightScale = 1.f, EStand Stand = EStand::Count)
	{
		const bool Detail = Stand != EStand::Count;
		if (Kind > EKind::Shingle && FMath::Abs(Z)<105.f && FMath::Abs(X)<430.f)
		{
			const float D = RoadDistance(X,Z) + .19f*FMath::Sin(X*1.71f + Z*2.93f);
			if (D < 2.51f) return;
			const float T = FMath::SmoothStep(2.51f,4.8f,D);
			Scale *= .31f+.69f*T;
			HeightScale *= .62f+.38f*T;
		}
		// Match the worn footway in M_FieldSand. Keep trunks and collidable rock fixed.
		if (Kind > EKind::Shingle && FMath::Abs(X+63)<43 && FMath::Abs(Z+247)<36)
		{
			const float Bend = Z+242-(X+57)*.58f-1.08f*FMath::Sin((X+57)*.36f)
				+3.7f*FMath::Exp(-FMath::Square((X+74)*.19f));
			const float Fray = .21f*FMath::Sin(5*Z+X*1.84f)+.15f*FMath::Cos(X*2.2f);
			const float Edge = FMath::Abs(Bend)+Fray;
			if (Edge < .74f) return;
			Scale *= .23f+.77f*FMath::SmoothStep(.76f,2.38f,Edge);
		}
		// Boots thin the meadow before they bare it: fewer tufts first, then short ones, then none.
		if (Kind > EKind::Shingle)
		{
			const float Worn = Ground::Trodden(X,Z);
			if (Worn > .12f+.8f*FMath::Frac(FMath::Abs(FMath::Sin(X*12.9898f+Z*78.233f))*43758.5f)) return;
			Scale *= 1.f-.35f*Worn;
			HeightScale *= 1.f-.55f*Worn;
		}
		const float Y = EarthAt(X, Z);
		FQuat Turn = FRotator(0, Yaw, 0).Quaternion();
		if (Kind >= EKind::Shingle)
		{
			const FVector Normal(EarthAt(X - .5f, Z) - EarthAt(X + .5f, Z),
				EarthAt(X, Z - .5f) - EarthAt(X, Z + .5f), 1.);
			Turn = FQuat::FindBetweenNormals(FVector::UpVector, Normal.GetSafeNormal()) * Turn;
		}
		const float Stretch = Kind <= EKind::Snag ? 1.05f+.57f*FMath::Abs(FMath::Sin(X*.413f+Z)) : HeightScale;
		const int K = Detail ? int(EKind::Count)+int(Stand) : int(Kind);
		// Flattening the turf also shortens the underground stems. Keep the outer
		// tufts planted when a clump crosses the diagonal between two terrain faces.
		const float Burial = Detail ? Scale*(.009f+.053f*FMath::Max(0.f,1.f-HeightScale)) : 0.f;
		Groups[K].Emplace(Turn, ToUnreal(X, Y-Burial, Z), FVector(Scale,Scale,Scale*Stretch));
	};

	// Shelter beneath the pines, with the occasional bare patch at an exposed root.
	for (const auto& P : Ground::Landmarks())
	{
		Plant(P.Kind, P.X, P.Z, P.Scale, P.Yaw);
		if (EarthAt(P.X, P.Z) < 2.4f) continue;
		for (int I = 0; I < 4; ++I)
		{
			const float A = Rand.FRand() * UE_TWO_PI, D = P.Radius + Rand.FRandRange(.2f, 3.9f);
			const float Scale = Rand.FRandRange(.58f, 1.23f);
			Plant(I == 0 ? EKind::Gorse : I == 1 ? EKind::Heather : EKind::Sward,
				P.X + D*FMath::Cos(A), P.Z + D*FMath::Sin(A), Scale, Rand.FRand()*360);
		}
	}
	// Streaks of marram and shingle above the tide line, shorter and sparser on the trampled flats.
	for (int I = 0; I < 13500; ++I)
	{
		const float CX = Rand.FRandRange(-635, 635), CZ = Rand.FRandRange(-510, 355);
		const float H = EarthAt(CX, CZ);
		const bool Grass = H > 1.7f && Rand.FRand() < FMath::Clamp(.16f + (H - 1.7f)*.18f, .16f, .91f);
		const bool Down = H > 5.1f;
		const int Count = Grass ? (Down ? 18 : 8) : 4;
		const float Angle = .27f + .52f*FMath::Sin(CZ*.05f + CX*.026f);
		for (int J = 0; J < Count; ++J)
		{
			const float D = Rand.FRandRange(-4.f, 4.f);
			const float X = CX + FMath::Cos(Angle)*D, Z = CZ + FMath::Sin(Angle)*D + Rand.FRandRange(-.85f, .85f);
			if (FMath::Abs(X) < 6 || EarthAt(X, Z) < (Grass ? 1.62f : TideLow)) continue;
			const EKind Kind = Grass ? (Down && J == 0 ? EKind::Gorse : EKind::Marram) : EKind::Shingle;
			const float Scale = Rand.FRandRange(.46f, 1.24f) * (Grass && !Down ? .59f : 1.f);
			Plant(Kind, X, Z, Scale, Rand.FRand()*360);
		}
	}
	// Leeward tussocks gather into long drifts around the exposed crest.
	for (int I = 0; I < 310; ++I)
	{
		const float A = Rand.FRand() * UE_TWO_PI, R = Rand.FRandRange(2.f, 58.f);
		const float CX = -71.f + R*FMath::Cos(A), CZ = -248.f + R*FMath::Sin(A);
		const float Width = Rand.FRandRange(.5f, 2.7f), Length = Rand.FRandRange(2.f, 9.f);
		for (int J = 0; J < 27; ++J)
		{
			const float D = Rand.FRandRange(-Length, Length);
			const float X = CX + D, Z = CZ + .4f*D + Rand.FRandRange(-Width, Width);
			if (X > -12 || EarthAt(X, Z) < 5.6f) continue;
			const float Scale = Rand.FRandRange(.42f, 1.12f) * (1.f - .36f*FMath::Abs(D)/Length);
			const EKind Kind = J == 0 ? EKind::Shingle : J == 1 && I%3 == 0 ? EKind::Gorse : EKind::Marram;
			Plant(Kind, X, Z, Scale, Rand.FRand()*360);
		}
	}

	// Curving, connected swathes of turf. On the trampled flats only the short
	// species survive, with gaps for the bridge, shoreline and tidal runnels.
	for (int I = 0; I < 335000; ++I)
	{
		const float X = Rand.FRandRange(-685,685), Z = Rand.FRandRange(-555,195);
		const float H = EarthAt(X,Z);
		if (H < 1.58f || FMath::Abs(X) < 8) continue;
		const float U = X + 26*FMath::Sin(Z*.044f), V = Z + 13*FMath::Sin(X*.065f);
		const float Bank = FMath::PerlinNoise2D(FVector2D(U*.011f,V*.031f)) +
			.44f*FMath::PerlinNoise2D(FVector2D(X*.08f,Z*.095f));
		const float Growth = FMath::SmoothStep(1.55f,5.6f,H);
		if (Bank + Growth*.49f < Rand.FRandRange(-.05f,.44f)) continue;
		const float Pick = Rand.FRand();
		const EKind Kind = Pick < .09f ? EKind::Heather : Pick < .124f && H > 3 ? EKind::Gorse : EKind::Sward;
		const float Scale = Rand.FRandRange(.77f,1.5f)*(.68f+.38f*Growth);
		// Trampled turf between formations stays low even on the new high shoulders.
		const float Lane = 1.f-FMath::SmoothStep(221.f,348.f,FMath::Abs(X));
		const float HeightScale = FMath::Lerp(.43f+.57f*Growth,.32f+.24f*Growth,Lane);
		Plant(Kind, X, Z, Scale, Rand.FRand()*360,HeightScale);
	}

	// Short blades fill gaps between the larger clumps when the camera is on
	// foot. Seed heads, flowers and scrub come in colonies rather than confetti.
	FRandomStream MeadowRand(782);
	for (int I=0; I<48500; ++I)
	{
		const float CX = MeadowRand.FRandRange(-365,365), CZ = MeadowRand.FRandRange(-386,188);
		const float H = EarthAt(CX,CZ);
		if (H < TideHigh-.21f || FMath::Abs(CX)<7.f) continue;
		const float Bank = FMath::PerlinNoise2D(FVector2D(CX*.037f,CZ*.061f)) +
			.48f*FMath::PerlinNoise2D(FVector2D(CX*.126f,CZ*.174f));
		const float Density = FMath::SmoothStep(-.54f,.41f,Bank);
		const float Water = FMath::SmoothStep(TideHigh-.21f,TideHigh+1.3f,H);
		const float U = MeadowRand.FRand();
		const EStand Stand = U < .066f && H > 2.6f ? EStand::Daisies :
			U < .27f && H > 1.95f ? EStand::WildOats : EStand::Fescue;
		const int Count = FMath::RoundToInt((2.5f+7.4f*Density)*(.33f+.67f*Water));
		const float Tilt = .41f*FMath::Sin(CX*.043f + CZ*.025f);
		for (int J=0; J<Count; ++J)
		{
			const float D = MeadowRand.FRandRange(-3.f,3.f);
			const float X = CX+D, Z = CZ+D*Tilt+MeadowRand.FRandRange(-1.18f,1.18f);
			if (FMath::Abs(X)<6.f || EarthAt(X,Z)<TideHigh-.25f) continue;
			const float Size = MeadowRand.FRandRange(.74f,1.31f);
			const float Mown = .55f+.39f*Density+.13f*FMath::Sin(X*.66f+Z*.35f);
			Plant(EKind::Marram,X,Z,Size,MeadowRand.FRand()*360,Mown,Stand);
		}
		if (I%6 == 0 && Bank > -.14f && Water > .5f)
		{
			const float Size = MeadowRand.FRandRange(.46f,1.14f);
			Plant(I%24 == 0 ? EKind::Bramble : EKind::Fern,CX,CZ,Size,MeadowRand.FRand()*360,.69f);
		}
		// These small flints sit nearly flush, below the height of a boot.
		if (Bank < -.23f || I%9 == 0)
		{
			const float Size = MeadowRand.FRandRange(.37f,1.15f);
			Plant(EKind::Shingle,CX,CZ,Size,MeadowRand.FRand()*360);
		}
	}

	// The same meadow goes on over the flood land, up to the walls and between the houses, wherever feet have left it alone.
	FRandomStream GateRand(4417);
	const bool bTerrace = Town::IsSiege();      // the siege is fought on dry ground, a little under a metre above the river
	auto Bare = [&](float X, float Z)
	{
		const float H = EarthAt(X,Z);
		const bool bDry = bTerrace && Z > 262.f;
		if (H < (bDry ? .5f : 1.f) || (!bDry && ((FMath::Abs(X) < 6.f && Z < 590.f) || Ground::Standing(X,Z) > .2f))) return true;
		if (bDry && FMath::Abs(X) < 65.f && FMath::Abs(Z-572.f) < 4.6f) return true;      // the fire ditch
		if (bDry && Ground::Lane(X,Z) < 2.45f) return true;
		if (Z < 594.f || FMath::Abs(X) > 172.f) return false;
		if ((Z > 634.f && Z < 792.f && FMath::Abs(X) < 167.f && Ground::Street(X,Z) < 6.f) || Town::InBailey(X,Z)) return true;
		return Town::Near(X,Z) && Town::Push(X,Z,.45f,0);
	};
	for (int I=0; I<150000; ++I)
	{
		const float X = GateRand.FRandRange(-420,420), Z = GateRand.FRandRange(195,810);
		const float Bank = FMath::PerlinNoise2D(FVector2D((X+26*FMath::Sin(Z*.044f))*.011f,(Z+13*FMath::Sin(X*.065f))*.031f)) +
			.44f*FMath::PerlinNoise2D(FVector2D(X*.08f,Z*.095f));
		const bool Slope = Z > 590.f;
		if (Bank + (Slope ? .4f : .16f) < GateRand.FRandRange(-.05f,.44f) || Bare(X,Z)) continue;
		const float Pick = GateRand.FRand();
		Plant(Pick < .05f ? EKind::Heather : Pick < .07f && Slope ? EKind::Gorse : EKind::Sward, X, Z,
			GateRand.FRandRange(.7f,1.35f)*(Slope ? 1.f : .84f), GateRand.FRand()*360, GateRand.FRandRange(.38f,.72f));
	}
	for (int I=0; I<42000; ++I)
	{
		const float CX = GateRand.FRandRange(-270,270), CZ = GateRand.FRandRange(195,800);
		const float Bank = FMath::PerlinNoise2D(FVector2D(CX*.037f,CZ*.061f)) + .48f*FMath::PerlinNoise2D(FVector2D(CX*.126f,CZ*.174f));
		const float Density = FMath::SmoothStep(-.54f,.41f,Bank), U = GateRand.FRand();
		const EStand Stand = U < .05f ? EStand::Daisies : U < .25f ? EStand::WildOats : EStand::Fescue;
		for (int J=0, Count=FMath::RoundToInt(2.5f+6.f*Density); J<Count; ++J)
		{
			const float X = CX+GateRand.FRandRange(-2.6f,2.6f), Z = CZ+GateRand.FRandRange(-1.6f,1.6f);
			if (Bare(X,Z)) continue;
			Plant(EKind::Marram,X,Z,GateRand.FRandRange(.7f,1.25f),GateRand.FRand()*360,.5f+.36f*Density,Stand);
		}
		if (Bank < -.2f && EarthAt(CX,CZ) > 1.f) Plant(EKind::Shingle,CX,CZ,GateRand.FRandRange(.35f,1.f),GateRand.FRand()*360);
	}

	// Before the wall nobody has mown or grazed since the gates were shut: hay stands to the thigh in drifts, thinner towards the trodden ways.
	for (int I=0; I<21000; ++I)
	{
		const float CX = GateRand.FRandRange(-330,330), CZ = GateRand.FRandRange(275,628);
		const float Drift = FMath::PerlinNoise2D(FVector2D((CX+19*FMath::Sin(CZ*.05f))*.021f,CZ*.034f)) + .4f*FMath::PerlinNoise2D(FVector2D(CX*.11f,CZ*.13f));
		if (Drift < GateRand.FRandRange(.02f,.3f) || Bare(CX,CZ)) continue;
		const float Tall = FMath::SmoothStep(.02f,.5f,Drift);
		for (int J=0; J<5; ++J)
		{
			const float X = CX+GateRand.FRandRange(-1.5f,1.5f), Z = CZ+GateRand.FRandRange(-1.1f,1.1f);
			Plant(EKind::Marram,X,Z,GateRand.FRandRange(.9f,1.4f),GateRand.FRand()*360,.9f+.75f*Tall,J<3 ? EStand::WildOats : EStand::Fescue);
		}
		if (I%3 == 0) Plant(I%27 ? EKind::Marram : EKind::Heather,CX,CZ,GateRand.FRandRange(.7f,1.1f),GateRand.FRand()*360,.7f+.4f*Tall);
	}
	// Flints turned up by the wheels, along both sides of every way
	for (int I=0; I<5200; ++I)
	{
		const float Z = GateRand.FRandRange(335,626), Side = GateRand.FRand()<.5f ? -1.f : 1.f, Way = GateRand.FRand();
		float X = Way < .4f ? -46.f : Way < .8f ? 30.f : 175.f;
		// walk across until the way is found, then a little to one side of it
		float Best = 99, At = X;
		for (float Step=0; Step<17.f; Step+=.7f) { const float D = Way < .8f ? Ground::LadderWay(X+Step,Z) : Ground::PosternWay(X+Step,Z); if (D < Best) { Best = D; At = X+Step; } }
		X = At+Side*GateRand.FRandRange(.9f,3.4f);
		if (EarthAt(X,Z) > .5f) Plant(EKind::Shingle,X,Z,GateRand.FRandRange(.3f,1.05f),GateRand.FRand()*360);
	}

	// Chips gather in the wheel ruts. Taller herbs survive along the two verges.
	for (int I=0; I<3000; ++I)
	{
		const float X = MeadowRand.FRandRange(-397,397);
		if (FMath::Abs(X)<6.f) continue;
		const float Sign = I%2 ? -1.f : 1.f;
		const float Z = Ground::CartTrack(X);
		const float Rut = Sign*MeadowRand.FRandRange(.55f,1.17f);
		const float Size = MeadowRand.FRandRange(.25f,.71f);
		Plant(EKind::Shingle,X,Z+Rut,Size,MeadowRand.FRand()*360);
		const float Verge = Z + Sign*MeadowRand.FRandRange(3.1f,6.3f);
		Plant(EKind::Marram,X,Verge,.69f+Size,MeadowRand.FRand()*360,1.f,
			I%9 == 0 ? EStand::Daisies : EStand::WildOats);
		if (I%4 == 0) Plant(EKind::Heather,X,Verge,Size,MeadowRand.FRand()*360);
	}

	// At the broken spans, the ledge between the stone and the limit of
	// foot traffic shelters heavier growth. Loose chips spill into both gaps.
	FRandomStream PierRand(685);
	for (int Bay=-1; Bay<=1; ++Bay)
	for (int S : {-1,1})
	{
		for (int Patch=0; Patch<18; ++Patch)
		{
			const float CX=PierRand.FRandRange(-4.2f,4.2f);
			for (int J=0; J<9; ++J)
			{
				const float X=CX+PierRand.FRandRange(-.55f,.55f);
				const float D=PierRand.FRandRange(2.26f,J<6 ? 3.14f : 4.8f);
				const float Z=Bay*BridgeStep+S*D;
				const float Size=PierRand.FRandRange(.43f,1.14f);
				const float Turn=PierRand.FRand()*360.f;
				if (J>=4) Plant(EKind::Shingle,X,Z,Size*(D<3.1f ? 1.36f : .57f),Turn);
				else if (J==0 && Patch%3==0) Plant(EKind::Fern,X,Z,Size,Turn,.86f);
				else Plant(EKind::Marram,X,Z,Size,Turn,.82f,J==0 ? EStand::WildOats : EStand::Fescue);
			}
		}
	}

	// Coppices frame the river bend. Leave the town's central axis and quay open.
	for (int I=0; I<5600; ++I)
	{
		const float X = Rand.FRandRange(-1120,1120), Z = Rand.FRandRange(586,796);
		const float H = EarthAt(X,Z);
		if (H < 1.55f || (FMath::Abs(X)<172 && Z<778 && !(X>39 && X<123 && Z>690 && Z<716))) continue;
		if (FMath::PerlinNoise2D(FVector2D(X*.009f,Z*.019f)) < -.09f) continue;
		const float Scale = Rand.FRandRange(.67f,1.55f);
		Plant(I%3 ? EKind::Pine : EKind::Lean,X,Z,Scale,Rand.FRand()*360);
	}
	for (int I=0; I<32000; ++I)
	{
		const float X = Rand.FRandRange(-490,490), Z = Rand.FRandRange(570,797);
		if (EarthAt(X,Z) < 1.3f || (FMath::Abs(X)<169 && Z>632 && Z<779 &&
			!(X>33 && X<129 && Z>692)) || FMath::Abs(X)<9 || (FMath::Abs(X)<86 && Z<637)) continue;
		const float Scale = Rand.FRandRange(.72f,1.41f);
		Plant(I%8 ? EKind::Sward : EKind::Gorse,X,Z,Scale,Rand.FRand()*360);
	}

	// Small gardens run between the terraces and along the keep's approach.
	for (int I=0; I<105; ++I)
	{
		float X = Rand.FRandRange(38,125), Z = Rand.FRandRange(691,710);
		// The market, the lanes and the road up to the castle gate are fought over, so nothing grows there.
		if (I < 44 || (X>62 && X<106)) continue;
		const float Scale = Rand.FRandRange(.61f,1.18f);
		Plant(I%4 ? EKind::Pine : EKind::Lean,X,Z,Scale,Rand.FRand()*360);
	}
	// Broken bands of rock and scrub on either side of the gate.
	for (int I=0; I<148; ++I)
	{
		const float X = (I%2 ? -1.f : 1.f)*Rand.FRandRange(92,209), Z = Rand.FRandRange(588,625);
		if (EarthAt(X,Z)<-.6f) continue;
		const float Scale = Rand.FRandRange(.43f,1.12f);
		Plant(I%4 ? EKind::Slab : EKind::Tor,X,Z,Scale,Rand.FRand()*360);
		if (EarthAt(X,Z)<1.8f) continue;
		if (I%3 == 0) Plant(EKind::Lean,X+2,Z+2,Scale,Rand.FRand()*360);
		for (int J=0; J<21; ++J)
		{
			const float U = X+Rand.FRandRange(-6,6), V = Z+Rand.FRandRange(-2,3);
			const float S = Rand.FRandRange(.97f,2.26f);
			Plant(J%4 ? EKind::Gorse : EKind::Heather,U,V,S,Rand.FRand()*360);
		}
	}

	// Keep the heavier leaf meshes close to the viewer. Scatter plants at roots,
	// build up the edges of the path and let small chips spill onto the track.
	for (const auto& P : Ground::Landmarks())
	{
		if (EarthAt(P.X,P.Z)<2.6f) continue;
		const float A = Rand.FRand()*UE_TWO_PI, D = P.Radius+Rand.FRandRange(.38f,1.32f);
		const float Scale = Rand.FRandRange(.72f,1.58f);
		Plant(Scale<.95f ? EKind::Bramble : EKind::Fern,P.X+D*FMath::Cos(A),P.Z+D*FMath::Sin(A),Scale,A*57.3f);
	}
	for (int I=0; I<380; ++I)
	{
		const float X = Rand.FRandRange(-96,-31);
		const float Verge = (I%2 ? 1.f : -1.f)*Rand.FRandRange(1.44f,5.8f);
		const float Z = -242+(X+57)*.58f+1.08f*FMath::Sin((X+57)*.36f)
			-3.7f*FMath::Exp(-FMath::Square((X+74)*.19f));
		const float Size = Rand.FRandRange(.56f,1.72f);
		if (I%4 == 0) Plant(EKind::Shingle,X,Z+Verge*.24f,Size*.37f,Rand.FRand()*360);
		else Plant(I%5 ? EKind::Fern : EKind::Bramble,X,Z+Verge,Size,Rand.FRand()*360);
	}
	// Build once. Instance culling and wind run on the GPU, with no per-frame component updates.
	for (int K = 0; K < int(UE_ARRAY_COUNT(Forms)); ++K)
	{
		const FForm& Form = Forms[K];
		UMaterialInterface* Material = StrandAssets::Material(Form.Surface);
		UStaticMesh* Mesh = nullptr;
		if (K >= int(EKind::Count)) Mesh = Meadow::Build(Owner,Material,EStand(K-int(EKind::Count)));
		else
		{
			TArray<FString> Files;
			for (int L = 0; L < Form.Levels; ++L) Files.Add(FString::Printf(TEXT("field_%s_lod%d.smesh"), Form.File, L));
			Mesh = StrandAssets::LoadMesh(Owner, Files, Material);
		}
		if (!Mesh) continue;
		Keep.Add(Mesh);
		if (FStaticMeshRenderData* Data = Mesh->GetRenderData())
		{
			if (Form.Levels > 1) Data->ScreenSize[1].Default = Form.Mid;
			if (Form.Levels > 2) Data->ScreenSize[2].Default = Form.Far;
		}
		auto* C = NewObject<UInstancedStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(Form.Shadow);
		C->SetAffectDynamicIndirectLighting(false);
		C->SetCullDistances(int(Form.Range*84), int(Form.Range*100));
		// The plants sway but their shadows hold still. Redrawing them every
		// frame cost 5 ms in the pine wood at 4K. -StrandStill=0 compares.
		int32 Still=1;
		FParse::Value(FCommandLine::Get(),TEXT("StrandStill="),Still);
		if (Still) C->ShadowCacheInvalidationBehavior=EShadowCacheInvalidationBehavior::Static;
		C->AddInstances(Groups[K], false, true); C->ComponentTags.Add(TEXT("Plant"));
		C->RegisterComponent();
		UE_LOG(LogTemp, Display, TEXT("StrandField: %d %s"), Groups[K].Num(), Form.File);
	}
}
}
