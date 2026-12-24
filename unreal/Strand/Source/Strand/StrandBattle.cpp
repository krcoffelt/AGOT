#include "StrandBattle.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "RenderTimer.h"
#include "UnrealClient.h"

using namespace Strand;

namespace
{
const TCHAR* SoldierNames[6] = {TEXT("wardens_swordsman"), TEXT("wardens_spearman"), TEXT("wardens_archer"), TEXT("levy_swordsman"), TEXT("levy_spearman"), TEXT("levy_archer")};
const TCHAR* DragonRoles[3] = {TEXT("dragon_tessarion"), TEXT("dragon_vermithor"), TEXT("dragon_silverwing")};
const TCHAR* DragonFiles[3] = {TEXT("dragon_pale"), TEXT("dragon_rust"), TEXT("dragon_pale")};      // stand-ins, stretched to the right length, until the new dragons are here
const TCHAR* DragonSkins[3] = {TEXT("Pale"), TEXT("Rust"), TEXT("Pale")}; const float DragonModel[3] = {26.8f, 20.3f, 26.8f};      // metres from nose to tail as modelled
const int32 LodCap[4] = {60, 600, 3000, 7000};      // for each of the six kinds, shared between their looks
const TCHAR* HeroRoles[8] = {TEXT("hero_dustin"), TEXT("hero_pate"), TEXT("hero_rivers"), TEXT("hero_hugh"), TEXT("hero_ormund"), TEXT("hero_bryndon"), TEXT("hero_vyne"), TEXT("hero_daeron")};
const int32 RiderOf[3] = {7, 3, INDEX_NONE};      // which of them rides each dragon. Ulf White has no model yet
enum { StarPlayer, StarDragon, StarRider = StarDragon + 3 };      // bodies kept for the player, each dragon and each rider
const float LodRange[3] = {18.f, 60.f, 190.f};      // metres
constexpr float DragonHip = 4.7f;                   // the model stands on its feet; the battle flies its chest

FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }
float Turns(float YawRadians) { return -FMath::RadiansToDegrees(YawRadians); }      // battle heading to Unreal yaw, for meshes that face +Y
}

// ---------------------------------------------------------------- pools
bool FStrandPool::Add(const FVector& Spot, const float* Values, const FQuat& Turn, const FVector& Size)
{
	if (!Mesh || Used >= Where.Num()) return false;
	Where[Used] = FTransform(Turn, Spot, Size); FMemory::Memcpy(&Data[Used * Floats], Values, sizeof(float) * Floats); ++Used; return true;
}
void FStrandPool::Flush()
{
	if (!Mesh) return;
	const int32 Touch = FMath::Max(Used, LastUsed); for (int32 I = Used; I < Touch; ++I) Where[I] = FTransform(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector);
	LastUsed = Used; Mesh->SetVisibility(Used > 0); if (!Touch) return;
	for (int32 I = 0; I < Used; ++I) Mesh->SetCustomData(I, MakeArrayView(&Data[I * Floats], Floats), false);
	Mesh->BatchUpdateInstancesTransforms(0, MakeArrayView(Where.GetData(), Touch), true, true, true); Used = 0;
}

// ---------------------------------------------------------------- setting up
AStrandBattle::AStrandBattle()
{
	PrimaryActorTick.bCanEverTick = true; RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root")); RootComponent->SetMobility(EComponentMobility::Movable);
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera")); Camera->SetupAttachment(RootComponent); Camera->SetUsingAbsoluteLocation(true); Camera->SetUsingAbsoluteRotation(true);
	Camera->PostProcessSettings.bOverride_MotionBlurAmount = true; Camera->PostProcessSettings.MotionBlurAmount = FBlur::Calm;      // BlurFrame changes it every frame
	Camera->PostProcessSettings.bOverride_MotionBlurMax = true; Camera->PostProcessSettings.MotionBlurMax = 4.f;      // no smear longer than this share of the picture's width, in percent
}
UInstancedStaticMeshComponent* AStrandBattle::MakePool(FStrandPool& Pool, UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, bool bShadow, int32 Floats)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(RootComponent); C->SetStaticMesh(Mesh); C->SetMaterial(0, Material);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(bShadow); C->SetNumCustomDataFloats(Floats); C->SetCanEverAffectNavigation(false); C->SetGenerateOverlapEvents(false);
	C->SetAffectDynamicIndirectLighting(false);      // thousands of moving soldiers made Lumen capture their surfaces again every frame, 5.6 ms of it
	Pool.Mesh = C; Pool.Floats = Floats; Pool.Where.Init(FTransform(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector), Count); Pool.Data.SetNumZeroed(Count * Floats); C->AddInstances(Pool.Where, false, true); C->RegisterComponent(); return C;
}
UStaticMeshComponent* AStrandBattle::Place(UStaticMesh* Mesh, const FTransform& Where)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(RootComponent); C->SetStaticMesh(Mesh); C->SetWorldTransform(Where); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->RegisterComponent(); return C;
}
UMaterialInstanceDynamic* AStrandBattle::Skinned(const FString& Set, const FStrandRig& Rig, bool bTwoSided)
{
	UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(bTwoSided ? TEXT("M_StrandWing") : TEXT("M_StrandSkinned")), this); Keep.Add(M);
	M->SetTextureParameterValue(TEXT("Bones"), Rig.Bones); M->SetScalarParameterValue(TEXT("BoneColumns"), float(Rig.Joints * 3)); M->SetScalarParameterValue(TEXT("BoneRows"), float(Rig.Rows));
	const TCHAR* Kinds[3] = {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")}; for (const TCHAR* Kind : Kinds) if (!(bTwoSided && Kind == Kinds[2])) if (UTexture2D* T = StrandAssets::Texture(FString::Printf(TEXT("T_%s_%s"), *Set, Kind))) M->SetTextureParameterValue(Kind, T);
	return M;
}
void AStrandBattle::BeginPlay()
{
	Super::BeginPlay(); Field.Open(this, Keep); BuildArmies(); Sound.Open(this, Keep); Story.Open(this, Keep); Muster();
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0)) PC->SetViewTargetWithBlend(this);
	bDemo = FParse::Value(FCommandLine::Get(), TEXT("StrandDemo="), DemoHero); if (FParse::Param(FCommandLine::Get(), TEXT("StrandWritten"))) Mode = EMode::Written;
}
void AStrandBattle::EndPlay(const EEndPlayReason::Type Reason) { Fighter.Reset(); Super::EndPlay(Reason); }
void AStrandBattle::Muster()
{
	Fighter.Reset(); Troupe.Release();      // the fighter holds a reference to the old battle, so it goes first
	const int32 Played = Phase == EStrandPhase::Menu ? -1 : HeroIndex; Sim = MakeUnique<FBattle>(uint32(FMath::Rand()) + 1u, 1.f, Played); Dragons = Hatch(); Tale = FTale(Mode, Played); Tale.Begin(*Sim, Dragons);
	Ask = FStrandAsk(); CrowdOf.Reset(); Effects.Reset(); bSnap = true; DragonFalls = 0; bWasDown = false; Shake = DragonHurt = 0; Sound.Reset(); Story.Reset();
}
void AStrandBattle::Begin(int32 InHero)
{
	HeroIndex = FMath::Clamp(InHero, 0, int32(Heroes.size()) - 1); Phase = EStrandPhase::Playing; if (!bDemo) Mode = FStrandOptions::Get().bWritten ? EMode::Written : EMode::Yours; Muster(); Yaw = Hero().Side ? -UE_HALF_PI : UE_HALF_PI; Pitch = -0.1f; if (Hero().Kind != EHeroKind::Rider) Fighter = MakeUnique<FFighter>(*Sim, Hero()); else Sim->PlayerKills = 0;
	Story.Begin(HeroIndex, bDemo); Say(Hero().Kind == EHeroKind::Rider ? TEXT("Ride with the first charge") : TEXT("Advance with your line"), 4.f);
}
void AStrandBattle::ToMenu() { Phase = EStrandPhase::Menu; Muster(); }
void AStrandBattle::SetPaused(bool bPause) { if (Phase == EStrandPhase::Playing && bPause) Phase = EStrandPhase::Paused; else if (Phase == EStrandPhase::Paused && !bPause) Phase = EStrandPhase::Playing; }

bool AStrandBattle::AddCrowd(const FString& Files, UMaterialInstanceDynamic* Material, const FStrandRig& Rig, float Share)
{
	FStrandCrowd C; C.Rig = Rig; Keep.Add(Rig.Bones);
	for (int32 L = 0; L < 4; ++L) { UStaticMesh* Mesh = StrandAssets::LoadMesh(this, {FString::Printf(TEXT("%s_lod%d.smesh"), *Files, L)}, Material); if (!Mesh) return false; Keep.Add(Mesh); MakePool(C.Pools[L], Mesh, Material, FMath::CeilToInt(LodCap[L] * Share), L < 3); }
	Crowds.Add(MoveTemp(C)); return true;
}
void AStrandBattle::BuildArmies()
{
	Troupe.Open(this, Keep); const FString Data = FPaths::ProjectContentDir() / TEXT("StrandData");
	for (int32 K = 0; K < 6; ++K)
	{
		if (const TArray<int32>* Looks = Troupe.LooksFor(SoldierNames[K])) KindLooks[K] = *Looks;
		// the crowd is made from the same characters when all of this role's looks have been baked, so that near and far match
		TArray<FString> Baked; for (const int32 L : KindLooks[K]) { const FString Stem = StrandCrowdFiles::Stem(Troupe.Def(L)); if (FPaths::FileExists(Data / Stem + TEXT(".sanim"))) Baked.Add(Stem); } if (Baked.Num() != KindLooks[K].Num()) { UE_LOG(LogTemp, Warning, TEXT("%s: the distant crowd does not match the full characters yet. Run Strand.BakeCrowd in the editor's console."), SoldierNames[K]); Baked.Reset(); }
		bool bOutside = Baked.Num() > 0; TArray<int32> Made;
		for (int32 Q = 0; Q < Baked.Num() && bOutside; ++Q)
		{
			FStrandRig Rig; bOutside = StrandAssets::LoadRig(this, Baked[Q] + TEXT(".sanim"), Rig); if (!bOutside) break; const FStrandLook& D = Troupe.Def(KindLooks[K][Q]); UMaterialInstanceDynamic* M = Skinned(K < 3 ? TEXT("Wardens") : TEXT("Levy"), Rig, false);
			const TPair<const TCHAR*, UTexture2D*> Maps[3] = {{TEXT("BaseColor"), D.CrowdColour.LoadSynchronous()}, {TEXT("Normal"), D.CrowdNormal.LoadSynchronous()}, {TEXT("ORM"), D.CrowdORM.LoadSynchronous()}}; for (const auto& Map : Maps) if (Map.Value) M->SetTextureParameterValue(Map.Key, Map.Value);
			bOutside = AddCrowd(Baked[Q], M, Rig, Baked.Num() > 1 ? 1.4f / Baked.Num() : 1.f); if (bOutside) Made.Add(Crowds.Num() - 1);
		}
		if (bOutside) { KindCrowds[K] = Made; continue; }
		FStrandRig Rig; if (StrandAssets::LoadRig(this, FString(SoldierNames[K]) + TEXT(".sanim"), Rig) && AddCrowd(SoldierNames[K], Skinned(K < 3 ? TEXT("Wardens") : TEXT("Levy"), Rig, false), Rig, 1.f)) KindCrowds[K] = {Crowds.Num() - 1};
	}
	for (int32 S = 0; S < 3; ++S)
	{
		DragonSize[S] = Breeds[S].Length / DragonModel[S]; if (!StrandAssets::LoadRig(this, FString(DragonFiles[S]) + TEXT(".sanim"), DragonRigs[S])) continue; Keep.Add(DragonRigs[S].Bones);
		for (int32 Q = 0; Q < 2; ++Q) { const FString Part = Q ? TEXT("_wingskin.smesh") : TEXT("_hide.smesh"); UMaterialInstanceDynamic* M = Skinned(FString(DragonSkins[S]) + (Q ? TEXT("_WingSkin") : TEXT("_Hide")), DragonRigs[S], Q == 1); UStaticMesh* Mesh = StrandAssets::LoadMesh(this, {FString(DragonFiles[S]) + Part, FString(DragonFiles[S]) + TEXT("_lod1") + Part, FString(DragonFiles[S]) + TEXT("_lod2") + Part}, M); Keep.Add(Mesh); MakePool(DragonPools[S][Q], Mesh, M, 1, true)->SetBoundsScale(3.f); }
	}
	UStaticMesh* Card = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	Effects.Open(this, Keep); MakePool(FlagPool, Card, StrandAssets::Material(TEXT("M_StrandFlag")), 160, true);
}

// ---------------------------------------------------------------- every frame
// Plays by itself for the unattended test: always turns to the nearest enemy, however far, and fights there.
void AStrandBattle::DriveDemo(FHeroInput& In, float Dt)
{
	In = FHeroInput(); const bool bRider = Hero().Kind == EHeroKind::Rider, bShoot = Hero().Kind == EHeroKind::Bow; if (!bRider && !Fighter) return; const FVec P = bRider ? Dragons[Hero().Dragon].Pos : Fighter->Pos; const float View = bRider ? Yaw : Fighter->LookYaw, Tilt = bRider ? Pitch : Fighter->LookPitch;
	float X = 0, Z = 0, Best = 1e9f; if (const int32 Foe = bRider ? -1 : Sim->NearestFoe(P.X, P.Z, MySide(), 45.f); Foe >= 0) { X = Sim->X[Foe]; Z = Sim->Z[Foe]; Best = FMath::Sqrt(FMath::Square(X - P.X) + FMath::Square(Z - P.Z)); }
	else for (const FCompany& U : Sim->Companies) if (U.Side != MySide() && U.Counted && U.State < EState::Rout) { const float D = FMath::Sqrt(FMath::Square(U.X - P.X) + FMath::Square(U.Z - P.Z)); if (D < Best) { Best = D; X = U.X; Z = U.Z; } }
	In.Forward = 1.f; if (Best > 1e8f) return; const float Off = FMath::UnwindRadians(FMath::Atan2(X - P.X, Z - P.Z) - View);
	if (bRider)
	{      // runs in low with the fire on, flies past, then comes round again
		const bool bPast = Best < 130.f && FMath::Abs(Off) > 0.9f; if (!bPast) In.LookYaw = Off * FMath::Min(1.f, Dt * 1.2f); const float Up = P.Y - HeightAt(P.X, P.Z); const float Want = bPast || Best > 160.f ? FMath::Clamp((38.f - Up) * 0.02f, -0.25f, 0.3f) : -FMath::Atan2(Up, FMath::Max(35.f, Best)); In.LookPitch = (Want - Tilt) * FMath::Min(1.f, Dt * 2.f); In.bAttack = !bPast && Best < 110.f && FMath::Abs(Off) < 0.5f; return;
	}
	In.LookYaw = Off * FMath::Min(1.f, Dt * 5.f); In.LookPitch = (-0.08f - Tilt) * FMath::Min(1.f, Dt * 3.f); In.Forward = Best > (bShoot ? 20.f : 2.f) ? 1.f : 0.f; In.bRun = Best > 12.f; In.bGuard = !bShoot && FMath::Frac(Clock * 0.17f) > 0.8f; In.bAttack = !In.bGuard && (bShoot || Best < 4.f) && FMath::Frac(Clock * 0.7f) < 0.75f;
}
FHeroInput AStrandBattle::ReadInput(float Dt)
{
	FHeroInput In; if (Story.Director.HasCamera()) { if (Hero().Kind == EHeroKind::Rider) In.LookYaw = Dt * UE_TWO_PI / FDirector::OpeningEnds; return In; }      // a dragon flies one wide ring while the scene plays
	APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0); if (!PC) return In; auto Down = [PC](const FKey& K) { return PC->IsInputKeyDown(K); }; float DX = 0, DY = 0; PC->GetInputMouseDelta(DX, DY);
	// Controller: left stick moves, right stick looks, right trigger strikes, left trigger blocks or aims, B dodges, a click of the left stick runs until
	// he stops, the directional pad gives orders. On a dragon the left trigger or right bumper surges and the left stick changes speed and turns.
	auto Stick = [PC](const FKey& K) { const float V = PC->GetInputAnalogKeyState(K), Size = FMath::Clamp((FMath::Abs(V) - 0.2f) / 0.75f, 0.f, 1.f); return FMath::Sign(V) * Size; }; auto Curve = [](float V) { return FMath::Sign(V) * FMath::Pow(FMath::Abs(V), 1.7f); };
	const bool bRider = Hero().Kind == EHeroKind::Rider, bAim = Hero().Kind == EHeroKind::Bow && (Down(EKeys::RightMouseButton) || Down(EKeys::Gamepad_LeftTrigger)); const float Fine = (bAim ? 0.02f : 0.04f) * FStrandOptions::Get().Mouse, Tilt = FStrandOptions::Get().bInvert ? -1.f : 1.f, Turn = (bAim ? 1.1f : bRider ? 1.7f : 3.1f) * Dt, PadX = Stick(EKeys::Gamepad_LeftX), PadY = Stick(EKeys::Gamepad_LeftY);
	In.LookYaw = -DX * Fine - Curve(Stick(EKeys::Gamepad_RightX)) * Turn; In.LookPitch = (DY * Fine + Curve(Stick(EKeys::Gamepad_RightY)) * Turn * 0.65f) * Tilt;
	In.Forward = float(Down(EKeys::W)) - float(Down(EKeys::S)) + PadY; In.Right = float(Down(EKeys::D)) - float(Down(EKeys::A)) + PadX;
	if (PadX == 0.f && PadY == 0.f) bPadRun = false; else if (PC->WasInputKeyJustPressed(EKeys::Gamepad_LeftThumbstick)) bPadRun = !bPadRun;
	In.bAttack = Down(EKeys::LeftMouseButton) || Down(EKeys::Gamepad_RightTrigger); In.bGuard = Down(EKeys::RightMouseButton) || Down(EKeys::Gamepad_LeftTrigger); In.bRun = Down(EKeys::LeftShift) || (bRider ? Down(EKeys::Gamepad_LeftTrigger) || Down(EKeys::Gamepad_RightShoulder) : bPadRun);
	In.bDodge = PC->WasInputKeyJustPressed(EKeys::SpaceBar) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right); In.bSlow = Down(EKeys::S) || PadY < -0.4f;
	auto Order = [&](const FKey& Key, EOrder O, const TCHAR* Text) { if (Fighter && !Fighter->IsDown() && PC->WasInputKeyJustPressed(Key)) { const int32 N = Fighter->Command(O); Say(N ? FString::Printf(TEXT("%s: %d %s"), Text, N, N == 1 ? TEXT("company answers") : TEXT("companies answer")) : FString(TEXT("No company close enough to hear you"))); } };
	if (bDemo) { DriveDemo(In, Dt); return In; }
	Order(EKeys::Q, EOrder::Charge, TEXT("Charge")); Order(EKeys::F, EOrder::Follow, TEXT("Form on me")); Order(EKeys::E, EOrder::Hold, TEXT("Hold the line"));
	Order(EKeys::Gamepad_DPad_Up, EOrder::Charge, TEXT("Charge")); Order(EKeys::Gamepad_DPad_Right, EOrder::Follow, TEXT("Form on me")); Order(EKeys::Gamepad_DPad_Left, EOrder::Follow, TEXT("Form on me")); Order(EKeys::Gamepad_DPad_Down, EOrder::Hold, TEXT("Hold the line")); return In;
}
void AStrandBattle::PlayRider(float Dt, const FHeroInput& In)
{
	FDragon& D = Mount(); Yaw = FMath::UnwindRadians(Yaw + In.LookYaw - In.Right * Dt * 0.9f); Pitch = FMath::Clamp(Pitch + In.LookPitch, -1.2f, 0.9f);
	// the breath goes where the centre of the view meets the ground
	const FVec Look = Heading(Yaw, Pitch - 0.03f), From{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}; float Reach = 140.f; for (float Q = 20.f; Q < 160.f; Q += 3.f) { const FVec P = From + Look * Q; if (P.Y < FMath::Max(Sim->Tide, HeightAt(P.X, P.Z))) { Reach = Q; break; } } D.Aim = (From + Look * Reach - D.Mouth()).Unit();
	const int32 Before = Sim->PlayerKills; const float Health = D.Health; D.Fly(*Sim, Dt, Yaw, Pitch + 0.1f, In.bRun ? 1.35f : In.Forward > 0.f ? 0.9f : In.bSlow ? 0.05f : 0.5f, In.bAttack, true); if (D.bBreathing) Shake = FMath::Max(Shake, 0.07f);
	if (D.Scald(Dragons, Dt)) { MarkKind = 0; MarkLeft = 0.2f; } if (Sim->PlayerKills > Before) { MarkKind = 1; MarkLeft = 0.2f; } DragonHurt = FMath::Clamp(DragonHurt + (D.Health < Health ? 1.5f : -1.f) * Dt, 0.f, 0.6f);
	if (D.Down > 0.f && !bWasDown) { ++DragonFalls; Sim->Drain(D.Side, 3.f); Say(FString::Printf(TEXT("%s is hurt and pulls out of the fight. Hold on."), ANSI_TO_TCHAR(D.Breed().Name)), 4.f); } bWasDown = D.Down > 0.f;
}
// "-StrandDemo=0" to "=7" on the command line plays that person without anyone at the keys, takes a picture every 20 seconds
// and logs how long frames took. "-StrandDemo=-1" does the same at the menu.
void AStrandBattle::Demo(float Dt)
{
	if (Phase == EStrandPhase::Menu && DemoHero >= 0 && DemoClock > 8.f) Begin(DemoHero);
	DemoClock += Dt; DemoShot += Dt; if (DemoClock > 8.f) { DemoFrames.Add(Dt * 1000.f); const double Now[4] = {FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime), FPlatformTime::ToMilliseconds(GRHIThreadTime), FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())}; for (int32 I = 0; I < 4; ++I) DemoCost[I] += Now[I]; }
	if (!bDemoProfiled && DemoClock > 95.f && GEngine) { bDemoProfiled = true; GEngine->Exec(GetWorld(), TEXT("ProfileGPU")); }      // once, when the lines have met
	if (DemoShot < 20.f) return; DemoShot = 0;
	if (DemoFrames.Num() > 20)
	{
		DemoFrames.Sort(); double Sum = 0; int32 Late = 0; for (const float F : DemoFrames) { Sum += F; Late += F > 17.2f; } const int32 N = DemoFrames.Num();
		UE_LOG(LogTemp, Display, TEXT("StrandDemo: hero %d, %.0f s in, %.1f frames a second, average %.2f ms, 99th percentile %.2f ms, worst %.2f ms, %.1f%% of frames late for 60"), DemoHero, DemoClock, N / Sum * 1000.0, Sum / N, DemoFrames[N * 99 / 100], DemoFrames.Last(), 100.f * Late / N);
	}
	if (const int32 N = DemoFrames.Num()) UE_LOG(LogTemp, Display, TEXT("StrandDemo: average ms: game %.2f, draw %.2f, RHI %.2f, GPU %.2f; of game: battle rules %.2f, armies %.2f, effects %.2f, sound %.2f"), DemoCost[0] / N, DemoCost[1] / N, DemoCost[2] / N, DemoCost[3] / N, DemoCost[4] / N, DemoCost[5] / N, DemoCost[6] / N, DemoCost[7] / N);
	for (double& C : DemoCost) C = 0;
	DemoFrames.Reset(); FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandDemo_%d_%03d.png"), DemoHero, FMath::RoundToInt(DemoClock)), true, false);
}
void AStrandBattle::Tick(float Dt)
{
	Super::Tick(Dt); if (bDemo) Demo(Dt); Dt = FMath::Min(Dt, 0.05f); const float Real = Dt; if (Phase == EStrandPhase::Playing) Dt *= Story.Director.Slow; MessageLeft -= Dt; MarkLeft -= Dt; if (!Sim) return; Sound.Hold(Phase == EStrandPhase::Paused); if (Phase == EStrandPhase::Paused) return;
	Clock += Dt; Shake = FMath::Max(0.f, Shake - Dt * 1.6f); const bool bField = Phase != EStrandPhase::Menu, bPlaying = Phase == EStrandPhase::Playing, bRider = bField && Hero().Kind == EHeroKind::Rider;
	Sim->EarX = float(Eye.X) / 100.f; Sim->EarZ = float(Eye.Y) / 100.f; const double T0 = FPlatformTime::Seconds(); if (!bField) Troupe.Warm(); else if (!Story.Director.Holding()) Sim->Step(Dt); DemoCost[4] += (FPlatformTime::Seconds() - T0) * 1000.0;
	if (bPlaying)
	{
		const FHeroInput In = ReadInput(Dt);
		if (Fighter)
		{
			const int32 WasFallen = Fighter->Falls; Fighter->Update(Dt, In, Dragons); Yaw = Fighter->LookYaw; Pitch = Fighter->LookPitch; if (Fighter->bLanded) { MarkKind = Fighter->LastHits.Killed > 0; MarkLeft = 0.2f; } if (Fighter->Falls > WasFallen) Say(TEXT("You have fallen. Another takes up your arms."), 4.4f);
			if (Fighter->bBlocked) Effects.Guard(*Fighter);
		}
		else PlayRider(Dt, In);
	}
	const int32 Ridden = bRider ? Hero().Dragon : -1;
	for (FDragon& D : Dragons) if (D.Id != Ridden) D.Pilot(*Sim, Dt, Dragons, Ridden); else if (!bPlaying) D.Fly(*Sim, Dt, D.Yaw, 0.1f, 0.5f, false, true);
	if (bField && !Story.Director.Holding()) Tale.Update(Dt, *Sim, Dragons, Fighter ? Fighter->Falls : 0);
	if (bField && !Story.Director.Holding()) { if (Ask.bOpen && Ask.Answer >= 0) Tale.Choose(Ask.Answer == 0); if (!Ask.bOpen) Ask.Answer = -1; Ask.bOpen = Tale.Choice == EChoice::Asking; Ask.Left = Tale.ChoiceLeft; }
	const double S0 = FPlatformTime::Seconds(); if (bField) TellStory(Real);
	{ FEars Ears; Ears.Pos = {float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}; Ears.bField = bField; Ears.Fighter = bField ? Fighter.Get() : nullptr; Ears.Riding = Ridden; Ears.Mine = MySide(); Sound.Tick(Dt, *Sim, {&Dragons[0], &Dragons[1], &Dragons[2]}, Ears); }      // hears the events before they are cleared
	DemoCost[7] += (FPlatformTime::Seconds() - S0) * 1000.0; ReadEvents(); if (bField && Story.Director.bMoment) { const FString Words = Story.Words(Story.Director.Line, Story.Director.MomentSide == MySide()); if (!Words.IsEmpty()) Say(Words, 3.5f); } MoveCamera(Dt); const double T1 = FPlatformTime::Seconds(); DrawArmies(Dt); const double T2 = FPlatformTime::Seconds(); DrawDragons(Dt); { FBreather Fires[3]; for (int32 S = 0; S < 3; ++S) Fires[S] = {&Dragons[S], DragonFires[S].Fire, DragonFires[S].Girth}; Effects.Frame(*Sim, MakeArrayView(Fires), Eye, Camera->GetForwardVector(), Dt); } DemoCost[5] += (T2 - T1) * 1000.0; DemoCost[6] += (FPlatformTime::Seconds() - T2) * 1000.0; Field.Frame(Sim->Tide, Eye, Clock);
	if (bPlaying && Sim->Winner >= 0 && Story.Director.bOver) Phase = EStrandPhase::Over;
}
void AStrandBattle::TellStory(float Real)
{
	FDirector& D = Story.Director; const bool bRider = IsRider(); FDragon& Mine = Mount();
	Story.Input(UGameplayStatics::GetPlayerController(this, 0), bDemo); if (bRider && D.bCut && !D.HasCamera()) { Mine.Reset(); Mine.Join(); Yaw = Mine.Yaw; Pitch = -0.1f; }      // skipped: back to the start of the ring
	if (!bRider && Fighter) { if (Hero().Side == Dragons[Tessarion].Side) Dragons[Tessarion].Salute(Fighter->Pos); if (D.HasCamera() && !Fighter->IsDown()) Fighter->Health = Hero().Health; }
	FPlayerView Me; Me.Side = MySide(); Me.bRider = bRider; Me.Ridden = bRider ? Hero().Dragon : -1; Me.Pos = Fighter ? Fighter->Pos : Mine.Pos; Me.Yaw = Yaw; Me.bDown = Fighter && Fighter->IsDown(); Me.Play = PlayView; const bool bSkipped = D.bCut && !D.HasCamera();
	Story.Frame(Real, *Sim, Dragons, Me); if (bSkipped) bSnap = true; if (D.bMoment) Shake = FMath::Max(Shake, D.Jolt);
}
void AStrandBattle::ReadEvents()
{
	const int32 Mine = MySide();
	for (const FBattleEvent& E : Sim->Events)
	{
		const FVector Spot = ToUnreal(E.X, E.Y, E.Z); const float Far = FVector::Dist2D(Spot, Eye) / 100.f;
		Effects.Event(*Sim, E);
		switch (E.Type)
		{
		case EEvent::PlayerArrow: MarkKind = E.bKilled; MarkLeft = 0.2f; break;
		case EEvent::PointTaken: Say(FString::Printf(TEXT("%s: %s"), ANSI_TO_TCHAR(Sim->Points[E.Index].Name), E.Side ? TEXT("held by the greens") : TEXT("held by the blacks"))); break;
		case EEvent::Rout: if (Far < 90.f) Say(E.Side == Mine ? TEXT("One of your companies is breaking") : TEXT("They are breaking")); break;
		case EEvent::Blow: case EEvent::ArrowStuck: case EEvent::Fall: case EEvent::Loose: case EEvent::ArrowHit: break;      // for the effects and the sound
		case EEvent::Charge: case EEvent::Count: break;
		case EEvent::PosternOpens: Say(TEXT("The postern is open. The Winter Wolves are out."), 5.f); break;
		case EEvent::LeaderDown: Say(FString::Printf(TEXT("%s has fallen"), ANSI_TO_TCHAR(Sim->Leaders[E.Index].Name)), 4.5f); break;
		case EEvent::DragonComes: Say(FString::Printf(TEXT("%s comes on %s"), ANSI_TO_TCHAR(Breeds[E.Index].Rider), ANSI_TO_TCHAR(Breeds[E.Index].Name)), 5.f); break;
		case EEvent::Betrayal: Say(FString::Printf(TEXT("%s has changed sides. %s is burning the town."), ANSI_TO_TCHAR(Breeds[E.Index].Rider), ANSI_TO_TCHAR(Breeds[E.Index].Name)), 6.f); break;
		case EEvent::GateOpens: Say(TEXT("The gates of Tumbleton are open"), 6.f); break;
		case EEvent::CrossingFills: Say(TEXT("The ford is choked with men"), 4.f); break;
		}
	}
	Sim->Events.clear();
}

// ---------------------------------------------------------------- drawing
void AStrandBattle::ShowSoldier(int32 Crowd, int32 Lod, const FVector& Spot, float Heading, float RowA, float RowB, float Blend, float Seed, float Hurt)
{
	const float D[6] = {RowA, RowB, Blend, Heading, Seed, Hurt}; for (int32 L = Lod; L < 4; ++L) if (Crowds[Crowd].Pools[L].Add(Spot, D)) return;
}
void AStrandBattle::DrawArmies(float Dt)
{
	const FBattle& B = *Sim; using FClip = const FStrandClip*; struct FSet { FClip Idle, Walk, Run, Block, Ready, Back, Strafe[2], Attack[4], Parry[2], Dodge, Stagger[4], Down[2], Rise[2], Death[4]; bool bRises; }; TArray<FSet, TInlineAllocator<24>> Sets;
	for (const FStrandCrowd& Crowd : Crowds)      // a set without a clip uses the nearest it has
	{
		const FStrandRig& R = Crowd.Rig; const FStrandClip &Idle = R.Clip(TEXT("Idle")), &Walk = R.Clip(TEXT("Walk")), &Hit = R.Clip(TEXT("Attack1"), R.Clip(TEXT("Attack"))), &Block = R.Clip(TEXT("Block"), Idle), &Parry = R.Clip(TEXT("Parry1"), Block), &Death = R.Clip(TEXT("DeathB"), R.Clip(TEXT("Death"))), &Reel = R.Clip(TEXT("StaggerB"), Block), &Down = R.Clip(TEXT("DownB"), Death), &Rise = R.Clip(TEXT("RiseB"), Down); FSet& S = Sets.AddDefaulted_GetRef();
		S = {&Idle, &Walk, &R.Clip(TEXT("Run"), Walk), &Block, &R.Clip(TEXT("Ready"), Block), &R.Clip(TEXT("Back"), Walk), {&R.Clip(TEXT("StrafeL"), Walk), &R.Clip(TEXT("StrafeR"), Walk)}, {&Hit, &R.Clip(TEXT("Attack2"), Hit), &R.Clip(TEXT("Attack3"), Hit), &R.Clip(TEXT("Attack4"), Hit)}, {&Parry, &R.Clip(TEXT("Parry2"), Parry)}, &R.Clip(TEXT("Dodge"), Block),
			{&Reel, &R.Clip(TEXT("StaggerF"), Reel), &R.Clip(TEXT("StaggerL"), Reel), &R.Clip(TEXT("StaggerR"), Reel)}, {&Down, &R.Clip(TEXT("DownF"), Down)}, {&Rise, &R.Clip(TEXT("RiseF"), Rise)}, {&Death, &R.Clip(TEXT("DeathF"), Death), &R.Clip(TEXT("DeathL"), Death), &R.Clip(TEXT("DeathR"), Death)}, &Rise != &Down};
	}
	const FVector Forward = Camera->GetForwardVector(); const float CosHalf = FMath::Cos(FMath::DegreesToRadians(FMath::Min(80.f, Camera->FieldOfView * 0.5f + 12.f)));
	// the archers' clip looses its arrow about two thirds through, and the battle looses at the start of the attack, so theirs plays from the release
	auto Legs = [&](const FSet& S, float StridePhase, float Amp, float Ready, float Seed, float& A, float& C, float& Mix)
	{
		const float Stride = FMath::Frac(StridePhase / UE_TWO_PI), Breath = FMath::Frac(Clock / S.Idle->Seconds + Seed * 7.f); A = Ready > 0.5f ? S.Ready->Row(FMath::Frac(Clock / S.Ready->Seconds + Seed * 7.f)) : S.Idle->Row(Breath); C = A; Mix = 0.f;
		if (Amp > 0.6f) { A = S.Walk->Row(Stride); C = S.Run->Row(Stride); Mix = FMath::GetRangePct(0.6f, 0.95f, FMath::Min(0.95f, Amp)); } else if (Amp > 0.02f) { C = S.Walk->Row(Stride); Mix = FMath::Min(1.f, Amp / 0.35f); }
	};
	auto Way = [](float Fall) { const float F = FMath::UnwindRadians(Fall); return FMath::Abs(F) > 2.36f ? 0 : FMath::Abs(F) < 0.79f ? 1 : F > 0.f ? 2 : 3; };
	auto Pose = [&](const FSet& S, int32 I, float& A, float& C, float& Mix)
	{
		const float T = B.ActT[I]; const int32 W = Way(B.Fall[I]), Half = FMath::Abs(FMath::UnwindRadians(B.Fall[I])) < UE_HALF_PI ? 1 : 0; Legs(S, B.Phase[I], B.Amp[I], B.Ready[I], B.Seed[I], A, C, Mix); auto Over = [&](float Row, float Weight) { if (Mix > 0.5f) A = C; C = Row; Mix = FMath::Clamp(Weight, 0.f, 1.f); };
		if (B.Dead[I] > 0.f) { Over(S.Death[W]->Row(B.Dead[I]), B.Dead[I] * 5.f); return; }
		switch (B.Act[I])
		{
		case EAct::Swing: Over(S.Attack[FMath::Min<int32>(3, B.Move[I])]->Row(T), FMath::Min(T, 1.f - T) * 7.f); break;
		case EAct::Loose: Over(S.Attack[0]->Row(FMath::Lerp(0.6f, 1.f, T)), FMath::Min(T, 1.f - T) * 7.f); break;      // the clip looses at 0.6, the battle at the start
		case EAct::Parry: Over(S.Parry[B.Move[I] & 1]->Row(T), FMath::Min(T, 1.f - T) * 8.f); break;
		case EAct::Dodge: Over(S.Dodge->Row(T), FMath::Min(T, 1.f - T) * 8.f); break;
		case EAct::Stagger: Over(S.Stagger[W]->Row(T), FMath::Min(T * 14.f, (1.f - T) * 5.f)); break;
		case EAct::Down: Over(S.Down[Half]->Row(T * 2.6f), T * 12.f); break;
		case EAct::Rise: Over(S.Rise[Half]->Row(S.bRises ? T : 1.f - T), (1.f - T) * 6.f); break;
		default: break;
		}
	};
	// each soldier's look is theirs for the whole battle, whether drawn as crowd or in full
	if (CrowdOf.Num() != B.Count) { CrowdOf.Init(255, B.Count); LookOf.Init(-1, B.Count); for (int32 I = 0; I < B.Count; ++I) { const int32 K = B.Side[I] * 3 + B.Arm[I], N = KindLooks[K].Num(), Q = N ? FMath::Min(N - 1, int32(B.Seed[I] * N)) : 0; if (KindCrowds[K].Num()) CrowdOf[I] = uint8(KindCrowds[K][FMath::Min(Q, KindCrowds[K].Num() - 1)]); if (N) LookOf[I] = int8(KindLooks[K][Q]); } }
	const UStrandCast& Settings = *GetDefault<UStrandCast>(); const bool bFull = Troupe.HasAny(), bScene = Story.Director.HasCamera();
	if (bFull)
	{
		Near.Reset(); const float Edge = Settings.CloseRange * 100.f;
		for (int32 I = 0; I < B.Count; ++I)
		{
			if (B.Out[I] || LookOf[I] < 0) continue; const FVector To = ToUnreal(B.X[I], B.Y[I], B.Z[I]) - Eye; const float Far = float(To.Size()); if ((bScene && Far < 160.f) || Far > Edge * 1.15f || (Far > Edge && (!Troupe.BodyOf.IsValidIndex(I) || Troupe.BodyOf[I] == INDEX_NONE))) continue;
			const bool bBehind = Far > 300.f && FVector::DotProduct(To, Forward) < Far * CosHalf; Near.Add({I, LookOf[I], Far * (bBehind ? 2.5f : 1.f) * (B.Dead[I] >= 1.f ? 1.6f : 1.f)});      // those in view and still fighting come first
		}
		Troupe.Embody(Near, B.Count);
		for (const FStrandNear& N : Near)
		{
			const int32 I = N.Who, Body = Troupe.BodyOf[I]; if (Body == INDEX_NONE) continue; FStrandMoment M; M.Spot = ToUnreal(B.X[I], B.Y[I], B.Z[I]); M.Heading = Turns(B.Yaw[I]); M.Dead = B.Dead[I]; M.Ready = B.Ready[I]; M.Fall = B.Fall[I]; M.Swing = B.Move[I]; M.bLow = B.Move[I] == 3;
			const float T = FMath::Max(0.001f, B.ActT[I]); switch (B.Act[I]) { case EAct::Swing: case EAct::Loose: M.Attack = T; break; case EAct::Parry: M.Parry = T; break; case EAct::Dodge: M.Dodge = 1.f - T; break; case EAct::Stagger: M.Stagger = T; break; case EAct::Down: M.Down = T; break; case EAct::Rise: M.Rise = T; break; default: break; }
			if (const int32 Foe = B.Target[I]; Foe >= 0) M.Look = FMath::Atan2(B.X[Foe] - B.X[I], B.Z[Foe] - B.Z[I]) - B.Yaw[I];
			 M.Health = B.Health[I]; M.Seed = B.Seed[I]; M.bBow = B.Arm[I] == Bow; Troupe.Play(Body, M, Dt, Clock);
		}
	}
	for (int32 I = 0; I < B.Count; ++I)
	{
		if (B.Out[I] || CrowdOf[I] == 255 || (bFull && Troupe.BodyOf[I] != INDEX_NONE)) continue; const FVector Spot = ToUnreal(B.X[I], B.Y[I], B.Z[I]), To = Spot - Eye; const float Far = float(To.Size()) / 100.f; if (bScene && Far < 1.6f) continue;      // no one stands in the lens
		if (Far > 25.f && FVector::DotProduct(To, Forward) < To.Size() * CosHalf) continue;      // behind the view; the near ring stays for its shadows
		const int32 Crowd = CrowdOf[I], Lod = Far < LodRange[0] ? 0 : Far < LodRange[1] ? 1 : Far < LodRange[2] ? 2 : 3; float A, C, Mix; Pose(Sets[Crowd], I, A, C, Mix); ShowSoldier(Crowd, Lod, Spot, B.Yaw[I], A, C, Mix, B.Seed[I], 0.f);
	}
	FStrandBody* Star = nullptr; const int32 Kind = Hero().Side * 3 + int32(Hero().Kind);
	if (Fighter && Phase != EStrandPhase::Menu) { Star = Troupe.Star(StarPlayer, HeroRoles[HeroIndex]); if (!Star) Star = Troupe.Star(StarPlayer, SoldierNames[Kind]); }
	if (Star)
	{
		const FFighter& F = *Fighter; FStrandMoment M; M.Spot = At(F.Pos); M.Heading = Turns(F.Yaw); M.Attack = F.Attack; M.Swing = F.Combo; M.Dead = F.Dead; M.Ready = 1.f; M.Fall = F.HitFrom + UE_PI - F.Yaw; M.Look = F.LookYaw - F.Yaw; M.Draw = F.Draw; M.Guard = F.Guard; M.Dodge = F.Dodging(); M.Health = F.Health / Hero().Health; M.Seed = 0.42f; M.bBow = F.Hero.Kind == EHeroKind::Bow; Troupe.Play(*Star, M, Dt, Clock);
	}
	else Troupe.HideStar(StarPlayer);
	if (!Star && Fighter && Phase != EStrandPhase::Menu && KindCrowds[Kind].Num())
	{
		const FFighter& F = *Fighter; const int32 Crowd = KindCrowds[Kind][0]; const FSet& S = Sets[Crowd]; float A, C, Mix; Legs(S, F.Phase, F.Amp, 1.f, 0.42f, A, C, Mix);
		if (F.Dead > 0.f) { C = S.Death[0]->Row(F.Dead); Mix = FMath::Min(1.f, F.Dead * 5.f); } else if (F.Attack > 0.f) { C = S.Attack[F.Combo % 3]->Row(F.Attack); Mix = FMath::Min(1.f, FMath::Min(F.Attack, 1.f - F.Attack) * 7.f); }
		else if (F.Draw > 0.f) { C = S.Attack[0]->Row(F.Draw * 0.62f); Mix = FMath::Min(1.f, F.Draw * 4.f); } else if (F.Guard > 0.05f) { C = S.Block->Row(0.5f); Mix = F.Guard; } ShowSoldier(Crowd, 0, At(F.Pos), F.Yaw, A, C, Mix, 2.f, F.Hurt);      // a seed of 2 marks the player: the material gives them a clean, brighter coat
	}
	for (FStrandCrowd& Crowd : Crowds) for (FStrandPool& P : Crowd.Pools) P.Flush();
	int32 Id = 0; for (const FCompany& U : B.Companies) { ++Id; if (U.State >= EState::Rout || !U.Counted) continue; const float D[6] = {float(U.Side), Id * 0.37f, 0, 0, 0, 0}; FlagPool.Add(ToUnreal(U.X, HeightAt(U.X, U.Z) + 3.4f, U.Z), D, FRotator(0.f, 25.f, 90.f).Quaternion(), FVector(1.5f, 2.1f, 1.f)); } FlagPool.Flush();
}
void AStrandBattle::DrawDragons(float Dt)
{
	for (int32 S = 0; S < 3; ++S)
	{
		const FDragon& D = Dragons[S]; const FStrandRig& R = DragonRigs[S]; FStrandBody* Body = Troupe.Star(StarDragon + S, DragonRoles[S]); if (!R.Bones && !Body) continue; const bool bDive = D.Pitch < -0.35f; const FStrandClip &Fly = R.Clip(TEXT("Fly")), &Glide = R.Clip(bDive ? TEXT("Dive") : TEXT("Glide")), &Breathe = R.Clip(TEXT("Breathe"));
		DragonClip[S] = FMath::Frac(DragonClip[S] + Dt * (0.55f + D.FlapAmount * 0.5f) / Fly.Seconds * 1.2f); const float Want = D.bBreathing ? 1.f : FMath::Clamp((D.FlapAmount - 0.35f) * 2.6f, 0.f, 1.f); DragonBlend[S] += (Want - DragonBlend[S]) * FMath::Min(1.f, Dt * 3.f);
		const float Slow = FMath::Frac(Clock / Glide.Seconds), V[6] = {Glide.Row(Slow), D.bBreathing ? Breathe.Row(FMath::Frac(Clock / Breathe.Seconds)) : Fly.Row(DragonClip[S]), DragonBlend[S], 0.f, 0.f, 0.f};
		// heading, then climb about the wing axis, then bank about the spine; the material is told to add no yaw of its own
		const FVec F = Heading(D.Yaw, D.Pitch); const FVector Nose = FVector(F.X, F.Z, F.Y), Side0 = FVector::CrossProduct(Nose, FVector::UpVector).GetSafeNormal(), Up0 = FVector::CrossProduct(Side0, Nose), Up = Up0.RotateAngleAxisRad(-D.Roll, Nose); const FQuat Turn = FRotationMatrix::MakeFromYZ(Nose, Up).ToQuat(); 
		if (Body)
		{
			Troupe.PlayDragon(*Body, FTransform(Turn, At(D.Pos)), DragonClip[S], FMath::Clamp((D.FlapAmount - 0.35f) * 2.6f, 0.f, 1.f), FMath::Clamp((-D.Pitch - 0.25f) * 5.f, 0.f, 1.f), D.bBreathing ? DragonBlend[S] : 0.f, Clock);
			if (FStrandBody* Rider = RiderOf[S] < 0 ? nullptr : Troupe.Star(StarRider + S, HeroRoles[RiderOf[S]])) { if (FStrandBody* Mount = Troupe.Star(StarDragon + S, DragonRoles[S])) Troupe.PlayRider(*Rider, *Mount, Clock); } continue;      // asked for again: adding the rider may have moved the dragon's record
		}
		const FVector Spot = At(D.Pos) - Turn.RotateVector(FVector(0, 0, DragonHip * 100.f * DragonSize[S]));
		for (FStrandPool& P : DragonPools[S]) { P.Add(Spot, V, Turn, FVector(DragonSize[S])); P.Flush(); }
	}
}
// blur rises in a sprint, a blow taken and a fast flight, and is held back while the view turns: see Core/StrandBlur.h
static TAutoConsoleVariable<float> CVarBlur(TEXT("Strand.Blur"), 1.f, TEXT("Motion blur. 0 none, 1 as made, 2 twice as strong."));
void AStrandBattle::BlurFrame(float Dt)
{
	FBlurSense S; S.Yaw = Yaw; S.Pitch = Pitch;
	if (Phase == EStrandPhase::Menu) Blur.Reset();
	else if (Fighter) { S.X = Fighter->Pos.X; S.Y = Fighter->Pos.Y; S.Z = Fighter->Pos.Z; S.Walk = Hero().Speed * 0.95f; S.Run = Hero().Speed * 1.4f; S.Hurt = FMath::Max(Fighter->Hurt, Fighter->Shake); S.bStriking = Fighter->Attack > 0.f; Blur.Step(S, Dt); }
	else { const FDragon& D = Mount(); S.X = D.Pos.X; S.Y = D.Pos.Y; S.Z = D.Pos.Z; S.Walk = 26.f; S.Run = 54.f; S.Hurt = Shake; S.bFlying = true; Blur.Step(S, Dt); }
	Camera->PostProcessSettings.MotionBlurAmount = Blur.Amount * FMath::Clamp(CVarBlur.GetValueOnGameThread(), 0.f, 2.f);
}
void AStrandBattle::MoveCamera(float Dt)
{
	BlurFrame(Dt);
	FVector Facing; float Held; if (Field.View(Eye, Facing, Held)) { Camera->SetWorldLocationAndRotation(Eye, Facing.Rotation()); Camera->SetFieldOfView(Held); return; }
	FVec Want, Look; float Fov = 62.f, Follow = 22.f; const float Jolt = (Fighter ? FMath::Max(Fighter->Shake, Story.Director.Jolt) * 0.32f : Shake * 1.4f) * FStrandOptions::Get().Shake; const bool bJump = bSnap;
	if (Phase == EStrandPhase::Menu && bMenuView) { Want = MenuView.Eye; Look = MenuView.Look; Fov = MenuView.Fov - 10.f; Follow = 60.f; }
	else if (Phase == EStrandPhase::Menu) { const float A = Clock * 0.035f; Want = {-262.f + FMath::Sin(A) * 26.f, HeightAt(-262.f, 30.f) + 6.2f, -78.f + FMath::Cos(A) * 20.f}; Look = (FVec{-120.f, 13.f, 62.f} - Want).Unit(); Fov = 46.f; Follow = 60.f; }
	else if (Fighter)
	{
		const bool bAim = Hero().Kind == EHeroKind::Bow && Fighter->Draw > 0.f; const float Back = bAim ? 2.2f : 4.7f, Beside = bAim ? 0.74f : 0.62f, H = bAim ? 1.85f : 2.15f; Look = Heading(Yaw, Pitch); Want = Fighter->Pos + Look * -Back + FVec{-FMath::Cos(Yaw) * Beside, H, FMath::Sin(Yaw) * Beside}; float X = Want.X, Z = Want.Z; if (PierPush(X, Z, 0.3f)) { Want.X = X; Want.Z = Z; } Fov = bAim ? 42.f : FStrandOptions::Get().View - 10.f;
	}
	else { const FDragon& D = Mount(); const float Long = D.Breed().Length; Look = Heading(Yaw, Pitch); Want = D.Pos + Look * -(12.f + Long * 0.95f + D.Speed * 0.13f) + FVec{0, 3.f + Long * 0.26f, 0}; Fov = 62.f + D.Speed * 0.22f; Follow = 9.f; }
	Want.Y = FMath::Max3(Want.Y, HeightAt(Want.X, Want.Z) + 0.35f, Sim->Tide + 0.35f); PlayView = {Want, Look, Fov + 10.f}; if (Phase != EStrandPhase::Menu && Story.Director.HasCamera()) { Story.Look(Camera, Eye); bSnap = false; return; } Fov += Story.Director.Widen; const FVector Goal = At(Want); Eye = bSnap ? Goal : FMath::Lerp(Eye, Goal, 1.f - FMath::Exp(-Follow * Dt)); bSnap = false; const FVector Dir(Look.X, Look.Z, Look.Y);
	Camera->SetWorldLocationAndRotation(Eye + FMath::VRand() * Jolt * 50.f, Dir.Rotation()); Camera->SetFieldOfView(bJump ? Fov + 10.f : FMath::FInterpTo(Camera->FieldOfView, Fov + 10.f, Dt, 6.f)); const float Red = Fighter ? FMath::Max(Fighter->Hurt, 0.35f - Fighter->Health / Hero().Health) : DragonHurt; Camera->PostProcessSettings.bOverride_SceneColorTint = true; Camera->PostProcessSettings.SceneColorTint = FMath::Lerp(FLinearColor::White, FLinearColor(1.f, 0.45f, 0.4f), Phase == EStrandPhase::Menu ? 0.f : FMath::Clamp(Red, 0.f, 0.8f));
}
