// Editor only. "Strand.BakeCrowd" in the console turns each soldier look in Strand Cast into the light files the distant crowd is drawn from,
// in the format written by tools/battle/bake_unreal.py. The files hold licensed shapes, so git ignores them (Content/StrandData/cast_*).
#include "StrandCast.h"
#if WITH_EDITOR
#include "Animation/AnimCurveTypes.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "Animation/AttributesRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Engine/SkeletalMesh.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/MemStack.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Rendering/SkeletalMeshModel.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandBake, Log, All);

namespace
{
void Put(TArray<uint8>& To, const void* From, int64 Bytes) { To.Append(static_cast<const uint8*>(From), Bytes); }
template <typename T> void Put(TArray<uint8>& To, const T& V) { Put(To, &V, sizeof(T)); }
bool Save(const FString& Name, const TArray<uint8>& Raw) { return FFileHelper::SaveArrayToFile(Raw, *(FPaths::ProjectContentDir() / TEXT("StrandData") / Name)); }

int32 BakeMesh(const USkeletalMesh& Mesh, int32 Lod, const FString& File)
{
	const FSkeletalMeshLODModel& Model = Mesh.GetImportedModel()->LODModels[Lod]; TArray<float> Floats; TArray<uint32> Faces; int32 Verts = 0;
	for (const FSkelMeshSection& S : Model.Sections)
	{
		if (S.bDisabled) continue;
		for (const FSoftSkinVertex& V : S.SoftVertices)
		{
			TArray<TPair<uint32, int32>, TInlineAllocator<MAX_TOTAL_INFLUENCES>> Pulls; for (int32 I = 0; I < MAX_TOTAL_INFLUENCES; ++I) if (V.InfluenceWeights[I]) Pulls.Emplace(uint32(V.InfluenceWeights[I]), int32(S.BoneMap[V.InfluenceBones[I]]));
			Pulls.Sort([](const TPair<uint32, int32>& A, const TPair<uint32, int32>& B) { return A.Key > B.Key; }); if (Pulls.Num() > 4) Pulls.SetNum(4); float Sum = 0; for (const TPair<uint32, int32>& P : Pulls) Sum += P.Key;
			float F[17] = {V.Position.X * 0.01f, V.Position.Z * 0.01f, V.Position.Y * 0.01f, V.TangentZ.X, V.TangentZ.Z, V.TangentZ.Y, V.UVs[0].X, V.UVs[0].Y}; for (int32 I = 0; I < Pulls.Num(); ++I) { F[8 + I] = float(Pulls[I].Value); F[12 + I] = Pulls[I].Key / FMath::Max(1.f, Sum); } F[16] = 1.f; Floats.Append(F, 17);
		}
		for (uint32 I = 0; I < S.NumTriangles * 3; ++I) Faces.Add(Model.IndexBuffer[S.BaseIndex + I] - S.BaseVertexIndex + Verts);
		Verts += S.SoftVertices.Num();
	}
	TArray<uint8> Raw; Put(Raw, "SMSH", 4); Put(Raw, uint32(Verts)); Put(Raw, uint32(Faces.Num())); Put(Raw, Floats.GetData(), int64(Floats.Num()) * 4); Put(Raw, Faces.GetData(), int64(Faces.Num()) * 4); return Verts && Save(File, Raw) ? Faces.Num() / 3 : 0;
}

bool BakeClips(USkeletalMesh& Mesh, const FStrandLook& Look, const FStrandMoves& M, const FString& File)
{
	const FReferenceSkeleton& Ref = Mesh.GetRefSkeleton(); const int32 Joints = Ref.GetNum(); TArray<FTransform> Rest; Rest.SetNum(Joints); for (int32 I = 0; I < Joints; ++I) { const int32 Up = Ref.GetParentIndex(I); Rest[I] = Up < 0 ? Ref.GetRefBonePose()[I] : Ref.GetRefBonePose()[I] * Rest[Up]; }
	TArray<FBoneIndexType> All; for (int32 I = 0; I < Joints; ++I) All.Add(FBoneIndexType(I)); FBoneContainer Bones; Bones.InitializeTo(All, UE::Anim::FCurveFilterSettings(), Mesh);
	const FTransform Fit(FRotator(0.f, Look.Turn, 0.f), FVector::ZeroVector, FVector(Look.Size)); const FStrandMove None; const bool bTip = !M.Deaths.Num() || M.Deaths[0].Clip.IsNull(); TArray<uint8> Head, Rows; uint32 First = 0; int32 Clips = 0;
	TArray<TPair<const TCHAR*, const FStrandMove*>> Wanted; auto Add = [&](const TCHAR* Name, const FStrandMove& Move, bool bNeeded = false) { if (bNeeded || !Move.Clip.IsNull()) Wanted.Emplace(Name, &Move); };
	auto List = [&](std::initializer_list<const TCHAR*> Names, const TArray<FStrandMove>& From) { int32 N = 0; for (const TCHAR* Name : Names) { if (N < From.Num()) Add(Name, From[N]); ++N; } };
	Add(TEXT("Idle"), M.Idle, true); Add(TEXT("Walk"), M.Walk, true); Add(TEXT("Run"), M.Run); Add(TEXT("Ready"), M.Ready); Add(TEXT("Back"), M.Back); Add(TEXT("StrafeL"), M.StrafeL); Add(TEXT("StrafeR"), M.StrafeR); Add(TEXT("Block"), M.Block); Add(TEXT("Dodge"), M.Dodge); Add(TEXT("Attack4"), M.Finish);
	if (M.Attacks.Num()) List({TEXT("Attack1"), TEXT("Attack2"), TEXT("Attack3")}, M.Attacks); else Add(TEXT("Attack1"), None, true); List({TEXT("Parry1"), TEXT("Parry2")}, M.Parries); List({TEXT("StaggerB"), TEXT("StaggerF"), TEXT("StaggerL"), TEXT("StaggerR")}, M.Hits); List({TEXT("DownB"), TEXT("DownF")}, M.Downs); List({TEXT("RiseB"), TEXT("RiseF")}, M.Rises);
	if (bTip) Add(TEXT("DeathB"), None, true); else List({TEXT("DeathB"), TEXT("DeathF"), TEXT("DeathL"), TEXT("DeathR")}, M.Deaths);
	for (const TPair<const TCHAR*, const FStrandMove*>& W : Wanted)
	{
		const FStrandMove* Move = W.Value->Clip.IsNull() ? &M.Idle : W.Value; UAnimSequence* Clip = Move->Clip.LoadSynchronous(); if (!Clip) { UE_LOG(LogStrandBake, Error, TEXT("%s: %s did not load"), *Look.Name.ToString(), W.Key); return false; }
		const float Long = Clip->GetPlayLength(), Seconds = FMath::Max(0.05f, FMath::Abs(Move->To - Move->From) * Long); const int32 Count = FMath::Max(2, FMath::RoundToInt(Seconds * 30.f) + 1);
		for (int32 R = 0; R < Count; ++R)
		{
			// the crowd's blows land half way through its clip (archers loose at 0.6), so the part before contact is stretched to fit
			float T = float(R) / (Count - 1); const FTransform Fall(FRotator(0.f, 0.f, bTip && FCString::Strcmp(W.Key, TEXT("DeathB")) == 0 ? 88.f * T * T : 0.f)); if (FCString::Strncmp(W.Key, TEXT("Attack"), 6) == 0 || FCString::Strncmp(W.Key, TEXT("Parry"), 5) == 0) { const float Mid = Look.Roles.ContainsByPredicate([](FName N) { return N.ToString().EndsWith(TEXT("_archer")); }) ? 0.6f : 0.5f; T = T < Mid ? FMath::Lerp(Move->From, Move->Contact, T / Mid) : FMath::Lerp(Move->Contact, Move->To, (T - Mid) / (1.f - Mid)); } else T = FMath::Lerp(Move->From, Move->To, T);
			FMemMark Mark(FMemStack::Get()); FCompactPose Pose; Pose.SetBoneContainer(&Bones); Pose.ResetToRefPose(); FBlendedCurve Curve; Curve.InitFrom(Bones); UE::Anim::FStackAttributeContainer Extra; FAnimationPoseData Data(Pose, Curve, Extra); Clip->GetAnimationPose(Data, FAnimExtractContext(double(T * Long)));
			TArray<FTransform, TInlineAllocator<128>> World; World.SetNum(Joints);
			for (int32 I = 0; I < Joints; ++I)
			{
				FTransform Local = Pose[FCompactPoseBoneIndex(I)]; const int32 Up = Ref.GetParentIndex(I); if (Up < 0) { FVector P = Local.GetTranslation(); P.X = Rest[I].GetTranslation().X; P.Y = Rest[I].GetTranslation().Y; Local.SetTranslation(P); } World[I] = Up < 0 ? Local : Local * World[Up];
				// skinning in the battle's axes (y up, metres): columns are the images of its x, y and z, rows are read as x, z, y
				const FTransform S = Rest[I].Inverse() * World[I] * Fit * Fall; const FVector O = S.TransformPosition(FVector::ZeroVector), X = S.TransformPosition(FVector(1, 0, 0)) - O, Y = S.TransformPosition(FVector(0, 0, 1)) - O, Z = S.TransformPosition(FVector(0, 1, 0)) - O;
				const float Out[12] = {float(X.X), float(Y.X), float(Z.X), float(O.X * 0.01), float(X.Z), float(Y.Z), float(Z.Z), float(O.Z * 0.01), float(X.Y), float(Y.Y), float(Z.Y), float(O.Y * 0.01)}; Put(Rows, Out, sizeof(Out));
			}
		}
		ANSICHAR Name[16] = {}; FCStringAnsi::Strncpy(Name, TCHAR_TO_ANSI(W.Key), 16); Put(Head, Name, 16); Put(Head, First); Put(Head, First + uint32(Count) - 1u); Put(Head, Seconds); First += uint32(Count); ++Clips;
	}
	TArray<uint8> Raw; Put(Raw, "SANM", 4); Put(Raw, uint32(Joints)); Put(Raw, uint32(Clips)); Put(Raw, First); Raw.Append(Head); Raw.Append(Rows); return Save(File, Raw);
}

void BakeCrowd()
{
	const UStrandCast& Settings = *GetDefault<UStrandCast>(); int32 Done = 0;
	for (const FStrandLook& L : Settings.Looks)
	{
		if (!L.Roles.ContainsByPredicate([](FName N) { const FString S = N.ToString(); return S.StartsWith(TEXT("wardens_")) || S.StartsWith(TEXT("levy_")); })) continue;
		const FString Name = L.Name.ToString(); USkeletalMesh* Mesh = L.Crowd.IsNull() ? L.Body.LoadSynchronous() : L.Crowd.LoadSynchronous(); const FStrandMoves* M = Settings.MovesOf(L);
		if (!Mesh || !M || !Mesh->GetImportedModel()) { UE_LOG(LogStrandBake, Error, TEXT("%s: needs a Crowd or Body mesh and a set of moves"), *Name); continue; }
		const int32 Lods = Mesh->GetImportedModel()->LODModels.Num(); bool bGood = Lods > 0 && BakeClips(*Mesh, L, *M, StrandCrowdFiles::Stem(L) + TEXT(".sanim"));
		for (int32 I = 0; I < 4 && bGood; ++I)
		{
			const int32 Tris = BakeMesh(*Mesh, FMath::Clamp(L.CrowdLod + I, 0, Lods - 1), FString::Printf(TEXT("%s_lod%d.smesh"), *StrandCrowdFiles::Stem(L), I)); bGood = Tris > 0; UE_LOG(LogStrandBake, Log, TEXT("%s, crowd level %d: %d triangles"), *Name, I, Tris);
			const int32 Most[4] = {15000, 6000, 2000, 600}; if (Tris > Most[I]) UE_LOG(LogStrandBake, Warning, TEXT("%s, crowd level %d has %d triangles; more than %d will cost frames. Give the mesh lighter detail levels."), *Name, I, Tris, Most[I]);
		}
		Done += bGood;
	}
	UE_LOG(LogStrandBake, Log, TEXT("Baked %d looks for the crowd. Press Play again to see them."), Done);
}
FAutoConsoleCommand BakeCommand(TEXT("Strand.BakeCrowd"), TEXT("Builds the distant crowd from the characters in Project Settings > Game > Strand Cast"), FConsoleCommandDelegate::CreateStatic(&BakeCrowd));
}
#endif
