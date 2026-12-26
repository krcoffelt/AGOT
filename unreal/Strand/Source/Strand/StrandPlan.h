#pragma once
#include "CoreMinimal.h"
class UCameraComponent;
class UMaterialInterface;
namespace StrandField
{
    void BuildPlan(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, UMaterialInterface* Ground);
    void SurveyPlan(AActor* Owner, UCameraComponent* Cam, float Dt, int32& Frame, bool& Walking);
}
