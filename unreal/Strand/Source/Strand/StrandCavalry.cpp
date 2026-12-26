#include "StrandCavalry.h"
#include "Core/StrandTown.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Core/StrandFaces.h"
#include "Core/StrandFigure.h"
#include "Core/StrandHouses.h"
#include "Core/StrandTrail.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace Strand;

namespace
{
constexpr float BodyRange[3] = {13.f, 38.f, 100.f}, ManNear = 10.f, ManMiddle = 27.f, ManFar[2] = {60.f, 150.f}, HairEnds = 260.f;      // metres
struct FCoat { const TCHAR* Name; int32 Build; FLinearColor Hair; };      // tools/horse: coat.py, builds.py, and TINTS in hair.py
const TCHAR* const BuildNames[3] = {TEXT("courser"), TEXT("lean"), TEXT("draft")};
const FCoat CoatList[12] = {
	{TEXT("Bay"), 0, {.022f, .017f, .015f}}, {TEXT("DarkBay"), 0, {.018f, .014f, .013f}}, {TEXT("Black"), 0, {.018f, .016f, .016f}}, {TEXT("Grey"), 0, {.24f, .235f, .23f}}, {TEXT("White"), 1, {.44f, .41f, .36f}}, {TEXT("Chestnut"), 1, {.18f, .075f, .032f}},
	{TEXT("RoughBay"), 2, {.030f, .021f, .017f}}, {TEXT("IronGrey"), 0, {.050f, .047f, .047f}}, {TEXT("FleaGrey"), 1, {.040f, .037f, .037f}}, {TEXT("DraftGrey"), 2, {.62f, .55f, .43f}}, {TEXT("Dun"), 2, {.026f, .019f, .015f}}, {TEXT("Palomino"), 0, {.60f, .49f, .31f}}};
const TCHAR* const KitFiles[5] = {TEXT("harness"), TEXT("harness"), TEXT("scales"), TEXT("plate"), TEXT("silver")};
const TCHAR* const KitSets[5] = {TEXT("HorseBlacks"), TEXT("HorseGreens"), TEXT("HorseBlacks"), TEXT("HorsePlate"), TEXT("HorseGreens")};
const TCHAR* const KindFiles[6] = {TEXT("wardens_swordsman"), TEXT("wardens_spearman"), TEXT("wardens_archer"), TEXT("levy_swordsman"), TEXT("levy_spearman"), TEXT("levy_archer")};
const int32 FolkFaces[8] = {17, 3, 6, 18, 13, 1, 10, 5};
// when each hoof comes down, as a part of the clip: near fore, off fore, near hind, off hind
constexpr float Beat[6][4] = {{0, 0, 0, 0}, {.18f, .67f, .94f, .42f}, {.43f, .90f, .90f, .43f}, {.22f, .50f, .89f, .17f}, {.29f, .43f, .93f, .01f}, {.50f, .02f, .91f, .41f}};
constexpr float HoofX[4] = {.15f, -.15f, .14f, -.14f}, HoofZ[4] = {.55f, .55f, -.86f, -.86f};

FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }
float Wrap(float A) { return FMath::UnwindRadians(A); }
uint32 Look(int32 I) { uint32 S = uint32(I + 1) * 0x9e3779b9u; S = (S ^ (S >> 16)) * 0x85ebca6bu; return S ^ (S >> 13); }
// from the horse's own space to the battle's
FVec Out(FV3 P, float X, float Y, float Z, float Yaw) { const float S = FMath::Sin(Yaw), C = FMath::Cos(Yaw); return {X + P.X * C + P.Z * S, Y + P.Y, Z - P.X * S + P.Z * C}; }
void Send(UTexture2D* To, const TArray<float>& From, int32 Joints, int32 First, int32 Rows)
{
	if (!Rows) return; const uint32 Pitch = Joints * 12 * sizeof(float); auto* Region = new FUpdateTextureRegion2D(0, First, 0, 0, Joints * 3, Rows); uint8* Data = static_cast<uint8*>(FMemory::Malloc(Rows * Pitch)); FMemory::Memcpy(Data, From.GetData() + First * Joints * 12, Rows * Pitch);
	To->UpdateTextureRegions(0, 1, Region, Pitch, 16, Data, [](uint8* D, const FUpdateTextureRegion2D* R) { FMemory::Free(D); delete R; });
}
void Palette(FStrandRig& Rig, int32 Joints, int32 Rows)
{
	Rig.Joints = Joints; Rig.Rows = Rows; UTexture2D* T = UTexture2D::CreateTransient(Joints * 3, Rows, PF_A32B32G32R32F); T->SRGB = false; T->Filter = TF_Bilinear; T->AddressX = T->AddressY = TA_Clamp; T->NeverStream = true; T->CompressionSettings = TC_HDR_F32;
	void* Data = T->GetPlatformData()->Mips[0].BulkData.Lock(LOCK_READ_WRITE); FMemory::Memzero(Data, int64(Joints) * 3 * Rows * 16); T->GetPlatformData()->Mips[0].BulkData.Unlock(); T->UpdateResource(); Rig.Bones = T;
}
}

UMaterialInstanceDynamic* FStrandCavalry::Skin(AStrandBattle& Game, const TCHAR* Surface, const FString& Set, const FStrandRig& Rig)
{
	auto* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(Surface), &Game); Game.Keep.Add(M);
	M->SetTextureParameterValue(TEXT("Bones"), Rig.Bones); M->SetScalarParameterValue(TEXT("BoneColumns"), float(Rig.Joints * 3)); M->SetScalarParameterValue(TEXT("BoneRows"), float(Rig.Rows));
	M->SetScalarParameterValue(TEXT("TrailRows"), float(Most));      // the lower half of both palettes: a frame ago
	if (!Set.IsEmpty()) for (const TCHAR* Kind : {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")}) {
        // All coats share the normal and ORM maps. Each has its own base colour.
        if (Set==TEXT("Horse") && FCString::Strcmp(Kind,TEXT("BaseColor"))==0) continue;
        if (UTexture2D* T = StrandAssets::Texture(FString::Printf(TEXT("T_%s_%s"), *Set, Kind))) M->SetTextureParameterValue(Kind, T);
    }
	return M;
}

void FStrandCavalry::Open(AStrandBattle& Game)
{
	const FString Folder = FPaths::ProjectContentDir() / TEXT("StrandData"); TArray<uint8> Raw;
	if (!FFileHelper::LoadFileToArray(Raw, *(Folder / TEXT("horse.sanim")), FILEREAD_Silent) || Raw.Num() < 16 || FMemory::Memcmp(Raw.GetData(), "SANM", 4)) { UE_LOG(LogTemp, Warning, TEXT("There are no horses: run tools/horse/bake.py.")); return; }
	uint32 Head[3]; FMemory::Memcpy(Head, Raw.GetData() + 4, 12); const int64 Start = 16 + int64(Head[1]) * 28, Count = int64(Head[0]) * Head[2] * 12;
	if (Head[0] != HorseRig::Joints || Head[1] != uint32(EHorseMove::Count) || Raw.Num() < Start + Count * 4) { UE_LOG(LogTemp, Warning, TEXT("horse.sanim does not fit this version of the game.")); return; }
	for (uint32 I = 0; I < Head[1]; ++I) { uint32 R[2]; FMemory::Memcpy(R, Raw.GetData() + 16 + I * 28 + 16, 8); Clips.First[I] = float(R[0]); Clips.Last[I] = float(R[1]); }
	Rows.Poses.SetNumUninitialized(Count); FMemory::Memcpy(Rows.Poses.GetData(), Raw.GetData() + Start, Count * 4); Clips.Poses = Rows.Poses.GetData();
	Palette(Horses, HorseRig::Joints, Most * 2); Palette(Riders, Men, Most * 2); Game.Keep.Add(Horses.Bones); Game.Keep.Add(Riders.Bones); HorseMats.SetNumZeroed(Most * 2 * HorseRig::Joints * 12); RiderMats.SetNumZeroed(Most * 2 * Men * 12); HorseLast.SetNumZeroed(Most * HorseRig::Joints * 12); RiderLast.SetNumZeroed(Most * Men * 12);

	auto Load = [&](const FString& Name, UMaterialInterface* M) { UStaticMesh* Mesh = StrandAssets::LoadMesh(&Game, {Name + TEXT(".smesh")}, M); if (Mesh) Game.Keep.Add(Mesh); return Mesh; };
	auto Pool = [&](FStrandPool& P, UStaticMesh* Mesh, UMaterialInterface* M, int32 Number, bool bShadow) { auto* C = Game.MakePool(P, Mesh, M, Number, bShadow); C->SetBoundsScale(1.7f); C->bForceMipStreaming = true; C->SetVisibility(false); };
	bReady = true; const int32 Number[4] = {12, 30, 40, 40};
	UStaticMesh *Bodies[3][4], *Manes[3][3], *Tails[3][3];
	for (int32 B = 0; B < Builds; ++B)
	{
		const FString Name = FString(TEXT("horse_")) + BuildNames[B]; UMaterialInterface* Any = StrandAssets::Material(TEXT("M_StrandHorse"));
		for (int32 L = 0; L < BodyLods; ++L) bReady &= (Bodies[B][L] = Load(FString::Printf(TEXT("%s_body%d"), *Name, L), Any)) != nullptr;
		for (int32 L = 0; L < Lods; ++L) { bReady &= (Manes[B][L] = Load(FString::Printf(TEXT("%s_mane%d"), *Name, L), Any)) != nullptr; bReady &= (Tails[B][L] = Load(FString::Printf(TEXT("%s_tail%d"), *Name, L), Any)) != nullptr; }
	}
	if (!bReady) { UE_LOG(LogTemp, Warning, TEXT("A horse's mesh is missing: there are no horses. Run tools/horse/bake.py.")); return; }
	for (int32 C = 0; C < Coats; ++C)
	{
		const FCoat& Q = CoatList[C]; auto* Hide = Skin(Game, TEXT("M_StrandHorse"), TEXT("Horse"), Horses); auto* Hair = Skin(Game, TEXT("M_StrandHorseHair"), FString(), Horses); Hair->SetVectorParameterValue(TEXT("Tint"), Q.Hair);
		if (UTexture2D* T = StrandAssets::Texture(FString::Printf(TEXT("T_Horse%s_BaseColor"), Q.Name))) Hide->SetTextureParameterValue(TEXT("BaseColor"), T);
		for (int32 L = 0; L < BodyLods; ++L) Pool(Body_[C][L], Bodies[Q.Build][L], Hide, Number[L], L < 3);
		for (int32 L = 0; L < Lods; ++L) { Pool(Mane[C][L], Manes[Q.Build][L], Hair, Number[L], L == 0); Pool(Tail[C][L], Tails[Q.Build][L], Hair, Number[L], L < 2); }
	}
	for (int32 K = 0; K < Kits; ++K)
	{
		auto* Metal = Skin(Game, TEXT("M_StrandHorseTack"), KitSets[K], Horses);
		for (int32 B = 0; B < Builds; ++B) for (int32 L = 0; L < Lods; ++L) if (UStaticMesh* Mesh = Load(FString::Printf(TEXT("horse_%s_%s%d"), BuildNames[B], KitFiles[K], L), Metal)) Pool(Tack[K][B][L], Mesh, Metal, L ? 50 : 14, L < 2);
	}
	for (int32 K = 0; K < 6; ++K) OpenKind(Game, K);
	for (int32 I = 0; I < 8; ++I)
	{
		const FStrandHeroLook& Look = Game.HeroLooks[I]; if (!Look.Ready) continue;
		auto Own = [&](FStrandPool& P, const FStrandPool& From, UMaterialInterface* M) { auto* Made = Game.MakePool(P, From.Mesh->GetStaticMesh(), M, 1, false, 7); Made->SetBoundsScale(2.6f); Made->SetVisibility(false); };
		auto* Face = Skin(Game, TEXT("M_StrandPortrait"), FString::Printf(TEXT("FaceHero%d"), I), Riders); Face->SetScalarParameterValue(TEXT("Helmet"), FStrandHeroLook::Helmeted(I) ? 1.f : 0.f); Face->SetScalarParameterValue(TEXT("HeroLook"), float(I+1)); Own(HeroHead[I], Look.Head, Face);
		Own(HeroArmour[I], Look.Armour, Skin(Game, TEXT("M_FirstPersonSteel"), TEXT("Close"), Riders)); if (Look.HasDress) Own(HeroDress[I], Look.Dress, Skin(Game, TEXT("M_StrandCloth"), TEXT("HeroCloth"), Riders));
	}
}

// The soldiers' own meshes, bound to the riders' poses
void FStrandCavalry::OpenKind(AStrandBattle& Game, int32 K)
{
	if (Game.KindCrowds[K].IsEmpty()) return; const FStrandCrowd& C = Game.Crowds[Game.KindCrowds[K][0]]; FKind& To = Kinds[K]; const bool bBow = K % 3 == 2; const int32 Close = bBow ? 2 : 8; const TCHAR* Army = K < 3 ? TEXT("Wardens") : TEXT("Levy");
	auto Again = [&](FStrandPool& P, const FStrandPool& From, UMaterialInterface* M, int32 Number, bool bShadow, int32 Floats)
	{
		if (!From.Mesh || !From.Mesh->GetStaticMesh()) return false; auto* Made = Game.MakePool(P, From.Mesh->GetStaticMesh(), M, Number, bShadow, Floats); Made->SetBoundsScale(2.6f); Made->bForceMipStreaming = true; Made->SetVisibility(false); return true;
	};
	auto* Crowd = Skin(Game, TEXT("M_StrandSkinned"), C.HasSuits ? FString::Printf(TEXT("%sCrowd"), Army) : FString(Army), Riders); if (C.HasSuits) Crowd->SetScalarParameterValue(TEXT("Atlas"), 1.f);
	To.Suits = C.HasSuits ? 3 : 1; To.bOn = true;
	for (int32 L = 0; L < 3; ++L) for (int32 V = 0; V < To.Suits; ++V) To.bOn &= Again(To.Far[L][V], C.Pools[L][V], Crowd, bBow ? 2 : 30, L < 2, 6);
	To.bOn &= Again(To.Last, C.Pools[3][0], Crowd, bBow ? 2 : 60, false, 6);
	if (Again(To.Shade, C.Pools[1][0], Crowd, 40, true, 6)) { To.Shade.Mesh->SetCastHiddenShadow(true); To.Shade.Mesh->SetHiddenInGame(true); }
	auto Dress = [&](FParts& P, const FStrandPool& Coat, const FStrandPool& Kit, const FStrandPool* Boards, const FStrandPool* Armour, const FStrandPool* Heads, int32 Number)
	{
		auto* Cloth = Skin(Game, TEXT("M_StrandCloth"), Army, Riders); auto* Steel = Skin(Game, TEXT("M_FirstPersonSteel"), TEXT("Close"), Riders); P.bBoards = C.HasBoards;
		bool bAll = Again(P.Coat, Coat, Cloth, Number, false, 7) && Again(P.Kit, Kit, Steel, Number, false, 7);
		for (int32 I = 0; I < 4 && C.HasBoards; ++I) bAll &= Again(P.Boards[I], Boards[I], Cloth, Number, false, 7);
		for (int32 I = 0; I < 3; ++I) bAll &= Again(P.Armour[I], Armour[I], Steel, Number, false, 7);
		for (int32 I = 0; I < Folk; ++I) bAll &= Again(P.Head[I], Heads[FolkFaces[I]], Skin(Game, TEXT("M_StrandPortrait"), FString::Printf(TEXT("Face%02d"), FolkFaces[I]), Riders), Number, false, 7);
		P.bOn = bAll;
	};
	if (C.Detailed && Game.HasHeads) Dress(To.Near, C.Coat, C.Kit, C.Boards, C.Armour, Game.Heads, Close);
	if (C.HasMiddle && Game.HasHeads) Dress(To.Middle, C.Middle[0].Coat, C.Middle[0].Kit, C.Middle[0].Boards, C.Middle[0].Armour, Game.MiddleHeads, bBow ? 2 : 16);
	auto* Inside = Skin(Game, TEXT("M_FirstPersonSteel"), TEXT("Close"), Riders);
	for (int32 I = 0; I < 3; ++I) if (UStaticMesh* Mesh = StrandAssets::LoadMesh(&Game, {FString::Printf(TEXT("%s_armour%d_ride.smesh"), KindFiles[K], I)}, Inside)) { Game.Keep.Add(Mesh); auto* P = Game.MakePool(To.Bare[I], Mesh, Inside, 1, false, 7); P->SetBoundsScale(3.f); P->bForceMipStreaming = true; P->SetVisibility(false); }
}

void FStrandCavalry::Muster(AStrandBattle& Game)
{
	bSaddled = bBody = bEyeKnown = false; Saddle = FSaddle{}; Rules.Reset(); if (!bReady) return;
	Rules = MakeUnique<FCavalry>(); Rules->Muster(60, Town::IsSiege() ? 948u : uint32(FMath::Rand()) + 1u);
    if (Town::IsSiege()) Rules->Riders.resize(60);
	const float Odds[2][12] = {{.22f, .20f, .10f, .05f, 0, .12f, .10f, .10f, .03f, .02f, .04f, .02f}, {.12f, .06f, .02f, .14f, .06f, .18f, .06f, .08f, .10f, .06f, .06f, .06f}};      // the blacks ride dark horses, the greens lighter ones
	for (FRider& R : Rules->Riders) { float Roll = FMath::Frac(R.Seed * 7.13f + .31f); R.Coat = R.Side == Attacker ? 2 : 4; if (!R.bLeader) for (int32 C = 0; C < Coats; ++C) if ((Roll -= Odds[R.Side == Attacker ? 0 : 1][C]) < 0.f) { R.Coat = C; break; } }
	HorseSteps.Init(FStep(), Most); RiderSteps.Init(FStep(), Most);
	const int32 N = int32(Rules->Riders.size()) + 1; check(N <= Most); Fallen.Reset(); Fallen.SetNum(N); Beats.Reset(); Beats.SetNum(N); Aims.Init(0.f, N); Moods.Init(0.f, N); for (FBeat& B : Beats) B.Snort = FMath::FRandRange(2.f, 25.f);
}

void FStrandCavalry::Play(AStrandBattle& Game, float Dt, const FHeroInput& In)
{
	FFighter& F = *Game.Fighter; FDragon& Foe = *Game.Dragons[1 - Game.Hero().Side];
	if (!bReady || !Rules) { F.Update(Dt, In, Foe); return; }
	if (!bSaddled) { bSaddled = true; Saddle.Muster(F, uint32(FMath::Rand()) + 1u); }
	FSaddleAsk Ask; Ask.bAhead = Game.bFirstPerson;
	if (auto* PC = UGameplayStatics::GetPlayerController(&Game, 0); PC && !Game.bDemo && !Game.bAwaitControl)
	{
		// a tap on Square is for the horse; held down it shows the places and buttons, see AStrandHUD
		const bool bDown = PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Left), bSquare = !bDown && Square > 0.f && Square < .25f; Square = bDown ? Square + Dt : 0.f;
		Ask.bMount = bSquare || PC->WasInputKeyJustPressed(EKeys::E); Ask.bWhistle = PC->WasInputKeyJustPressed(EKeys::H) || (bSquare && Saddle.Offer < 0 && !Saddle.Mounted());
		Ask.bBrake = PC->IsInputKeyDown(EKeys::LeftControl);
	}
	if (Game.bDemo && FParse::Param(FCommandLine::Get(), TEXT("StrandRide")))
	{      // an unattended ride: mounts, then goes round in wide turns at every gait
		const float T = Game.DemoClock; Ask.bWhistle = T > 1.f && T - Dt <= 1.f; Ask.bMount = T > 4.f && !Saddle.Mounted() && Saddle.Offer >= 0; FHeroInput Go; Go.Forward = T > 7.f ? 1.f : 0.f; Go.Right = T > 7.f ? .35f * FMath::Sin(T * .21f) : 0.f; Go.bRun = FMath::Fmod(T, 40.f) > 16.f; Go.bDodge = FMath::Fmod(T, 12.f) < Dt; Go.bAttack = FMath::Fmod(T, 3.f) < 1.f; Ask.bAhead = true;
		Saddle.Step(*Game.Sim, F, *Rules, Foe, Go, Ask, Dt);
	}
	else Saddle.Step(*Game.Sim, F, *Rules, Foe, In, Ask, Dt);
	if (Game.SpokenOrder != EOrder::None) Rules->GiveOrder(Game.SpokenOrder, Game.Hero().Side, F.Pos.X, F.Pos.Z, 130.f, 1e9f);

	const FVec Mouth{F.Pos.X, F.Pos.Y + 1.6f, F.Pos.Z}, Nose{Saddle.Horse.X, Saddle.Horse.Y + 1.8f, Saddle.Horse.Z};
	if (Saddle.bWhistled) { Game.Sound.Ask(ESound::Whistle, Mouth); Game.Sound.Ask(ESound::Neigh, Nose, .8f, .9f); }
	if (Saddle.bHurtHorse && Told <= 0.f) { Told = 2.5f; Game.Sound.Ask(ESound::Neigh, Nose, 1.f); } Told -= Dt;
	FFallen& Me = Fallen.Last();
	if (Saddle.bThrown || Saddle.bKilled)
	{      // out of the saddle with the speed the horse had
		FCombatant A = Body(Me, Game.Hero().Side); const float S = FMath::Sin(Saddle.Horse.Yaw), C = FMath::Cos(Saddle.Horse.Yaw), V = FMath::Max(1.f, Saddle.Horse.Speed); Me.Body.Start({S * V, 0, C * V}, Saddle.bThrown ? FVec{S * 110.f + C * 40.f, 70.f, C * 110.f - S * 40.f} : FVec{-S * 60.f + C * 90.f, 30.f, -C * 60.f - S * 90.f}, 1.35f);
		(void)A; bBody = Me.bDown = true; Game.Sound.Ask(ESound::Fall, Mouth, 1.f, .45f); if (Saddle.bThrown) { Game.Sound.Ask(ESound::Neigh, Nose, 1.f); Game.Say(TEXT("Your horse is down. Whistle for another"), 3.5f); } else Game.Say(TEXT("You have fallen. Another takes up your arms."), 4.4f);
	}
	if (bBody && !(Saddle.State == EMount::Thrown || F.Dead > 0.f)) { bBody = Me.bDown = false; Me.Body = FTumble{}; }
	// ride on for a while without touching the view and it settles behind the horse
	Idle = FMath::Abs(In.LookYaw) + FMath::Abs(In.LookPitch) > .0015f ? 0.f : Idle + Dt;
	if (Saddle.InSaddle() && !Game.bFirstPerson && Idle > 1.2f && Saddle.Horse.Speed > 2.f && !In.bAttack && !In.bGuard && FMath::Abs(In.Right) < .2f) F.LookYaw = Wrap(F.LookYaw + Wrap(Saddle.Horse.Yaw - F.LookYaw) * (1.f - FMath::Exp(-1.1f * Dt)));
	PosePlayer(Game, Dt);
}

FCombatant FStrandCavalry::Body(FFallen& F, int32 Side) const { FCombatant A{}; A.Id = 0; A.Role = Blade; A.Side = Side; A.Pos = F.At; A.Yaw = F.Yaw; A.Scale = 1.f; A.Mat = F.Mat; return A; }

void FStrandCavalry::Pose(const FHorse& H, const FSeat& Seat, float Seed, float Dt, int32 Row, bool bRider, float Drawn, bool bArrow)
{
	float* Horse = HorseMats.GetData() + Row * HorseRig::Joints * 12; FHorseMood Mood; const float T = Clock + Seed * 40.f;
	// ears turn to what they hear and lie back at speed; at rest the head looks about
	const float Alarm = H.Move == EHorseMove::Rear || H.Move == EHorseMove::Hit || H.Move == EHorseMove::Stop ? .9f : FMath::GetMappedRangeValueClamped(FVector2f(7.f, 11.f), FVector2f(.10f, .55f), H.Speed); Moods[Row] += (Alarm - Moods[Row]) * (1.f - FMath::Exp(-5.f * Dt));
	const float Rest = FMath::Clamp(1.f - H.Speed / 2.f, 0.f, 1.f), Flick = FMath::Max(0.f, FMath::Sin(T * .83f) * FMath::Sin(T * 2.9f) - .55f);
	Mood.Ears = FMath::Clamp(Moods[Row] + Flick * .5f, 0.f, 1.f); Mood.Look = FMath::Clamp(H.Spin * .24f, -.30f, .30f) + Rest * .22f * FMath::Sin(T * .31f) * FMath::Sin(T * .113f); Mood.Nod = Rest * .10f * FMath::Sin(T * .27f + 1.f) - (H.Move == EHorseMove::Stop ? .12f : 0.f); if (H.IsDown()) Mood = FHorseMood{};
	PoseHorse(Clips, H, Mood, Horse); if (!bRider) return; float* Man = RiderMats.GetData() + Row * Men * 12; PoseRider(H, Horse, Seat, Man); PoseBow(Man, Drawn, bArrow);
}

void FStrandCavalry::PosePlayer(AStrandBattle& Game, float Dt)
{
	const int32 Row = Fallen.Num() - 1; FFallen& Me = Fallen[Row]; const FFighter& F = *Game.Fighter; const bool bUp = Saddle.State >= EMount::Up && Saddle.State <= EMount::Off; const FHorse& H = Saddle.Horse;
	Pose(H, Saddle.Seat(F), .37f, Dt, Row, bUp, F.Draw, F.Draw > .02f || Saddle.Aiming > .6f);
	float* Man = RiderMats.GetData() + Row * Men * 12;
	if (bUp) { FMemory::Memcpy(Me.Mat, Man, sizeof(Me.Mat)); Me.At = {H.X, H.Y, H.Z}; Me.Yaw = H.Yaw; FCombatant A = Body(Me, Game.Hero().Side); Me.Body.Watch(A, Dt); }
	else if (bBody) { FCombatant A = Body(Me, Game.Hero().Side); Me.Body.Open = Game.Sim->Open(); Me.Body.Step(A, Dt, F.Dead > 0.f); FMemory::Memcpy(Man, Me.Mat, sizeof(Me.Mat)); PoseBow(Man, 0.f, false); }
}

bool FStrandCavalry::View(AStrandBattle& Game, float Dt, FVec& Want, FVec& LookTo, float& Fov, float& Follow)
{
	if (!bReady || !Game.Fighter || !HidesPlayer()) { bEyeKnown = false; return false; }
	const FFighter& F = *Game.Fighter; const FHorse& H = Saddle.Horse; const float* Man = RiderMats.GetData() + (Fallen.Num() - 1) * Men * 12; LookTo = Heading(Game.Yaw, Game.Pitch); const float Fast = FMath::Max(0.f, H.Speed);
	if (Game.bFirstPerson)
	{
		// the rider's own eyes. The neck and back take up half of what the horse does.
		const FV3 Eyes = Through(Man + Man::Head * 12, {0, 1.705f, bBody ? .05f : .135f}); if (!bEyeKnown || Game.bSnap) { EyeAt = Eyes; bEyeKnown = true; }
		EyeAt = Mix(EyeAt, Eyes, 1.f - FMath::Exp(-Dt * (Saddle.InSaddle() ? 7.f : 16.f))); const FV3 Now = Mix(EyeAt, Eyes, .45f); const FFallen& Me = Fallen.Last(); Want = Out(Now, Me.At.X, Me.At.Y, Me.At.Z, Me.Yaw);
		if (Saddle.State == EMount::Thrown) { const float Up = FMath::SmoothStep(.55f, 1.f, Saddle.T); Want = Want * (1.f - Up) + FVec{F.Pos.X, F.Pos.Y + 1.65f, F.Pos.Z} * Up; }
		if (bBody) Want.Y = FMath::Max(Want.Y, HeightAt(Want.X, Want.Z) + .28f);
		Fov = FMath::Lerp(82.f + .55f * Fast, 48.f, Game.BowZoom); return true;
	}
	bEyeKnown = false; const float Aim = Game.Hero().Kind == EHeroKind::Bow ? Game.BowZoom : 0.f, Up = bBody ? 1.3f : 2.15f, Back = FMath::Lerp(5.1f + .13f * Fast, 3.1f, Aim), Beside = FMath::Lerp(.35f, .95f, Aim); const FVec Me = bBody ? Out(Through(Man, {0, 1, 0}), Fallen.Last().At.X, Fallen.Last().At.Y - 1.f, Fallen.Last().At.Z, Fallen.Last().Yaw) : FVec{H.X, H.Y + H.Up * .6f, H.Z};
	Want = Me + LookTo * -Back + FVec{-FMath::Cos(Game.Yaw) * Beside, Up, FMath::Sin(Game.Yaw) * Beside}; float X = Want.X, Z = Want.Z; if (Ground::Clear(X, Z, .3f)) { Want.X = X; Want.Z = Z; }
	Fov = 64.f + .8f * Fast - 22.f * Aim; Follow = 16.f; return true;
}

void FStrandCavalry::Hooves(AStrandBattle& Game, const FHorse& H, FBeat& B, float Seed, float Dt, bool bMine)
{
	const float Far = float(FVector::Dist(ToUnreal(H.X, H.Y, H.Z), Game.Eye)) / 100.f; const bool bStep = H.Move >= EHorseMove::Walk && H.Move <= EHorseMove::Back;
	if (bStep && B.Move == H.Move && Far < 70.f && H.Up <= 0.f) for (int32 I = 0; I < 4; ++I)
	{
		const float T = Beat[int32(H.Move)][I]; const bool bDown = B.At <= H.At ? B.At < T && T <= H.At : T > B.At || T <= H.At; if (!bDown) continue;
		const FVec Hoof = Out({HoofX[I], 0, HoofZ[I]}, H.X, H.Y, H.Z, H.Yaw); const float Hard = FMath::Clamp(.30f + FMath::Abs(H.Speed) * .065f, .3f, 1.f);
		Game.Sound.Ask(HeightAt(Hoof.X, Hoof.Z) < Game.Sim->Tide - .04f ? ESound::StepWater : ESound::Hoof, Hoof, Hard * (bMine ? 1.f : .8f)); if (FMath::Abs(H.Speed) > 2.f && Far < 60.f) Game.Effects.Cardmaker().Hoof(*Game.Sim, Hoof, Heading(H.Yaw, 0.f), H.Speed);
		if (I == 0 && H.Move != EHorseMove::Back && Far < 14.f && FMath::Frac(Seed * 9.1f + Clock) < .5f) Game.Sound.Ask(ESound::Tack, {H.X, H.Y + 1.4f, H.Z}, .35f + .4f * Hard);
	}
	if (B.Move == EHorseMove::Jump && H.Move == EHorseMove::Jump && B.At < .74f && H.At >= .74f && Far < 70.f) for (int32 I = 0; I < 2; ++I) { const FVec Hoof = Out({HoofX[I], 0, .7f}, H.X, H.Y, H.Z, H.Yaw); Game.Sound.Ask(ESound::Hoof, Hoof, 1.f, .05f * I); Game.Effects.Cardmaker().Hoof(*Game.Sim, Hoof, Heading(H.Yaw, 0.f), 12.f); }
	if ((H.Move == EHorseMove::Rear || H.Move == EHorseMove::Death || H.Move == EHorseMove::Fall) && B.Move != H.Move && Far < 120.f) Game.Sound.Ask(ESound::Neigh, {H.X, H.Y + 2.f, H.Z}, bMine ? .9f : .7f);
	if ((H.Move == EHorseMove::Death || H.Move == EHorseMove::Fall) && B.At < .5f && H.At >= .5f && Far < 70.f) { Game.Sound.Ask(ESound::Fall, {H.X, H.Y, H.Z}, 1.f); for (int32 I = 0; I < 4; ++I) Game.Effects.Cardmaker().Hoof(*Game.Sim, Out({HoofX[I] * 4.f, 0, HoofZ[I]}, H.X, H.Y, H.Z, H.Yaw), Heading(H.Yaw, 0.f), 10.f); }
	if (!H.IsDown() && (B.Snort -= Dt * (H.Speed > 6.f ? 3.f : 1.f)) <= 0.f) { B.Snort = FMath::FRandRange(9.f, 28.f); if (Far < 40.f) Game.Sound.Ask(ESound::Snort, Out({0, 1.75f, 1.45f}, H.X, H.Y, H.Z, H.Yaw), bMine ? .7f : .6f); }
	B.Move = H.Move; B.At = H.At;
}

void FStrandCavalry::Step(AStrandBattle& Game, float Dt, bool bField)
{
	Clock += Dt; if (!Rules) return;
	if (!bField) { for (FRider& R : Rules->Riders) R.Horse.Step({}, Dt, Game.Sim->Open()); return; }
	Rules->Step(*Game.Sim, Dt);
	for (int32 S = 0; S < 2; ++S) { const FDragon& D = *Game.Dragons[S]; if (D.bBreathing && D.bScorching && D.Hit.Y < HeightAt(D.Hit.X,D.Hit.Z)+3.f) { const int32 Dead = Rules->Burn(D.Hit.X, D.Hit.Z, 6.f, 2.2f * Dt, S); if (Dead && !Game.Fighter && Game.Hero().Side == S) { Game.Sim->PlayerKills += Dead; Game.MarkKind = 1; Game.MarkLeft = .2f; } } }
	for (const FRideEvent& E : Rules->Events)
	{
		const FRider& R = Rules->Riders[E.Index]; const FVec At_{E.X, E.Y, E.Z}; const float Far = float(FVector::Dist(At(At_), Game.Eye)) / 100.f; if (Far > 130.f) continue;
		switch (E.Type)
		{
		case ERideEvent::RiderDown: Game.Sound.Ask(ESound::Shout, At_, .8f); Game.Sound.Ask(ESound::Fall, At_, .9f, .5f); break;
		case ERideEvent::Lance: Game.Sound.Ask(ESound::SwingHeavy, At_, .8f); break;
		case ERideEvent::Trample: Game.Sound.Ask(ESound::Armor, At_, .7f); break;
		case ERideEvent::Charge: if (Far < 110.f) Game.Say(R.Side == Game.Hero().Side ? TEXT("Our horse are charging") : TEXT("Their horse are charging. Stand fast"), 2.4f); break;
		default: break;
		}
	}
	Rules->Events.clear();
	for (int32 I = 0; I < int32(Rules->Riders.size()); ++I) if (!Rules->Riders[I].bAway) Hooves(Game, Rules->Riders[I].Horse, Beats[I], Rules->Riders[I].Seed, Dt, false);
	if (bSaddled && Saddle.bHorse) Hooves(Game, Saddle.Horse, Beats.Last(), .37f, Dt, Saddle.Mounted());
}

void FStrandCavalry::ShowHorse(const FHorse& H, int32 Coat, int32 Armour, int32 Side, float Seed, float Size, int32 Row, const FVector& Eye)
{
	{ FStep& W = HorseSteps[Row]; W.At = FVector3f(H.X, H.Y, H.Z); W.Yaw = H.Yaw; W.Tall = Size; W.bNow = true; }
	const FVector Spot = ToUnreal(H.X, H.Y, H.Z), Scale(Size); const float Far = float(FVector::Dist(Spot, Eye)) / 100.f; const int32 Build = CoatList[Coat].Build; int32 L = 0; while (L < 3 && Far > BodyRange[L]) ++L;
	// the sixth number is how hot it has run: dark, wet neck and flanks
	const float D[6] = {float(Row), float(Row), 0.f, H.Yaw, .02f + .96f * Seed, FMath::Clamp((1.f - H.Wind) * 1.5f, 0.f, 1.f)}, Hair[6] = {float(Row), float(Row), 0.f, H.Yaw, .02f + .96f * Seed, FMath::Clamp(FMath::Abs(H.Speed) / 11.f, 0.f, 1.f)};
	auto Add = [&](auto& Pools, int32 From, int32 To, const float* Values) { for (int32 I = From; I < To; ++I) if (Pools[I].Add(Spot, Values, FQuat::Identity, Scale)) return; };
	Add(Body_[Coat], L, BodyLods, D); if (Far > HairEnds) return; const int32 Q = FMath::Min(L, Lods - 1);
	if (Armour != Plate) Add(Mane[Coat], Q, Lods, Hair); Add(Tail[Coat], Q, Lods, Hair); Add(Tack[Side == Attacker ? HarnessBlacks : HarnessGreens][Build], Q, Lods, D); if (Armour >= 0) Add(Tack[Armour][Build], Q, Lods, D);
}

void FStrandCavalry::ShowMan(int32 Kind, int32 Who, const FVector& Spot, float Yaw, float Size, int32 Row, float Hurt, const FVector& Eye, bool bInside, int32 Hero)
{
	FKind& K = Kinds[Kind]; if (!K.bOn) return; const uint32 Style = Look(Who); const int32 V = Style % 3u, Face = (Style >> 5) % Folk; const float Far = float(FVector::Dist(Spot, Eye)) / 100.f, Stamp = (8 * 16.f + 6.f + float((Style >> 9) % 5u) + .06f + .88f * FMath::Frac(Who * .289f)) / 256.f; const FVector Scale(Size);
	{ FStep& W = RiderSteps[Row]; W.At = FVector3f(Spot.X, Spot.Z, Spot.Y) * .01f; W.Yaw = Yaw; W.Tall = Size * (Shortest + (Tallest - Shortest) * (8 + .5f) / 16.f); W.bNow = true; }
	const float House = float(HouseOfSide(Kind / 3)), D[7] = {float(Row), float(Row), -House, Yaw, Stamp, Hurt, 1.f}, C[6] = {float(Row), float(Row), 0.f, Yaw, Stamp, K.Suits > 1 ? 64.f * House + 2.f * FolkFaces[Face] + FMath::Clamp(Hurt, 0.f, .9f) : Hurt}; auto Put = [&](FStrandPool& P, const float* Values) { return P.Add(Spot, Values, FQuat::Identity, Scale); };
	for (int32 Q = 0; Q < 2; ++Q)
	{
		FParts& P = Q ? K.Middle : K.Near; if (!P.bOn || (Q ? Far > ManMiddle : Far > ManNear) || !Put(P.Coat, D)) continue;
		Put(P.Kit, D); if (P.bBoards) Put(P.Boards[(Style >> 16) & 3u], D); if (bInside && K.Bare[V].Mesh) Put(K.Bare[V], D); else if (!Q && Hero >= 0 && HeroHead[Hero].Mesh) { Put(HeroHead[Hero], D); Put(HeroArmour[Hero], D); Put(HeroDress[Hero], D); } else { Put(P.Armour[V], D); Put(P.Head[Face], D); } Put(K.Shade, C); return;
	}
	for (int32 L = Far < ManFar[0] ? 1 : Far < ManFar[1] ? 2 : 3; L < 3; ++L) if (Put(K.Far[L][K.Suits > 1 ? V : 0], C)) return;
	Put(K.Last, C);
}

// Fills the lower half of a palette. Each horse keeps its row for the whole battle, so last frame's pose is found in the same place.
void FStrandCavalry::Trail(TArray<FStep>& Steps, TArray<float>& Mats, TArray<float>& Last, int32 Joints, int32 Used)
{
	const int32 Width = Joints * 12;
	for (int32 I = 0; I < Used; ++I)
	{
		FStep& W = Steps[I]; const float* Now = Mats.GetData() + I * Width; const FVector3f Moved = W.WasAt - W.At;
		const bool bSame = W.bNow && W.bWas && Moved.SizeSquared() < 2.25f;      // otherwise it was put there and did not travel
		TrailPose(bSame ? Last.GetData() + I * Width : Now, Mats.GetData() + (Most + I) * Width, Joints, bSame ? Moved.X : 0.f, bSame ? Moved.Y : 0.f, bSame ? Moved.Z : 0.f, W.Yaw, bSame ? W.WasYaw - W.Yaw : 0.f, W.Tall);
		W.WasAt = W.At; W.WasYaw = W.Yaw; W.bWas = W.bNow; W.bNow = false;
	}
	FMemory::Memcpy(Last.GetData(), Mats.GetData(), Used * Width * sizeof(float));
}

// Siege owns movement, collision and casualties. Use the same locomotion clips,
 // tack, riders and hoof contacts as the field, without stepping a second army.
static void TrackSiegeHorse(FHorse& H, FVec P, float Facing, float Speed, float Dt)
{
    H.X=P.X; H.Y=P.Y; H.Z=P.Z; H.Yaw=Facing;
    H.Speed=FMath::FInterpTo(H.Speed, Speed, Dt, 10.f);
    const EHorseMove Gait=H.Speed<.24f ? EHorseMove::Idle : H.Speed<2.6f ? EHorseMove::Walk :
        H.Speed<5.3f ? EHorseMove::Trot : H.Speed<8.2f ? EHorseMove::Canter : EHorseMove::Gallop;
    if(H.Move!=Gait) H.Start(Gait);
    auto Sample=[&](EHorseMove Move, float& Cycle){
        const auto& Clip=HorseClips[size_t(Move)];
        Cycle=FMath::Frac(Cycle+Dt*(Clip.Speed>0 ? FMath::Clamp(H.Speed/Clip.Speed,.35f,1.5f) : 1.f)/Clip.Seconds);
    };
    Sample(H.Move,H.At);
    if(H.Mix<1.f) { Sample(H.Was,H.WasAt); H.Mix=FMath::Min(1.f,H.Mix+Dt*6.25f); }
}

void FStrandCavalry::Draw(AStrandBattle& Game, float Dt)
{
	if (!Rules) return; if(Game.Story) Clock+=Dt; const FVector Eye = Game.Eye; const int32 N = int32(Rules->Riders.size());
	for (int32 I = 0; I < N; ++I)
	{
		FRider& R = Rules->Riders[I];
        if (Town::IsSiege())
        {
            const int32 J=300+I;
            if (!Game.Story || Game.Sim->Out[J] || Game.Sim->Dead[J]) continue;
            const FBattle& B=*Game.Sim;
            Rules->Squadrons[R.Squad].State=Game.Story->Charge ? ESquad::Charge : ESquad::Form;
            TrackSiegeHorse(R.Horse,{B.X[J],B.Y[J],B.Z[J]},B.Yaw[J],FMath::Sqrt(B.VX[J]*B.VX[J]+B.VZ[J]*B.VZ[J]),Dt);
            Hooves(Game,R.Horse,Beats[I],R.Seed,Dt,false);
        }
        if (R.bAway) continue; const FHorse& H = R.Horse; const FSquadron& U = Rules->Squadrons[R.Squad]; FFallen& F = Fallen[I]; const float Far = float(FVector::Dist(ToUnreal(H.X, H.Y, H.Z), Eye)) / 100.f, Size = .965f + .07f * FMath::Frac(R.Seed * 5.7f); const bool bUp = R.Gone == 0.f, bSpear = !R.bLeader && FMath::Frac(R.Seed * 3.1f) < .5f;
		FSeat S; S.bShield = true; S.bLeft = R.bLeft; S.Look = R.Strike > 0.f ? (R.bLeft ? .9f : -.9f) : .18f * FMath::Sin(Clock * .4f + R.Seed * 30.f); const bool bLevel = bSpear && (U.State == ESquad::Charge || U.State == ESquad::Through) && H.Speed > 5.f;
		if (R.Strike > 0.f) { S.Arms = bSpear ? EArms::Couch : EArms::Strike; S.At = 1.f - R.Strike; S.Weight = bSpear ? 1.f : FMath::SmoothStep(0.f, 1.f, FMath::Min(1.f, FMath::Min(S.At, R.Strike) * 9.f)); }
		else { const float To = bLevel ? 1.f : U.State == ESquad::Broken ? .3f : 1.f; Aims[I] = FMath::FInterpConstantTo(Aims[I], To, Dt, 2.f); S.Arms = bLevel ? EArms::Couch : EArms::Carry; S.Weight = FMath::SmoothStep(0.f, 1.f, Aims[I]); }
		if (R.bLeader && U.State == ESquad::Charge && R.Strike <= 0.f && U.Clock > 22.f) S.Arms = EArms::Point;      // he points the way
		Pose(H, S, R.Seed, Dt, I, bUp, 0.f, false); float* Man = RiderMats.GetData() + I * Men * 12;
		const int32 Armour = R.bLeader ? (R.Side == Attacker ? Plate : Silver) : R.Side == Attacker ? (R.Slot % 4 == 1 ? Scales : -1) : (R.Slot % 5 == 1 ? Silver : -1); ShowHorse(H, R.Coat, R.Gone > 19.f ? -1 : Armour, R.Side, R.Seed, Size, I, Eye);
		if (bUp) { F.At = {H.X, H.Y, H.Z}; F.Yaw = H.Yaw; if (Far < 95.f) { FMemory::Memcpy(F.Mat, Man, sizeof(F.Mat)); FCombatant A = Body(F, R.Side); F.Body.Watch(A, Dt); } else F.Body.Known = false; }
		else
		{
			if (!F.bDown) { F.bDown = true; const float X = FMath::Sin(H.Yaw), Z = FMath::Cos(H.Yaw), Side = R.bLeft ? -1.f : 1.f; F.Body.Start({H.VX(), 0, H.VZ()}, {Z * 85.f * Side - X * 40.f, 35.f, -X * 85.f * Side - Z * 40.f}, 1.35f); }
			if (!F.Body.Known) continue; FCombatant A = Body(F, R.Side); F.Body.Open = Game.Sim->Open(); if (Far < 110.f || R.Gone < 4.f) F.Body.Step(A, Dt, true); FMemory::Memcpy(Man, F.Mat, sizeof(F.Mat)); PoseBow(Man, 0.f, false);
		}
		ShowMan((R.Side == Attacker ? 0 : 3) + (bSpear ? 1 : 0), 30000 + I, At(F.At), F.Yaw, Size, I, bUp ? 0.f : .3f, Eye, false);
	}
	if(Game.Story && Game.Story->Mounted && Game.Fighter)
    {
        const FFighter& F=*Game.Fighter;
        FHorse& H=Saddle.Horse;
        const auto V=F.Velocity();
        TrackSiegeHorse(H,F.Pos,F.Yaw,FMath::Sqrt(V.X*V.X+V.Z*V.Z),Dt);
        Hooves(Game,H,Beats[N],.37f,Dt,true);
        FSeat Seat; Seat.bShield=F.Guard>.1f; Seat.Arms=EArms::Carry;
        Pose(H,Seat,.37f,Dt,N,!Game.bFirstPerson,F.Draw,F.Draw>.02f);
        ShowHorse(H,2,Plate,Game.Hero().Side,.37f,1.f,N,Eye);
        if(!Game.bFirstPerson) ShowMan(Game.Hero().Side*3+int32(Game.Hero().Kind),Game.HeroIndex,At(F.Pos),H.Yaw,1.f,N,F.Hurt*.4f,Eye,false,Game.HeroIndex);
    }
    else if (bSaddled && Game.Fighter)
    {
		const FHorse& H = Saddle.Horse; if (Saddle.bHorse) ShowHorse(H, Saddle.Coat, -1, Game.Hero().Side, .37f, 1.f, N, Eye);
		if (HidesPlayer()) { const FFallen& Me = Fallen[N]; ShowMan(Game.Hero().Side * 3 + int32(Game.Hero().Kind), Game.HeroIndex, At(Me.At), Me.Yaw, 1.f, N, Game.Fighter->Hurt * .4f, Eye, Game.bFirstPerson, Game.HeroIndex); }
	}
	Trail(HorseSteps, HorseMats, HorseLast, HorseRig::Joints, N + 1); Trail(RiderSteps, RiderMats, RiderLast, Men, N + 1);
	for (const int32 First : {0, int32(Most)}) { Send(Horses.Bones, HorseMats, HorseRig::Joints, First, N + 1); Send(Riders.Bones, RiderMats, Men, First, N + 1); }
	for (int32 C = 0; C < Coats; ++C) { for (FStrandPool& P : Body_[C]) P.Flush(); for (int32 L = 0; L < Lods; ++L) { Mane[C][L].Flush(); Tail[C][L].Flush(); } }
	for (int32 I = 0; I < 8; ++I) for (FStrandPool* P : {&HeroHead[I], &HeroArmour[I], &HeroDress[I]}) P->Flush();
	for (auto& K : Tack) for (auto& B : K) for (FStrandPool& P : B) P.Flush();
	for (FKind& K : Kinds)
	{
		for (auto& L : K.Far) for (FStrandPool& P : L) P.Flush(); K.Last.Flush(); K.Shade.Flush(); for (FStrandPool& P : K.Bare) P.Flush();
		for (FParts* P : {&K.Near, &K.Middle}) { P->Coat.Flush(); P->Kit.Flush(); for (FStrandPool& Q : P->Boards) Q.Flush(); for (FStrandPool& Q : P->Armour) Q.Flush(); for (FStrandPool& Q : P->Head) Q.Flush(); }
	}
}
