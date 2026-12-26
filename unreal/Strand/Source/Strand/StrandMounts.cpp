// The dragons in the game: loads their skeletons, tells Core/StrandClaws what the player asks and what the field is like, and turns what happens into
// sound, dust, blood and words. If a skeleton is missing or does not fit its .sanim, the dragons fly by their clips as before and cannot land or bite.
#include "StrandMounts.h"
#include "StrandBattle.h"
#include "Core/StrandCloud.h"
#include "Core/StrandGround.h"
#include "Core/StrandScorpion.h"
#include "Components/InstancedStaticMeshComponent.h"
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
	const std::vector<float>& Row = Body.Rows(); if (!Fill(Row.data(), int32(Row.size()))) return;
	if (Rig.Joints == 310 || Rig.Joints == 297)      // the saddle, as LoadRig finds it in the clips
	{
		Rig.Saddle.SetNum(1); Rig.Saddle[0] = Laid(Row.data() + 291 * 12); float M[12]; Collar = Body.Collar(M) ? Laid(M) : Rig.Saddle[0];
	}
}

bool FStrandLiveRig::Fill(const float* Row, int32 Count)
{
	if (!Rig.Bones || Count * 2 != Rig.Poses.Num()) return false;
	const uint32 Bytes = uint32(Count * sizeof(float)); float* Poses = Rig.Poses.GetData();
	FMemory::Memcpy(Poses + Count, bKnown ? Poses : Row, Bytes); FMemory::Memcpy(Poses, Row, Bytes); bKnown = true;
	float* Copy = new float[Count * 2]; FMemory::Memcpy(Copy, Poses, Bytes * 2);
	Rig.Bones->UpdateTextureRegions(0, 1, &Region, Bytes, 16, reinterpret_cast<uint8*>(Copy), [](uint8* Data, const FUpdateTextureRegion2D*) { delete[] reinterpret_cast<float*>(Data); });
	return true;
}

// ---------------------------------------------------------------- the riders
bool FStrandSeat::Load(const FString& File)
{
	Joints.Reset(); TArray<FString> Lines; if (!FFileHelper::LoadFileToStringArray(Lines, *File)) return false;
	for (const FString& Line : Lines)
	{
		TArray<FString> Words; if (Line.ParseIntoArrayWS(Words) != 16) continue;
		if (FCString::Atoi(*Words[0]) != Joints.Num()) return false;
		FJoint J; J.A = FCString::Atoi(*Words[1]); J.B = FCString::Atoi(*Words[2]); J.Share = FCString::Atof(*Words[3]);
		if (J.A < 0 || J.A >= Riders || J.B < 0 || J.B >= Riders) return false;
		for (int32 K = 0; K < 12; ++K) J.M[K] = FCString::Atof(*Words[4 + K]);
		Joints.Add(J);
	}
	return Joints.Num() > 17;
}
void FStrandSeat::Pose(const float* Dragon, TArray<float>& Out) const
{
	Out.SetNumUninitialized(Joints.Num() * 12);
	for (int32 I = 0; I < Joints.Num(); ++I)
	{
		const FJoint& J = Joints[I]; const float* A = Dragon + (First + J.A) * 12; const float* B = Dragon + (First + J.B) * 12; float* To = Out.GetData() + I * 12;
		for (int32 R = 0; R < 3; ++R)
		{
			float C[4]; for (int32 K = 0; K < 4; ++K) C[K] = FMath::Lerp(A[R * 4 + K], B[R * 4 + K], J.Share);
			for (int32 K = 0; K < 4; ++K) To[R * 4 + K] = C[0] * J.M[K] + C[1] * J.M[4 + K] + C[2] * J.M[8 + K] + (K == 3 ? C[3] : 0.f);
		}
	}
}
void AStrandBattle::BuildRiders()
{
	// They need the full skeleton, which has the rider's joints, and a body that is posed here and not by a clip in the material.
	const FString Data = FPaths::ProjectContentDir() / TEXT("StrandData"); if (!bBeasts || !RiderSeat.Load(Data / TEXT("rider_seat.txt"))) return;
	for (int32 S = 0; S < 2; ++S)
	{
		FStrandRiderLook& Look = RiderLooks[S]; if (DragonRigs[S].Joints != FStrandSeat::First + FStrandSeat::Riders) continue;
		const int32 Who = S * 4 + 3; const FString Army = S ? TEXT("levy_swordsman") : TEXT("wardens_swordsman");
		Look.Body.Open(this, RiderSeat.Joints.Num()); Keep.Add(Look.Body.Rig.Bones);
		const FBeastRoom Most; const float Long = Beasts[S].Long; const FBox Room(ToUnreal(Most.Low.X, Most.Low.Y, Most.Low.Z) * Long, ToUnreal(Most.High.X, Most.High.Y, Most.High.Z) * Long);
		auto Part = [&](FStrandPool& Pool, const FString& File, UMaterialInstanceDynamic* Mat)
		{
			UStaticMesh* Mesh = StrandAssets::LoadMesh(this, {File + TEXT(".smesh")}, Mat); if (!Mesh) return false;
			Keep.Add(Mesh); StrandAssets::Contain(Mesh, Room); MakePool(Pool, Mesh, Mat, 1, true, 7)->SetBoundsScale(2.f); Pool.bCarried = true; return true;
		};
		auto Own = [Who](const TCHAR* Name) { return FString::Printf(TEXT("hero_%d_%s"), Who, Name); };
		const FStrandRig& Rig = Look.Body.Rig;
		UMaterialInstanceDynamic* Skin = Skinned(FString::Printf(TEXT("FaceHero%d"), Who), Rig, false); Skin->SetScalarParameterValue(TEXT("Helmet"), 0.f); Skin->SetScalarParameterValue(TEXT("HeroLook"), float(Who+1));
		UMaterialInstanceDynamic* Steel = Skinned(TEXT("Close"), Rig, false, false, true); UMaterialInstanceDynamic* Cloth = Skinned(TEXT("HeroCloth"), Rig, false);
		bool bAll = Part(Look.Parts[0], Own(TEXT("coat")), Skinned(S ? TEXT("Levy") : TEXT("Wardens"), Rig, false));
		bAll = bAll && Part(Look.Parts[1], Army + TEXT("_hands"), Steel) && Part(Look.Parts[2], Own(TEXT("armour")), Steel);
		bAll = bAll && Part(Look.Parts[3], Own(TEXT("dress")), Cloth) && Part(Look.Parts[4], Own(TEXT("cape")), Cloth) && Part(Look.Parts[5], Own(TEXT("head")), Skin);
		UMaterialInstanceDynamic* Leather = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_StrandProp")), this); Keep.Add(Leather);
		for (const TCHAR* Kind : {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")}) Leather->SetTextureParameterValue(Kind, StrandAssets::Texture(FString(TEXT("T_Close_")) + Kind));
		if (UStaticMesh* Mesh = bAll ? StrandAssets::LoadMesh(this, {FString(TEXT("rider_saddle.smesh"))}, Leather) : nullptr)
		{
			Keep.Add(Mesh); MakePool(Look.Saddle, Mesh, Leather, 1, true); Look.Saddle.bCarried = true; Look.bReady = true;
		}
	}
}
// False when the supplied knight is to be drawn in his place, as he is from far away.
bool AStrandBattle::ShowRider(int32 S, const FVector& Spot, const FQuat& Turn, bool bUnseen)
{
	FStrandRiderLook& Look = RiderLooks[S]; if (!Look.bReady) return false;
	const FStrandPool& Knight = DragonPools[S][2]; const bool bKnight = Knight.Mesh && Knight.Mesh->GetStaticMesh();
	const bool bNear = !bKnight || FVector::DistSquared(Spot, Eye) < FMath::Square(14000.0);
	if (bNear && !bUnseen)
	{
		TArray<float> Pose; RiderSeat.Pose(Live[S].Rig.Poses.GetData(), Pose); Look.Body.Fill(Pose.GetData(), Pose.Num());
		// one pose, his army's own arms, no turn of his own, neither tall nor broad (1), unhurt, wholly there
		const float V[7] = {0.f, 0.f, 0.f, 0.f, 1.f, 0.f, 1.f};
		const bool bAway = S == 1 && Fighter && HeroIndex == 7;      // in the siege he has left his mount
		if (!bAway) for (FStrandPool& Pool : Look.Parts) Pool.Add(Spot, V, Turn);
		const FTransform Sits = SeatOf(S); const float None[6] = {}; Look.Saddle.Add(Spot + Turn.RotateVector(Sits.GetTranslation()), None, Turn * Sits.GetRotation());
	}
	HideRider(S);
	return bNear;
}
void AStrandBattle::HideRider(int32 S) { for (FStrandPool& Pool : RiderLooks[S].Parts) Pool.Flush(); RiderLooks[S].Saddle.Flush(); }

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
// the buttons only a rider has. All are kept until the next step, so that a press is never lost
void AStrandBattle::AskBeast(const APlayerController& PC)
{
	Ask.bBite |= PC.WasInputKeyJustPressed(EKeys::E) || PC.WasInputKeyJustPressed(EKeys::MiddleMouseButton) || (!bOrbit && PC.WasInputKeyJustPressed(EKeys::Gamepad_RightShoulder));
	Ask.bClaw |= PC.WasInputKeyJustPressed(EKeys::Q) || (!bOrbit && PC.WasInputKeyJustPressed(EKeys::Gamepad_LeftShoulder));
	Ask.bLand |= PC.WasInputKeyJustPressed(EKeys::F) || PC.WasInputKeyJustPressed(EKeys::SpaceBar) || PC.WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
}
void AStrandBattle::StepBeast(int32 S, float Dt, bool bRider)
{
	// In the siege the story flies the other dragon. It is prey only once it has turned on its own side, and then it can be bitten but not held.
	if (Story) { FClaws& Other = Claws[1 - S]; const FMountState& M = Story->Sky[1 - S]; Other.bLed = true; Other.bOut = !M.Flying || M.Allegiance == S; Other.Notes.clear(); }
	FDragon& D = *Dragons[S]; FDragon& Foe = *Dragons[1 - S]; const bool bMine = bRider && Hero().Side == S; FClawInput In;
	if (bMine) { In = Ask; In.bPlayer = In.bOwn = true; Ask.bBite = Ask.bClaw = Ask.bLand = false;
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
			case EClawEvent::Touchdown: Sound.Ask(ESound::DragonLand, N.At); Shake = FMath::Max(Shake, 0.55f * Felt); break;
			case EClawEvent::Step: Sound.Ask(ESound::DragonStep, N.At, 0.45f + 0.5f * N.Force); Shake = FMath::Max(Shake, 0.10f * Felt); break;
			case EClawEvent::Leap: Sound.Ask(S ? ESound::FlapRust : ESound::FlapPale, N.At, 1.f); Shake = FMath::Max(Shake, 0.18f * Felt); break;
			case EClawEvent::Snap: Sound.Ask(ESound::DragonSnap, N.At); break;
			case EClawEvent::Bite:
				Sound.Ask(ESound::DragonBite, N.At); Shake = FMath::Max(Shake, 0.45f * Felt); if (C.Prey) Sound.Ask(S ? ESound::RoarPale : ESound::RoarRust, N.At, 1.f, 0.12f); if (bMine) { MarkKind = 1; MarkLeft = 0.3f; if (Story && C.Prey && Story->Stage == 8) Story->Passed = true; }
				if (C.Prey && bTheirs) { Say(FString::Printf(TEXT("%s has you in its jaws"), ANSI_TO_TCHAR(DragonNames[S])), 1.6f); DragonHurt = 0.6f; } break;
			case EClawEvent::Rake:
			{
				const bool bBeast = N.Kills == 0 && C.Rival(); Sound.Ask(ESound::DragonBite, N.At, bBeast ? 0.9f : 0.6f); Shake = FMath::Max(Shake, 0.40f * Felt); if (!bBeast) { Sound.Ask(ESound::Cry, N.At); break; }
				Sound.Ask(S ? ESound::RoarPale : ESound::RoarRust, N.At, 0.9f, 0.1f); if (bMine) { MarkKind = 1; MarkLeft = 0.3f; if (Story && Story->Stage == 8) Story->Passed = true; } if (bTheirs) { Say(FString::Printf(TEXT("%s tears at you with its claws"), ANSI_TO_TCHAR(DragonNames[S])), 1.6f); DragonHurt = 0.6f; } break;
			}
			case EClawEvent::Swipe: Sound.Ask(ESound::SwingHeavy, N.At, 1.4f); break;
			case EClawEvent::Seize: Sound.Ask(ESound::ClashHeavy, N.At, 0.7f); Sound.Ask(ESound::Cry, N.At, 1.2f, 0.1f); Shake = FMath::Max(Shake, 0.18f * Felt); if (bMine) { MarkKind = 1; MarkLeft = 0.3f; } break;
			case EClawEvent::Drop: Sound.Ask(ESound::Cry, N.At, 1.2f); break;
			case EClawEvent::LetGo: Sound.Ask(Roar, N.At, 0.9f, 0.1f); break;
			case EClawEvent::Pierced: Sound.Ask(Roar, N.At, 1.f); Sound.Ask(ESound::ArrowWood, N.At, 1.6f); if (bMine) { Shake = FMath::Max(Shake, 0.5f); DragonHurt = 0.6f; } break;
			case EClawEvent::NoRoom: if (bMine) Say(TooHighToLand(S) ? TEXT("Too high to land. Come lower") : TEXT("No room to land here"), 1.8f); break;
			}
		}
	}
}
bool AStrandBattle::Carrying() const { return bBeasts && !Fighter && Claws[Hero().Side].Carrying(); }
bool AStrandBattle::TooHighToLand(int32 S) const { const FVec& P = Dragons[S]->Pos; return P.Y - HeightAt(P.X, P.Z) > ClawTuning.LandFrom; }
