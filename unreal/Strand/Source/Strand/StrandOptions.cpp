#include "StrandOptions.h"
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
const TCHAR* Section = TEXT("Strand.Options");
template <typename F> void Each(FStrandOptions& O, F&& Do)
{
	Do(TEXT("Sharpness"), O.Sharpness, 50.f, 100.f); Do(TEXT("Brightness"), O.Brightness, 0.f, 100.f); Do(TEXT("View"), O.View, 66.f, 100.f); Do(TEXT("Loud"), O.Loud, 0.f, 1.f); Do(TEXT("Effects"), O.Effects, 0.f, 1.f);
	Do(TEXT("Voices"), O.Voices, 0.f, 1.f); Do(TEXT("Music"), O.Music, 0.f, 1.f); Do(TEXT("Mouse"), O.Mouse, 0.2f, 3.f); Do(TEXT("Shake"), O.Shake, 0.f, 1.f); Do(TEXT("Words"), O.Words, 1.f, 1.4f);
}
void SetNumber(const TCHAR* Name, float Value) { if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name)) V->Set(Value, ECVF_SetByCode); }
}

FStrandOptions& FStrandOptions::Get() { static FStrandOptions Options; return Options; }
void FStrandOptions::Load()
{
	*this = FStrandOptions(); if (!GConfig) return;
	GConfig->GetInt(Section, TEXT("Quality"), Quality, GGameUserSettingsIni); GConfig->GetInt(Section, TEXT("FrameRate"), FrameRate, GGameUserSettingsIni); GConfig->GetBool(Section, TEXT("ShowRate"), bShowRate, GGameUserSettingsIni); GConfig->GetBool(Section, TEXT("Invert"), bInvert, GGameUserSettingsIni); GConfig->GetBool(Section, TEXT("AsWritten"), bWritten, GGameUserSettingsIni);
	Quality = FMath::Clamp(Quality, 0, 3); FrameRate = FrameRate <= 0 ? 0 : FMath::Clamp(FrameRate, 30, 240);
	Each(*this, [](const TCHAR* Name, float& Value, float Least, float Most) { GConfig->GetFloat(Section, Name, Value, GGameUserSettingsIni); Value = FMath::Clamp(Value, Least, Most); });
}
void FStrandOptions::Save() const
{
	if (!GConfig) return; FStrandOptions Copy = *this;
	GConfig->SetInt(Section, TEXT("Quality"), Quality, GGameUserSettingsIni); GConfig->SetInt(Section, TEXT("FrameRate"), FrameRate, GGameUserSettingsIni); GConfig->SetBool(Section, TEXT("ShowRate"), bShowRate, GGameUserSettingsIni); GConfig->SetBool(Section, TEXT("Invert"), bInvert, GGameUserSettingsIni); GConfig->SetBool(Section, TEXT("AsWritten"), bWritten, GGameUserSettingsIni);
	Each(Copy, [](const TCHAR* Name, float& Value, float, float) { GConfig->SetFloat(Section, Name, Value, GGameUserSettingsIni); }); GConfig->Flush(false, GGameUserSettingsIni);
}
void FStrandOptions::Apply() const
{
	if (!GEngine) return;
	if (UGameUserSettings* S = GEngine->GetGameUserSettings())
	{
		if (S->GetOverallScalabilityLevel() != Quality) S->SetOverallScalabilityLevel(Quality);
		S->SetFrameRateLimit(float(FrameRate)); S->SetDynamicResolutionEnabled(true); S->ApplyNonResolutionSettings();
	}
	// resolution moves so that the frame rate does not: aim a little under the time that one frame may take
	SetNumber(TEXT("r.DynamicRes.FrameTimeBudget"), 936.f / (FrameRate > 0 ? FrameRate : 144)); SetNumber(TEXT("r.DynamicRes.MinScreenPercentage"), Sharpness);
	GEngine->DisplayGamma = 2.2f + (Brightness - 50.f) * 0.01f;
}
