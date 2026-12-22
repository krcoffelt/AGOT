// Editor only. "Strand.BuildBody <mesh asset>" gives an imported soldier what the importer cannot: how a limp body bends, and when each detail level is used.
// Content/Python/strand_people.py runs it. The sizes follow Art/People/ragdoll.json.
#include "CoreMinimal.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/IConsoleManager.h"
#include "Misc/PackageName.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "ReferenceSkeleton.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandPeople, Log, All);

namespace
{
// Toward: the bone a capsule points at (none: across the hips, or straight up for the head). Swing A bends about the body's left-right axis, B sideways.
// Hinge: 0 none, 1 bends forward as an elbow, -1 backward as a knee.
struct FLimb { const TCHAR *Bone, *Parent, *Toward; float Radius, Length, Mass, SwingA, SwingB, Twist; int32 Hinge; };
const FLimb Trunk[] = {{TEXT("pelvis"), nullptr, nullptr, 14, 12, 14, 0, 0, 0, 0}, {TEXT("spine_03"), TEXT("pelvis"), TEXT("spine_05"), 15, 16, 18, 25, 20, 20, 0}, {TEXT("spine_05"), TEXT("spine_03"), TEXT("neck_01"), 16, 16, 18, 15, 12, 15, 0}, {TEXT("head"), TEXT("spine_05"), nullptr, 11, 8, 6, 40, 30, 45, 0}};
const FLimb Side[] = {{TEXT("upperarm"), TEXT("spine_05"), TEXT("lowerarm"), 6, 24, 3, 90, 70, 45, 0}, {TEXT("lowerarm"), TEXT("upperarm"), TEXT("hand"), 5, 22, 2, 0, 0, 0, 1}, {TEXT("hand"), TEXT("lowerarm"), TEXT("weapon"), 5, 5, 1, 45, 25, 10, 0}, {TEXT("thigh"), TEXT("pelvis"), TEXT("calf"), 9, 34, 10, 70, 35, 25, 0}, {TEXT("calf"), TEXT("thigh"), TEXT("foot"), 7, 34, 5, 0, 0, 0, -1}, {TEXT("foot"), TEXT("calf"), TEXT("ball"), 5, 12, 2, 30, 15, 10, 0}};

bool Keep(UObject* Asset)
{
	UPackage* Package = Asset->GetOutermost(); Package->MarkPackageDirty(); FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
	return UPackage::SavePackage(Package, Asset, *FPackageName::LongPackageNameToFilename(Package->GetName(), FPackageName::GetAssetPackageExtension()), Args);
}

void BuildBody(const TArray<FString>& Args)
{
	USkeletalMesh* Mesh = Args.Num() ? LoadObject<USkeletalMesh>(nullptr, *Args[0]) : nullptr; if (!Mesh) { UE_LOG(LogStrandPeople, Error, TEXT("Strand.BuildBody needs the path of a skeletal mesh")); return; }
	const FReferenceSkeleton& Ref = Mesh->GetRefSkeleton(); TArray<FTransform> Rest; Rest.SetNum(Ref.GetNum()); for (int32 I = 0; I < Rest.Num(); ++I) { const int32 Up = Ref.GetParentIndex(I); Rest[I] = Up < 0 ? Ref.GetRefBonePose()[I] : Ref.GetRefBonePose()[I] * Rest[Up]; }
	const FString Name = Mesh->GetName() + TEXT("_Limp"), Path = FPackageName::GetLongPackagePath(Mesh->GetOutermost()->GetName()) / Name; UPackage* Package = CreatePackage(*Path); Package->FullyLoad();
	UPhysicsAsset* Body = FindObject<UPhysicsAsset>(Package, *Name); const bool bNew = !Body; if (bNew) Body = NewObject<UPhysicsAsset>(Package, *Name, RF_Public | RF_Standalone | RF_Transactional); Body->SkeletalBodySetups.Empty(); Body->ConstraintSetup.Empty(); Body->CollisionDisableTable.Empty();

	auto Add = [&](const FLimb& L, const FString& Suffix)
	{
		const FName Bone(*(FString(L.Bone) + Suffix)), Parent = L.Parent ? FName(*(FString(L.Parent) + Suffix)) : NAME_None, Trunked = L.Parent ? FName(L.Parent) : NAME_None; const int32 At = Ref.FindBoneIndex(Bone); if (At == INDEX_NONE) { UE_LOG(LogStrandPeople, Error, TEXT("%s has no bone %s"), *Mesh->GetName(), *Bone.ToString()); return; }
		const FVector Here = Rest[At].GetTranslation(), Across(1, 0, 0); FString Toward = L.Toward ? FString(L.Toward) + Suffix : FString(); if (Toward == TEXT("weapon_l")) Toward = TEXT("shield_l");
		const int32 End = L.Toward ? Ref.FindBoneIndex(FName(*Toward)) : INDEX_NONE; FVector Way = L.Parent ? FVector(0, 0, L.Length + L.Radius) : FVector::ZeroVector; if (End != INDEX_NONE) Way = Rest[End].GetTranslation() - Here; const FVector Along = Way.IsNearlyZero() ? Across : Way.GetSafeNormal();
		USkeletalBodySetup* S = NewObject<USkeletalBodySetup>(Body, NAME_None, RF_Transactional); S->BoneName = Bone; S->PhysicsType = PhysType_Default; S->CollisionTraceFlag = CTF_UseSimpleAsComplex; S->DefaultInstance.SetMassOverride(L.Mass, true); S->DefaultInstance.LinearDamping = 0.05f; S->DefaultInstance.AngularDamping = 0.6f;
		FKSphylElem Shape(L.Radius, L.Length); const FQuat Local = Rest[At].GetRotation().Inverse(); Shape.Center = Local.RotateVector(Way * 0.5); Shape.Rotation = (Local * FQuat::FindBetweenNormals(FVector::UpVector, Along)).Rotator(); S->AggGeom.SphylElems.Add(Shape); S->CreatePhysicsMeshes(); const int32 Mine = Body->SkeletalBodySetups.Add(S);
		if (!L.Parent) { Body->UpdateBodySetupIndexMap(); return; }
		const int32 Above = Ref.FindBoneIndex(Parent) != INDEX_NONE ? Ref.FindBoneIndex(Parent) : Ref.FindBoneIndex(Trunked); const FName AboveName = Ref.GetBoneName(Above);
		// a joint's x is the limb, its z the left-right axis. A hinge's middle is half way through its bend, so the parent's side is turned by that much.
		const FVector Forward(0, 1, 0); FVector Z = L.Hinge ? FVector::CrossProduct(Along, Forward * L.Hinge) : Across - Along * FVector::DotProduct(Across, Along); Z = Z.GetSafeNormal(); constexpr float Open = 12.f, Closed = 128.f, Half = (Open + Closed) * 0.5f;      // degrees either side of the bend at rest
		const FTransform Limb(FMatrix(Along, FVector::CrossProduct(Z, Along), Z, FVector::ZeroVector).ToQuat(), Here); FTransform Socket = Limb; if (L.Hinge) Socket.SetRotation(FQuat(Z, FMath::DegreesToRadians(Half - Open)) * Limb.GetRotation());
		UPhysicsConstraintTemplate* J = NewObject<UPhysicsConstraintTemplate>(Body, NAME_None, RF_Transactional); FConstraintInstance& C = J->DefaultInstance; C.JointName = Bone; C.ConstraintBone1 = Bone; C.ConstraintBone2 = AboveName; C.SetRefFrame(EConstraintFrame::Frame1, Limb.GetRelativeTransform(Rest[At])); C.SetRefFrame(EConstraintFrame::Frame2, Socket.GetRelativeTransform(Rest[Above]));
		C.SetLinearXLimit(LCM_Locked, 0.f); C.SetLinearYLimit(LCM_Locked, 0.f); C.SetLinearZLimit(LCM_Locked, 0.f); if (L.Hinge) { C.SetAngularSwing1Limit(ACM_Limited, Half); C.SetAngularSwing2Limit(ACM_Locked, 0.f); C.SetAngularTwistLimit(ACM_Locked, 0.f); } else { C.SetAngularSwing1Limit(ACM_Limited, L.SwingA); C.SetAngularSwing2Limit(ACM_Limited, L.SwingB); C.SetAngularTwistLimit(ACM_Limited, L.Twist); }
		C.SetDisableCollision(true); J->SetDefaultProfile(C); Body->ConstraintSetup.Add(J); Body->UpdateBodySetupIndexMap(); Body->DisableCollision(Mine, Body->FindBodyIndex(AboveName));
	};
	for (const FLimb& L : Trunk) Add(L, FString()); for (const TCHAR* S : {TEXT("_l"), TEXT("_r")}) for (const FLimb& L : Side) Add(L, S);
	Body->UpdateBodySetupIndexMap(); auto Apart = [Body](const TCHAR* A, const TCHAR* B) { const int32 I = Body->FindBodyIndex(A), J = Body->FindBodyIndex(B); if (I != INDEX_NONE && J != INDEX_NONE) Body->DisableCollision(I, J); };      // neighbours that overlap at rest
	Apart(TEXT("pelvis"), TEXT("spine_05")); Apart(TEXT("thigh_l"), TEXT("thigh_r")); for (const TCHAR* S : {TEXT("_l"), TEXT("_r")}) { Apart(*(FString(TEXT("upperarm")) + S), TEXT("spine_03")); Apart(*(FString(TEXT("upperarm")) + S), TEXT("head")); Apart(*(FString(TEXT("thigh")) + S), TEXT("spine_03")); }
	Body->SetPreviewMesh(Mesh); Body->UpdateBoundsBodiesArray(); if (bNew) FAssetRegistryModule::AssetCreated(Body);

	const float Screens[] = {1.f, 0.42f, 0.16f, 0.07f, 0.035f, 0.018f, 0.009f}; for (int32 I = 0; I < Mesh->GetLODNum() && I < int32(UE_ARRAY_COUNT(Screens)); ++I) { FSkeletalMeshLODInfo* Info = Mesh->GetLODInfo(I); Info->ScreenSize = FPerPlatformFloat(Screens[I]); Info->LODHysteresis = 0.015f; }
	Mesh->SetPhysicsAsset(Body); const bool bSaved = Keep(Body) && Keep(Mesh); const FBox Box = Mesh->GetBounds().GetBox();
	if (bSaved) { UE_LOG(LogStrandPeople, Log, TEXT("%s: %d bodies, %d joints, %d detail levels, stands %.0f cm tall, from %.0f to %.0f along y"), *Mesh->GetName(), Body->SkeletalBodySetups.Num(), Body->ConstraintSetup.Num(), Mesh->GetLODNum(), Box.Max.Z, Box.Min.Y, Box.Max.Y); } else { UE_LOG(LogStrandPeople, Error, TEXT("%s could not be saved"), *Mesh->GetName()); }
}
FAutoConsoleCommand BuildBodyCommand(TEXT("Strand.BuildBody"), TEXT("Gives a soldier its ragdoll and its detail distances: Strand.BuildBody /Game/Strand/People/SK_Name.SK_Name"), FConsoleCommandWithArgsDelegate::CreateStatic(&BuildBody));
}
#endif
