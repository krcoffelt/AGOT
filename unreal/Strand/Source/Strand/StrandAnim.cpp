#include "StrandAnim.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"

FAnimInstanceProxy* UStrandAnim::CreateAnimInstanceProxy() { return new FStrandAnimProxy(this); }

void FStrandAnimProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
	const UStrandAnim* A = CastChecked<UStrandAnim>(Instance); Now.Reset(); Now.Append(A->Layers); Waist = A->Waist; Chest = A->Chest; Head = A->Head; Lean = A->Lean; Look = A->Look;
}

bool FStrandAnimProxy::Evaluate(FPoseContext& Output)
{
	Output.ResetToRefPose(); const FBoneContainer& Bones = Output.Pose.GetBoneContainer(); const int32 Count = Output.Pose.GetNumBones(); if (!Count) return true;

	// which bones are at or above the waist; parents always come before their children
	TArray<bool, TInlineAllocator<256>> Upper; Upper.SetNumZeroed(Count); const int32 WaistMesh = Bones.GetPoseBoneIndexForBoneName(Waist);
	const FCompactPoseBoneIndex WaistBone = WaistMesh == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(WaistMesh));
	for (const FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex()) { const FCompactPoseBoneIndex Up = Bones.GetParentBoneIndex(I); Upper[I.GetInt()] = I == WaistBone || (Up.GetInt() != INDEX_NONE && Upper[Up.GetInt()]); }
	const bool bSplit = WaistBone.GetInt() != INDEX_NONE;

	bool bFirst = true;
	for (const FStrandLayer& L : Now)
	{
		if (!L.Clip || L.Weight < 0.01f) continue;
		FPoseContext Over(Output); Over.ResetToRefPose(); FAnimationPoseData Data(Over); L.Clip->GetAnimationPose(Data, FAnimExtractContext(double(L.Seconds)));
		// the battle decides where people stand, so a clip may not walk its own root away
		const FCompactPoseBoneIndex Root(0); FVector Where = Over.Pose[Root].GetTranslation(); const FVector Rest = Over.Pose.GetRefPose(Root).GetTranslation(); Where.X = Rest.X; Where.Y = Rest.Y; Over.Pose[Root].SetTranslation(Where);
		if (bFirst) { Output.Pose.CopyBonesFrom(Over.Pose); bFirst = false; continue; }
		for (const FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex()) { const float W = L.Weight * (bSplit && !Upper[I.GetInt()] ? L.Legs : 1.f); if (W > 0.99f) Output.Pose[I] = Over.Pose[I]; else if (W > 0.01f) Output.Pose[I].BlendWith(Over.Pose[I], W); }
	}
	// bends on top of the clips: half the lean at the waist and half at the chest, and the head turns to watch the opponent
	auto Bend = [&](FName Name, const FQuat& Turn)
	{
		const int32 Mesh = Bones.GetPoseBoneIndexForBoneName(Name); if (Mesh == INDEX_NONE) return; const FCompactPoseBoneIndex Bone = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh)); if (Bone.GetInt() == INDEX_NONE) return;
		FQuat Above = FQuat::Identity; for (FCompactPoseBoneIndex Up = Bones.GetParentBoneIndex(Bone); Up.GetInt() != INDEX_NONE; Up = Bones.GetParentBoneIndex(Up)) Above = Output.Pose[Up].GetRotation() * Above;
		Output.Pose[Bone].SetRotation(Above.Inverse() * Turn * Above * Output.Pose[Bone].GetRotation());
	};
	if (Lean.SizeSquared() > 1e-5) { const FQuat Half = FQuat::FindBetweenNormals(FVector::UpVector, (FVector::UpVector + Lean * 0.5).GetSafeNormal()); Bend(Waist, Half); Bend(Chest, Half); }
	if (FMath::Abs(Look) > 0.01f) Bend(Head, FQuat(FVector::UpVector, Look));
	Output.Pose.NormalizeRotations(); return true;
}
