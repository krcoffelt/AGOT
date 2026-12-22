// The battlefield as it is drawn: the ground, the sea, the ruins and wreckage, grass, sky, light and mist.
// The shape of the land is in Core/StrandGround. The meshes are made once in the editor by "Strand.BuildField" (StrandFieldBuild.cpp).
#pragma once
#include "CoreMinimal.h"

class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

struct FStrandField
{
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& InKeep);
	void Frame(float Tide, const FVector& Eye, float Now);
	bool View(FVector& Eye, FVector& Look, float& Fov) const;      // -StrandView=1 to 5 holds the camera at a chosen spot, for pictures and frame times

private:
	void Light();
	void Ground();
	void Bridge();
	void Things();
	void Wreckage();
	void Growth();
	void Burn();
	UStaticMesh* Piece(const FString& Name);
	void Many(const TCHAR* Name, const TArray<FTransform>& Where, float Far = 0.f, bool bShadow = true, float Sway = 0.f);      // Far: metres at which they are gone; Sway: metres within which wind moves them
	FTransform On(float X, float Z, float Heading, float Size = 1.f, float Sink = 0.f, bool bLean = false) const;
	template <typename T> T* Make();

	AActor* Owner = nullptr; TArray<TObjectPtr<UObject>>* Keep = nullptr;
	TArray<UMaterialInstanceDynamic*> Tidal; float LastTide = -1000.f;      // materials that follow the tide

	// something burning: its height in metres is 0 when only smoke is left
	struct FFire { FVector Foot; float Flame, Smoke; bool bDark; };
	TArray<FFire> Fires;
	struct FSheet { UStaticMeshComponent* Plane; FVector Foot; float Wide, Tall, FootAt; bool bLeans, bMirror; };      // an upright picture that turns to the camera. FootAt: how far from its left edge the smoke starts
	TArray<FSheet> Sheets;
	struct FGlow { UPointLightComponent* Lamp; float Strength, Seed; };
	TArray<FGlow> Glows;
};
