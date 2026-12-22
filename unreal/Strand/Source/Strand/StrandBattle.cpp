#include "StrandBattle.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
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
const TCHAR* DragonFiles[2] = {TEXT("dragon_pale"), TEXT("dragon_rust")};
const int32 LodCap[4] = {60, 600, 3000, 7000};      // for each of the six kinds, shared between their looks
const TCHAR* HeroRoles[8] = {TEXT("hero_marr"), TEXT("hero_teck"), TEXT("hero_quill"), TEXT("hero_sallow"), TEXT("hero_roe"), TEXT("hero_thatch"), TEXT("hero_ames"), TEXT("hero_oster")};
enum { StarPlayer, StarDragon, StarRider = StarDragon + 2 };      // bodies kept for the player, each dragon and each rider
const float LodRange[3] = {18.f, 60.f, 190.f};      // metres
constexpr int32 MaxPuffs = 2400, MaxStuck = 1800;
constexpr float DragonHip = 4.7f;                   // the model stands on its feet; the battle flies its chest
const FLinearColor FireColour[2] = {FLinearColor(0.45f, 0.75f, 1.2f), FLinearColor(1.3f, 0.5f, 0.12f)};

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
	Super::BeginPlay(); BuildField(); BuildArmies(); Muster();
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0)) PC->SetViewTargetWithBlend(this);
	bDemo = FParse::Value(FCommandLine::Get(), TEXT("StrandDemo="), DemoHero);
}
void AStrandBattle::EndPlay(const EEndPlayReason::Type Reason) { Fighter.Reset(); Super::EndPlay(Reason); }
void AStrandBattle::Muster()
{
	Fighter.Reset(); Troupe.Release();      // the fighter holds a reference to the old battle, so it goes first
	Sim = MakeUnique<FBattle>(uint32(FMath::Rand()) + 1u); for (int32 S = 0; S < 2; ++S) Dragons[S] = MakeUnique<FDragon>(S);
	CrowdOf.Reset(); Puffs.Reset(); Stuck.Reset(); NextStuck = 0; bSnap = true; DragonFalls = 0; bWasDown = false; Shake = DragonHurt = 0;
}
void AStrandBattle::Begin(int32 InHero)
{
	HeroIndex = FMath::Clamp(InHero, 0, int32(Heroes.size()) - 1); Muster(); Yaw = Hero().Side ? -UE_HALF_PI : UE_HALF_PI; Pitch = -0.1f; if (Hero().Kind != EHeroKind::Rider) Fighter = MakeUnique<FFighter>(*Sim, Hero()); else Sim->PlayerKills = 0;
	Phase = EStrandPhase::Playing; Say(Hero().Kind == EHeroKind::Rider ? TEXT("Ride with the first charge") : TEXT("Advance with your line"), 4.f);
}
void AStrandBattle::ToMenu() { Phase = EStrandPhase::Menu; Muster(); }
void AStrandBattle::SetPaused(bool bPause) { if (Phase == EStrandPhase::Playing && bPause) Phase = EStrandPhase::Paused; else if (Phase == EStrandPhase::Paused && !bPause) Phase = EStrandPhase::Playing; }

void AStrandBattle::BuildField()
{
	auto Add = [this]<typename T>(T* C) { C->SetupAttachment(RootComponent); return C; };
	UDirectionalLightComponent* Sun = Add(NewObject<UDirectionalLightComponent>(this)); Sun->SetMobility(EComponentMobility::Movable); Sun->SetWorldRotation(FRotator(-12.5f, -49.6f, 0.f)); Sun->SetIntensity(9.f); Sun->bUseTemperature = true; Sun->SetTemperature(4300.f); Sun->SetAtmosphereSunLight(true); Sun->SetEnableLightShaftBloom(true); Sun->RegisterComponent();
	Add(NewObject<USkyAtmosphereComponent>(this))->RegisterComponent(); UVolumetricCloudComponent* Clouds = Add(NewObject<UVolumetricCloudComponent>(this)); if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"))) Clouds->SetMaterial(M); Clouds->RegisterComponent();
	USkyLightComponent* Sky = Add(NewObject<USkyLightComponent>(this)); Sky->SetMobility(EComponentMobility::Movable); Sky->bRealTimeCapture = true; Sky->RegisterComponent();
	UExponentialHeightFogComponent* Fog = Add(NewObject<UExponentialHeightFogComponent>(this)); Fog->SetFogDensity(0.012f); Fog->SetFogHeightFalloff(0.08f); Fog->SetVolumetricFog(true); Fog->RegisterComponent();
	UPostProcessComponent* Post = Add(NewObject<UPostProcessComponent>(this)); Post->bUnbound = true; FPostProcessSettings& P = Post->Settings;
	P.bOverride_BloomIntensity = true; P.BloomIntensity = 0.7f; P.bOverride_VignetteIntensity = true; P.VignetteIntensity = 0.45f; P.bOverride_FilmGrainIntensity = true; P.FilmGrainIntensity = 0.12f; P.bOverride_MotionBlurAmount = true; P.MotionBlurAmount = 0.25f; P.bOverride_AutoExposureMinBrightness = true; P.AutoExposureMinBrightness = -2.f; P.bOverride_AutoExposureMaxBrightness = true; P.AutoExposureMaxBrightness = 4.f;      // in EV100, to suit a sun of 9 lux rather than a real one of 100,000
	 Post->RegisterComponent();

	// the strand, in tiles so that what is behind the camera is not drawn
	UMaterialInterface* Ground = Sand = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_StrandGround")), this); constexpr int32 Tiles = 6, Quads = 100;
	for (int32 TZ = 0; TZ < Tiles; ++TZ) for (int32 TX = 0; TX < Tiles; ++TX)
	{
		TArray<TArray<FStrandVertex>> V; TArray<TArray<uint32>> I;
		for (int32 L = 0; L < 3; ++L)
		{
			const int32 N = Quads >> (L * 2), Row = N + 1; TArray<FStrandVertex>& Out = V.AddDefaulted_GetRef(); TArray<uint32>& Idx = I.AddDefaulted_GetRef();
			for (int32 J = 0; J <= N; ++J) for (int32 K = 0; K <= N; ++K)
			{
				const float X = -HalfW + (TX + float(K) / N) * FieldW / Tiles, Z = -HalfD + (TZ + float(J) / N) * FieldD / Tiles, E = 1.5f; FStrandVertex Q{}; Q.P = FVector3f(X, HeightAt(X, Z), Z); Q.N = FVector3f(HeightAt(X - E, Z) - HeightAt(X + E, Z), 2.f * E, HeightAt(X, Z - E) - HeightAt(X, Z + E)); Q.N.Normalize(); Q.UV = FVector2f(X, Z) * 0.1f; Q.Shade = 1.f; Out.Add(Q);
			}
			for (int32 J = 0; J < N; ++J) for (int32 K = 0; K < N; ++K) { const uint32 A = J * Row + K, B = A + 1, C = A + Row, D = C + 1; Idx.Append({A, C, B, B, C, D}); }
		}
		UStaticMesh* M = StrandAssets::BuildMesh(this, V, I, Ground); Keep.Add(M); Place(M, FTransform::Identity)->bUseAsOccluder = false;
	}
	if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"))) { Water = Place(Plane, FTransform(FQuat::Identity, ToUnreal(0, TideLow, 0), FVector(9000.f, 9000.f, 1.f))); Water->SetMaterial(0, StrandAssets::Material(TEXT("M_StrandWater"))); Water->SetCastShadow(false); }

	// the sea-bridge: a pier every 24 m, with a span between two whole piers unless it has fallen
	auto Prop = [this](const TCHAR* Name, const TCHAR* Set, int32 Lods)
	{
		TArray<FString> Files; for (int32 L = 0; L < Lods; ++L) Files.Add(FString::Printf(TEXT("%s_lod%d.smesh"), Name, L)); UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_StrandProp")), this); Keep.Add(M);
		for (const TCHAR* Kind : {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")}) if (UTexture2D* T = StrandAssets::Texture(FString::Printf(TEXT("T_%s_%s"), Set, Kind))) M->SetTextureParameterValue(Kind, T);
		UStaticMesh* Mesh = StrandAssets::LoadMesh(this, Files, M); Keep.Add(Mesh); return Mesh;
	};
	UStaticMesh* Pier = Prop(TEXT("bridge_pier"), TEXT("Masonry"), 3); UStaticMesh* PierBroken = Prop(TEXT("bridge_pier_broken"), TEXT("Masonry"), 3); UStaticMesh* Span = Prop(TEXT("bridge_span"), TEXT("Masonry"), 3); UStaticMesh* SpanBroken = Prop(TEXT("bridge_span_broken"), TEXT("Masonry"), 3);
	UStaticMesh* Rubble[2] = {Prop(TEXT("rubble_a"), TEXT("Masonry"), 3), Prop(TEXT("rubble_b"), TEXT("Masonry"), 3)}; UStaticMesh* Wreck[2] = {Prop(TEXT("wreck_long"), TEXT("Timber"), 1), Prop(TEXT("wreck_ribs"), TEXT("Timber"), 1)};
	const TSet<int32> Fallen = {-8, -7, -1, 0, 8, 9, 10, 15, 19, 20, 22}; FRandomStream R(5); const int32 K0 = FMath::CeilToInt(BridgeZ0 / BridgeStep), K1 = FMath::FloorToInt(BridgeZ1 / BridgeStep);
	auto Turned = [](float X, float Y, float Z, float Heading) { return FTransform(FRotator(0.f, Turns(Heading), 0.f), ToUnreal(X, Y, Z)); };
	for (int32 K = K0; K <= K1; ++K)
	{
		const float Z = K * BridgeStep; const bool bNext = K < K1 && !Fallen.Contains(K), bLast = K > K0 && !Fallen.Contains(K - 1);
		if (UStaticMesh* M = bNext || bLast ? Pier : PierBroken) Place(M, Turned(0, 0, Z, 0)); if (K == K1) continue;
		if (bNext) { if (Span) Place(Span, Turned(0, 0, Z + 12.f, 0)); }
		else { if (SpanBroken && R.FRand() < 0.4f) Place(SpanBroken, Turned(0, 0, Z + 12.f, 0)); for (int32 Q = 0; Q < 2; ++Q) if (Rubble[Q]) { const float X = R.FRandRange(-5.f, 5.f), RZ = Z + 8.f + Q * 8.f; Place(Rubble[Q], Turned(X, HeightAt(X, RZ), RZ, R.FRand() * 6.28f)); } }
	}
	const float Wrecks[7][3] = {{52, 218, 0.5f}, {-48, 262, 2.2f}, {118, 300, 1.2f}, {-150, 330, 0.1f}, {330, 240, 2.6f}, {-420, 290, 1.f}, {560, 330, 0.7f}};
	for (int32 I = 0; I < 7; ++I) if (UStaticMesh* M = Wreck[I % 2]) Place(M, Turned(Wrecks[I][0], HeightAt(Wrecks[I][0], Wrecks[I][1]), Wrecks[I][1], Wrecks[I][2]));
}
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
	for (int32 S = 0; S < 2; ++S)
	{
		if (!StrandAssets::LoadRig(this, FString(DragonFiles[S]) + TEXT(".sanim"), DragonRigs[S])) continue; Keep.Add(DragonRigs[S].Bones);
		for (int32 Q = 0; Q < 2; ++Q) { const FString Part = Q ? TEXT("_wingskin.smesh") : TEXT("_hide.smesh"); UMaterialInstanceDynamic* M = Skinned(FString(S ? TEXT("Rust") : TEXT("Pale")) + (Q ? TEXT("_WingSkin") : TEXT("_Hide")), DragonRigs[S], Q == 1); UStaticMesh* Mesh = StrandAssets::LoadMesh(this, {FString(DragonFiles[S]) + Part, FString(DragonFiles[S]) + TEXT("_lod1") + Part, FString(DragonFiles[S]) + TEXT("_lod2") + Part}, M); Keep.Add(Mesh); MakePool(DragonPools[S][Q], Mesh, M, 1, true)->SetBoundsScale(3.f); }
	}
	UStaticMesh* Rod = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")); UStaticMesh* Card = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	MakePool(ArrowPool, Rod, StrandAssets::Material(TEXT("M_StrandShaft")), FBattle::MaxArrows + MaxStuck, false); MakePool(PuffPool, Card, StrandAssets::Material(TEXT("M_StrandPuff")), MaxPuffs, false); MakePool(FlagPool, Card, StrandAssets::Material(TEXT("M_StrandFlag")), 160, true);
}

// ---------------------------------------------------------------- every frame
FHeroInput AStrandBattle::ReadInput(float Dt)
{
	FHeroInput In; APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0); if (!PC) return In; auto Down = [PC](const FKey& K) { return PC->IsInputKeyDown(K); }; float DX = 0, DY = 0; PC->GetInputMouseDelta(DX, DY);
	const bool bAim = Hero().Kind == EHeroKind::Bow && Down(EKeys::RightMouseButton); const float Fine = bAim ? 0.02f : 0.04f;
	In.LookYaw = -DX * Fine - PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX) * 0.04f; In.LookPitch = DY * Fine + PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY) * 0.03f;
	auto Dead = [](float V) { return FMath::Abs(V) < 0.2f ? 0.f : V; };
	In.Forward = float(Down(EKeys::W)) - float(Down(EKeys::S)) + Dead(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY)); In.Right = float(Down(EKeys::D)) - float(Down(EKeys::A)) + Dead(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX));
	In.bAttack = Down(EKeys::LeftMouseButton) || Down(EKeys::Gamepad_RightTrigger); In.bGuard = Down(EKeys::RightMouseButton) || Down(EKeys::Gamepad_LeftTrigger); In.bRun = Down(EKeys::LeftShift) || Down(EKeys::Gamepad_LeftThumbstick); In.bDodge = PC->WasInputKeyJustPressed(EKeys::SpaceBar) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right); In.bSlow = Down(EKeys::S);
	auto Order = [&](const FKey& Key, EOrder O, const TCHAR* Text) { if (Fighter && !Fighter->IsDown() && PC->WasInputKeyJustPressed(Key)) { const int32 N = Fighter->Command(O); Say(N ? FString::Printf(TEXT("%s: %d %s"), Text, N, N == 1 ? TEXT("company answers") : TEXT("companies answer")) : FString(TEXT("No company close enough to hear you"))); } };
	if (bDemo) { In = FHeroInput(); In.Forward = 1.f; if (Hero().Kind == EHeroKind::Rider) In.LookYaw = Dt * 0.35f;
		else if (Fighter) { const int32 Foe = Sim->NearestFoe(Fighter->Pos.X, Fighter->Pos.Z, Hero().Side, 45.f); const bool bShoot = Hero().Kind == EHeroKind::Bow; if (Foe >= 0) { const float A = Sim->X[Foe] - Fighter->Pos.X, C = Sim->Z[Foe] - Fighter->Pos.Z; In.LookYaw = FMath::UnwindRadians(FMath::Atan2(A, C) - Fighter->LookYaw) * FMath::Min(1.f, Dt * 5.f); In.Forward = FMath::Sqrt(A * A + C * C) > (bShoot ? 20.f : 2.f) ? 1.f : 0.f; } In.LookPitch = (-0.08f - Fighter->LookPitch) * Dt * 3.f; if (Sim->Time < 90.f && Foe < 0) In.Right = 0.35f; }
		 In.bRun = FMath::Frac(Clock * 0.1f) < 0.5f; In.bAttack = FMath::Frac(Clock * 0.7f) < 0.75f; return In; }
	Order(EKeys::Q, EOrder::Charge, TEXT("Charge")); Order(EKeys::F, EOrder::Follow, TEXT("Form on me")); Order(EKeys::E, EOrder::Hold, TEXT("Hold the line")); return In;
}
void AStrandBattle::PlayRider(float Dt, const FHeroInput& In)
{
	FDragon& D = *Dragons[Hero().Side]; Yaw = FMath::UnwindRadians(Yaw + In.LookYaw - In.Right * Dt * 0.9f); Pitch = FMath::Clamp(Pitch + In.LookPitch, -1.2f, 0.9f);
	// the breath goes where the centre of the view meets the ground
	const FVec Look = Heading(Yaw, Pitch - 0.03f), From{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}; float Reach = 140.f; for (float Q = 20.f; Q < 160.f; Q += 3.f) { const FVec P = From + Look * Q; if (P.Y < FMath::Max(Sim->Tide, HeightAt(P.X, P.Z))) { Reach = Q; break; } } D.Aim = (From + Look * Reach - D.Mouth()).Unit();
	const int32 Before = Sim->PlayerKills; const float Health = D.Health; D.Fly(*Sim, Dt, Yaw, Pitch + 0.1f, In.bRun ? 1.35f : In.Forward > 0.f ? 0.9f : In.bSlow ? 0.05f : 0.5f, In.bAttack, true); if (D.bBreathing) Shake = FMath::Max(Shake, 0.07f);
	if (D.Scald(*Dragons[1 - D.Side], Dt)) { MarkKind = 0; MarkLeft = 0.2f; } if (Sim->PlayerKills > Before) { MarkKind = 1; MarkLeft = 0.2f; } DragonHurt = FMath::Clamp(DragonHurt + (D.Health < Health ? 1.5f : -1.f) * Dt, 0.f, 0.6f);
	if (D.Down > 0.f && !bWasDown) { ++DragonFalls; Sim->Drain(D.Side, 3.f); Say(FString::Printf(TEXT("%s is hurt and pulls out of the fight. Hold on."), ANSI_TO_TCHAR(DragonNames[D.Side])), 4.f); } bWasDown = D.Down > 0.f;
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
	if (const int32 N = DemoFrames.Num()) UE_LOG(LogTemp, Display, TEXT("StrandDemo: average ms: game %.2f, draw %.2f, RHI %.2f, GPU %.2f; of game: battle rules %.2f, armies %.2f, effects %.2f"), DemoCost[0] / N, DemoCost[1] / N, DemoCost[2] / N, DemoCost[3] / N, DemoCost[4] / N, DemoCost[5] / N, DemoCost[6] / N);
	for (double& C : DemoCost) C = 0;
	DemoFrames.Reset(); FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandDemo_%d_%03d.png"), DemoHero, FMath::RoundToInt(DemoClock)), true, false);
}
void AStrandBattle::Tick(float Dt)
{
	Super::Tick(Dt); if (bDemo) Demo(Dt); Dt = FMath::Min(Dt, 0.05f); MessageLeft -= Dt; MarkLeft -= Dt; if (!Sim || !Dragons[0] || !Dragons[1]) return; if (Phase == EStrandPhase::Paused) return;
	Clock += Dt; Shake = FMath::Max(0.f, Shake - Dt * 1.6f); const bool bField = Phase != EStrandPhase::Menu, bPlaying = Phase == EStrandPhase::Playing, bRider = bField && Hero().Kind == EHeroKind::Rider;
	Sim->EarX = float(Eye.X) / 100.f; Sim->EarZ = float(Eye.Y) / 100.f; const double T0 = FPlatformTime::Seconds(); if (bField) Sim->Step(Dt); else Troupe.Warm(); DemoCost[4] += (FPlatformTime::Seconds() - T0) * 1000.0;
	if (bPlaying)
	{
		const FHeroInput In = ReadInput(Dt);
		if (Fighter)
		{
			const int32 WasFallen = Fighter->Falls; Fighter->Update(Dt, In, *Dragons[1 - Hero().Side]); Yaw = Fighter->LookYaw; Pitch = Fighter->LookPitch; if (Fighter->bLanded) { MarkKind = Fighter->LastHits.Killed > 0; MarkLeft = 0.2f; } if (Fighter->Falls > WasFallen) Say(TEXT("You have fallen. Another takes up your arms."), 4.4f);
			if (Fighter->bBlocked) for (int32 I = 0; I < 6; ++I) Puff(At(Fighter->Pos) + FVector(0, 0, 130) + FMath::VRand() * 20.f, FMath::VRand() * 350.f, 0.25f, 5.f, 1.f, FLinearColor(1.f, 0.7f, 0.35f), 9.f, -900.f);
		}
		else PlayRider(Dt, In);
	}
	for (int32 S = 0; S < 2; ++S) if (!(bRider && S == Hero().Side)) Dragons[S]->Pilot(*Sim, Dt, *Dragons[1 - S], bRider && S != Hero().Side); else if (!bPlaying) Dragons[S]->Fly(*Sim, Dt, Dragons[S]->Yaw, 0.1f, 0.5f, false, true);
	ReadEvents(); MoveCamera(Dt); const double T1 = FPlatformTime::Seconds(); DrawArmies(Dt); const double T2 = FPlatformTime::Seconds(); DrawDragons(Dt); DrawEffects(Dt); DemoCost[5] += (T2 - T1) * 1000.0; DemoCost[6] += (FPlatformTime::Seconds() - T2) * 1000.0; if (Water) Water->SetWorldLocation(ToUnreal(0, Sim->Tide, 0)); if (Sand) Sand->SetScalarParameterValue(TEXT("Tide"), Sim->Tide);
	if (bPlaying && Sim->Winner >= 0) Phase = EStrandPhase::Over;
}
void AStrandBattle::ReadEvents()
{
	const int32 Mine = Hero().Side;
	for (const FBattleEvent& E : Sim->Events)
	{
		const FVector Spot = ToUnreal(E.X, E.Y, E.Z); const float Far = FVector::Dist2D(Spot, Eye) / 100.f;
		switch (E.Type)
		{
		case EEvent::Blow: if (Far < 45.f && (E.Met == EMet::Weapon || E.Met == EMet::Shield)) for (int32 I = 0; I < 5; ++I) Puff(Spot, FMath::VRand() * 400.f, 0.25f, 5.f, 1.f, FLinearColor(1.f, 0.7f, 0.35f), 9.f, -900.f); break;
		case EEvent::ArrowStuck: { const FVector Way = FVector(E.VX, E.VZ, E.VY).GetSafeNormal(); const FTransform T(FRotationMatrix::MakeFromZ(Way).ToQuat(), Spot - Way * 22.f, FVector(0.014f, 0.014f, 0.8f)); if (Stuck.Num() < MaxStuck) Stuck.Add(T); else { Stuck[NextStuck] = T; NextStuck = (NextStuck + 1) % MaxStuck; } break; }
		case EEvent::PlayerArrow: MarkKind = E.bKilled; MarkLeft = 0.2f; break;
		case EEvent::PointTaken: Say(FString::Printf(TEXT("%s: %s"), ANSI_TO_TCHAR(Sim->Points[E.Index].Name), E.Side ? TEXT("held by the Levy") : TEXT("held by the Wardens"))); break;
		case EEvent::Rout: if (Far < 90.f) Say(E.Side == Mine ? TEXT("One of your companies is breaking") : TEXT("They are breaking")); break;
		case EEvent::Fall: case EEvent::Loose: case EEvent::ArrowHit: break;      // for the effects and the sound
		case EEvent::Charge: break;      // a horn belongs here once there is sound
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
	const UStrandCast& Settings = *GetDefault<UStrandCast>(); const bool bFull = Troupe.HasAny();
	if (bFull)
	{
		Near.Reset(); const float Edge = Settings.CloseRange * 100.f;
		for (int32 I = 0; I < B.Count; ++I)
		{
			if (B.Out[I] || LookOf[I] < 0) continue; const FVector To = ToUnreal(B.X[I], B.Y[I], B.Z[I]) - Eye; const float Far = float(To.Size()); if (Far > Edge * 1.15f || (Far > Edge && (!Troupe.BodyOf.IsValidIndex(I) || Troupe.BodyOf[I] == INDEX_NONE))) continue;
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
		if (B.Out[I] || CrowdOf[I] == 255 || (bFull && Troupe.BodyOf[I] != INDEX_NONE)) continue; const FVector Spot = ToUnreal(B.X[I], B.Y[I], B.Z[I]), To = Spot - Eye; const float Far = float(To.Size()) / 100.f;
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
	int32 Id = 0; for (const FCompany& U : B.Companies) { ++Id; if (U.State >= EState::Rout) continue; const float D[6] = {float(U.Side), Id * 0.37f, 0, 0, 0, 0}; FlagPool.Add(ToUnreal(U.X, HeightAt(U.X, U.Z) + 3.4f, U.Z), D, FRotator(0.f, 25.f, 90.f).Quaternion(), FVector(1.5f, 2.1f, 1.f)); } FlagPool.Flush();
}
void AStrandBattle::DrawDragons(float Dt)
{
	for (int32 S = 0; S < 2; ++S)
	{
		const FDragon& D = *Dragons[S]; const FStrandRig& R = DragonRigs[S]; FStrandBody* Body = Troupe.Star(StarDragon + S, DragonFiles[S]); if (!R.Bones && !Body) continue; const bool bDive = D.Pitch < -0.35f; const FStrandClip &Fly = R.Clip(TEXT("Fly")), &Glide = R.Clip(bDive ? TEXT("Dive") : TEXT("Glide")), &Breathe = R.Clip(TEXT("Breathe"));
		DragonClip[S] = FMath::Frac(DragonClip[S] + Dt * (0.55f + D.FlapAmount * 0.5f) / Fly.Seconds * 1.2f); const float Want = D.bBreathing ? 1.f : FMath::Clamp((D.FlapAmount - 0.35f) * 2.6f, 0.f, 1.f); DragonBlend[S] += (Want - DragonBlend[S]) * FMath::Min(1.f, Dt * 3.f);
		const float Slow = FMath::Frac(Clock / Glide.Seconds), V[6] = {Glide.Row(Slow), D.bBreathing ? Breathe.Row(FMath::Frac(Clock / Breathe.Seconds)) : Fly.Row(DragonClip[S]), DragonBlend[S], 0.f, 0.f, 0.f};
		// heading, then climb about the wing axis, then bank about the spine; the material is told to add no yaw of its own
		const FVec F = Heading(D.Yaw, D.Pitch); const FVector Nose = FVector(F.X, F.Z, F.Y), Side0 = FVector::CrossProduct(Nose, FVector::UpVector).GetSafeNormal(), Up0 = FVector::CrossProduct(Side0, Nose), Up = Up0.RotateAngleAxisRad(-D.Roll, Nose); const FQuat Turn = FRotationMatrix::MakeFromYZ(Nose, Up).ToQuat(); 
		if (Body)
		{
			Troupe.PlayDragon(*Body, FTransform(Turn, At(D.Pos)), DragonClip[S], FMath::Clamp((D.FlapAmount - 0.35f) * 2.6f, 0.f, 1.f), FMath::Clamp((-D.Pitch - 0.25f) * 5.f, 0.f, 1.f), D.bBreathing ? DragonBlend[S] : 0.f, Clock);
			if (FStrandBody* Rider = Troupe.Star(StarRider + S, HeroRoles[S * 4 + 3])) { if (FStrandBody* Mount = Troupe.Star(StarDragon + S, DragonFiles[S])) Troupe.PlayRider(*Rider, *Mount, Clock); } continue;      // asked for again: adding the rider may have moved the dragon's record
		}
		const FVector Spot = At(D.Pos) - Turn.RotateVector(FVector(0, 0, DragonHip * 100.f));
		for (FStrandPool& P : DragonPools[S]) { P.Add(Spot, V, Turn); P.Flush(); }
	}
}
void AStrandBattle::Puff(const FVector& Spot, const FVector& Vel, float Life, float Size0, float Size1, const FLinearColor& Colour, float Glow, float Rise, float Drag)
{
	if (Puffs.Num() >= MaxPuffs) return; FStrandPuff& P = Puffs.AddDefaulted_GetRef(); P.At = Spot; P.Vel = Vel; P.Life = Life; P.Size0 = Size0; P.Size1 = Size1; P.Colour = Colour; P.Glow = Glow; P.Rise = Rise; P.Drag = Drag;
}
void AStrandBattle::DrawEffects(float Dt)
{
	for (int32 S = 0; S < 2; ++S)
	{
		const FDragon& D = *Dragons[S]; if (!D.bBreathing) continue; const FVector M = At(D.Mouth()), Aim(D.Aim.X, D.Aim.Z, D.Aim.Y), Vel(D.Vel.X, D.Vel.Z, D.Vel.Y); const float Reach = float(FVector::Dist(M, At(D.Hit))) / 100.f; SparePuff += Dt * 150.f;
		while (SparePuff > 1.f) { SparePuff -= 1.f; Puff(M + Aim * FMath::FRand() * Dt * 7800.f, Aim * 7800.f + Vel * 60.f + FMath::VRand() * 420.f, Reach / 78.f * FMath::FRandRange(0.85f, 1.2f), 45.f, FMath::FRandRange(420.f, 620.f), FireColour[S], 6.f, 200.f, 0.12f); }
		if (D.bScorching) { const FVector H = At(D.Hit) + FMath::VRand() * FVector(320, 320, 0); if (FMath::FRand() < Dt * 40.f) Puff(H, FVector(0, 0, 250), FMath::FRandRange(1.f, 3.f), 80.f, 220.f, FireColour[S], 3.5f, 220.f, 0.5f); if (FMath::FRand() < Dt * 14.f) Puff(H, FVector(160, 40, 260), FMath::FRandRange(5.f, 9.f), 150.f, 850.f, FLinearColor(0.05f, 0.047f, 0.045f), 0.f, 40.f, 0.2f); }
	}
	if (Phase != EStrandPhase::Menu) for (int32 I = 0; I < 5; ++I)      // dust and spray where companies are fighting
	{
		const FCompany& U = Sim->Companies[FMath::RandHelper(int32(Sim->Companies.size()))]; if (U.State != EState::Melee || FMath::FRand() > Dt * 25.f) continue; const float X = U.X + FMath::FRandRange(-9.f, 9.f), Z = U.Z + FMath::FRandRange(-9.f, 9.f), H = HeightAt(X, Z); const bool bWet = H < Sim->Tide;
		Puff(ToUnreal(X, FMath::Max(H, Sim->Tide) + 0.4f, Z), FVector(60, 0, bWet ? 280 : 50), bWet ? 0.7f : 5.f, bWet ? 20.f : 90.f, bWet ? 90.f : 460.f, bWet ? FLinearColor(0.7f, 0.68f, 0.64f) : FLinearColor(0.36f, 0.29f, 0.21f), 0.f, bWet ? -900.f : 15.f, 0.5f);
	}
	for (int32 I = Puffs.Num() - 1; I >= 0; --I)
	{
		FStrandPuff& P = Puffs[I]; P.Age += Dt / P.Life; if (P.Age >= 1.f) { Puffs.RemoveAtSwap(I); continue; } P.Vel *= FMath::Exp(-P.Drag * Dt); P.Vel.Z += P.Rise * Dt; P.At += P.Vel * Dt; if (P.Glow > 3.f) { const float Floor = FMath::Max(Sim->Tide, HeightAt(float(P.At.X) / 100.f, float(P.At.Y) / 100.f)) * 100.f + 50.f; if (P.At.Z < Floor) { P.At.Z = Floor; P.Vel *= 0.7f; } }
		const float Size = FMath::Lerp(P.Size0, P.Size1, FMath::Sqrt(P.Age)) / 50.f, D[6] = {P.Colour.R, P.Colour.G, P.Colour.B, P.Glow, P.Age, FMath::Frac(I * 0.618f)}; PuffPool.Add(P.At, D, FRotationMatrix::MakeFromZ(Eye - P.At).ToQuat(), FVector(Size, Size, 1.f));
	}
	PuffPool.Flush(); const FBattle::FArrows& A = Sim->Arrows; const float None[6] = {}; for (int32 I = 0; I < FBattle::MaxArrows; ++I) if (A.On[I]) ArrowPool.Add(ToUnreal(A.X[I], A.Y[I], A.Z[I]), None, FRotationMatrix::MakeFromZ(FVector(A.VX[I], A.VZ[I], A.VY[I])).ToQuat(), FVector(0.014f, 0.014f, 0.8f));
	for (const FTransform& T : Stuck) ArrowPool.Add(T.GetLocation(), None, T.GetRotation(), T.GetScale3D()); ArrowPool.Flush();
}
void AStrandBattle::MoveCamera(float Dt)
{
	FVec Want, Look; float Fov = 62.f, Follow = 22.f; const float Jolt = (Fighter ? Fighter->Shake * 0.32f : Shake * 1.4f);
	if (Phase == EStrandPhase::Menu) { const float A = Clock * 0.035f; Want = {-262.f + FMath::Sin(A) * 26.f, HeightAt(-262.f, 30.f) + 6.2f, -78.f + FMath::Cos(A) * 20.f}; Look = (FVec{-120.f, 13.f, 62.f} - Want).Unit(); Fov = 46.f; Follow = 60.f; }
	else if (Fighter)
	{
		const bool bAim = Hero().Kind == EHeroKind::Bow && Fighter->Draw > 0.f; const float Back = bAim ? 2.2f : 4.7f, Beside = bAim ? 0.74f : 0.62f, H = bAim ? 1.85f : 2.15f; Look = Heading(Yaw, Pitch); Want = Fighter->Pos + Look * -Back + FVec{-FMath::Cos(Yaw) * Beside, H, FMath::Sin(Yaw) * Beside}; float X = Want.X, Z = Want.Z; if (PierPush(X, Z, 0.3f)) { Want.X = X; Want.Z = Z; } Fov = bAim ? 42.f : 66.f;
	}
	else { const FDragon& D = *Dragons[Hero().Side]; Look = Heading(Yaw, Pitch); Want = D.Pos + Look * -(30.f + D.Speed * 0.13f) + FVec{0, 8.5f, 0}; Fov = 62.f + D.Speed * 0.22f; Follow = 9.f; }
	Want.Y = FMath::Max3(Want.Y, HeightAt(Want.X, Want.Z) + 0.35f, Sim->Tide + 0.35f); const FVector Goal = At(Want); Eye = bSnap ? Goal : FMath::Lerp(Eye, Goal, 1.f - FMath::Exp(-Follow * Dt)); bSnap = false; const FVector Dir(Look.X, Look.Z, Look.Y);
	Camera->SetWorldLocationAndRotation(Eye + FMath::VRand() * Jolt * 50.f, Dir.Rotation()); Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView, Fov + 10.f, Dt, 6.f)); const float Red = Fighter ? FMath::Max(Fighter->Hurt, 0.35f - Fighter->Health / Hero().Health) : DragonHurt; Camera->PostProcessSettings.bOverride_SceneColorTint = true; Camera->PostProcessSettings.SceneColorTint = FMath::Lerp(FLinearColor::White, FLinearColor(1.f, 0.45f, 0.4f), Phase == EStrandPhase::Menu ? 0.f : FMath::Clamp(Red, 0.f, 0.8f));
}
