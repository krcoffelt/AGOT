// Editor only. "Strand.BuildField" makes the battlefield's meshes under /Game/Strand/Field: the land and the sea from Core/StrandGround,
// and the ruins, wrecks and grass from the .sprop files that tools/battlefield/pieces.py writes. Content/Python/strand_field.py runs it.
#include "CoreMinimal.h"
#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Core/StrandGround.h"
#include "Engine/StaticMesh.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "MeshDescription.h"
#include "Misc/Compression.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "PhysicsEngine/BodySetup.h"
#include "StaticMeshAttributes.h"
#include "StrandAssets.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

using namespace Strand;

DEFINE_LOG_CATEGORY_STATIC(LogStrandFieldBuild, Log, All);

namespace
{
const TCHAR* SlotMaterials[5] = {TEXT("M_FieldStone"), TEXT("M_FieldWood"), TEXT("M_FieldIron"), TEXT("M_FieldCloth"), TEXT("M_FieldGrass")};
struct FRaw { TArray<FVector3f> P, N; TArray<FVector2f> UV, UV1; TArray<FVector4f> Colour; TArray<uint32> Faces; TArray<TPair<int32, int32>> Slots; TArray<UMaterialInterface*> Materials; };      // P in Unreal's axes and centimetres; Slots: triangles in each
// the mesh builder stores colours gamma-encoded and shaders read them raw, so undo that beforehand
float Plain(float C) { return C <= 0.04045f ? C / 12.92f : FMath::Pow((C + 0.055f) / 1.055f, 2.4f); }
FVector4f Plain(const FVector4f& C) { return FVector4f(Plain(C.X), Plain(C.Y), Plain(C.Z), C.W); }
enum class EMake { Nanite, Plain, Solid };

void Save(const FString& Name, const FRaw& R, EMake Make)
{
	const FString Asset = TEXT("SM_") + Name, Path = TEXT("/Game/Strand/Field/") + Asset; UPackage* Package = CreatePackage(*Path); Package->FullyLoad();
	UStaticMesh* Mesh = FindObject<UStaticMesh>(Package, *Asset); const bool bNew = !Mesh; if (bNew) Mesh = NewObject<UStaticMesh>(Package, *Asset, RF_Public | RF_Standalone);
	Mesh->SetNumSourceModels(1); Mesh->GetStaticMaterials().Reset(); for (int32 S = 0; S < R.Slots.Num(); ++S) { const FName Slot(*FString::Printf(TEXT("Slot%d"), S)); Mesh->GetStaticMaterials().Add(FStaticMaterial(R.Materials.IsValidIndex(S) ? R.Materials[S] : nullptr, Slot, Slot)); }
	FMeshBuildSettings& B = Mesh->GetSourceModel(0).BuildSettings; B.bRecomputeNormals = false; B.bRecomputeTangents = !R.UV1.Num() && Make == EMake::Nanite; B.bRemoveDegenerates = false; B.bGenerateLightmapUVs = false; B.bUseFullPrecisionUVs = true; B.bUseHighPrecisionTangentBasis = false; B.DistanceFieldResolutionScale = Make == EMake::Nanite ? 1.f : 0.f;
	FMeshDescription& D = *Mesh->CreateMeshDescription(0); D.Empty(); FStaticMeshAttributes A(D); A.Register(); const int32 NumV = R.P.Num(), NumT = R.Faces.Num() / 3; D.ReserveNewVertices(NumV); D.ReserveNewVertexInstances(NumV); D.ReserveNewTriangles(NumT);
	TVertexAttributesRef<FVector3f> Position = A.GetVertexPositions(); TVertexInstanceAttributesRef<FVector3f> Normal = A.GetVertexInstanceNormals(), Tangent = A.GetVertexInstanceTangents(); TVertexInstanceAttributesRef<float> Sign = A.GetVertexInstanceBinormalSigns(); TVertexInstanceAttributesRef<FVector4f> Colour = A.GetVertexInstanceColors(); TVertexInstanceAttributesRef<FVector2f> UV = A.GetVertexInstanceUVs(); UV.SetNumChannels(R.UV1.Num() ? 2 : 1);
	TArray<FVertexInstanceID> Corner; Corner.Reserve(NumV);
	for (int32 I = 0; I < NumV; ++I)
	{
		const FVertexID V = D.CreateVertex(); Position[V] = R.P[I]; const FVertexInstanceID W = D.CreateVertexInstance(V); Corner.Add(W); FVector3f T, U; R.N[I].FindBestAxisVectors(T, U); Normal[W] = R.N[I]; Tangent[W] = T; Sign[W] = 1.f; Colour[W] = Plain(R.Colour[I]); UV.Set(W, 0, R.UV[I]); if (R.UV1.Num()) UV.Set(W, 1, R.UV1[I]);
	}
	int32 T = 0;
	for (int32 S = 0; S < R.Slots.Num(); ++S)
	{
		const FPolygonGroupID Group = D.CreatePolygonGroup(); A.GetPolygonGroupMaterialSlotNames()[Group] = FName(*FString::Printf(TEXT("Slot%d"), S));
		for (int32 K = 0; K < R.Slots[S].Value; ++K, ++T) { const uint32 I0 = R.Faces[T * 3], I1 = R.Faces[T * 3 + 1], I2 = R.Faces[T * 3 + 2]; if (I0 != I1 && I1 != I2 && I0 != I2) D.CreateTriangle(Group, {Corner[I0], Corner[I1], Corner[I2]}); }
	}
	Mesh->CommitMeshDescription(0);
	// through reflection, because the member's name in C++ changes between engine versions
	if (const FStructProperty* P = FindFProperty<FStructProperty>(UStaticMesh::StaticClass(), TEXT("NaniteSettings"))) { FMeshNaniteSettings* N = P->ContainerPtrToValuePtr<FMeshNaniteSettings>(Mesh); N->bEnabled = Make == EMake::Nanite; N->FallbackPercentTriangles = NumT > 20000 ? 0.04f : 0.3f; } else UE_LOG(LogStrandFieldBuild, Error, TEXT("No Nanite settings on static meshes in this engine"));
	if (Make == EMake::Solid) { Mesh->CreateBodySetup(); Mesh->GetBodySetup()->CollisionTraceFlag = CTF_UseComplexAsSimple; }
	Mesh->Build(true); Mesh->PostEditChange(); if (bNew) FAssetRegistryModule::AssetCreated(Mesh); Package->MarkPackageDirty();
	FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone; if (!UPackage::SavePackage(Package, Mesh, *FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension()), Args)) UE_LOG(LogStrandFieldBuild, Error, TEXT("%s could not be saved"), *Asset);
	UE_LOG(LogStrandFieldBuild, Display, TEXT("%s: %d triangles"), *Asset, NumT);
}

// a patch of land. Colour: mud, turf, shingle, rock. UV1: how trampled it is, and the height of the standing water in metres
FRaw Land(float X0, float Z0, float X1, float Z1, float Step, bool bSkirt, float (*Height)(float, float), TFunctionRef<bool(float, float)> Skip)
{
	FRaw R; const int32 NX = FMath::RoundToInt((X1 - X0) / Step), NZ = FMath::RoundToInt((Z1 - Z0) / Step), Row = NX + 1; const float E = FMath::Max(0.35f, Step * 0.75f);
	auto Add = [&](float X, float Z, float Drop) { const float H = Height(X, Z); const FGroundMix G = GroundMix(X, Z); R.P.Add(FVector3f(X, Z, H - Drop) * 100.f); R.N.Add(FVector3f(Height(X - E, Z) - Height(X + E, Z), Height(X, Z - E) - Height(X, Z + E), 2.f * E).GetSafeNormal()); R.UV.Add(FVector2f(X, Z)); R.UV1.Add(FVector2f(G.Churn, WaterTable(X, Z))); R.Colour.Add(FVector4f(G.Mud, G.Turf, G.Shingle, G.Rock)); };
	for (int32 J = 0; J <= NZ; ++J) for (int32 I = 0; I <= NX; ++I) Add(X0 + I * Step, Z0 + J * Step, 0.f);
	auto Quad = [&](uint32 A, uint32 B, uint32 C, uint32 D) { R.Faces.Append({A, C, B, B, C, D}); };      // clockwise seen from above
	for (int32 J = 0; J < NZ; ++J) for (int32 I = 0; I < NX; ++I) if (!Skip(X0 + (I + 0.5f) * Step, Z0 + (J + 0.5f) * Step)) { const uint32 A = J * Row + I; Quad(A, A + 1, A + Row, A + Row + 1); }
	if (bSkirt)      // a lip hanging under each edge hides the seams between patches of different fineness
	{
		auto Edge = [&](int32 I0, int32 J0, int32 DI, int32 DJ, int32 N, bool bFlip) { const uint32 S = R.P.Num(); for (int32 K = 0; K <= N; ++K) Add(X0 + (I0 + DI * K) * Step, Z0 + (J0 + DJ * K) * Step, 0.7f); for (int32 K = 0; K < N; ++K) { const uint32 A = (J0 + DJ * K) * Row + I0 + DI * K, B = (J0 + DJ * (K + 1)) * Row + I0 + DI * (K + 1); if (bFlip) Quad(B, A, S + K + 1, S + K); else Quad(A, B, S + K, S + K + 1); } };
		Edge(0, 0, 1, 0, NX, true); Edge(0, NZ, 1, 0, NX, false); Edge(0, 0, 0, 1, NZ, false); Edge(NX, 0, 0, 1, NZ, true);
	}
	R.Slots.Emplace(0, R.Faces.Num() / 3); R.Materials.Add(StrandAssets::Material(TEXT("M_FieldGround"))); return R;
}
// beyond the field: the same land carried on, rising to downs inland and long headlands on both sides
float FarHeight(float X, float Z)
{
	const float Over = FMath::Max(FMath::Abs(X) - HalfW, -HalfD - Z), Inland = FMath::Clamp((-HalfD - Z) / 1800.f, 0.f, 1.f), Beside = FMath::Clamp((FMath::Abs(X) - HalfW) / 1500.f, 0.f, 1.f), Dry = FMath::SmoothStep(700.f, 100.f, Z - (FMath::Abs(X) - HalfW) * 0.25f);
	if (Over <= 0.f && Z <= HalfD) return HeightAt(X, Z);
	const float Roll = 0.5f + 0.5f * FMath::PerlinNoise2D(FVector2D(X, Z) * 0.0011f) + 0.22f * FMath::PerlinNoise2D(FVector2D(X, Z) * 0.0042f); return RawHeight(X, Z) + (Inland * 130.f + Beside * 110.f) * Roll * Dry - (Z > HalfD ? 12.f : 0.f);
}
FRaw Sea()
{
	FRaw R; TArray<float> Xs, Zs;      // 5 m apart over the field, then wider and wider out to the horizon
	auto Fill = [](TArray<float>& L, float Half) { for (float V = -Half; V <= Half + 0.1f; V += 5.f) L.Add(V); float S = 8.f; while (L.Last() < 30000.f) { L.Add(L.Last() + S); L.Insert(L[0] - S, 0); S *= 1.22f; } }; Fill(Xs, HalfW); Fill(Zs, HalfD);
	for (const float Z : Zs) for (const float X : Xs) { const bool bField = FMath::Abs(X) <= HalfW && FMath::Abs(Z) <= HalfD; const float Table = bField ? WaterTable(X, Z) : -20.f, Bed = bField ? HeightAt(X, Z) : FarHeight(X, Z); R.P.Add(FVector3f(X, Z, Table) * 100.f); R.N.Add(FVector3f(0, 0, 1)); R.UV.Add(FVector2f(Bed, Table)); R.Colour.Add(FVector4f(1, 1, 1, 1)); }
	const uint32 Row = Xs.Num(); for (int32 J = 0; J + 1 < Zs.Num(); ++J) for (int32 I = 0; I + 1 < Xs.Num(); ++I) { const uint32 A = J * Row + I; bool bUnder = false; for (const uint32 K : {A, A + 1, A + Row, A + Row + 1}) bUnder |= R.UV[K].X < FMath::Max(TideHigh, R.UV[K].Y) + 0.6f; if (bUnder) R.Faces.Append({A, A + Row, A + 1, A + 1, A + Row, A + Row + 1}); }      // no water under dry land
	R.Slots.Emplace(0, R.Faces.Num() / 3); R.Materials.Add(StrandAssets::Material(TEXT("M_FieldWater"))); return R;
}
bool LoadPiece(const FString& File, FRaw& R)
{
	TArray<uint8> In; if (!FFileHelper::LoadFileToArray(In, *File) || In.Num() < 48 || FMemory::Memcmp(In.GetData(), "SPRP", 4)) return false;
	uint32 H[5]; float B[6]; FMemory::Memcpy(H, In.GetData() + 4, 20); FMemory::Memcpy(B, In.GetData() + 24, 24); const int32 V = H[0], F = H[1], S = H[2]; const int64 Want = int64(V) * 20 + int64(F) * 12 + S * 8; if (H[3] != Want || int64(H[4]) + 48 > In.Num()) return false;
	TArray<uint8> Out; Out.SetNumUninitialized(H[3]); if (!FCompression::UncompressMemory(NAME_Zlib, Out.GetData(), H[3], In.GetData() + 48, H[4])) return false;
	const uint8* At = Out.GetData(); auto U16 = [&](int64 I) { uint16 X; FMemory::Memcpy(&X, At + I * 2, 2); return X; }; auto I32 = [&](int64 I) { int32 X; FMemory::Memcpy(&X, At + I * 4, 4); return X; };
	R.P.SetNum(V); R.N.SetNum(V); R.UV.SetNum(V); R.Colour.SetNum(V); R.Faces.SetNum(F * 3);
	// battle axes (x, y up, z) to Unreal's (x, z, y up)
	const int32 To[3] = {0, 2, 1}; for (int32 K = 0; K < 3; ++K) { uint16 Sum = 0; for (int32 I = 0; I < V; ++I) { Sum = uint16(Sum + U16(int64(K) * V + I)); R.P[I][To[K]] = (B[K] + Sum / 65535.f * (B[K + 3] - B[K])) * 100.f; } } At += int64(V) * 6;
	for (int32 K = 0; K < 3; ++K) for (int32 I = 0; I < V; ++I) R.N[I][To[K]] = float(int8(At[int64(K) * V + I])); for (FVector3f& N : R.N) N = N.GetSafeNormal(UE_SMALL_NUMBER, FVector3f(0, 0, 1)); At += int64(V) * 3;
	for (int32 K = 0; K < 2; ++K) { int32 Sum = 0; for (int32 I = 0; I < V; ++I) { Sum += I32(int64(K) * V + I); R.UV[I][K] = Sum / 2048.f; } } At += int64(V) * 8;
	for (int32 I = 0; I < V; ++I) R.Colour[I] = FVector4f(At[I] / 255.f, At[int64(V) + I] / 255.f, At[int64(V) * 2 + I] / 255.f, 1.f); At += int64(V) * 3;
	for (int32 K = 0; K < 3; ++K) { int32 Sum = 0; for (int32 I = 0; I < F; ++I) { Sum += I32(int64(K) * F + I); if (Sum < 0 || Sum >= V) return false; R.Faces[I * 3 + K] = uint32(Sum); } } At += int64(F) * 12;
	for (int32 I = 0; I < S; ++I) { const int32 Slot = I32(I * 2), Count = I32(I * 2 + 1); if (Slot < 0 || Slot > 4) return false; R.Slots.Emplace(Slot, Count); R.Materials.Add(StrandAssets::Material(SlotMaterials[Slot])); }
	return true;
}
void BuildField(const TArray<FString>& Args)
{
	const bool bAll = !Args.Num(); auto Wanted = [&](const TCHAR* What) { return bAll || Args.Contains(What); }; const double Start = FPlatformTime::Seconds(); auto Nowhere = [](float, float) { return false; };
	if (Wanted(TEXT("pieces")))
	{
		TArray<FString> Files; const FString Folder = FPaths::ProjectDir() / TEXT("Art/Field"); IFileManager::Get().FindFiles(Files, *(Folder / TEXT("*.sprop")), true, false); Files.Sort(); if (!Files.Num()) UE_LOG(LogStrandFieldBuild, Error, TEXT("No .sprop files in %s"), *Folder);
		for (const FString& F : Files) { FRaw R; if (LoadPiece(Folder / F, R)) Save(FPaths::GetBaseFilename(F), R, EMake::Nanite); else UE_LOG(LogStrandFieldBuild, Error, TEXT("%s is damaged. Run tools/battlefield/pieces.py."), *F); }
	}
	if (Wanted(TEXT("land")))
	{
		for (int32 J = 0; J < 8; ++J) for (int32 I = 0; I < 12; ++I) { const float X = -HalfW + I * 200.f, Z = -HalfD + J * 200.f; const bool bNear = X >= -400.f && X < 400.f && Z >= -400.f && Z < 400.f; Save(FString::Printf(TEXT("Ground_%d_%d"), I, J), Land(X, Z, X + 200.f, Z + 200.f, bNear ? 0.5f : 1.25f, true, DrawnHeight, Nowhere), EMake::Nanite); }
		Save(TEXT("GroundFar"), Land(-6000.f, -6000.f, 6000.f, 2000.f, 40.f, false, FarHeight, [](float X, float Z) { return FMath::Abs(X) < HalfW && FMath::Abs(Z) < HalfD; }), EMake::Nanite);
		for (int32 J = 0; J < 4; ++J) for (int32 I = 0; I < 5; ++I) { const float X = -500.f + I * 200.f, Z = -400.f + J * 200.f; Save(FString::Printf(TEXT("GroundSolid_%d_%d"), I, J), Land(X, Z, X + 200.f, Z + 200.f, 2.f, false, HeightAt, Nowhere), EMake::Solid); }
	}
	if (Wanted(TEXT("sea"))) Save(TEXT("Sea"), Sea(), EMake::Plain);
	UE_LOG(LogStrandFieldBuild, Display, TEXT("Strand.BuildField: done in %.0f s"), FPlatformTime::Seconds() - Start);
}
FAutoConsoleCommand Command(TEXT("Strand.BuildField"), TEXT("Makes the battlefield's meshes. Name parts to make only those: pieces, land, sea."), FConsoleCommandWithArgsDelegate::CreateStatic(&BuildField));
}
#endif
