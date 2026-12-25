// The dragons in the game: loads their skeletons, tells Core/StrandClaws what the player asks and what the field is like, and turns what happens into
// sound, dust, blood and words. If a skeleton is missing or does not fit its .sanim, the dragons fly by their clips as before and cannot land or bite.
#include "StrandMounts.h"
#include "StrandBattle.h"
#include "Core/StrandCloud.h"
#include "Core/StrandGround.h"
#include "Core/StrandScorpion.h"
#include "Engine/Texture2D.h"
#include "InputCoreTypes.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

using namespace Strand;

void FStrandLiveRig::Open(UObject* Outer, int32 Joints)
{
	UTexture2D* T = UTexture2D::CreateTransient(Joints * 3, 2, PF_A32B32G32R32F); T->SRGB = false; T->Filter = TF_Nearest; T->AddressX = T->AddressY = TA_Clamp; T->NeverStream = true; T->CompressionSettings = TC_HDR_F32; T->UpdateResource(); T->Rename(nullptr, Outer);
	Rig.Bones = T; Rig.Joints = Joints; Rig.Rows = 2; Rig.Poses.SetNumZeroed(Joints * 24); Region = FUpdateTextureRegion2D(0, 0, 0, 0, uint32(Joints) * 3, 2); bKnown = false;
}
// a row of twelve as Unreal has it
static FTransform Laid(const float* M) { return FTransform(FRotationMatrix::MakeFromXY(FVector(M[0], M[8], M[4]), FVector(M[2], M[10], M[6])).ToQuat(), ToUnreal(M[3], M[7], M[11])); }
void FStrandLiveRig::Set(const FBeastBody& Body)
{
	const std::vector<float>& Row = Body.Rows();
	if (!Rig.Bones || int32(Row.size()) * 2 != Rig.Poses.Num()) return; const uint32 Bytes = uint32(Row.size() * sizeof(float)); float* Poses = Rig.Poses.GetData();
	FMemory::Memcpy(Poses + Row.size(), bKnown ? Poses : Row.data(), Bytes); FMemory::Memcpy(Poses, Row.data(), Bytes); bKnown = true;
	float* Copy = new float[Row.size() * 2]; FMemory::Memcpy(Copy, Poses, Bytes * 2);
	Rig.Bones->UpdateTextureRegions(0, 1, &Region, Bytes, 16, reinterpret_cast<uint8*>(Copy), [](uint8* Data, const FUpdateTextureRegion2D*) { delete[] reinterpret_cast<float*>(Data); });
	if (Rig.Joints == 310 || Rig.Joints == 297)      // the saddle, as LoadRig finds it in the clips
	{
		Rig.Saddle.SetNum(1); Rig.Saddle[0] = Laid(Row.data() + 291 * 12); float M[12]; Collar = Body.Collar(M) ? Laid(M) : Rig.Saddle[0];
	}
}

bool AStrandBattle::OpenBeast(int32 S, const FString& Name)
{
	FString Text; TArray<uint8> Raw; const FString Base = FPaths::ProjectContentDir() / TEXT("StrandData") / Name; const FStrandRig& From = DragonRigs[S];
	if (!FFileHelper::LoadFileToString(Text, *(Base + TEXT(".sbone"))) || !FFileHelper::LoadFileToArray(Raw, *(Base + TEXT(".sanim")))) { UE_LOG(LogTemp, Warning, TEXT("%s.sbone is missing: this dragon can only fly. Run tools/dragonkit/beast_rig.py."), *Name); return false; }
	std::vector<FBeastClip> Clips; for (const FStrandClip& C : From.Clips) Clips.push_back({std::string(TCHAR_TO_ANSI(*C.Name)), int(C.First), int(C.Last), C.Seconds});
	const int64 Floats = int64(From.Rows) * From.Joints * 12, Head = 16 + 28 * From.Clips.Num(); if (Raw.Num() < Head + Floats * int64(sizeof(float))) return false; std::vector<float> Rows(static_cast<size_t>(Floats)); FMemory::Memcpy(Rows.data(), Raw.GetData() + Head, SIZE_T(Floats) * sizeof(float));
	if (!Beasts[S].Load(std::string(TCHAR_TO_ANSI(*Text)), Clips, Rows.data(), From.Rows, From.Joints)) { UE_LOG(LogTemp, Warning, TEXT("%s.sbone does not belong to this dragon's model: it can only fly. Run tools/dragonkit/beast_rig.py again."), *Name); return false; }
	Live[S].Open(this, From.Joints); Keep.Add(Live[S].Rig.Bones); return true;
}
void AStrandBattle::BindBeasts()
{
	Ask = {}; AllClaws.clear(); if (!bBeasts) return;
	for (int32 S = 0; S < 2; ++S) { Claws[S].Bind(Dragons[S].Get(), &Beasts[S], Beasts[S].Long); AllClaws.push_back(&Claws[S]); }
	BeastField = FieldOf(*Sim); BeastOffer = 0; OfferClock = 0.f;
}
// the buttons only a rider has. Both are kept until the next step, so that a press is never lost
void AStrandBattle::AskBeast(const APlayerController& PC)
{
	Ask.bBite |= PC.WasInputKeyJustPressed(EKeys::E) || PC.WasInputKeyJustPressed(EKeys::MiddleMouseButton) || (!bOrbit && PC.WasInputKeyJustPressed(EKeys::Gamepad_RightShoulder));
	Ask.bLand |= PC.WasInputKeyJustPressed(EKeys::F) || PC.WasInputKeyJustPressed(EKeys::SpaceBar) || PC.WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
}
void AStrandBattle::StepBeast(int32 S, float Dt, bool bRider)
{
	// In the siege the story flies the other dragon. It is prey only once it has turned on its own side, and then it can be bitten but not held.
	if (Story) { FClaws& Other = Claws[1 - S]; const FMountState& M = Story->Sky[1 - S]; Other.bLed = true; Other.bOut = !M.Flying || M.Allegiance == S; Other.Notes.clear(); }
	FDragon& D = *Dragons[S]; FDragon& Foe = *Dragons[1 - S]; const bool bMine = bRider && Hero().Side == S; FClawInput In;
	if (bMine) { In = Ask; In.bPlayer = In.bOwn = true; Ask.bBite = Ask.bLand = false;
		// for the screen: is there something for the landing button to do?
		OfferClock -= Dt; const EStance Now = Claws[S].Stance; if (Now != EStance::Air) BeastOffer = Now == EStance::Ground ? 2 : 0; else if (OfferClock <= 0.f) { FVec Room; OfferClock = 0.3f; BeastOffer = D.Down <= 0.f && D.Pos.Y - HeightAt(D.Pos.X, D.Pos.Z) < 45.f && Claws[S].CanLand(BeastField, Room) ? 1 : 0; }
	}
	else In = Claws[S].Think(Dt, BeastField, AllClaws, [&](FVec& Where) {
		// the nearest company worth landing among, and of two alike the one the player can see
		const FVec Seen{float(Eye.X) / 100.f, 0, float(Eye.Y) / 100.f}; float Best = 420.f; for (const FCompany& U : Sim->Companies) if (U.Side != S && U.State < EState::Rout && U.Alive > 30 && !(Sim->Engines && Sim->Engines->Danger({U.X, HeightAt(U.X, U.Z) + 25.f, U.Z}, S) > 0.3f)) { const float L = std::hypot(U.X - D.Pos.X, U.Z - D.Pos.Z) + 0.5f * std::min(400.f, std::hypot(U.X - Seen.X, U.Z - Seen.Z)); if (L < Best) { Best = L; Where = {U.X, HeightAt(U.X, U.Z), U.Z}; } }
		return Best < 420.f; }, D.Fighting() || Sim->Time < 60.f);
	Claws[S].Step(Dt, In, BeastField, AllClaws, [&](const FClawInput& How) {
		if (How.bOwn) D.Fly(*Sim, Dt, How.WantYaw, How.WantPitch, How.Throttle, How.bFire, bMine); else D.Pilot(*Sim, Dt, Foe, bRider); },
		[&](bool bFire) { D.Breathe(*Sim, Dt, bFire, bMine); if (!bMine) D.Scald(Foe, Dt); });
}
void AStrandBattle::ShowBeasts(float Dt, bool bRider)
{
	for (int32 S = 0; S < 2; ++S)
	{
		FClaws& C = Claws[S]; const bool bMine = bRider && Hero().Side == S, bTheirs = bRider && !bMine; C.bRidden = bMine && bFirstPerson && !InspectingMount(); C.Show(Dt, BeastField); Live[S].Set(C.Body);
		const ESound Roar = S ? ESound::RoarRust : ESound::RoarPale;
		for (const FClawNote& N : C.Notes)
		{
			const float Far = FVector::Dist(ToUnreal(N.At.X, N.At.Y, N.At.Z), Eye) / 100.f, Felt = N.Force * FMath::Clamp(1.3f - Far / 70.f, 0.f, 1.f); Effects.Claw(*Sim, N, C.Length); if (bMine && N.Kills > 0) { MarkKind = 1; MarkLeft = 0.2f; }
			switch (N.What)
			{
			case EClawEvent::Touchdown: Sound.Ask(ESound::Fall, N.At, 1.6f); Sound.Ask(ESound::ClashHeavy, N.At, 0.35f); Shake = FMath::Max(Shake, 0.55f * Felt); break;
			case EClawEvent::Step: Sound.Ask(ESound::Fall, N.At, 0.45f + 0.5f * N.Force); Shake = FMath::Max(Shake, 0.10f * Felt); break;
			case EClawEvent::Leap: Sound.Ask(S ? ESound::FlapRust : ESound::FlapPale, N.At, 1.f); Shake = FMath::Max(Shake, 0.18f * Felt); break;
			case EClawEvent::Snap: Sound.Ask(ESound::Shield, N.At, 1.1f); break;
			case EClawEvent::Bite:
				Sound.Ask(ESound::Flesh, N.At, 1.8f); Sound.Ask(ESound::Armor, N.At, 0.7f); Shake = FMath::Max(Shake, 0.45f * Felt); if (C.Prey) Sound.Ask(S ? ESound::RoarPale : ESound::RoarRust, N.At, 1.f, 0.12f); if (bMine) { MarkKind = 1; MarkLeft = 0.3f; if (Story && C.Prey && Story->Stage == 8) Story->Passed = true; }
				if (C.Prey && bTheirs) { Say(FString::Printf(TEXT("%s has you in its jaws"), ANSI_TO_TCHAR(DragonNames[S])), 1.6f); DragonHurt = 0.6f; } break;
			case EClawEvent::LetGo: Sound.Ask(Roar, N.At, 0.9f, 0.1f); break;
			case EClawEvent::Pierced: Sound.Ask(Roar, N.At, 1.f); Sound.Ask(ESound::ArrowWood, N.At, 1.6f); if (bMine) { Shake = FMath::Max(Shake, 0.5f); DragonHurt = 0.6f; } break;
			case EClawEvent::NoRoom: if (bMine) Say(TooHighToLand(S) ? TEXT("Too high to land. Come lower") : TEXT("No room to land here"), 1.8f); break;
			}
		}
	}
}
bool AStrandBattle::TooHighToLand(int32 S) const { const FVec& P = Dragons[S]->Pos; return P.Y - HeightAt(P.X, P.Z) > ClawTuning.LandFrom; }
