// The battlefield as it is drawn: the ground, the sea, the ruins and wreckage, grass, sky, light and mist.
// The shape of the land is in Core/StrandGround. The meshes are made once in the editor by "Strand.BuildField" (StrandFieldBuild.cpp).
#pragma once
#include "CoreMinimal.h"

class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMesh;

struct FStrandField
{
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& InKeep);
	void Frame(float Tide);
	// where fires stand on the field and how tall they are, in Unreal centimetres; W is the height in metres
	TArray<FVector4> Fires;

private:
	void Light();
	void Ground();
	void Bridge();
	void Things();
	void Wreckage();
	void Growth();
	UStaticMesh* Piece(const FString& Name);
	void Many(const TCHAR* Name, const TArray<FTransform>& Where, float Far = 0.f, bool bShadow = true, float Sway = 0.f);      // Far: metres at which they are gone; Sway: metres within which wind moves them
	FTransform On(float X, float Z, float Heading, float Size = 1.f, float Sink = 0.f, bool bLean = false) const;
	template <typename T> T* Make();

	AActor* Owner = nullptr; TArray<TObjectPtr<UObject>>* Keep = nullptr;
	TArray<UMaterialInstanceDynamic*> Tidal; float LastTide = -1000.f;      // materials that follow the tide
};
