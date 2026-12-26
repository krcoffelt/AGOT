#include "StrandAssets.h"
#include "StrandSkinning.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/Material.h"
#include "MeshDescription.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "StaticMeshAttributes.h"
#include "StaticMeshResources.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandAssets, Log, All);

namespace
{
bool ReadFile(const FString& File, const ANSICHAR* Magic, TArray<uint8>& Out)
{
	const FString Path = FPaths::ProjectContentDir() / TEXT("StrandData") / File;
	if (FFileHelper::LoadFileToArray(Out, *Path) && Out.Num() > 16 && FMemory::Memcmp(Out.GetData(), Magic, 4) == 0) return true;
	UE_LOG(LogStrandAssets, Error, TEXT("Missing or damaged file: %s. Run tools/battle/bake_unreal.py."), *Path);
	return false;
}
template <typename T> T Take(const uint8*& At) { T V; FMemory::Memcpy(&V, At, sizeof(T)); At += sizeof(T); return V; }
}

const FStrandClip& FStrandRig::Clip(const TCHAR* Name) const
{
	for (const FStrandClip& C : Clips) if (C.Name == Name) return C;
	static const FStrandClip None; return None;
}

UStaticMesh* StrandAssets::BuildMesh(UObject* Outer, const TArray<TArray<FStrandVertex>>& Verts, const TArray<TArray<uint32>>& Indices, UMaterialInterface* Material)
{
	TArray<FMeshDescription> Descriptions; Descriptions.SetNum(Verts.Num()); TArray<const FMeshDescription*> Pointers;
	for (int32 L = 0; L < Verts.Num(); ++L)
	{
		FMeshDescription& D = Descriptions[L]; FStaticMeshAttributes A(D); A.Register();
		const int32 NumV = Verts[L].Num(), NumI = Indices[L].Num(); D.ReserveNewVertices(NumV); D.ReserveNewVertexInstances(NumV); D.ReserveNewTriangles(NumI / 3);
		TVertexAttributesRef<FVector3f> Position = A.GetVertexPositions(); TVertexInstanceAttributesRef<FVector3f> Normal = A.GetVertexInstanceNormals(), Tangent = A.GetVertexInstanceTangents();
		TVertexInstanceAttributesRef<float> Sign = A.GetVertexInstanceBinormalSigns(); TVertexInstanceAttributesRef<FVector4f> Color = A.GetVertexInstanceColors(); TVertexInstanceAttributesRef<FVector2f> UV = A.GetVertexInstanceUVs(); UV.SetNumChannels(8);
		const FPolygonGroupID Group = D.CreatePolygonGroup(); A.GetPolygonGroupMaterialSlotNames()[Group] = TEXT("Main");
		TArray<FVertexInstanceID> Corner; Corner.Reserve(NumV);
		for (const FStrandVertex& V : Verts[L])
		{
			const FVertexID Id = D.CreateVertex(); Position[Id] = FVector3f(ToUnreal(V.P.X, V.P.Y, V.P.Z)); const FVertexInstanceID I = D.CreateVertexInstance(Id); Corner.Add(I);
			const FVector3f N = FVector3f(V.N.X, V.N.Z, V.N.Y).GetSafeNormal(); FVector3f T, B; N.FindBestAxisVectors(T, B); Normal[I] = N; Tangent[I] = T; Sign[I] = 1.f;
			// Cast clothes pack linear RGB bytes into the otherwise scalar shade.
			// Decode before mesh building clamps the channels to [0,1].
			if (V.Shade <= -1.f && V.Shade >= -16777216.f)
			{
				const uint32 Packed = uint32(-V.Shade) - 1u;
				// The fast mesh builder writes sRGB bytes. Preserve the source's linear vertex multiplier.
                const FLinearColor Linear=FLinearColor::FromSRGBColor(FColor(uint8(Packed>>16),uint8(Packed>>8),uint8(Packed),255));
                Color[I]=FVector4f(Linear.R,Linear.G,Linear.B,1.f);
			}
			else Color[I] = FVector4f(V.Shade, V.Shade, V.Shade, 1.f);
			// the rest pose, joints and weights ride in the spare UV channels, still in the battle's own axes; the material does the skinning
			UV.Set(I, 0, V.UV); UV.Set(I, 1, FVector2f(V.P.X, V.P.Y)); UV.Set(I, 2, FVector2f(V.P.Z, V.N.X)); UV.Set(I, 3, FVector2f(V.N.Y, V.N.Z));
			UV.Set(I, 4, FVector2f(V.Joint.X, V.Joint.Y)); UV.Set(I, 5, FVector2f(V.Joint.Z, V.Joint.W)); UV.Set(I, 6, FVector2f(V.Weight.X, V.Weight.Y)); UV.Set(I, 7, FVector2f(V.Weight.Z, V.Weight.W));
		}
		for (int32 T = 0; T + 2 < NumI; T += 3)
		{
			const uint32 I0 = Indices[L][T], I1 = Indices[L][T + 1], I2 = Indices[L][T + 2]; if (I0 == I1 || I1 == I2 || I0 == I2) continue;
			D.CreateTriangle(Group, {Corner[I0], Corner[I1], Corner[I2]});      // turning a mesh inside out? swap the last two here
		}
		Pointers.Add(&D);
	}
	UStaticMesh* Mesh = NewObject<UStaticMesh>(Outer);
	FStaticMaterial Slot(Material, TEXT("Main"));
#if WITH_EDITORONLY_DATA
	Slot.ImportedMaterialSlotName = TEXT("Main");
#endif
	Mesh->GetStaticMaterials().Add(Slot);
	UStaticMesh::FBuildMeshDescriptionsParams Params; Params.bFastBuild = true; Params.bBuildSimpleCollision = false; Params.bCommitMeshDescription = false; Params.bMarkPackageDirty = false; Params.bAllowCpuAccess = false;
	Mesh->BuildFromMeshDescriptions(Pointers, Params);
	if (FStaticMeshRenderData* Data = Mesh->GetRenderData()) for (int32 L = 0; L < Verts.Num(); ++L) Data->ScreenSize[L].Default = L == 0 ? 1.f : 0.36f / FMath::Pow(3.f, float(L - 1));
	return Mesh;
}

void StrandAssets::Contain(UStaticMesh* Mesh, const FBox& Room)
{
	if (!Mesh) return;
	const FBox Rest = Mesh->GetBounds().GetBox();
	Mesh->SetPositiveBoundsExtension((Room.Max - Rest.Max).ComponentMax(FVector::ZeroVector));
	Mesh->SetNegativeBoundsExtension((Rest.Min - Room.Min).ComponentMax(FVector::ZeroVector));
	Mesh->CalculateExtendedBounds();
}

UStaticMesh* StrandAssets::LoadMesh(UObject* Outer, const TArray<FString>& LodFiles, UMaterialInterface* Material, FStrandNeck* Neck)
{
	TArray<TArray<FStrandVertex>> Verts; TArray<TArray<uint32>> Indices;
	for (const FString& File : LodFiles)
	{
		TArray<uint8> Raw; if (!ReadFile(File, "SMSH", Raw)) continue;
		const uint8* At = Raw.GetData() + 4; const uint32 NumV = Take<uint32>(At), NumI = Take<uint32>(At); if (int64(Raw.Num()) < 12 + int64(NumV) * 68 + int64(NumI) * 4) continue;
		TArray<FStrandVertex>& V = Verts.AddDefaulted_GetRef(); V.SetNum(NumV); static_assert(sizeof(float) == 4);
		for (FStrandVertex& X : V) { float F[17]; FMemory::Memcpy(F, At, sizeof(F)); At += sizeof(F); X.P = {F[0], F[1], F[2]}; X.N = {F[3], F[4], F[5]}; X.UV = {F[6], F[7]}; X.Joint = FVector4f(F[8], F[9], F[10], F[11]); X.Weight = FVector4f(F[12], F[13], F[14], F[15]); X.Shade = F[16]; }
		TArray<uint32>& I = Indices.AddDefaulted_GetRef(); I.SetNumUninitialized(NumI); FMemory::Memcpy(I.GetData(), At, SIZE_T(NumI) * 4);
		if (Neck && Verts.Num()==1) Neck->Collect(V,I);
	}
	return Verts.Num() ? BuildMesh(Outer, Verts, Indices, Material) : nullptr;
}

FTransform FStrandRig::SeatAt(float Row) const
{
	if (!Saddle.Num()) return FTransform::Identity;
	const int32 I = FMath::Clamp(FMath::FloorToInt(Row), 0, Saddle.Num() - 1);
	FTransform Pose;
	Pose.Blend(Saddle[I], Saddle[FMath::Min(I + 1, Saddle.Num() - 1)], FMath::Clamp(Row - I, 0.f, 1.f));
	return Pose;
}

bool StrandAssets::LoadRig(UObject* Outer, const FString& File, FStrandRig& Out)
{
	TArray<uint8> Raw; if (!ReadFile(File, "SANM", Raw)) return false;
	const uint8* At = Raw.GetData() + 4; Out.Joints = Take<uint32>(At); const int32 NumClips = Take<uint32>(At); Out.Rows = Take<uint32>(At);
	for (int32 I = 0; I < NumClips; ++I) { ANSICHAR Name[17] = {}; FMemory::Memcpy(Name, At, 16); At += 16; FStrandClip& C = Out.Clips.AddDefaulted_GetRef(); C.Name = ANSI_TO_TCHAR(Name); C.First = float(Take<uint32>(At)); C.Last = float(Take<uint32>(At)); C.Seconds = Take<float>(At); }
	const int64 Bytes = int64(Out.Joints) * 3 * Out.Rows * 16; if (Raw.GetData() + Raw.Num() - At < Bytes) return false;
	// The original saddle socket stays at joint 291 in both rider layouts.
	// Rigid attachments need their bounds at the animated socket even in first person.
	Out.Saddle.Reset();
	if ((Out.Joints == 297 || Out.Joints == 310) && File.StartsWith(TEXT("dragon_")))
	{
		for (int32 Frame = 0; Frame < Out.Rows; ++Frame)
		{
			float M[12];
			FMemory::Memcpy(M, At + (Frame * Out.Joints + 291) * sizeof(M), sizeof(M));
			const FQuat Rotation = FRotationMatrix::MakeFromXY(FVector(M[0], M[8], M[4]), FVector(M[2], M[10], M[6])).ToQuat();
			Out.Saddle.Emplace(Rotation, ToUnreal(M[3], M[7], M[11]));
		}
	}
	// Contact banks remain on the CPU. The hands and their equipment share
	// one small dynamic texture containing only the current interpolated pose.
	const bool Contact = Out.Joints==FStrandGrip::Count+FStrandGrip::Fingers && File.EndsWith(TEXT("_close.sanim"));
	if (Contact || !Out.Saddle.IsEmpty() || File.EndsWith(TEXT("_combat.sanim")))
	{
		Out.Poses.SetNumUninitialized(Bytes/sizeof(float));
		FMemory::Memcpy(Out.Poses.GetData(),At,Bytes);
	}
	const int32 Width=(Contact ? FStrandGrip::Count : Out.Joints)*3, Height=Contact ? 1 : Out.Rows;
	UTexture2D* T = UTexture2D::CreateTransient(Width, Height, PF_A32B32G32R32F); T->SRGB = false; T->Filter = TF_Bilinear; T->AddressX = T->AddressY = TA_Clamp; T->NeverStream = true; T->CompressionSettings = TC_HDR_F32;
	void* Data = T->GetPlatformData()->Mips[0].BulkData.Lock(LOCK_READ_WRITE); FMemory::Memcpy(Data, At, int64(Width)*Height*16); T->GetPlatformData()->Mips[0].BulkData.Unlock(); T->UpdateResource(); T->Rename(nullptr, Outer); Out.Bones = T; return true;
}

UMaterialInterface* StrandAssets::Material(const TCHAR* Name)
{
	// Match the generated surface library in Content/Python/init_unreal.py.
	const FString Key(Name);
	const bool bSurface = Key.StartsWith(TEXT("M_Field")) || Key == TEXT("M_FirstPersonSteel")
		|| Key == TEXT("M_SaddleScales") || Key == TEXT("M_StrandCloth") || Key == TEXT("M_StrandPortrait")
		|| Key == TEXT("M_StrandClothFade") || Key == TEXT("M_FirstPersonSteelFade");
	const FString Path = FString::Printf(TEXT("/Game/Strand/%s%s.%s"), bSurface ? TEXT("Surfaces/Materials/") : TEXT(""), Name, Name);
	if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *Path)) return M;
	UE_LOG(LogStrandAssets, Error, TEXT("%s is missing. Open the project in the editor once: Content/Python/init_unreal.py makes it."), *Path);
	return UMaterial::GetDefaultMaterial(MD_Surface);
}
UTexture2D* StrandAssets::Texture(const FString& Name) { return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Strand/Textures/%s.%s"), *Name, *Name)); }
