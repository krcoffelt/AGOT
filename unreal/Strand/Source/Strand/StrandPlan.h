#pragma once
#include "CoreMinimal.h"
class UCameraComponent;
namespace StrandField
{
    void BuildPlan(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
    void SurveyPlan(AActor* Owner, UCameraComponent* Cam, float Dt, int32& Frame, bool& Walking);
}
