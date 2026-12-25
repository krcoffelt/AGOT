// Editor only. "Strand.BuildTown" turns the .sprop files that tools/battlefield/siege_town.py writes into Nanite meshes under
// /Game/Strand/Town. Content/Python/strand_town.py runs it when a file has changed. Name pieces to make only those.
#include "CoreMinimal.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "HAL/FileManager.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "StaticMeshAttributes.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandPieces, Log, All);

namespace
{
const TCHAR* const SlotNames[] = {TEXT("Stone"), TEXT("Wood"), TEXT("Iron"), TEXT("Cloth"), TEXT("Grass"), TEXT("Plaster"), TEXT("Thatch"), TEXT("Glow"), TEXT("Leaf")};
struct FPieceMesh
{
	TArray<FVector3f> P, N;                      // Unreal's axes and centimetres
	TArray<FVector2f> UV;
	TArray<FVector4f> Tone;
	TArray<uint32> Faces;
	TArray<TPair<int32, int32>> Slots;           // which surface, and how many triangles of it
};
// the mesh builder gamma-encodes colours and shaders read them raw, so undo that beforehand
float Plain(float C) { return C <= 0.04045f ? C / 12.92f : FMath::Pow((C + 0.055f) / 1.055f, 2.4f); }

// Header: SPRP, vertices, triangles, slots, plain size, packed size, bounds. Each column is stored as differences and packed with zlib.
bool Load(const FString& File, FPieceMesh& R)
{
	TArray<uint8> In;
	if (!FFileHelper::LoadFileToArray(In, *File) || In.Num() < 48 || FMemory::Memcmp(In.GetData(), "SPRP", 4)) return false;
	uint32 H[5]; float B[6];
	FMemory::Memcpy(H, In.GetData() + 4, 20); FMemory::Memcpy(B, In.GetData() + 24, 24);
	const int32 V = H[0], F = H[1], S = H[2];
	if (int64(H[3]) != int64(V) * 20 + int64(F) * 12 + S * 8 || int64(H[4]) + 48 > In.Num()) return false;
	TArray<uint8> Out; Out.SetNumUninitialized(H[3]);
	if (!FCompression::UncompressMemory(NAME_Zlib, Out.GetData(), H[3], In.GetData() + 48, H[4])) return false;
	const uint8* At = Out.GetData();
	auto Short = [&](int64 I) { uint16 X; FMemory::Memcpy(&X, At + I * 2, 2); return X; };
	auto Whole = [&](int64 I) { int32 X; FMemory::Memcpy(&X, At + I * 4, 4); return X; };
	R.P.SetNum(V); R.N.SetNum(V); R.UV.SetNum(V); R.Tone.SetNum(V); R.Faces.SetNum(F * 3);
	const int32 To[3] = {0, 2, 1};      // x, y up, z to Unreal's x, z, y up
	for (int32 K = 0; K < 3; ++K)
	{
		uint16 Sum = 0;
		for (int32 I = 0; I < V; ++I) { Sum = uint16(Sum + Short(int64(K) * V + I)); R.P[I][To[K]] = (B[K] + Sum / 65535.f * (B[K + 3] - B[K])) * 100.f; }
	}
	At += int64(V) * 6;
	for (int32 K = 0; K < 3; ++K) for (int32 I = 0; I < V; ++I) R.N[I][To[K]] = float(int8(At[int64(K) * V + I]));
	for (FVector3f& N : R.N) N = N.GetSafeNormal(UE_SMALL_NUMBER, FVector3f(0, 0, 1));
	At += int64(V) * 3;
	for (int32 K = 0; K < 2; ++K) { int32 Sum = 0; for (int32 I = 0; I < V; ++I) { Sum += Whole(int64(K) * V + I); R.UV[I][K] = Sum / 2048.f; } }
	At += int64(V) * 8;
	for (int32 I = 0; I < V; ++I) R.Tone[I] = FVector4f(Plain(At[I] / 255.f), Plain(At[int64(V) + I] / 255.f), Plain(At[int64(V) * 2 + I] / 255.f), 1.f);
	At += int64(V) * 3;
	for (int32 K = 0; K < 3; ++K)
	{
		int32 Sum = 0;
		for (int32 I = 0; I < F; ++I) { Sum += Whole(int64(K) * F + I); if (Sum < 0 || Sum >= V) return false; R.Faces[I * 3 + K] = uint32(Sum); }
	}
	At += int64(F) * 12;
	int64 Counted = 0;
	for (int32 I = 0; I < S; ++I)
	{
		const int32 Slot = Whole(I * 2), Count = Whole(I * 2 + 1);
		if (Slot < 0 || Slot >= int32(UE_ARRAY_COUNT(SlotNames)) || Count < 0) return false;
		R.Slots.Emplace(Slot, Count); Counted += Count;
	}
	return Counted == F;
}

bool Save(const FString& Name, const FPieceMesh& R)
{
	const FString Asset = TEXT("SM_") + Name, Path = TEXT("/Game/Strand/Town/") + Asset;
	UPackage* Package = CreatePackage(*Path); Package->FullyLoad();
	UStaticMesh* Mesh = FindObject<UStaticMesh>(Package, *Asset); const bool bNew = !Mesh;
	if (bNew) Mesh = NewObject<UStaticMesh>(Package, *Asset, RF_Public | RF_Standalone);
	Mesh->SetNumSourceModels(1); Mesh->GetStaticMaterials().Reset();
	for (const TPair<int32, int32>& S : R.Slots)
	{
		// only flags fly in the wind; tents, sacks and wall hangings keep still
		const bool bFlies = Name.StartsWith(TEXT("flag")) && FCString::Strcmp(SlotNames[S.Key], TEXT("Cloth")) == 0;
		const FString Surface = FString::Printf(TEXT("M_Kit%s"), bFlies ? TEXT("Flag") : SlotNames[S.Key]);
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Strand/Town/%s.%s"), *Surface, *Surface));
		if (!M) { UE_LOG(LogStrandPieces, Error, TEXT("%s needs %s, which is missing"), *Asset, *Surface); return false; }
		Mesh->GetStaticMaterials().Add(FStaticMaterial(M, SlotNames[S.Key], SlotNames[S.Key]));
	}
	FMeshBuildSettings& B = Mesh->GetSourceModel(0).BuildSettings;
	B.bRecomputeNormals = false; B.bRecomputeTangents = true; B.bRemoveDegenerates = false; B.bGenerateLightmapUVs = false; B.bUseFullPrecisionUVs = true; B.DistanceFieldResolutionScale = 1.f;
	FMeshDescription& D = *Mesh->CreateMeshDescription(0); D.Empty();
	FStaticMeshAttributes A(D); A.Register();
	const int32 NumV = R.P.Num(); D.ReserveNewVertices(NumV); D.ReserveNewVertexInstances(NumV); D.ReserveNewTriangles(R.Faces.Num() / 3);
	TVertexAttributesRef<FVector3f> Position = A.GetVertexPositions();
	TVertexInstanceAttributesRef<FVector3f> Normal = A.GetVertexInstanceNormals(), Tangent = A.GetVertexInstanceTangents();
	TVertexInstanceAttributesRef<float> Sign = A.GetVertexInstanceBinormalSigns();
	TVertexInstanceAttributesRef<FVector4f> Colour = A.GetVertexInstanceColors();
	TVertexInstanceAttributesRef<FVector2f> UV = A.GetVertexInstanceUVs(); UV.SetNumChannels(1);
	TArray<FVertexInstanceID> Corner; Corner.Reserve(NumV);
	for (int32 I = 0; I < NumV; ++I)
	{
		const FVertexID V = D.CreateVertex(); Position[V] = R.P[I];
		const FVertexInstanceID W = D.CreateVertexInstance(V); Corner.Add(W);
		FVector3f T, U; R.N[I].FindBestAxisVectors(T, U);
		Normal[W] = R.N[I]; Tangent[W] = T; Sign[W] = 1.f; Colour[W] = R.Tone[I]; UV.Set(W, 0, R.UV[I]);
	}
	int32 T = 0;
	for (const TPair<int32, int32>& S : R.Slots)
	{
		const FPolygonGroupID Group = D.CreatePolygonGroup(); A.GetPolygonGroupMaterialSlotNames()[Group] = SlotNames[S.Key];
		for (int32 K = 0; K < S.Value; ++K, ++T)
		{
			const uint32 I0 = R.Faces[T * 3], I1 = R.Faces[T * 3 + 1], I2 = R.Faces[T * 3 + 2];
			if (I0 != I1 && I1 != I2 && I0 != I2) D.CreateTriangle(Group, {Corner[I0], Corner[I1], Corner[I2]});
		}
	}
	Mesh->CommitMeshDescription(0);
	// through reflection, because the member's name in C++ changes between engine versions
	if (const FStructProperty* P = FindFProperty<FStructProperty>(UStaticMesh::StaticClass(), TEXT("NaniteSettings")))
	{
		FMeshNaniteSettings* N = P->ContainerPtrToValuePtr<FMeshNaniteSettings>(Mesh);
		N->bEnabled = true; N->FallbackPercentTriangles = T > 20000 ? 0.04f : 0.3f;
		// leaves grow as they are merged, so that a crown stays closed however far off it is. This setting too has had two names
		if (R.Slots.ContainsByPredicate([](const TPair<int32, int32>& S) { return FCString::Strcmp(SlotNames[S.Key], TEXT("Leaf")) == 0; }))
		{
			const FEnumProperty* const Keeps = FindFProperty<FEnumProperty>(P->Struct, TEXT("ShapePreservation")); const FBoolProperty* const Kept = FindFProperty<FBoolProperty>(P->Struct, TEXT("bPreserveArea"));
			const int64 Area = Keeps ? Keeps->GetEnum()->GetValueByNameString(TEXT("PreserveArea")) : INDEX_NONE;
			if (Area != INDEX_NONE) Keeps->GetUnderlyingProperty()->SetIntPropertyValue(Keeps->ContainerPtrToValuePtr<void>(N), Area);
			else if (Kept) Kept->SetPropertyValue_InContainer(N, true);
			else UE_LOG(LogStrandPieces, Warning, TEXT("%s: no way to keep the leaves' area in this engine; the crown thins out far away"), *Asset);
		}
	}
	else UE_LOG(LogStrandPieces, Error, TEXT("No Nanite settings on static meshes in this engine"));
	Mesh->Build(true); Mesh->PostEditChange();
	if (bNew) FAssetRegistryModule::AssetCreated(Mesh);
	Package->MarkPackageDirty();
	FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone;
	if (!UPackage::SavePackage(Package, Mesh, *FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension()), Args)) { UE_LOG(LogStrandPieces, Error, TEXT("%s could not be saved"), *Asset); return false; }
	UE_LOG(LogStrandPieces, Display, TEXT("%s: %d triangles"), *Asset, T);
	return true;
}

void BuildTown(const TArray<FString>& Only)
{
	const double Start = FPlatformTime::Seconds(); int32 Made = 0, Failed = 0;
	const FString Folder = FPaths::ProjectDir() / TEXT("Art/Town");
	TArray<FString> Files; IFileManager::Get().FindFiles(Files, *(Folder / TEXT("*.sprop")), true, false); Files.Sort();
	if (!Files.Num()) UE_LOG(LogStrandPieces, Error, TEXT("No .sprop files in %s"), *Folder);
	for (const FString& File : Files)
	{
		const FString Name = FPaths::GetBaseFilename(File);
		if (Only.Num() && !Only.Contains(Name)) continue;
		FPieceMesh R;
		if (Load(Folder / File, R) && Save(Name, R)) ++Made;
		else { ++Failed; UE_LOG(LogStrandPieces, Error, TEXT("%s was not made. If the file is damaged, run tools/battlefield/siege_town.py."), *File); }
	}
	UE_LOG(LogStrandPieces, Display, TEXT("Strand.BuildTown: %d made, %d failed, %.0f s"), Made, Failed, FPlatformTime::Seconds() - Start);
}
FAutoConsoleCommand Command(TEXT("Strand.BuildTown"), TEXT("Makes the town's Nanite meshes from Art/Town. Name pieces to make only those."), FConsoleCommandWithArgsDelegate::CreateStatic(&BuildTown));
}
#endif
