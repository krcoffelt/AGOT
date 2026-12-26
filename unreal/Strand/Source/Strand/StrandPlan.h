#pragma once
#include "CoreMinimal.h"
class UCameraComponent;
namespace StrandField
{
    struct FLookout { const TCHAR* Title; float X,Z,Y,TX,TZ,TY,Fov; };
    const FLookout* Lookout(int32 Index);
    void BuildPlan(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep);
    void SurveyPlan(AActor* Owner, UCameraComponent* Cam, float Dt, int32& Frame, bool& Walking);
}
