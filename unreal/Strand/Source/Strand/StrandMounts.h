// The skeleton of one dragon as it is this frame, in the form the material reads: a bone texture, and the same numbers for the saddle and reins.
// The texture's second row is the skeleton of the frame before, for the motion vectors; see SKIN_TRAIL in init_unreal.py.
#pragma once
#include "CoreMinimal.h"
#include "StrandAssets.h"
#include "Core/StrandClaws.h"

struct FStrandLiveRig
{
	FStrandRig Rig;
	void Open(UObject* Outer, int32 Joints);
	FTransform Collar;      // the harness on the neck, from the saddle's space as Rig.Saddle is
	void Set(const Strand::FBeastBody& Body);
private:
	FUpdateTextureRegion2D Region; bool bKnown = false;
};
