// Loads the flat files written by tools/battle/bake_unreal.py and builds meshes and bone textures from them at start-up.
#pragma once
#include "CoreMinimal.h"

class UStaticMesh;
struct FStrandNeck;
class UTexture2D;
class UMaterialInterface;

// the battle's metres (x, y up, z) to Unreal's centimetres (x, y, z up)
inline FVector ToUnreal(double X, double Y, double Z) { return FVector(X * 100.0, Z * 100.0, Y * 100.0); }

struct FStrandClip { FString Name; float First = 0, Last = 0, Seconds = 1; float Row(float Fraction) const { return FMath::Lerp(First, Last, FMath::Clamp(Fraction, 0.f, 1.f)); } };
struct FStrandRig
{
	TArray<FStrandClip> Clips; UTexture2D* Bones = nullptr; int32 Rows = 0, Joints = 0;
	TArray<FTransform> Saddle;
	TArray<float> Poses;
	FTransform SeatAt(float Row) const;
	const FStrandClip& Clip(const TCHAR* Name) const;
	const FStrandClip& Clip(const TCHAR* Name, const FStrandClip& Otherwise) const { const FStrandClip& C = Clip(Name); return C.Last > C.First ? C : Otherwise; }
};
struct FStrandVertex { FVector3f P, N; FVector2f UV; FVector4f Joint = FVector4f(0.f, 0.f, 0.f, 0.f), Weight = FVector4f(0.f, 0.f, 0.f, 0.f); float Shade; };

namespace StrandAssets
{
	// A mesh that its material bends is still culled, and hidden behind things, by the box round its rest pose. This makes the box hold what is really drawn.
	// Call it before the mesh is given to a component. BoundsScale on the component is not enough: it need not reach the test of each instance.
	void Contain(UStaticMesh* Mesh, const FBox& Room);
	UStaticMesh* LoadMesh(UObject* Outer, const TArray<FString>& LodFiles, UMaterialInterface* Material, FStrandNeck* Neck = nullptr);
	UStaticMesh* BuildMesh(UObject* Outer, const TArray<TArray<FStrandVertex>>& Verts, const TArray<TArray<uint32>>& Indices, UMaterialInterface* Material);
	bool LoadRig(UObject* Outer, const FString& File, FStrandRig& Out);
	UMaterialInterface* Material(const TCHAR* Name);
	UTexture2D* Texture(const FString& Name);
}
