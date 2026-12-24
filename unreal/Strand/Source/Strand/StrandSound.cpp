#include "StrandSound.h"
#include "Components/AudioComponent.h"
#include "GameFramework/Actor.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"
#include "StrandAssets.h"

using namespace Strand;

namespace
{
USoundWave* LoadWave(const FString& Name) { return LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Strand/Sound/%s.%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet); }
USoundAttenuation* Shape(UObject* Outer, float Inner, float Falloff)
{
	USoundAttenuation* A = NewObject<USoundAttenuation>(Outer); FSoundAttenuationSettings& S = A->Attenuation;
	S.bAttenuate = true; S.bSpatialize = true; S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound; S.dBAttenuationAtMax = -50.f; S.AttenuationShape = EAttenuationShape::Sphere; S.AttenuationShapeExtents = FVector(Inner * 100.f, 0.f, 0.f); S.FalloffDistance = Falloff * 100.f;
	// air takes the top off distant sounds
	S.bAttenuateWithLPF = true; S.LPFRadiusMin = Inner * 100.f; S.LPFRadiusMax = (Inner + Falloff) * 100.f; S.LPFFrequencyAtMin = 20000.f; S.LPFFrequencyAtMax = 1400.f; return A;
}
}

UAudioComponent* FStrandSound::Make(USoundAttenuation* InShape)
{
	UAudioComponent* C = NewObject<UAudioComponent>(Owner); C->bAutoActivate = false; C->bAutoDestroy = false; C->bStopWhenOwnerDestroyed = true; C->SetupAttachment(Owner->GetRootComponent()); C->SetUsingAbsoluteLocation(true); C->bAllowSpatialization = InShape != nullptr; C->AttenuationSettings = InShape; C->RegisterComponent(); Kept->Add(C); return C;
}
void FStrandSound::Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep)
{
	Owner = InOwner; Kept = &Keep; Scape.Reset(); int32 Missing = 0; LastPick.Init(-1, int32(ESound::Count)); Shapes.Reset(); Voices.Reset(); Waiting.Reset();
	Speech = Make(nullptr);
	for (int32 S = 0; S < int32(ESound::Count); ++S)
	{
		const FSoundInfo& Info = SoundInfo[S]; Waves[S].Reset(); const FString File(ANSI_TO_TCHAR(Info.File)); for (int32 V = 0; V < FMath::Max(1, Info.Variants); ++V) { USoundWave* W = LoadWave(Info.Variants ? FString::Printf(TEXT("%s_%d"), *File, V + 1) : File); if (W) { Waves[S].Add(W); Keep.Add(W); } else ++Missing; }
		USoundAttenuation* A = Shape(Owner, Info.Inner, Info.Falloff); Shapes.Add(A); Keep.Add(A);
	}
	for (int32 V = 0; V < MaxVoices; ++V) Voices.Add({Make(nullptr), 0.f, 0.f});
	for (int32 B = 0; B < int32(EBed::Count); ++B)
	{
		const FBedInfo& Info = BedInfo[B]; Beds[B] = nullptr; USoundWave* W = LoadWave(ANSI_TO_TCHAR(Info.File)); if (!W) { ++Missing; continue; } W->bLooping = true; Keep.Add(W); USoundAttenuation* A = nullptr; if (Info.bPlaced) { A = Shape(Owner, Info.Inner, Info.Falloff); Keep.Add(A); }
		// all beds start together and never stop, so that the three layers of music stay in step. Silent ones keep their place without being mixed.
		W->VirtualizationMode = EVirtualizationMode::PlayWhenSilent; UAudioComponent* C = Beds[B] = Make(A); C->bIsUISound = Info.Bus == EBus::Music; C->SetSound(W); C->SetVolumeMultiplier(0.f); C->Play(!Info.bPlaced || Info.Bus == EBus::Music ? 0.f : FMath::FRand() * W->Duration * 0.9f);
	}
	if (Missing) UE_LOG(LogTemp, Warning, TEXT("%d sounds are missing from /Game/Strand/Sound. Open the project in the editor once to import them."), Missing);
}
void FStrandSound::Reset()
{
	Scape.Reset();
	Waiting.Reset();
	if (Speech) Speech->Stop();
}

void FStrandSound::SetDialogueEnabled(bool Enabled)
{
	bDialogue = Enabled;
	if (!Enabled && Speech) Speech->Stop();
}

float FStrandSound::Speak(const char* Clip, float Level)
{
	if (!Speech || !bDialogue) return 0.f;
	Speech->Stop();
	USoundWave* Wave = LoadWave(UTF8_TO_TCHAR(Clip));
	if (!Wave)
	{
		UE_LOG(LogTemp, Warning, TEXT("Strand dialogue missing %s, showing subtitles only"), UTF8_TO_TCHAR(Clip));
		return 0.f;
	}
	Speech->SetSound(Wave);
	Speech->SetVolumeMultiplier(Gain(EBus::Voices) * Level);
	Speech->Play();
	return Wave->Duration;
}

void FStrandSound::Hold(bool bHeld)
{
	if (bHeld == bHolding) return; if (Speech) Speech->SetPaused(bHeld); bHolding = bHeld; for (FVoice& V : Voices) if (V.Out) V.Out->SetPaused(bHeld); for (int32 B = 0; B < int32(EBed::Count); ++B) if (Beds[B] && BedInfo[B].Bus != EBus::Music) Beds[B]->SetPaused(bHeld);
}
void FStrandSound::Play(const FCue& Cue)
{
	const int32 S = int32(Cue.Sound); TArray<USoundWave*>& From = Waves[S]; if (!From.Num()) return; const float Loud = Cue.Loud * Gain(SoundInfo[S].Bus); if (Loud < 0.005f) return;
	int32 Pick = FMath::RandHelper(From.Num()); if (From.Num() > 1 && Pick == LastPick[S]) Pick = (Pick + 1) % From.Num(); LastPick[S] = Pick;      // never the same one twice running
	const float Far = FMath::Max(1.f, Cue.Delay * 343.f / FMath::Max(1.f, SoundInfo[S].Inner)), Worth = Cue.bMine ? 10.f : Loud / Far; FVoice* Best = nullptr; for (FVoice& V : Voices) { if (V.Until <= Clock) { Best = &V; break; } if (V.Loud < Worth && (!Best || V.Loud < Best->Loud)) Best = &V; } if (!Best || !Best->Out) return;
	UAudioComponent* C = Best->Out; C->Stop(); C->SetSound(From[Pick]); C->AttenuationSettings = Cue.bMine ? nullptr : Shapes[S]; C->bAllowSpatialization = !Cue.bMine; C->SetWorldLocation(ToUnreal(Cue.At.X, Cue.At.Y, Cue.At.Z)); C->SetVolumeMultiplier(Loud); C->SetPitchMultiplier(SoundInfo[S].Bus == EBus::Music ? 1.f : Cue.Pitch); C->Play(); Best->Until = Clock + From[Pick]->Duration / Cue.Pitch; Best->Loud = Worth;
}
void FStrandSound::Tick(float Dt, const FBattle& Battle, const FDragon& Pale, const FDragon& Rust, const FEars& Ears)
{
	if (!Owner) return; Clock += Dt; Scape.Update(Dt, Battle, Pale, Rust, Ears);
	for (int32 I = Waiting.Num() - 1; I >= 0; --I) if ((Waiting[I].Left -= Dt) <= 0.f) { Play(Waiting[I].Cue); Waiting.RemoveAtSwap(I); }
	for (const FCue& C : Scape.Cues) if (C.Delay <= Dt) Play(C); else Waiting.Add({C, C.Delay});      // sound takes a second to cross 343 metres
	for (int32 B = 0; B < int32(EBed::Count); ++B) if (UAudioComponent* C = Beds[B]) { const FBedState& S = Scape.Beds[B]; if (BedInfo[B].bPlaced) C->SetWorldLocation(ToUnreal(S.At.X, S.At.Y, S.At.Z)); const float V = S.Loud * Gain(BedInfo[B].Bus); if (FMath::Abs(C->VolumeMultiplier - V) > 0.002f || (V == 0.f && C->VolumeMultiplier != 0.f)) C->SetVolumeMultiplier(V); }
}
