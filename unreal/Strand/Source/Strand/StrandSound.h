// Plays what Core/StrandSoundscape decides: a fixed set of voices for single sounds and one lasting voice for each bed.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandSoundscape.h"

class UAudioComponent;
class USoundAttenuation;
class USoundWave;

class FStrandSound
{
public:
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep);      // Keep holds what is made here against garbage collection
	void Reset();
	float Speak(const char* Clip, float Level);
	void SetDialogueEnabled(bool Enabled);
	bool DialogueEnabled() const { return bDialogue; }
	void Hold(bool bHeld);                                               // stops the battle's sound while paused, and lets the music go on
	void Tick(float Dt, const Strand::FBattle& Battle, const Strand::FDragon& Pale, const Strand::FDragon& Rust, const Strand::FEars& Ears);
	void Ask(Strand::ESound What, const Strand::FVec& At, float Loud = 1.f, float Delay = 0.f) { Scape.Asked.push_back({What, At, Loud, 1.f, Delay, false}); }      // a sound that no battle event brings
	void SetVolume(Strand::EBus Bus, float Volume) { Volumes[int32(Bus)] = FMath::Clamp(Volume, 0.f, 1.f); }      // for a settings screen: 0 to 1
	float GetVolume(Strand::EBus Bus) const { return Volumes[int32(Bus)]; }
	float Master = 1.f;
private:
	UAudioComponent* Speech = nullptr;
	bool bDialogue = true;
	struct FVoice { UAudioComponent* Out = nullptr; float Until = 0, Loud = 0; };
	struct FWait { Strand::FCue Cue; float Left; };
	UAudioComponent* Make(USoundAttenuation* Shape);
	void Play(const Strand::FCue& Cue);
	float Gain(Strand::EBus Bus) const { return Master * Volumes[int32(Bus)]; }
	static constexpr int32 MaxVoices = 48;
	AActor* Owner = nullptr; TArray<TObjectPtr<UObject>>* Kept = nullptr; Strand::FSoundscape Scape; TArray<FVoice> Voices; TArray<FWait> Waiting; TArray<USoundWave*> Waves[int32(Strand::ESound::Count)]; TArray<int32> LastPick; TArray<USoundAttenuation*> Shapes;
	UAudioComponent* Beds[int32(Strand::EBed::Count)] = {}; float Volumes[int32(Strand::EBus::Count)] = {1.f, 1.f, 0.8f}, Clock = 0; bool bHolding = false;
};
