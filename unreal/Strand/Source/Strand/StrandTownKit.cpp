#include "StrandTownKit.h"
#include "Core/StrandGround.h"
#include "Core/StrandPlanGround.h"
#include "Core/StrandPlace.h"
#include "Core/StrandPlanCamp.h"
#include "Core/StrandPlanPlots.h"
#include "Core/StrandSim.h"
#include "Core/StrandTown.h"
#include "StrandAssets.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandTown, Log, All);

namespace StrandField
{
using namespace Strand;

namespace
{
TAutoConsoleVariable<float> SmallThings(TEXT("Strand.SmallThings"), 450.f, TEXT("How far off the town's small pieces are still drawn, in times their own radius, and never less than 140 m. 0 draws them all. Read when a battle opens."));
// Where a mesh of tools/battlefield/siege_town.py goes within one of the town's buildings: metres on the building's own axes, and a turn.
struct FPart { const TCHAR* Mesh; float X, Y, Z, Yaw; };
constexpr FPart Castle[] = {
	{TEXT("castle_gate"), 0, 0, 0, 0}, {TEXT("castle_wall_a"), -16.1f, 0, 20, 0}, {TEXT("castle_wall_b"), 16.1f, 0, 20, 0},
	{TEXT("castle_wall_a"), 26, 0, -10.2f, -90}, {TEXT("castle_wall_b"), 26, 0, 0, -90}, {TEXT("castle_wall_a"), 26, 0, 10.2f, -90},
	{TEXT("castle_wall_b"), -26, 0, -10.2f, 90}, {TEXT("castle_wall_a"), -26, 0, 0, 90}, {TEXT("castle_wall_b"), -26, 0, 10.2f, 90},
	{TEXT("castle_wall_a"), -15.9f, 0, -20, 180}, {TEXT("castle_wall_b"), -5.3f, 0, -20, 180}, {TEXT("castle_wall_a"), 5.3f, 0, -20, 180}, {TEXT("castle_wall_b"), 15.9f, 0, -20, 180},
	{TEXT("castle_tower_deck"), 26, 0, 20, 0}, {TEXT("castle_tower_deck"), -26, 0, 20, 130}, {TEXT("castle_tower_deck"), 26, 0, -20, 70}, {TEXT("castle_tower_deck"), -26, 0, -20, 220},
	{TEXT("footly_hall"), 0, 0, 0, 0},
	{TEXT("banner_long"), 8.3f, 9.3f, 21.6f, 0}, {TEXT("banner_long"), -8.3f, 9.3f, 21.6f, 0}, {TEXT("banner_long"), 10.f, 21.4f, 14.2f, 0}, {TEXT("banner_long"), -10.f, 21.4f, 14.2f, 0},
	{TEXT("flag"), 30.2f, 15, 20, 219}, {TEXT("flag"), -30.2f, 15, 20, 211},
	{TEXT("heap_a"), 23.3f, 0, -6, -90}, {TEXT("heap_b"), -23.3f, 0, 8, 90}, {TEXT("logs"), -23.8f, 0, -4, 90}, {TEXT("heap_b"), 17, 0, -17.6f, 0},
};
constexpr FPart TownGate[] = {
	{TEXT("gate"), 0, 0, 0, 0}, {TEXT("gate_gallery"), 0, 0, 0, 0}, {TEXT("banner_long"), 8, 12.1f, 5.0f, 0}, {TEXT("banner_long"), -8, 12.1f, 5.0f, 0},
};
// Each house for the fires, two on every footprint. Half: from the ridge's middle to a gable, and from the ridge to the eaves
struct FLook { bool bAlong; float Half, Side, Eaves, Ridge; };
constexpr FLook Looks[6][2] = {
	{{false, 4.6f, 3.1f, 5.4f, 9.1f}, {false, 4.6f, 3.1f, 5.4f, 9.1f}},
	{{true, 3.9f, 4.1f, 3.f, 8.2f}, {true, 3.9f, 4.1f, 3.f, 7.1f}},
	{{false, 4.4f, 2.9f, 7.7f, 11.1f}, {false, 4.4f, 2.9f, 7.7f, 11.1f}},
	{{true, 4.3f, 4.2f, 5.4f, 9.8f}, {true, 4.3f, 4.2f, 7.7f, 11.9f}},
	{{false, 4.8f, 3.3f, 5.4f, 9.7f}, {false, 4.8f, 3.3f, 5.4f, 9.3f}},
	{{false, 3.8f, 3.6f, 3.f, 7.1f}, {true, 3.6f, 3.8f, 5.4f, 9.9f}},
};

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
	UMaterialInterface* Paving=nullptr;
	for (const auto& [Name, List] : Where)
	{
		UStaticMesh* const M = Mesh(*Name.ToString());
		if (!M) { UE_LOG(LogStrandTown, Error, TEXT("SM_%s is missing. Open the project in the editor once, or type Strand.BuildTown in its console."), *Name.ToString()); continue; }
		Keep.Add(M);
		auto* C = NewObject<UInstancedStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
        if(Name.ToString().StartsWith(TEXT("sett_")))
        {
            if(!Paving) Paving=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Strand/Town/M_KitSett.M_KitSett"));
            if(Paving) C->SetMaterial(0,Paving);
        }
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetAffectDynamicIndirectLighting(false);
		C->SetWorldPositionOffsetDisableDistance(17000);
        const FString Key=Name.ToString();
        if(Key.Contains(TEXT("sett")) || Key.Contains(TEXT("grit")) || Key.Contains(TEXT("weed")) ||
           Key.Contains(TEXT("tuft")) || Key.Contains(TEXT("collar"))) {
            C->SetCullDistances(6000,9500);
            C->SetCastShadow(false);
        }
		// Pots and tools are left out where they are only a few pixels wide and lie behind the haze.
		else if (const float Reach = SmallThings.GetValueOnGameThread(); Reach > 0.f)
		{
			double Size = 0; for (const FTransform& At : List) Size = FMath::Max(Size, At.GetMaximumAxisScale());
			if (const double Far = M->GetBounds().SphereRadius * Size * Reach; Far < 90000.) C->SetCullDistances(int32(FMath::Max(Far, 14000.) * .9), int32(FMath::Max(Far, 14000.)));
		}
		if (!bShadow) C->SetCastShadow(false);
		C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;      // a flag's shadow holds still
		C->AddInstances(List, false, true);
		C->RegisterComponent();
		Count += List.Num();
	}
	UE_LOG(LogStrandTown, Display, TEXT("%d pieces in %d meshes"), Count, Where.Num());
	Where.Reset();
}

void StoneTown(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates, std::vector<FHouse>& Houses)
{
	FKit Kit;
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
	for (const Town::FPiece& P : Town::Pieces())
	{
		const FTransform At(FRotator(P.Pitch, P.Yaw, 0), ToUnreal(P.X, P.Y, P.Z), P.Scale * FVector(P.Wide, 1, P.Tall));
		auto Near = [&](const TCHAR* Name, float X, float Y, float Z, float Yaw) { Set({Name, X, Y, Z, Yaw}, At); };
		if (P.Kind <= Town::Home5)
		{
			FLook Look = Looks[P.Kind][P.Look];
            if(const auto* Form=Plan::DistrictHouse(P.Kind,P.Look,Place::PlanX(P.X),Place::PlanZ(P.Z)))
            {
                if(Form->Crosswise!=Look.bAlong) Swap(Look.Half,Look.Side);
                Look.bAlong=Form->Crosswise;
                Look.Eaves=Form->Eaves;
                Look.Ridge=Form->Ridge;
            }
			const float A = FMath::DegreesToRadians(P.Yaw), S = FMath::Sin(A), C = FMath::Cos(A);
			Houses.push_back({FVec{P.X, P.Y, P.Z}, Look.Half * P.Scale, Look.Side * P.Scale, Look.bAlong ? FMath::Atan2(-S, C) : FMath::Atan2(-C, -S), Look.Eaves * P.Scale, Look.Ridge * P.Scale});
			continue;
		}
		switch (P.Kind)
		{
		case Town::Keep:
			for (const FPart& Part : Castle) Set(Part, At);
			break;
		case Town::Gate:
			for (const FPart& Part : TownGate) Set(Part, At);
			break;
		case Town::Tower: Near(P.Look ? TEXT("tower_a") : TEXT("tower_b"), 0, 0, 0, 0); break;
		case Town::Wall:
		{
			if (P.Portal >= 0)
			{
				auto& Door = Gates.Doors[P.Portal];
				Door.Whole.Add(Single(TEXT("wall_a"), At, true));
				Door.Broken.Add(Single(TEXT("breach"), At, false));
				break;
			}
			Near(P.Look ? TEXT("wall_a") : TEXT("wall_b"), 0, 0, 0, 0);
			// masons still at work on the south-eastern length
			if (P.X > 80.f && P.X < 121.f && P.Z > 825.f) Kit.Add(TEXT("works"), FTransform(At.GetRotation(), ToUnreal(P.X, P.Y + .12f, P.Z), FVector(1, 1, 1.15f)));
			// timber galleries over the stretches that face the ford, as a town makes ready for a siege. The staged siege has screens of its own
			if (!Town::IsSiege() && P.Z < 634.f && FMath::Abs(P.X) < 46.f)
				for (float X : {-3.03f, 3.03f}) Near(TEXT("hoarding"), X, 6.95f, -1.05f, 0);
			break;
		}
		case Town::GateDoors: case Town::KeepDoors:
		{
			// Two leaves hung on the sides of the passage. They swing inward, toward the piece's own -Z.
			const bool bKeep = P.Kind == Town::KeepDoors;
			const float Half = bKeep ? 2.9f : 3.14f, Along = bKeep ? 20.f : 0.f;
			if (P.Portal < 0)      // barred for good before the battle
			{
				for (int Side = 0; Side < 2; ++Side) Near(TEXT("gateleaf"), Side ? Half : -Half, 0, 0, Side ? 180.f : 0.f);
				break;
			}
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
	Kit.Build(Owner, Keep);
}

void WarCamp(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
{
	if (!Mesh(TEXT("tent_a"))) return;
	using Ground::ECamp;
	FKit Kit; FRandomStream R(77);
	// What lies about beside the tents is low enough to step over, so the rules don't know of it. It stays out of the roads and off everything else.
	auto Free = [](float X, float Z, const Ground::FCampItem* Own)
	{
		if (Ground::Lane(X, Z) < 4.f) return false;
		for (const auto& Item : Ground::Camp()) if (&Item != Own && FMath::Square(Item.X - X) + FMath::Square(Item.Z - Z) < FMath::Square(Item.Radius + 1.f)) return false;
		return true;
	};
	for (const Ground::FCampItem& C : Ground::Camp())
	{
		Kit.Stand(ANSI_TO_TCHAR(C.Mesh), C.X, C.Z, C.Yaw, C.Scale, .04f, C.Kind != ECamp::Pavilion);
	}
	// chips and trodden stones along the tracks between the tents
	for (int32 K = 0; K < 2600; ++K)
	{
		const float East = R.FRandRange(58.f, 241.f), North = R.FRandRange(507.f, 614.f), Side = Plan::Road(East, North);
		if (Side < 1.8f || (Side > 4.36f && Plan::CampWear(East, North) < .33f) || Plan::CampBlocks(East, North)) continue;
		const auto At = Ground::FromPlan(East, North);
		Kit.Stand(K % 3 ? TEXT("grit_b") : TEXT("grit_a"), At.X, At.Z, R.FRandRange(0.f, 360.f), R.FRandRange(.29f, .83f), .007f);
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
		const float East = Place::East + Side * (98.f + 17.f * K), North = 192.5f * 1.1f * FMath::Sqrt(FMath::Max(0.f, 1.f - FMath::Square(East / 264.f)));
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
			if (EarthAt(X, Z) < Place::Lift + .6f || Ground::Trodden(X, Z) > .3f || Plan::WallGap(P.X, P.Z) > -7.f) continue;
			Kit.Stand(Boulders[(K + Q) % 3], X, Z, R.FRand() * 360.f, Size, .12f * Size, true);
		}
	}
	Kit.Build(Owner, Keep);
}
}
