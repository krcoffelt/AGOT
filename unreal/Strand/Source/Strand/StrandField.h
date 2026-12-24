#pragma once
#include "CoreMinimal.h"
#include "Core/StrandTownFire.h"

namespace StrandField
{
	void Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
	// the houses of the town as Open placed them, for the fires
	const std::vector<Strand::FHouse>& Homes();
}
