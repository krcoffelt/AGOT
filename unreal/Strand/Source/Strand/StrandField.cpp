#include "StrandField.h"
#include "StrandPlan.h"
#include "StrandTownKit.h"
#include "Core/StrandSim.h"
#include "GameFramework/Actor.h"

namespace StrandField
{
using namespace Strand;

namespace { std::vector<FHouse> Houses; }      // what Homes gives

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

void Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, FGates& Gates, UMaterialInterface* Soil)
{
	BuildPlan(Owner, Keep, Soil);
	StoneTown(Owner, Keep, Gates, Houses);
}
}
