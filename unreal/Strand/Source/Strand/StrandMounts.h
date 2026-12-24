// The skeleton of one dragon as it is this frame, in the form the material reads: a bone texture one row high, and the same numbers for the saddle and reins.
#pragma once
#include "CoreMinimal.h"
#include "StrandAssets.h"
#include "Core/StrandClaws.h"

struct FStrandLiveRig
{
	FStrandRig Rig;
	void Open(UObject* Outer, int32 Joints);
	void Set(const std::vector<float>& Row);      // twelve floats a joint
private:
	FUpdateTextureRegion2D Region;
};
