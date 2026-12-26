#include "StrandTownKit.h"
#include "Core/StrandGround.h"
#include "Core/StrandPlanGround.h"
#include "Core/StrandPlanPlots.h"
#include "Core/StrandSim.h"
#include "Core/StrandTown.h"
#include "StrandAssets.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandTown, Log, All);

namespace StrandField
{
using namespace Strand;

namespace
{
// Where a mesh of tools/battlefield/siege_town.py goes within one of the town's buildings: metres on the building's own axes, and a turn.
struct FPart { const TCHAR* Mesh; float X, Y, Z, Yaw; };
constexpr FPart Castle[] = {
	{TEXT("castle_gate"), 0, 0, 0, 0}, {TEXT("castle_wall_a"), -16.1f, 0, 20, 0}, {TEXT("castle_wall_b"), 16.1f, 0, 20, 0},
	{TEXT("castle_wall_a"), 26, 0, -10.2f, -90}, {TEXT("castle_wall_b"), 26, 0, 0, -90}, {TEXT("castle_wall_a"), 26, 0, 10.2f, -90},
	{TEXT("castle_wall_b"), -26, 0, -10.2f, 90}, {TEXT("castle_wall_a"), -26, 0, 0, 90}, {TEXT("castle_wall_b"), -26, 0, 10.2f, 90},
	{TEXT("castle_wall_a"), -15.9f, 0, -20, 180}, {TEXT("castle_wall_b"), -5.3f, 0, -20, 180}, {TEXT("castle_wall_a"), 5.3f, 0, -20, 180}, {TEXT("castle_wall_b"), 15.9f, 0, -20, 180},
	{TEXT("castle_tower_deck"), 26, 0, 20, 0}, {TEXT("castle_tower_deck"), -26, 0, 20, 130}, {TEXT("castle_tower_roof"), 26, 0, -20, 70}, {TEXT("castle_tower_roof"), -26, 0, -20, 220},
	{TEXT("hall_side"), 0, 0, 0, 0}, {TEXT("hall_side"), 0, 0, 0, 180}, {TEXT("hall_end"), 0, 0, 0, 0}, {TEXT("hall_end"), 0, 0, 0, 180}, {TEXT("hall_roof"), 0, 0, 0, 0},
	{TEXT("hall_tower_deck"), 12, 0, 10, 0}, {TEXT("hall_tower_deck"), -12, 0, 10, 90}, {TEXT("hall_tower_roof"), -12, 0, -12, 180}, {TEXT("hall_tower_roof"), 12, 0, -12, -90},
	{TEXT("banner_long"), 8.3f, 9.3f, 21.6f, 0}, {TEXT("banner_long"), -8.3f, 9.3f, 21.6f, 0}, {TEXT("banner_long"), 10.f, 21.4f, 14.2f, 0}, {TEXT("banner_long"), -10.f, 21.4f, 14.2f, 0},
	{TEXT("flag"), 15.6f, 27, 10, 214}, {TEXT("flag"), -15.6f, 27, 10, 207}, {TEXT("flag"), 30.2f, 15, 20, 219}, {TEXT("flag"), -30.2f, 15, 20, 211},
	{TEXT("heap_a"), 23.3f, 0, -6, -90}, {TEXT("heap_b"), -23.3f, 0, 8, 90}, {TEXT("logs"), -23.8f, 0, -4, 90}, {TEXT("heap_b"), 17, 0, -17.6f, 0},
};
constexpr FPart TownGate[] = {
	{TEXT("gate"), 0, 0, 0, 0}, {TEXT("banner_long"), 8, 12.1f, 5.0f, 0}, {TEXT("banner_long"), -8, 12.1f, 5.0f, 0},
	{TEXT("flag"), 12.1f, 13, 0, 200}, {TEXT("flag"), -12.1f, 13, 0, 190},
};
// What each house looks like, two on every footprint. Half: from the ridge's middle to a gable, and from the ridge to the eaves
struct FLook { const TCHAR* Mesh; bool bAlong; float Half, Side, Eaves, Ridge; };
constexpr FLook Looks[6][2] = {
	{{TEXT("home0a"), false, 4.6f, 3.1f, 5.4f, 9.1f}, {TEXT("home0b"), false, 4.6f, 3.1f, 5.4f, 9.1f}},
	{{TEXT("home1a"), true, 3.9f, 4.1f, 3.f, 8.2f}, {TEXT("home1b"), true, 3.9f, 4.1f, 3.f, 7.1f}},
	{{TEXT("home2a"), false, 4.4f, 2.9f, 7.7f, 11.1f}, {TEXT("home2b"), false, 4.4f, 2.9f, 7.7f, 11.1f}},
	{{TEXT("home3a"), true, 4.3f, 4.2f, 5.4f, 9.8f}, {TEXT("home3b"), true, 4.3f, 4.2f, 7.7f, 11.9f}},
	{{TEXT("home4a"), false, 4.8f, 3.3f, 5.4f, 9.7f}, {TEXT("home4b"), false, 4.8f, 3.3f, 5.4f, 9.3f}},
	{{TEXT("home5a"), false, 3.8f, 3.6f, 3.f, 7.1f}, {TEXT("home5b"), true, 3.6f, 3.8f, 5.4f, 9.9f}},
};
constexpr float HalfWide[] = {3.1f, 3.9f, 2.9f, 4.3f, 3.3f, 3.6f};

UStaticMesh* Mesh(const TCHAR* Name)
{
	return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Strand/Town/SM_%s.SM_%s"), Name, Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
}
}

UStaticMesh* TownPiece(const TCHAR* Name) { return Mesh(Name); }
void FKit::Add(const TCHAR* Name, const FTransform& At) { Where.FindOrAdd(FName(Name)).Add(At); }
void FKit::Stand(const TCHAR* Name, float X, float Z, float Yaw, float Scale, float Sink, bool bLean)
{
	FQuat Turn = FRotator(0, Yaw, 0).Quaternion();
	if (bLean)
	{
		const FVector Up(HeightAt(X - .7f, Z) - HeightAt(X + .7f, Z), HeightAt(X, Z - .7f) - HeightAt(X, Z + .7f), 1.4);
		Turn = FQuat::FindBetweenNormals(FVector::UpVector, Up.GetSafeNormal()) * Turn;
	}
	Add(Name, FTransform(Turn, ToUnreal(X, HeightAt(X, Z) - Sink, Z), FVector(Scale)));
}
void FKit::Build(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, bool bShadow)
{
	int32 Count = 0;
	for (const auto& [Name, List] : Where)
	{
		UStaticMesh* const M = Mesh(*Name.ToString());
		if (!M) { UE_LOG(LogStrandTown, Error, TEXT("SM_%s is missing. Open the project in the editor once, or type Strand.BuildTown in its console."), *Name.ToString()); continue; }
		Keep.Add(M);
		auto* C = NewObject<UInstancedStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetAffectDynamicIndirectLighting(false);
		C->SetWorldPositionOffsetDisableDistance(40000);
		C->SetCastShadow(bShadow);
		C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;      // a flag's shadow holds still
		C->AddInstances(List, false, true);
		C->RegisterComponent();
		Count += List.Num();
	}
	UE_LOG(LogStrandTown, Display, TEXT("%d pieces in %d meshes"), Count, Where.Num());
	Where.Reset();
}

bool StoneTown(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates, std::vector<FHouse>& Houses)
{
	if (!Mesh(TEXT("gate")) || !Mesh(TEXT("wall_a")) || !Mesh(TEXT("castle_gate"))) return false;
	FKit Kit; FRandomStream Rand(6142);
	auto Single = [&](const TCHAR* Name, const FTransform& At, bool bShow) -> USceneComponent*
	{
		UStaticMesh* const M = Mesh(Name);
		if (!M) return nullptr;
		Keep.Add(M);
		auto* C = NewObject<UStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCanEverAffectNavigation(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetAffectDynamicIndirectLighting(false);
		C->RegisterComponent();
		C->SetWorldTransform(At);
		C->SetVisibility(bShow);
		return C;
	};
	auto Set = [&](const FPart& Part, const FTransform& At) { Kit.Add(Part.Mesh, FTransform(FRotator(0, Part.Yaw, 0), ToUnreal(Part.X, Part.Y, Part.Z)) * At); };
	Gates.Doors.Reset(); Gates.Doors.SetNum(Town::Portals);
	Houses.clear();
	int32 Walls = 0, Towers = 0;
	for (const Town::FPiece& P : Town::Pieces())
	{
		const FTransform At(FRotator(0, P.Yaw, 0), ToUnreal(P.X, P.Y, P.Z), FVector(P.Scale));
		auto Near = [&](const TCHAR* Name, float X, float Y, float Z, float Yaw) { Set({Name, X, Y, Z, Yaw}, At); };
		if (P.Kind <= Town::Home5)
		{
			const FLook& Look = Looks[P.Kind][P.Look];
			Kit.Add(Look.Mesh, At);
			const float A = FMath::DegreesToRadians(P.Yaw), S = FMath::Sin(A), C = FMath::Cos(A);
			Houses.push_back({FVec{P.X, P.Y, P.Z}, Look.Half * P.Scale, Look.Side * P.Scale, Look.bAlong ? FMath::Atan2(-S, C) : FMath::Atan2(-C, -S), Look.Eaves * P.Scale, Look.Ridge * P.Scale});
			// stores and firewood against the side walls, close enough that nobody has to walk through them
			const float Pick = Rand.FRand(), Side = Rand.FRand() < .5f ? -1.f : 1.f, Back = Rand.FRandRange(-2.2f, 1.4f);
			if (Pick < .55f)
			{
				const float LX = Side * (HalfWide[P.Kind] + .62f), X = P.X + P.Scale * (LX * C - Back * S), Z = P.Z + P.Scale * (LX * S + Back * C);
				Kit.Stand(Pick < .2f ? TEXT("heap_a") : Pick < .38f ? TEXT("heap_b") : TEXT("logs"), X, Z, P.Yaw - Side * 90.f, Rand.FRandRange(.9f, 1.05f), .03f, true);
			}
			continue;
		}
		switch (P.Kind)
		{
		case Town::Keep:
		{
			const bool Footly = Town::IsSiege() && Mesh(TEXT("footly_hall"));
			for (const FPart& Part : Castle)
			{
				if (Footly && (FCString::Strncmp(Part.Mesh,TEXT("hall_"),5)==0 ||
				    (Part.Y==27.f && FCString::Strcmp(Part.Mesh,TEXT("flag"))==0))) continue;
				Set(Part,At);
			}
			if (Footly) Near(TEXT("footly_hall"),0,0,0,0);
			break;
		}
		case Town::Gate:
		{
			const bool Gallery = Town::IsSiege() && Mesh(TEXT("gate_gallery"));
			for (const FPart& Part : TownGate)
				if (!Gallery || FCString::Strcmp(Part.Mesh,TEXT("flag"))) Set(Part, At);
			if (Gallery) Near(TEXT("gate_gallery"),0,0,0,0);
			break;
		}
		case Town::Tower: Near(Towers % 3 ? TEXT("tower_a") : TEXT("tower_b"), 0, 0, 0, 47.f * (Towers + 1)); ++Towers; break;
		case Town::RedStall: Near(TEXT("stall_a"), 0, 0, 0, 0); break;
		case Town::BlueStall: Near(TEXT("stall_b"), 0, 0, 0, 0); break;
		case Town::Cart: Near(TEXT("cart"), 0, 0, 0, 0); break;
		case Town::Olive: Near(P.X<0 ? TEXT("olive_a") : TEXT("olive_b"),0,0,0,0); break;
		case Town::Cross: Near(TEXT("cross"), 0, 0, 0, 0); break;
		case Town::Wall:
		{
			if (P.Portal >= 0)
			{
				auto& Door = Gates.Doors[P.Portal];
				Door.Whole.Add(Single(TEXT("wall_a"), At, true));
				Door.Broken.Add(Single(TEXT("breach"), At, false));
				break;
			}
			++Walls;
            if (Town::IsSiege() && P.Z==633 && (P.X==136 || P.X==148) && Mesh(TEXT("works")))
                Near(TEXT("works"),0,0,0,0);
			Near(Walls % 2 ? TEXT("wall_a") : TEXT("wall_b"), 0, 0, 0, 0);
			// timber galleries over the stretches that face the ford, as a town makes ready for a siege. The staged siege has screens of its own
			const float Out = FMath::Abs(P.X);
			if (!Town::IsSiege() && P.Z < 646.f && (Out < 46.f || (Out > 88.f && Out < 128.f)) && Walls % 5 != 0)
				for (float X : {-3.03f, 3.03f}) Near(TEXT("hoarding"), X, 6.95f, -1.05f, 0);
			break;
		}
		case Town::GateDoors: case Town::KeepDoors:
		{
			// Two leaves hung on the sides of the passage. They swing inward, toward the piece's own -Z.
			const bool bKeep = P.Kind == Town::KeepDoors;
			const float Half = bKeep ? 2.9f : 3.14f, Along = bKeep ? 20.f : 0.f;
			auto& Door = Gates.Doors[P.Portal];
			for (int Side = 0; Side < 2; ++Side)
			{
				const FTransform Hung = FTransform(FRotator(0, Side ? 180.f : 0.f, 0), ToUnreal(Side ? Half : -Half, 0, Along)) * At;
				Door.Shut[Side] = Hung.Rotator();
				USceneComponent* const C = Single(bKeep ? TEXT("keepleaf") : TEXT("gateleaf"), Hung, true);
				Door.Leaf[Side] = C;
				Door.Whole.Add(C);
			}
			Door.Broken.Add(Single(TEXT("wreck"), FTransform(ToUnreal(0, .02f, Along - 2.6f)) * At, false));
			break;
		}
		default: break;
		}
	}
	if (Town::IsSiege() && Mesh(TEXT("market_refuge"))) Kit.Stand(TEXT("market_refuge"),-40,688,0);
	if (Town::IsSiege() && Mesh(TEXT("market_inn")) && Mesh(TEXT("market_sept")) && Mesh(TEXT("market_forge")))
	{
		Kit.Stand(TEXT("market_inn"), -25,701,180);
		Kit.Stand(TEXT("market_forge"),27,680,0);
		Kit.Stand(TEXT("market_sept"),-60,675,180);
	}
	Kit.Build(Owner, Keep);
	return true;
}

void PlanKeep(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
{
    FKit Kit;
    const FTransform Origin(FRotator(0,79,0),ToUnreal(192,Strand::Plan::KeepLevel,-48),FVector(.79));
    Kit.Add(TEXT("footly_hall"),Origin);
    for(const auto& Part:Castle)
    {
        if (!FCString::Strncmp(Part.Mesh,TEXT("hall_"),5) || Part.Y==27.f) continue;
        Kit.Add(Part.Mesh,FTransform(FRotator(0,Part.Yaw,0),ToUnreal(Part.X,Part.Y,Part.Z))*Origin);
    }
    Kit.Build(Owner,Keep);
}

bool StoneBridge(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
{
	if (!Mesh(TEXT("pier")) || !Mesh(TEXT("span"))) return false;
	const TSet<int32> Fallen = {-8, -7, -1, 0, 8, 9, 10, 15, 19, 20, 22};
	FRandomStream R(5); FKit Kit;
	const int32 K0 = FMath::CeilToInt(BridgeZ0 / BridgeStep), K1 = FMath::FloorToInt((Town::IsSiege()?264.f:BridgeZ1) / BridgeStep);
	auto Put = [&](const TCHAR* Name, float Z, float Yaw) { Kit.Add(Name, FTransform(FRotator(0, Yaw, 0), ToUnreal(0, 0, Z))); };
	for (int32 K = K0; K <= K1; ++K)
	{
		const float Z = K * BridgeStep, Flip = R.FRand() < .5f ? 180.f : 0.f;
		const bool bNext = K < K1 && !Fallen.Contains(K), bLast = K > K0 && !Fallen.Contains(K - 1);
		Put(bNext || bLast ? TEXT("pier") : TEXT("pier_broken"), Z, Flip);
		if (K == K1) continue;
		if (bNext) { Put(TEXT("span"), Z + 12.f, Flip); continue; }
		// a stump of the arch hangs on from a whole pier; what fell lies below
		if (bLast) Put(TEXT("span_broken"), Z + 12.f, 0);
		else if (K + 1 < K1 && !Fallen.Contains(K + 1) && R.FRand() < .6f) Put(TEXT("span_broken"), Z + 12.f, 180);
		for (int32 Q = 0; Q < 2; ++Q)
		{
			const float X = R.FRandRange(-4.f, 4.f), RZ = Z + 8.f + Q * 8.f;
			// men fight through the two gaps by the road, so the stones there stay below the knee
			const FVector Size = FMath::Abs(RZ) < 22.f ? FVector(.51, .51, .24) : FVector(R.FRandRange(.85f, 1.2f));
			Kit.Add(Q ? TEXT("rubble_b") : TEXT("rubble_a"), FTransform(FRotator(0, R.FRand() * 360.f, 0), ToUnreal(X, HeightAt(X, RZ) - .2f, RZ), Size));
		}
	}
	Kit.Build(Owner, Keep);
	return true;
}

void WarCamp(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
{
	if (!Mesh(TEXT("tent_a"))) return;
	using Ground::ECamp;
	FKit Kit; FRandomStream R(77);
	const TCHAR* const Names[] = {TEXT("tent_a"), TEXT("tent_b"), TEXT("tent_c"), TEXT("wagon"), TEXT("campfire"), TEXT("heap_a")};
	static_assert(UE_ARRAY_COUNT(Names) == int(ECamp::Count), "One mesh for each thing in the camp");
	// What lies about beside the tents is low enough to step over, so the rules don't know of it. It stays out of the roads and off everything else.
	auto Free = [](float X, float Z, const Ground::FCampItem* Own)
	{
		if (Ground::Lane(X, Z) < 4.f) return false;
		for (const auto& Item : Ground::Camp()) if (&Item != Own && FMath::Square(Item.X - X) + FMath::Square(Item.Z - Z) < FMath::Square(Item.Radius + 1.f)) return false;
		return true;
	};
	for (const Ground::FCampItem& C : Ground::Camp())
	{
		Kit.Stand(Names[int(C.Kind)], C.X, C.Z, C.Yaw, C.Scale, .04f, C.Kind != ECamp::Pavilion);
		if (C.Kind > ECamp::TentB) continue;
		const bool Lord = C.Kind == ECamp::Pavilion;
		const float Turn = FMath::DegreesToRadians(C.Yaw), Cos = FMath::Cos(Turn), Sin = FMath::Sin(Turn);
		for (float Side : {-1.f, 1.f})
		{
			if (!Lord && R.FRand() < .6f) continue;
			const float Across = Side * (Lord ? 4.4f : 2.7f) * C.Scale, Along = R.FRandRange(.6f, 2.1f);
			const float X = C.X + Across * Cos - Along * Sin, Z = C.Z + Across * Sin + Along * Cos;
			if (Free(X, Z, &C)) Kit.Stand(Lord && Side > 0 ? TEXT("flag_black") : Side > 0 ? TEXT("heap_b") : TEXT("logs"), X, Z, C.Yaw + R.FRandRange(-17.f, 17.f), Lord && Side > 0 ? 1.f : R.FRandRange(.72f, .96f), .02f, !Lord);
		}
	}
	// the yard where the ram was built: timber, chips and the carts that brought it
	const Ground::FSpot Yard = Ground::RamRoad().front();
	for (int32 K = 0; K < 9; ++K)
	{
		const float A = 1.9f + K * .52f, D = 9.f + 2.5f * (K % 3), X = Yard.X + D * FMath::Cos(A), Z = Yard.Z - 6.f + D * FMath::Sin(A);
		if (Free(X, Z, nullptr)) Kit.Stand(K % 4 == 1 ? TEXT("cart") : K % 3 ? TEXT("logs") : TEXT("heap_a"), X, Z, FMath::RadiansToDegrees(A) + R.FRandRange(-30.f, 30.f), R.FRandRange(.85f, 1.1f), .04f, true);
	}
	// sharpened stakes beyond the corner towers, clear of the gate and the ladders
	for (int32 Side : {-1, 1}) for (int32 K = 0; K < 4; ++K)
	{
		// down the outer lip of the dry ditch, which follows the wall round
		const float East = -Ground::MarketX + Side * (98.f + 17.f * K), North = 192.5f * 1.1f * FMath::Sqrt(FMath::Max(0.f, 1.f - FMath::Square(East / 264.f)));
		const auto At = Ground::FromPlan(East, North);
		if (Ground::Lane(At.X, At.Z) > 9.f) Kit.Stand(TEXT("stakes"), At.X, At.Z, 90.f + FMath::RadiansToDegrees(FMath::Atan(.642f * East / FMath::Sqrt(FMath::Max(1.f, 264.f * 264.f - East * East)))) + R.FRandRange(-6.f, 6.f), 1.f, 0.f, true);
	}
	// field stones, half sunk, in loose clusters over the meadow between the camp and the wall; none stands higher than a man's shin or two
	const TCHAR* const Boulders[] = {TEXT("boulder_a"), TEXT("boulder_b"), TEXT("boulder_c")};
	for (int32 K = 0; K < 260; ++K)
	{
		const float CX = R.FRandRange(-250.f, 330.f), CZ = R.FRandRange(290.f, 620.f);
		for (int32 Q = 0, Many = 2 + R.RandRange(0, 6); Q < Many; ++Q)
		{
			const float X = CX + R.FRandRange(-4.5f, 4.5f), Z = CZ + R.FRandRange(-3.f, 3.f), Size = (Q ? .3f : .62f) * R.FRandRange(.35f, 1.f);
			const auto P = Ground::ToPlan(X, Z);
			if (EarthAt(X, Z) < Ground::Raised + .6f || Ground::Trodden(X, Z) > .3f || Plan::PlotDetail::Wall(P.X, P.Z) > -7.f) continue;
			Kit.Stand(Boulders[(K + Q) % 3], X, Z, R.FRand() * 360.f, Size, .12f * Size, true);
		}
	}
	Kit.Build(Owner, Keep);
}
}
