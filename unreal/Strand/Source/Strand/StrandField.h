#pragma once
#include "CoreMinimal.h"
#include "Core/StrandTownFire.h"

class UMaterialInterface;
namespace Strand { class FBattle; }

namespace StrandField
{
	// The gates and weak walls. The rules decide whether each one stands (Core/StrandTown.h); this only shows it.
	struct FGates
	{
		struct FDoor
		{
			TArray<TWeakObjectPtr<USceneComponent>> Whole, Broken;
			TWeakObjectPtr<USceneComponent> Leaf[2];
			FRotator Shut[2];
			float Swing = 1.f;      // 1 stands open, 0 is shut
		};
		TArray<FDoor> Doors;
		void Show(const Strand::FBattle& Battle, float Dt);
	};
	void Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates, UMaterialInterface* Soil);
	// the houses of the town as Open placed them, for the fires
	const std::vector<Strand::FHouse>& Homes();
}
