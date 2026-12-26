// Optional third-person clothes. The head, hands, shield, weapon and their
// stowed versions remain with the battle's own hero and soldier components.
#pragma once

#include "CoreMinimal.h"
#include "StrandAssets.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

template<class PoolType>
struct TStrandWardrobe
{
	PoolType Garments[5];
	int32 Count = 0;

	template<class BindPart>
	void Open(UObject* Owner, int32 Hero, const FStrandRig& Rig, BindPart Bind, bool Duty=false)
	{
		Count = 0;
		if (FParse::Param(FCommandLine::Get(), TEXT("StrandNativeOutfits"))) return;
		auto* Surface = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Strand/M_CastFabric.M_CastFabric"),
			nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Surface || !Rig.Bones) return;

		// All or nothing. A missing piece leaves the original outfit intact.
		const bool Mail = Duty ? Hero == 0 : Hero == 0 || Hero == 1 || Hero == 4 || Hero == 5;
		const int32 Needed = Mail ? (Duty ? 5 : 4) : 3;
		const TCHAR* Names[] = {TEXT("cloth"), TEXT("steel"), TEXT("hide"), TEXT("mail"), TEXT("pelt")};
		const TCHAR* Maps[] = {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")};
		for (int32 Index = 0; Index < Needed; ++Index)
		{
			const FString Stem = FString::Printf(TEXT("Cast%s%02d_%s"), Duty ? TEXT("R") : TEXT("H"), Hero + 1, Names[Index]);
			auto* Mat = UMaterialInstanceDynamic::Create(Surface, Owner);
			if (!Mat) return;
			Mat->SetTextureParameterValue(TEXT("Bones"), Rig.Bones);
			Mat->SetScalarParameterValue(TEXT("BoneColumns"), float(Rig.Joints * 3));
			Mat->SetScalarParameterValue(TEXT("BoneRows"), float(Rig.Rows));
			Mat->SetScalarParameterValue(TEXT("TrailRows"), float(Rig.Rows / 2));
			for (const TCHAR* Map : Maps)
			{
				auto* Texture = StrandAssets::Texture(FString::Printf(TEXT("T_%s_%s"), *Stem, Map));
				if (!Texture) return;
				Mat->SetTextureParameterValue(Map, Texture);
			}
			auto* Mesh = StrandAssets::LoadMesh(Owner, {Stem + TEXT(".smesh")}, Mat);
			if (!Mesh) return;
			Mesh->SetNegativeBoundsExtension(FVector(145,165,164));
			Mesh->SetPositiveBoundsExtension(FVector(145,165,60));
			Mesh->CalculateExtendedBounds();
			Bind(Garments[Index], Mesh, Mat);
		}
		Count = Needed;
		UE_LOG(LogTemp, Display, TEXT("Strand wardrobe %s%02d: %d pieces"), Duty ? TEXT("R") : TEXT("H"), Hero + 1, Count);
	}

	void Add(const FVector& Spot, const float* Pose)
	{
		for (int32 Index = 0; Index < Count; ++Index) Garments[Index].Add(Spot, Pose);
	}

	void Flush()
	{
		for (int32 Index = 0; Index < Count; ++Index) Garments[Index].Flush();
	}
};
