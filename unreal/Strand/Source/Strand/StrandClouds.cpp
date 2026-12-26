#include "StrandClouds.h"
#include "StrandAssets.h"
#include "Core/StrandCloud.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Engine/VolumeTexture.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TextureResource.h"

using namespace Strand;

namespace
{
TAutoConsoleVariable<int32> CloudQuality(TEXT("Strand.CloudQuality"), -1, TEXT("The cloud the dragons fight in. -1 follows the Effects setting, 0 off, 1 fastest to 4 finest."));
TAutoConsoleVariable<float> CloudBright(TEXT("Strand.CloudBright"), 1.f, TEXT("How bright the cloud is."));
TAutoConsoleVariable<float> CloudShade(TEXT("Strand.CloudShade"), 0.55f, TEXT("How much sunlight the cloud takes from the ground, 0 to 1."));
TAutoConsoleVariable<float> FarAir(TEXT("Strand.FarAir"), 1.f, TEXT("Softness, dimness and mist in the distance, 0 none to 2 twice as strong. Read when a battle opens."));
FLinearColor Colour(const FVec& V) { return FLinearColor(V.X, V.Y, V.Z, 0.f); }

UVolumeTexture* MakeNoise()
{
	const std::vector<uint8_t>& From = CloudNoise(); UVolumeTexture* T = UVolumeTexture::CreateTransient(CloudNoiseSize, CloudNoiseSize, CloudNoiseSize, PF_R8G8, TEXT("StrandCloudNoise")); if (!T) return nullptr;
	FByteBulkData& To = T->GetPlatformData()->Mips[0].BulkData; void* Bytes = To.Lock(LOCK_READ_WRITE); const bool bFits = To.GetBulkDataSize() == int64(From.size()); if (bFits) FMemory::Memcpy(Bytes, From.data(), From.size()); To.Unlock();
	if (!ensureMsgf(bFits, TEXT("The cloud noise does not fit its texture"))) return nullptr;
	T->SRGB = false; T->NeverStream = true; T->Filter = TF_Trilinear; T->AddressMode = TA_Wrap; T->UpdateResource(); return T;
}
}

void FStrandClouds::Open(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, UDirectionalLightComponent* InSun, USceneComponent* InHighClouds)
{
	// The far air has a pass of its own, since it is there whether or not the clouds are.
	if (UMaterialInterface* Air = StrandAssets::Material(TEXT("M_FarAir")); Air && Air->GetMaterial()->MaterialDomain == MD_PostProcess && InSun && FarAir.GetValueOnGameThread() > 0.f)
	{
		const float Much = FMath::Min(FarAir.GetValueOnGameThread(), 2.f); Far = UMaterialInstanceDynamic::Create(Air, Owner); Keep.Add(Far);
		Far->SetScalarParameterValue(TEXT("Soft"), 2.4f * Much); Far->SetScalarParameterValue(TEXT("Deep"), .24f * Much); Far->SetVectorParameterValue(TEXT("HorizonTint"), FLinearColor(.0415f, .0435f, .0455f) * (InSun->Intensity * CloudBright.GetValueOnGameThread()));
		auto* Distance = NewObject<UPostProcessComponent>(Owner); Distance->SetupAttachment(Owner->GetRootComponent()); Distance->bUnbound = true; Distance->Settings.AddBlendable(Far, 1.f); Distance->RegisterComponent(); Keep.Add(Distance);
	}
	Sun = InSun; HighClouds = InHighClouds; UMaterialInterface *Over = StrandAssets::Material(TEXT("M_CloudLayer")), *Under = StrandAssets::Material(TEXT("M_CloudShade")); UVolumeTexture* Noise = MakeNoise(); const auto Is = [](const UMaterialInterface* M, EMaterialDomain Domain) { return M && M->GetMaterial() && M->GetMaterial()->MaterialDomain == Domain; };
	if (!Is(Over, MD_PostProcess) || !Is(Under, MD_LightFunction) || !Noise || !Sun) { UE_LOG(LogTemp, Warning, TEXT("No cloud: its materials are missing. Open the project in the editor once to make them.")); return; }
	Layer = UMaterialInstanceDynamic::Create(Over, Owner); Shade = UMaterialInstanceDynamic::Create(Under, Owner); Keep.Add(Noise); Keep.Add(Layer); Keep.Add(Shade);
	for (UMaterialInstanceDynamic* M : {Layer, Shade}) { M->SetTextureParameterValue(TEXT("Noise"), Noise); M->SetScalarParameterValue(TEXT("Base"), CloudBase); M->SetScalarParameterValue(TEXT("Top"), CloudTop); }
	Layer->SetScalarParameterValue(TEXT("Thick"), CloudThick);
	Post = NewObject<UPostProcessComponent>(Owner); Post->SetupAttachment(Owner->GetRootComponent()); Post->bUnbound = true; Post->bEnabled = false; Post->Settings.AddBlendable(Layer, 1.f); Post->RegisterComponent(); Keep.Add(Post);
	Sun->SetLightFunctionFadeDistance(1000000.f); Sun->SetLightFunctionDisabledBrightness(0.75f);
}
// the colours of sunlight and daylight on a white cloud, from the scene's own sun
void FStrandClouds::Tint()
{
	const FVector To = -Sun->GetForwardVector(); const float Air = 1.f / FMath::Max(float(To.Z), 0.1f), Lux = Sun->Intensity * CloudBright.GetValueOnGameThread();      // the lower the sun, the more air it shines through, and the redder it gets
	FLinearColor Light = Sun->GetLightColor(); if (Sun->bUseTemperature) Light *= FLinearColor::MakeFromColorTemperature(Sun->Temperature); Light *= FLinearColor(FMath::Exp(-0.035f * Air), FMath::Exp(-0.06f * Air), FMath::Exp(-0.1f * Air));
	const float Grey = Light.GetLuminance(); Light = FMath::Lerp(Light, FLinearColor(Grey, Grey, Grey), 0.35f);      // a cloud is lit by the white middle of the sky as well: without this it turns brown
	const FLinearColor Direct = Light * (Lux / UE_PI), Day = FLinearColor(0.0433f, 0.0512f, 0.063f) * Lux, Horizon = FLinearColor(0.079f, 0.085f, 0.0945f) * Lux;
	Layer->SetVectorParameterValue(TEXT("SunTint"), Direct); Layer->SetVectorParameterValue(TEXT("DayTint"), Day); Layer->SetVectorParameterValue(TEXT("HorizonTint"), Horizon);
	for (UMaterialInstanceDynamic* M : {Layer, Shade}) M->SetVectorParameterValue(TEXT("Sun"), FLinearColor(To.X, To.Z, To.Y, 0.f));
}
void FStrandClouds::Frame(const FBattle& Battle, const TUniquePtr<FDragon>* Dragons, int32 Count, const FVector& Eye)
{
	if (!Post) return;
	static IConsoleVariable* Effects = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.EffectsQuality")); int32 Quality = CloudQuality.GetValueOnGameThread(); if (Quality < 0) Quality = 1 + FMath::Clamp(Effects ? Effects->GetInt() : 2, 0, 3);
	constexpr int32 Fineness[] = {0, 14, 20, 26, 36}; const int32 Want = Fineness[FMath::Clamp(Quality, 0, 4)];
	if (Want != Steps)
	{
		Steps = Want; Post->bEnabled = Steps > 0; Sun->SetLightFunctionMaterial(Steps > 0 ? Shade : nullptr); if (HighClouds) HighClouds->SetVisibility(Steps == 0); Layer->SetScalarParameterValue(TEXT("Count"), Steps);
	}
	if (!Steps) return;
	Tint(); for (UMaterialInstanceDynamic* M : {Layer, Shade}) M->SetScalarParameterValue(TEXT("Now"), Battle.Time);      // the battle's own clock, so that who is hidden is who looks hidden
	Shade->SetScalarParameterValue(TEXT("Strength"), CloudShade.GetValueOnGameThread()); Layer->SetScalarParameterValue(TEXT("Above"), CloudAbove(float(Eye.Z) / 100.f));
	static const FName LampAt[] = {TEXT("LampAt0"), TEXT("LampAt1"), TEXT("LampAt2")}, Glow[] = {TEXT("Glow0"), TEXT("Glow1"), TEXT("Glow2")}, LampTint[] = {TEXT("LampTint0"), TEXT("LampTint1"), TEXT("LampTint2")}, WakeAt[] = {TEXT("WakeAt0"), TEXT("WakeAt1"), TEXT("WakeAt2")}, Half[] = {TEXT("Half0"), TEXT("Half1"), TEXT("Half2")};
	for (int32 I = 0; I < FMath::Min(Count, 3); ++I)
	{
		const FDragon& D = *Dragons[I]; Layer->SetVectorParameterValue(LampAt[I], Colour(D.Mouth() + D.Aim * 7.f)); Layer->SetScalarParameterValue(Glow[I], D.Glow); Layer->SetVectorParameterValue(LampTint[I], FLinearColor(4.f, 1.35f, 0.32f));
		Layer->SetVectorParameterValue(WakeAt[I], Colour(D.Pos)); Layer->SetScalarParameterValue(Half[I], 14.f);
	}
}
