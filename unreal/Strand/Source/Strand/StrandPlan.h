#pragma once
#include "CoreMinimal.h"
class UCameraComponent;
class UMaterialInterface;
namespace StrandField
{
    struct FLookout { const TCHAR* Title; float X,Z,Y,TX,TZ,TY,Fov; };      // in the survey's own metres
    const FLookout* Lookout(int32 Index);
    void BuildPlan(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, UMaterialInterface* Ground);
    void SurveyPlan(AActor* Owner, UCameraComponent* Cam, float Dt, int32& Frame, bool& Walking);
}
