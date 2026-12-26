// Sets out the Nanite pieces that Strand.BuildTown makes: the walls, the castle, the houses and what stands about them.
#pragma once
#include "CoreMinimal.h"
#include "StrandField.h"
#include <vector>

class UStaticMesh;

namespace StrandField
{
// Collects places by mesh, then draws each mesh once for all of them.
class FKit
{
public:
	void Add(const TCHAR* Name, const FTransform& At);
	void Stand(const TCHAR* Name, float X, float Z, float Yaw, float Scale = 1.f, float Sink = 0.f, bool bLean = false);      // on the ground, in the battle's metres
	void Build(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, bool bShadow = true);
private:
	TMap<FName, TArray<FTransform>> Where;
};
// One of those meshes, or null when it has not been made yet.
UStaticMesh* TownPiece(const TCHAR* Name);
// The old bridge, stone by stone. False when its pieces have not been made yet.
bool StoneBridge(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
// Tents, wagons and fires behind the attackers, stakes under the walls and hedges round the fields beyond.
void PlanKeep(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
void WarCamp(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
// False when the pieces have not been made yet; the simpler town in StrandField.cpp stands in for them.
bool StoneTown(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates, std::vector<Strand::FHouse>& Houses);
}
