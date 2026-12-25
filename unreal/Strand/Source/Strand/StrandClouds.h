// The cloud the dragons fight in, as it is drawn. Its shape and its rules are in Core/StrandCloud, its shaders in Content/Python/strand_clouds.py.
// Console: Strand.CloudQuality (-1 follows the Effects setting, 0 off, 1 to 4), Strand.CloudBright, Strand.CloudShade, Strand.FarAir (0 off, 1 as made; read when a battle opens).
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandHeroes.h"

class UDirectionalLightComponent;
class UMaterialInstanceDynamic;
class UPostProcessComponent;
class USceneComponent;

class FStrandClouds
{
public:
	void Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, UDirectionalLightComponent* InSun, USceneComponent* InHighClouds);      // HighClouds: the engine's own, shown only while these are off
	void Frame(const Strand::FBattle& Battle, const TUniquePtr<Strand::FDragon>* Dragons, int32 Count, const FVector& Eye);

private:
	void Tint();
	UDirectionalLightComponent* Sun = nullptr; USceneComponent* HighClouds = nullptr; UPostProcessComponent* Post = nullptr;
	UMaterialInstanceDynamic *Layer = nullptr, *Shade = nullptr, *Far = nullptr;
	int32 Steps = -1;      // of the last frame; -1 before the first
};
