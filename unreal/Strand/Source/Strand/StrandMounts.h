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
	bool Fill(const float* Row, int32 Count);      // this frame's matrices, twelve floats a joint; false if they are not as many as the rig has
private:
	FUpdateTextureRegion2D Region; bool bKnown = false;
};
// Which of a dragon's rider joints carries each joint of a person made standing up, and how that person comes to sit.
// Content/StrandData/rider_seat.txt, written by tools/battle/rider_seat.py.
struct FStrandSeat
{
	struct FJoint { int32 A = 0, B = 0; float Share = 0.f; float M[12] = {}; };
	TArray<FJoint> Joints;
	static constexpr int32 First = 291, Riders = 19;      // the dragon's Saddle, and how many joints it and the rider have
	bool Load(const FString& File);
	void Pose(const float* Dragon, TArray<float>& Out) const;      // Dragon: all the matrices of the dragon under him
};
