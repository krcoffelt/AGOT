#include "StrandBattle.h"
#include "Core/StrandDragonfire.h"

#include "StrandPlan.h"
#include "StrandKitReview.h"
#include "StrandCavalry.h"
#include "StrandField.h"
#include "StrandScorpions.h"
#include "StrandSettings.h"
#include "StrandTownKit.h"
#include "Core/StrandMelee.h"
#include "Core/StrandGround.h"
#include "Core/StrandHouses.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "DynamicRHI.h"
#include "DynamicResolutionState.h"
#include "Engine/Engine.h"
#include "RenderTimer.h"
#include "UnrealClient.h"
#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

#if __has_include("Core/StrandCloud.h")
#include "Core/StrandCloud.h"
#else      // until the clouds are merged: nothing to rise above
namespace Strand { static float CloudAbove(float) { return 0.f; } }
#endif

using namespace Strand;

namespace
{
constexpr float FogDeep=.0175f, FogLow=.030f;      // the ground fog: the deep layer over the valley, and the mist on the river
FQuat MountRotation(const FDragon& D)
{
	const FVec F = Heading(D.Yaw, D.Pitch);
	const FVector Nose(F.X, F.Z, F.Y);
	const FVector Side = FVector::CrossProduct(Nose, FVector::UpVector).GetSafeNormal();
	const FVector Up = FVector::CrossProduct(Side, Nose).RotateAngleAxisRad(-D.Roll, Nose);
	return FRotationMatrix::MakeFromYZ(Nose, Up).ToQuat();
}

constexpr float DragonHip = 4.7f;                   // the model stands on its feet; the battle flies its chest

FTransform SaddlePose(const FStrandRig& Rig, float Phase, float Blend)
{
	const auto& Glide = Rig.Clip(TEXT("Glide"));
	const auto& Stroke = Rig.Clip(Blend<0.f ? TEXT("Dive") : TEXT("Fly"));
	FTransform Seat;
	Seat.Blend(Rig.SeatAt(Glide.Row(Phase)), Rig.SeatAt(Stroke.Row(Phase)), FMath::Abs(Blend));
	return Seat;
}

const TCHAR* SoldierNames[6] = {TEXT("wardens_swordsman"), TEXT("wardens_spearman"), TEXT("wardens_archer"), TEXT("levy_swordsman"), TEXT("levy_spearman"), TEXT("levy_archer")};
// Mix the rank index so neighbouring files do not repeat the
// same helmet, face and shield as one matching set.
uint32 StyleOf(int32 I)
{
	uint32 Style=uint32(I+1)*0x9e3779b9u;
	Style=(Style^(Style>>16))*0x85ebca6bu;
	return Style^(Style>>13);
}
// The first suit carries each role's reference silhouette (e.g. the
// broad kettle brim on northern spearmen). Use a 3:1:1 split at every
// infantry LOD. Heroes retain their separately fitted armour and shadows.
int32 InfantrySuit(uint32 Style)
{
    constexpr int32 Suits[]={0,0,0,1,2};
    return Suits[Style%UE_ARRAY_COUNT(Suits)];
}
const TCHAR* DragonFiles[2] = {TEXT("dragon_pale"), TEXT("dragon_rust")};
const int32 LodCap[4] = {60, 600, 3000, 7000};      // for each of the six kinds, shared between their looks
const TCHAR* HeroRoles[8] = {TEXT("hero_marr"), TEXT("hero_teck"), TEXT("hero_quill"), TEXT("hero_sallow"), TEXT("hero_roe"), TEXT("hero_thatch"), TEXT("hero_ames"), TEXT("hero_oster")};
enum { StarPlayer, StarDragon, StarRider = StarDragon + 2 };      // bodies kept for the player, each dragon and each rider
const float LodRange[3] = {12.f, 38.f, 146.f};      // metres
// Two levels more: one from 26 to 46 m, where a man is one to two hundred pixels high at 4K, and one from 260 m on, where he is twenty.
constexpr float BetweenFrom = 26.f, BetweenTo = 46.f, VanishFrom = 260.f;
constexpr int32 BetweenCap = 1600, VanishCap = 7000;
TAutoConsoleVariable<int32> CrowdDetail(TEXT("Strand.CrowdDetail"), 1, TEXT("1 draws soldiers from 26 to 46 m and beyond 260 m with lighter models and simpler shadows. 0 is as before."));
constexpr float CloseRange = 8.f, FadeBand = 3.f;      // metres; the full models, and the depth over which the middle distance fades in
TAutoConsoleVariable<float> FaceDistance(TEXT("Strand.FaceDistance"), 20.f, TEXT("How far away, in metres, soldiers still show their own face, armor and shield. 0 turns the middle distance off."));
constexpr float SunYaw = 139.f, SunAltitude = 15.5f;
constexpr int32 ShadowSize = 1536;
constexpr float ShadowSpan = 1152.f, ShadowZ = 620.f; // metres across the north field and the town, and the middle of it

FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }
float Turns(float YawRadians) { return -FMath::RadiansToDegrees(YawRadians); }      // battle heading to Unreal yaw, for meshes that face +Y
}

namespace
{
// One instanced mesh per company. UV4.x selects cloth, oak or the brass ferrules.
// The seams stay on the staff while the shader moves the free edge of the cloth.
UStaticMesh* BuildStandard(UObject* Owner, UMaterialInterface* Material)
{
	TArray<TArray<FStrandVertex>> Vertices;
	TArray<TArray<uint32>> Indices;
	auto& V = Vertices.AddDefaulted_GetRef();
	auto& I = Indices.AddDefaulted_GetRef();
	auto Point = [&](FVector3f P, FVector3f N, float U, float T, float Part)
	{
		auto& Q = V.AddDefaulted_GetRef();
		Q.P = P;
		Q.N = N;
		Q.UV = FVector2f(U,T);
		Q.Joint.X = Part;
		Q.Shade = 1.f;
	};
	constexpr int32 Across = 32, Down = 36;
	FRandomStream Wear(921);
	for (int32 J=0; J<=Down; ++J)
	{
		const float T = float(J)/Down;
		const float Fray = Wear.FRandRange(.002f,.035f) + (J==26 || J==31 ? .105f : 0.f);
		for (int32 K=0; K<=Across; ++K)
		{
			const float U = float(K)/Across;
			const float X = .015f + 1.49f*U - Fray*FMath::SmoothStep(.94f,1.f,U);
			Point(FVector3f(X,4.43f-T*2.02f,0.f),FVector3f(0,0,1),U,T,0.f);
			if (K && J)
			{
				const uint32 D = V.Num()-1, B = D-Across-1;
				I.Append({B-1,D-1,B, B,D-1,D});
			}
		}
	}
	auto Shaft = [&](float Bottom, float Top, float Base, float Tip, float Part)
	{
		for (int32 K=0; K<=10; ++K)
		{
			const float U = K*.1f, A = U*UE_TWO_PI;
			const FVector3f N(FMath::Cos(A),0,FMath::Sin(A));
			Point(N*Base+FVector3f(0,Bottom,0), N, U,0,Part);
			Point(N*Tip+FVector3f(0,Top,0), N, U,1,Part);
			if (K)
			{
				const uint32 D = V.Num()-1;
				I.Append({D-3,D-2,D-1, D-1,D-2,D});
			}
		}
	};
	Shaft(0,4.49f,.032f,.023f,1);
	for (float H : {2.38f,3.39f,4.4f}) Shaft(H,H+.065f,.036f,.036f,2);
	Shaft(4.45f,4.54f,.031f,.067f,2);
	Shaft(4.54f,4.79f,.067f,.001f,2);
	return StrandAssets::BuildMesh(Owner,Vertices,Indices,Material);
}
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
	if (Used>0) Mesh->SetCustomData(0,Used-1,MakeArrayView(Data.GetData(),Used*Floats),false);
	if (bCarried && Used==1)
	{
		// The whole component moves and its one instance stays where it is. Unreal remembers where a component was a frame ago, but not where
		// an instance was, and would smear everything that travels with the camera as if it stood still in the world.
		Mesh->SetWorldTransform(Where[0]);
		Mesh->UpdateInstanceTransform(0,FTransform::Identity,false,true,true);
		Used=0;
		return;
	}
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
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(RootComponent); C->SetStaticMesh(Mesh); if (Material) C->SetMaterial(0, Material);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(bShadow); C->SetNumCustomDataFloats(Floats); C->SetCanEverAffectNavigation(false); C->SetGenerateOverlapEvents(false);
	C->SetAffectDynamicIndirectLighting(false);      // thousands of moving soldiers made Lumen capture their surfaces again every frame, 5.6 ms of it
	Pool.Mesh = C; Pool.Floats = Floats; Pool.Where.Init(FTransform(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector), Count); Pool.Data.SetNumZeroed(Count * Floats); C->AddInstances(Pool.Where, false, true); C->RegisterComponent(); return C;
}
UStaticMeshComponent* AStrandBattle::Place(UStaticMesh* Mesh, const FTransform& Where)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(RootComponent); C->SetStaticMesh(Mesh); C->SetWorldTransform(Where); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->RegisterComponent(); return C;
}
UMaterialInstanceDynamic* AStrandBattle::Skinned(const FString& Set, const FStrandRig& Rig, bool bTwoSided, bool bMount, bool bClose, bool bFade)
{
	const TCHAR* Surface = Set==TEXT("Village") ? TEXT("M_CastFabric") : bClose ? (bFade ? TEXT("M_FirstPersonSteelFade") : TEXT("M_FirstPersonSteel")) : bMount ? TEXT("M_SaddleScales") :
		bTwoSided ? TEXT("M_StrandWing") : Set.StartsWith(TEXT("Face")) ? TEXT("M_StrandPortrait") :
		&Rig == &CloseCombat.Palette || &Rig == &CloseCombat.MiddlePalette || &Rig == &RiderLooks[0].Body.Rig || &Rig == &RiderLooks[1].Body.Rig ? (bFade ? TEXT("M_StrandClothFade") : TEXT("M_StrandCloth")) : TEXT("M_StrandSkinned");
	auto* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(Surface), this);
	Keep.Add(M);
	M->SetTextureParameterValue(TEXT("Bones"), Rig.Bones); M->SetScalarParameterValue(TEXT("BoneColumns"), float(Rig.Joints * 3)); M->SetScalarParameterValue(TEXT("BoneRows"), float(Rig.Rows));
	// The palettes keep last frame's poses in their lower half; see FStrandCloseCombat::FTrail.
	if (&Rig == &CloseCombat.Palette || &Rig == &CloseCombat.MiddlePalette) M->SetScalarParameterValue(TEXT("TrailRows"), float(Rig.Rows / 2));
	// So do the living dragons. The dragons that fly by their clips have no such row.
	for (const FStrandLiveRig& L : Live) if (&Rig == &L.Rig) M->SetScalarParameterValue(TEXT("TrailRows"), 1.f);
	for (const FStrandRiderLook& L : RiderLooks) if (&Rig == &L.Body.Rig) M->SetScalarParameterValue(TEXT("TrailRows"), 1.f);
	const FString Atlas = Set==TEXT("Village") ? TEXT("HeroCloth") : Set;
	const TCHAR* Kinds[3] = {TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM")}; for (const TCHAR* Kind : Kinds) if (!(bTwoSided && Kind == Kinds[2])) if (UTexture2D* T = StrandAssets::Texture(FString::Printf(TEXT("T_%s_%s"), *Atlas, Kind))) M->SetTextureParameterValue(Kind, T);
	return M;
}
FTransform AStrandBattle::SeatOf(int32 S) const { return bBeasts && !Live[S].Rig.Saddle.IsEmpty() ? Live[S].Rig.SeatAt(0.f) : SaddlePose(DragonRigs[S], DragonClip[S], DragonBlend[S]); }
FVec AStrandBattle::RiderEye(int32 S) const
{
	// Aim, wrists and eyes follow one animated seat. Keep the horizon level. The eye sits well back between the wing roots, so that the
	// hands, the neck and the leading edge of both wings are in view.
	const FDragon& D = *Dragons[S]; const float K = S ? 1.39f/1.18f : 1.f;
	const FVector Local = DragonRigs[S].Saddle.IsEmpty() ?
		(S ? FVector(0,162,360) : FVector(0,111,332)) :
		SeatOf(S).TransformPosition(FVector(0,-280*K,160*K))-FVector(0,0,DragonHip*100.);
	const FVector Offset = MountRotation(D).RotateVector(Local*.01);
	return D.Pos + FVec{float(Offset.X), float(Offset.Z), float(Offset.Y)};
}
static int32 ChosenBattle=-1;      // -1 as the command line says, 0 the open battle, 1 the siege. Outlives a change of level.
void AStrandBattle::ChangeBattle()
{
	ChosenBattle=Town::IsSiege() ? 0 : 1;      // the ground, the town and the armies differ, so everything is built again
	UGameplayStatics::OpenLevel(this,FName(*GetWorld()->GetOutermost()->GetName()));
}
void AStrandBattle::BeginPlay()
{
	Super::BeginPlay(); const TCHAR* Args=FCommandLine::Get();
	int32 Ignored=0;
	const bool Legacy=FParse::Param(Args,TEXT("StrandField")) || FParse::Value(Args,TEXT("StrandDemo="),Ignored) || FParse::Value(Args,TEXT("StrandMelee="),Ignored);
	const bool Changed=ChosenBattle>=0;      // picked in the menu, which loads the level again
	Town::SelectSiege(Changed ? ChosenBattle==1 : !Legacy);
    bMapPreview = FParse::Param(Args,TEXT("TumbletonPlan"));
    BuildField();
    Flock.Open(this);
    OpenVillage();
    if (bMapPreview)
    {
        bDemo=FParse::Param(Args,TEXT("PlanPhotos"));
        if (auto* PC=UGameplayStatics::GetPlayerController(this,0))
        {
            PC->SetViewTargetWithBlend(this);
            PC->SetInputMode(FInputModeGameOnly());
            PC->bShowMouseCursor=false;
        }
        return;
    }
    BuildArmies(); Sound.Open(this, Keep); Telling.Open(); Dialogue = MakeUnique<FDialogue>(FPlatformTime::Cycles()); Muster();
	if (APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0)) PC->SetViewTargetWithBlend(this);
	bDemo = FParse::Value(FCommandLine::Get(), TEXT("StrandDemo="), DemoHero);
	if (bDemo && FParse::Param(FCommandLine::Get(),TEXT("StrandMotionFrames")))
	{
		MotionFolder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Motion")/
			FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S")));
		IFileManager::Get().MakeDirectory(*MotionFolder,true);
		UE_LOG(LogTemp,Display,TEXT("Motion frames in %s"),*MotionFolder);
	}
	int32 Start=0;
	bMelee=FParse::Value(FCommandLine::Get(),TEXT("StrandMelee="),Start);
	if (Town::IsSiege())
    {
        if(FParse::Value(FCommandLine::Get(),TEXT("SiegeHero="),Start)) bMelee=true;
        if(FParse::Value(FCommandLine::Get(),TEXT("SiegeTour="),Start)) {bDemo=bMelee=true; DemoHero=Start;}
        bFilm=FParse::Param(FCommandLine::Get(),TEXT("SiegeFilm"));
        // Initialise once. Begin() also runs after the player changes view
        // in the roster, or chooses another role during this siege.
        bFirstPerson=!bDemo && FParse::Param(Args,TEXT("StrandFirstPerson"));
    }
	if (Changed) bMelee=bDemo=false;
	if (bMelee) Begin(Start);
	else if (FParse::Param(FCommandLine::Get(),TEXT("StrandMenuShot"))) bMenuShot=true;
#if WITH_EDITOR
	// The desktop launchers use uncooked materials. On the first run after
	// a shader change the fallback shader loses the GPU skinning transform.
	if (IsRunningGame() && GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
		GShaderCompilingManager->FinishAllCompilation();
#endif
}
void AStrandBattle::EndPlay(const EEndPlayReason::Type Reason) { Fighter.Reset(); Super::EndPlay(Reason); }
void AStrandBattle::Muster()
{
	Telling.Reset();
	bWallSaid=false; Fighter.Reset(); Story.Reset(); Troupe.Release();      // the fighter holds a reference to the old battle, so it goes first
	int32 Seed=0;
	if (bMelee) FParse::Value(FCommandLine::Get(),TEXT("StrandSeed="),Seed);
	Sim = MakeUnique<FBattle>(Seed>0 ? uint32(Seed) : uint32(FMath::Rand())+1u,FBattle::PlayScale); for (int32 S = 0; S < 2; ++S) Dragons[S] = MakeUnique<FDragon>(S);
	CrowdOf.Reset(); Effects.Reset(); bSnap = true; DragonFalls = 0; bWasDown = false; Shake = DragonHurt = 0; Sound.Reset();
	Caption = {}; CaptionLeft = 0; SpokenOrder = EOrder::None;
	bOrbit = false;
	BowRecovery = BowZoom = LastDraw = 0.f;
	BlockLoad=StrikeLoad=0.f;
	CloseCombat.Reset();
	for (auto& Crowd : Crowds) Crowd.Grip.Reset();
	for (auto& Skin : HarnessSkin) Skin.Reset();
	for (int32 S=0; S<2; ++S)
	{
		DragonBlend[S]=Jaw[S]=0.f;
		DragonClip[S]=.37f*S;
		MouthOpen[S].Reset(0.f); Stroke[S].Reset(0.f); Tempo[S].Reset(.91f);
	}
	BindBeasts();
	if (!Town::IsSiege()) Scorpions->Muster(*this);
	Cavalry->Muster(*this);
}
void AStrandBattle::Begin(int32 InHero)
{
	HeroIndex = FMath::Clamp(InHero, 0, int32(Heroes.size()) - 1); Muster();
    if(Town::IsSiege())
    {
        Story=MakeUnique<FSiege>(*Sim,HeroIndex,Dragons[0].Get(),Dragons[1].Get());
        int32 StartAt=1, Job=0;
        FParse::Value(FCommandLine::Get(),TEXT("SiegePhase="),StartAt);
        if(FParse::Value(FCommandLine::Get(),TEXT("SiegeDuty="),Job)) Story->Assign(EDuty(FMath::Clamp(Job,0,3)));
        if(bDemo) Story->Sky[0].Player=false;
        Story->RunTo(FMath::Clamp(StartAt,1,9));
        // A launcher that goes straight into the siege holds it until the player is there. The input tests and the survey play from the first frame.
        bAwaitControl=bMelee && !bDemo && !FParse::Param(FCommandLine::Get(),TEXT("SiegePadTest")) && !FParse::Param(FCommandLine::Get(),TEXT("SiegeKeysTest")) && !FParse::Param(FCommandLine::Get(),TEXT("SiegeScenery")) && !FParse::Param(FCommandLine::Get(),TEXT("CastPhotos"));
        EntryFrames=0; LastStage=TourTicks=SiegeShot=Film=0; EndAge=LastTime=0;
    }
    Yaw = Armies[Hero().Side].Dir > 0.f ? 0.f : UE_PI; Pitch = -0.1f; if (Hero().Kind != EHeroKind::Rider) Fighter = MakeUnique<FFighter>(*Sim, Hero()); else Sim->PlayerKills = 0;
	if (bMelee && !Story)
	{
		EnterMelee(*Sim,Fighter.Get(),*Dragons[0],*Dragons[1],HeroIndex);
		const FDragon& D=*Dragons[Hero().Side];
		Yaw=Fighter ? Fighter->LookYaw : FMath::UnwindRadians(D.Yaw);
		Pitch=Fighter ? Fighter->LookPitch : D.Pitch-.1f;
		bSnap=true;
		if (Phase==EStrandPhase::Menu || Phase==EStrandPhase::Playing)
			bFirstPerson=Fighter || !FParse::Param(FCommandLine::Get(),TEXT("StrandThirdPerson"));
		bAwaitControl=!bDemo;
		EntryFrames=0;
		UE_LOG(LogTemp,Display,TEXT("StrandMelee hero=%d at %.2fs deployed=%d alive=%d arrows=%d interactive=%d"),
			HeroIndex,Sim->Time,Sim->Count,Sim->Alive[0]+Sim->Alive[1],
			int32(std::count(Sim->Arrows.On.begin(),Sim->Arrows.On.end(),1)),int32(!bDemo));
	}
	Dialogue->Begin(HeroIndex);
	Telling.Begin(HeroIndex,Hero().Side,bDemo,bMelee || (Story && Story->Stage>1));
	if (Telling.Director.HasCamera()) bAwaitControl=false;
	Phase = EStrandPhase::Playing;
	MessageLeft=0.f;      // the screen opens with the orders, see AStrandHUD::Opening
}
// Unreal looks for objects nobody uses any more once a minute, and the picture may stand still for a sixth of a second then.
// DefaultEngine.ini puts that off, and it is done here instead, where nothing moves.
static void TidyUp()
{
	static double Last=0;
	const double Now=FPlatformTime::Seconds();
	if (Now-Last<60. || !GEngine) return;
	Last=Now;
	GEngine->ForceGarbageCollection(true);
}
void AStrandBattle::ToMenu() { bMelee=bAwaitControl=false; Phase = EStrandPhase::Menu; Muster(); TidyUp(); }
void AStrandBattle::SetPaused(bool bPause) { if (Phase == EStrandPhase::Playing && bPause) { Phase = EStrandPhase::Paused; TidyUp(); } else if (Phase == EStrandPhase::Paused && !bPause) Phase = EStrandPhase::Playing; }

void AStrandBattle::BuildField()
{
	auto Add = [this]<typename T>(T* C) { C->SetupAttachment(RootComponent); return C; };
	// Keep both directions in one place. Effects and distant terrain use this same key.
	auto* Sun = Add(NewObject<UDirectionalLightComponent>(this));
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->SetWorldRotation(FRotator(-SunAltitude, SunYaw, 0.f));
	Sun->SetIntensity(12.7f);
	Sun->bUseTemperature = true;
	Sun->SetTemperature(Town::IsSiege() ? 4700.f : 5050.f);
	Sun->SetLightSourceAngle(1.2f);
	Sun->SetVolumetricScatteringIntensity(1.08f);
	Sun->SetForwardShadingPriority(1);
	Sun->SetAtmosphereSunLight(true);
	// A fixed 9 cm ray falls below a pixel from the saddle and produces
	// square patches of self-shadow. Keep the trace relative to the view.
	Sun->ContactShadowLengthInWS = false;
	Sun->ContactShadowLength = .028f;
	Sun->ContactShadowCastingIntensity = .66f;
	// Grass relies on screen-space contact where it meets the soil.
	Sun->ContactShadowNonCastingIntensity = .84f;
	Sun->bCastCloudShadows = true;
	Sun->CloudShadowStrength = .86f;
	Sun->CloudShadowOnSurfaceStrength = .90f;
	Sun->CloudShadowOnAtmosphereStrength = .68f;
	Sun->CloudShadowExtent = 3.f;
	Sun->RegisterComponent();

	// Low broken clouds leave broad pools of sunlight across the floodplain.
	// Sky and cloud layer distances are in kilometres.
	auto* Atmosphere = Add(NewObject<USkyAtmosphereComponent>(this));
	Atmosphere->SetMieScatteringScale(.0047f);
	Atmosphere->SetMieAnisotropy(.78f);
	Atmosphere->SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(.74f,.87f,.99f));
	Atmosphere->RegisterComponent();
	auto* Clouds = Add(NewObject<UVolumetricCloudComponent>(this));
	Clouds->SetLayerBottomAltitude(2.35f);
	Clouds->SetLayerHeight(6.4f);
	Clouds->SetSkyLightCloudBottomOcclusion(.88f);
	Clouds->SetGroundAlbedo(FColor(127,128,111));
	if (auto* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")))
	{
		auto* Weather = UMaterialInstanceDynamic::Create(M,this);
		Keep.Add(Weather);
		Weather->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"),-.152f);
		Weather->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"),.018f);
		Weather->SetVectorParameterValue(TEXT("Noise_Strength"),FLinearColor(.84f,.225f,.078f,2.5f));
		Weather->SetVectorParameterValue(TEXT("Noise1_Coordinates"),FLinearColor(6.3f,5.9f,10.4f,7.f));
		Clouds->SetMaterial(Weather);
	}
	Clouds->SetViewSampleCountScale(1.25f);
	Clouds->SetReflectionViewSampleCountScale(.72f);
	Clouds->RegisterComponent();
	auto* Sky = Add(NewObject<USkyLightComponent>(this));
	Sky->SetMobility(EComponentMobility::Movable);
	Sky->SetIntensity(2.21f);
	Sky->bRealTimeCapture = true;
	Sky->RegisterComponent();
	CloudLayer.Open(this, Keep, Sun, Clouds);

	// Let the occluded sky do most of the fill. A diffuse lift from the
	// river keeps faces readable without a second sun reflected in steel.
	auto* Bounce = Add(NewObject<UDirectionalLightComponent>(this));
	Bounce->SetMobility(EComponentMobility::Movable);
	Bounce->SetWorldRotation(FRotator(-12.f, SunYaw - 180.f, 0.f));
	Bounce->SetIntensity(1.08f);
	Bounce->SetLightColor(FLinearColor(.75f,.86f,1.f));
	Bounce->SetCastShadows(false);
	Bounce->SetVolumetricScatteringIntensity(0.f);
	Bounce->SetSpecularScale(0.f);
	Bounce->RegisterComponent();

	auto* Fog = Add(NewObject<UExponentialHeightFogComponent>(this));
	GroundFog = Fog;
	// A shallow layer of mist sits just above the water. The more gradual
	// layer keeps the treeline and higher ridges distinct from the town.
	Fog->SetFogDensity(FogDeep);
	Fog->SetFogHeightFalloff(.145f);
	Fog->SetSecondFogHeightOffset(280.f);
	Fog->SetSecondFogHeightFalloff(1.05f);
	Fog->SetSecondFogDensity(FogLow);
	Fog->SetFogInscatteringColor(FLinearColor(.046f,.063f,.082f));
	Fog->SetStartDistance(650.f);
	Fog->SetVolumetricFog(true);
	Fog->SetVolumetricFogStartDistance(260.f);
	Fog->SetVolumetricFogNearFadeInDistance(490.f);
	Fog->SetVolumetricFogScatteringDistribution(.58f);
	Fog->SetVolumetricFogAlbedo(FColor(233,238,244));
	Fog->SetVolumetricFogDistance(18200.f);
	Fog->RegisterComponent();

	auto* Post = Add(NewObject<UPostProcessComponent>(this));
	Post->bUnbound = true;
	auto& P = Post->Settings;
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = .285f;
	P.bOverride_VignetteIntensity = true;
	P.VignetteIntensity = .265f;
	P.bOverride_FilmGrainIntensity = true;
	P.FilmGrainIntensity = 0.f;
	// Keep exposure stable when a shield fills the frame or the rider looks skyward.
	P.bOverride_AutoExposureMinBrightness = P.bOverride_AutoExposureMaxBrightness = true;
	P.AutoExposureMinBrightness = -.9f;
	P.AutoExposureMaxBrightness = 2.6f;
	P.bOverride_AutoExposureBias = true;
	P.AutoExposureBias = Town::IsSiege() ? -.18f : -.45f;
	// Preserve the sunlit sky over a shaded shield, and keep the detail of
	// the armour in a tight formation when the horizon leaves the frame.
	P.bOverride_LocalExposureHighlightContrastScale = true;
	P.LocalExposureHighlightContrastScale = .81f;
	P.bOverride_LocalExposureShadowContrastScale = true;
	P.LocalExposureShadowContrastScale = .82f;
	P.bOverride_LocalExposureDetailStrength = true;
	P.LocalExposureDetailStrength = 1.025f;
	P.bOverride_FilmToe = true;
	P.FilmToe = .515f;
	P.bOverride_FilmShoulder = true;
	P.FilmShoulder = .23f;
	P.bOverride_ColorSaturation = true;
	P.ColorSaturation = FVector4(.97,1,1,.92);
	P.bOverride_ColorGainShadows = true;
	P.ColorGainShadows = Town::IsSiege() ? FVector4(.94,1.012,1.045,1) : FVector4(.84,1.008,1.125,1);
	P.bOverride_ColorContrast = true;
	P.ColorContrast = FVector4(1.,1.,1.,1.045);
	P.bOverride_ColorGainHighlights = true;
	P.ColorGainHighlights = Town::IsSiege() ? FVector4(1.055,1.018,.966,1) : FVector4(1.022,1.01,.985,1);
	Post->RegisterComponent();
	Sand = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_FieldPlanGround")), this);
	RankShadow = UTexture2D::CreateTransient(ShadowSize,ShadowSize,PF_G8);
	RankShadow->SRGB = false;
	RankShadow->NeverStream = true;
	RankShadow->Filter = TF_Bilinear;
	RankShadow->AddressX = RankShadow->AddressY = TA_Clamp;
	RankShadow->UpdateResource();
	Sand->SetTextureParameterValue(TEXT("RankShadow"),RankShadow);
	Sand->SetScalarParameterValue(TEXT("RankSpan"),ShadowSpan);
	Sand->SetVectorParameterValue(TEXT("RankMiddle"),FLinearColor(0,ShadowZ,0,0));
	Sand->SetScalarParameterValue(TEXT("ShadowStart"),LodRange[1]);
	StrandField::Open(this, Keep, Gates, Sand);
}

bool AStrandBattle::AddCrowd(const FString& Files, UMaterialInstanceDynamic* Material, const FStrandRig& Rig, float Share)
{
	FStrandCrowd C; C.Rig = Rig; Keep.Add(Rig.Bones);
	const FString Dir=FPaths::ProjectContentDir() / TEXT("StrandData");
	// The distant crowd wears the same suits and faces as the men close by.
	// tools/faces/crowd.py makes these meshes and their shared texture.
	C.HasSuits=FPaths::FileExists(Dir / (Files+TEXT("_crowd1_0.smesh")));
	Material->SetScalarParameterValue(TEXT("TrailRows"),-1.f);      // each of its men says how far he came since the last frame; see ShowSoldier
	if (C.HasSuits)
	{
		const TCHAR* Army=Files.StartsWith(TEXT("wardens")) ? TEXT("Wardens") : TEXT("Levy");
		for (const TCHAR* Kind : {TEXT("BaseColor"),TEXT("Normal"),TEXT("ORM")})
			if (UTexture2D* T=StrandAssets::Texture(FString::Printf(TEXT("T_%sCrowd_%s"),Army,Kind))) Material->SetTextureParameterValue(Kind,T);
		Material->SetScalarParameterValue(TEXT("Atlas"),1.f);
	}
	for (int32 L=0; L<4; ++L)
	{
		const int32 Suits=C.HasSuits && L<3 ? 3 : 1;
		for (int32 V=0; V<Suits; ++V)
		{
			const FString Name=C.HasSuits ? FString::Printf(TEXT("%s_crowd%d_%d.smesh"),*Files,L,V) : FString::Printf(TEXT("%s_lod%d.smesh"),*Files,L);
			UStaticMesh* Mesh=StrandAssets::LoadMesh(this,{Name},Material);
			if (!Mesh) return false;
			Keep.Add(Mesh);
			MakePool(C.Pools[L][V],Mesh,Material,FMath::CeilToInt(LodCap[L]*Share*(Suits>1 ? .45f : 1.f)),L<2,9);
		}
	}
	// The two levels in between and at the end. A checkout without their files goes on as before.
	auto Level=[&](FStrandPool& Pool,const TCHAR* What,int32 L,int32 V,float Room,bool bShadow)
	{
		UStaticMesh* Mesh=StrandAssets::LoadMesh(this,{FString::Printf(TEXT("%s_%s%d_%d.smesh"),*Files,What,L,V)},Material);
		if (!Mesh) return false;
		Keep.Add(Mesh);
		MakePool(Pool,Mesh,Material,FMath::CeilToInt(Room*Share),bShadow,9);
		return true;
	};
	// Between 26 and 38 m a man's shadow is that of the next lighter model, a quarter of the triangles of his own.
	auto Shade=[&](FStrandPool& Pool,const FStrandPool& From,float Room)
	{
		auto* Cast=MakePool(Pool,From.Mesh->GetStaticMesh(),Material,FMath::CeilToInt(Room*Share),true,9);
		Cast->SetCastHiddenShadow(true);
		Cast->SetHiddenInGame(true);
	};
	C.HasBetween=C.HasSuits && FPaths::FileExists(Dir / (Files+TEXT("_crowd4_0.smesh"))) && FPaths::FileExists(Dir / (Files+TEXT("_crowd5_0.smesh")));
	for (int32 V=0; V<3 && C.HasBetween; ++V) C.HasBetween=Level(C.Pools[FStrandCrowd::Between][V],TEXT("crowd"),FStrandCrowd::Between,V,BetweenCap*.45f,false);
	C.HasBetween=C.HasBetween && Level(C.Pools[FStrandCrowd::Vanishing][0],TEXT("crowd"),FStrandCrowd::Vanishing,0,VanishCap,false);
	if (C.HasBetween) Shade(C.BetweenShadow,C.Pools[2][0],BetweenCap);
	// The same men without a shield, about one in five. tools/faces/crowd.py bare makes them.
	constexpr float LoneShare[4]={.2f,.16f,.13f,.26f};
	const FStrandClip& Both=Rig.Clip(TEXT("Ready_2h"));
	C.HasLone=C.HasSuits && Both.Last>Both.First && FPaths::FileExists(Dir / (Files+TEXT("_bare3_0.smesh")));
	for (int32 L=0; L<4 && C.HasLone; ++L) for (int32 V=0; V<(L<3 ? 3 : 1) && C.HasLone; ++V)
	{
		UStaticMesh* Mesh=StrandAssets::LoadMesh(this,{FString::Printf(TEXT("%s_bare%d_%d.smesh"),*Files,L,V)},Material);
		C.HasLone=Mesh!=nullptr;
		if (!Mesh) break;
		Keep.Add(Mesh);
		MakePool(C.Lone[L][V],Mesh,Material,FMath::CeilToInt(LodCap[L]*Share*LoneShare[L]),L<2,9);
	}
	for (int32 V=0; V<3 && C.HasLone && C.HasBetween; ++V) C.HasBetween=Level(C.Lone[FStrandCrowd::Between][V],TEXT("bare"),FStrandCrowd::Between,V,BetweenCap*.16f,false);
	if (C.HasLone && C.HasBetween) C.HasBetween=Level(C.Lone[FStrandCrowd::Vanishing][0],TEXT("bare"),FStrandCrowd::Vanishing,0,VanishCap*.26f,false);
	if (C.HasLone && C.HasBetween) Shade(C.BetweenLoneShadow,C.Lone[2][0],BetweenCap*.4f);
	if (!Rig.Poses.IsEmpty() && Rig.Clip(TEXT("March")).Last>0.f && FPaths::FileExists(Dir / (Files+TEXT("_coat.smesh"))))
	{
		const auto& NearRig=CloseCombat.Palette;
		auto* Cloth=Skinned(Files.StartsWith(TEXT("wardens")) ? TEXT("Wardens") : TEXT("Levy"),NearRig,false);
		auto* Steel=Skinned(TEXT("Close"),NearRig,false,false,true);
		// A single lower-detail, fully animated silhouette replaces four
		// non-Nanite casters for every soldier at the front.
		auto* Proxy=MakePool(C.Shadow,C.Pools[1][0].Mesh->GetStaticMesh(),Cloth,FStrandCloseCombat::Capacity+1,true);
		Proxy->SetCastHiddenShadow(true);
		Proxy->SetHiddenInGame(true);
		auto Part=[&](FStrandPool& Pool,const FString& Suffix, UMaterialInstanceDynamic* Mat)
		{
			auto* Mesh=StrandAssets::LoadMesh(this,{Files+Suffix+TEXT(".smesh")},Mat);
			if (!Mesh) return false;
			Keep.Add(Mesh);
			auto* PartMesh = MakePool(Pool,Mesh,Mat,FStrandCloseCombat::Capacity+1,false);
			PartMesh->SetBoundsScale(1.4f);
			// The two clothing atlases also cover painted shields. Generated meshes
			// have no cooked texture density for the streamer to estimate from.
			if (Mat == Cloth) PartMesh->bForceMipStreaming = true;
			return true;
		};
		C.HasBoards=FPaths::FileExists(Dir / (Files+TEXT("_tunic.smesh")));
		for (int32 J=0; J<4 && C.HasBoards; ++J)
			C.HasBoards=Part(C.Boards[J],FString::Printf(TEXT("_board%d"),J),Cloth);
		C.Detailed=HasHeads && Part(C.Coat,C.HasBoards ? TEXT("_tunic") : TEXT("_coat"),Cloth) && Part(C.Kit,TEXT("_kit"),Steel);
		for (int32 I=0; I<3 && C.Detailed; ++I)
			C.Detailed=Part(C.Armour[I],FString::Printf(TEXT("_armour%d"),I),Steel);
		C.HasStow=C.Detailed && FPaths::FileExists(Dir / (Files+TEXT("_stow_mid.smesh"))) && Part(C.Hands,TEXT("_hands"),Steel) && Part(C.Stow,TEXT("_stow"),Steel);
		for (int32 J=0; J<4 && C.HasStow && C.HasBoards; ++J)
			C.HasStow=Part(C.Slung[J],FString::Printf(TEXT("_slung%d"),J),Cloth);
		C.HasStow=C.HasStow && (!C.HasBoards || Part(C.Rack,TEXT("_rack"),Steel));
		for (int32 I=0; I<3 && C.HasStow; ++I)
			C.HasStow=Part(C.Bare[I],FString::Printf(TEXT("_armour%d_ride"),I),Steel);
		C.HasLone=C.HasLone && C.HasStow && Part(C.Held,TEXT("_held"),Steel);
		if (C.HasLone)
		{
			auto* Lone=MakePool(C.LoneShadow,C.Lone[1][0].Mesh->GetStaticMesh(),Cloth,FStrandCloseCombat::Capacity+1,true);
			Lone->SetCastHiddenShadow(true);
			Lone->SetHiddenInGame(true);
		}
		// The middle distance: one mesh for each part, in a solid pool and in
		// one whose material dithers a soldier in over the crowd's version.
		C.HasMiddle=C.Detailed && FPaths::FileExists(Dir / (Files+TEXT("_kit_mid.smesh")));
		if (C.HasMiddle)
		{
			const auto& Middle=CloseCombat.MiddlePalette;
			UMaterialInstanceDynamic *Dress[2], *Metal[2];
			for (int32 Q=0; Q<2; ++Q)
			{
				Dress[Q]=Skinned(Files.StartsWith(TEXT("wardens")) ? TEXT("Wardens") : TEXT("Levy"),Middle,false,false,false,Q==1);
				Metal[Q]=Skinned(TEXT("Close"),Middle,false,false,true,Q==1);
			}
			auto Pair=[&](FStrandPool& Solid,FStrandPool& Fading,const FString& Suffix,UMaterialInstanceDynamic** Mats)
			{
				auto* Mesh=StrandAssets::LoadMesh(this,{Files+Suffix+TEXT("_mid.smesh")},Mats[0]);
				if (!Mesh) return false;
				Keep.Add(Mesh);
				FStrandPool* Pools[2]={&Solid,&Fading};
				for (int32 Q=0; Q<2; ++Q)
				{
					auto* P=MakePool(*Pools[Q],Mesh,Mats[Q],FStrandCloseCombat::MiddleCapacity,false,7);
					P->SetBoundsScale(1.4f);
					if (Mats==Dress) P->bForceMipStreaming=true;
				}
				return true;
			};
			auto& Solid=C.Middle[0];
			auto& Fading=C.Middle[1];
			C.HasMiddle=Pair(Solid.Coat,Fading.Coat,C.HasBoards ? TEXT("_tunic") : TEXT("_coat"),Dress)
				&& Pair(Solid.Kit,Fading.Kit,TEXT("_kit"),Metal);
			for (int32 J=0; J<4 && C.HasBoards && C.HasMiddle; ++J)
				C.HasMiddle=Pair(Solid.Boards[J],Fading.Boards[J],FString::Printf(TEXT("_board%d"),J),Dress);
			for (int32 I=0; I<3 && C.HasMiddle; ++I)
				C.HasMiddle=Pair(Solid.Armour[I],Fading.Armour[I],FString::Printf(TEXT("_armour%d"),I),Metal);
			if (C.HasMiddle && C.HasStow)
			{
				C.HasStow=Pair(Solid.Hands,Fading.Hands,TEXT("_hands"),Metal) && Pair(Solid.Stow,Fading.Stow,TEXT("_stow"),Metal);
				for (int32 J=0; J<4 && C.HasBoards && C.HasStow; ++J)
					C.HasStow=Pair(Solid.Slung[J],Fading.Slung[J],FString::Printf(TEXT("_slung%d"),J),Dress);
				C.HasStow=C.HasStow && (!C.HasBoards || Pair(Solid.Rack,Fading.Rack,TEXT("_rack"),Metal));
			}
			auto* Cast=MakePool(C.MiddleShadow,C.Pools[1][0].Mesh->GetStaticMesh(),Material,FStrandCloseCombat::MiddleCapacity,true);
			Cast->SetCastHiddenShadow(true);
			Cast->SetHiddenInGame(true);
			C.HasLone=C.HasLone && C.HasMiddle && C.HasStow && Pair(Solid.Held,Fading.Held,TEXT("_held"),Metal);
			if (C.HasLone)
			{
				auto* Lone=MakePool(C.MiddleLoneShadow,C.Lone[1][0].Mesh->GetStaticMesh(),Material,FStrandCloseCombat::MiddleCapacity,true);
				Lone->SetCastHiddenShadow(true);
				Lone->SetHiddenInGame(true);
			}
		}
	}
	const FString ArmsFile = Files + TEXT("_arms.smesh");
	if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("StrandData") / ArmsFile))
	{
		if (UStaticMesh* Arms = StrandAssets::LoadMesh(this, {ArmsFile}, Material))
		{
			// The shader raises the lowered bow above its rest bounds, especially during zoom.
			Arms->SetPositiveBoundsExtension(FVector(100, 160, 160));
			Arms->SetNegativeBoundsExtension(FVector(100, 100, 100));
			Arms->CalculateExtendedBounds();
			Keep.Add(Arms);
			MakePool(C.Arms, Arms, Material, 1, false)->SetBoundsScale(3.f);
			C.Arms.bCarried=C.Weapon.bCarried=true;
		}
	}
	const FString WeaponFile = Files + TEXT("_weapon.smesh");
	if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("StrandData") / WeaponFile))
	{
		FStrandRig Close;
		const FString CloseFile = Files + TEXT("_close.sanim");
		if (FPaths::FileExists(FPaths::ProjectContentDir() / TEXT("StrandData") / CloseFile)
			&& StrandAssets::LoadRig(this, CloseFile, Close) && Close.Rows <= Rig.Rows) Keep.Add(Close.Bones);
		else Close = Rig;
		const bool bFitted=!Close.Poses.IsEmpty();
		if (bFitted) C.Grip.Bank=MoveTemp(Close);
		UMaterialInstanceDynamic* Steel = Skinned(TEXT("Close"), bFitted ? CloseCombat.Palette : Close, false, false, true);
		if (UStaticMesh* Weapon = StrandAssets::LoadMesh(this, {WeaponFile}, Steel))
		{
			// The drawn bow is authored at the grip origin before GPU skinning.
			// Include both the carry and full draw positions for instance culling.
			Weapon->SetPositiveBoundsExtension(FVector(110, 220, 235));
			Weapon->SetNegativeBoundsExtension(FVector(100, 100, 100));
			Weapon->CalculateExtendedBounds();
			Keep.Add(Weapon);
			if (C.Arms.Mesh) C.Arms.Mesh->SetMaterial(0, Steel);
			MakePool(C.Weapon, Weapon, Steel, 1, false)->SetBoundsScale(4.f);
		}
	}
	Crowds.Add(MoveTemp(C)); ClipSets.Reset(); return true;
}
void AStrandBattle::BuildHeads()
{
	HasHeads=true;
	for (int32 I=0; I<FaceCount && HasHeads; ++I)
	{
		// The full head has a face and hair that move. The lighter one follows the skull.
		const FStrandRig* Rigs[2]={&CloseCombat.Palette,&CloseCombat.MiddlePalette};
		FStrandPool* Pools[2]={&Heads[I],&MiddleHeads[I]};
		const int32 Most[2]={FStrandCloseCombat::Capacity+1,FStrandCloseCombat::MiddleCapacity};
		for (int32 Q=0; Q<2 && HasHeads; ++Q)
		{
			auto* Skin=Skinned(FString::Printf(TEXT("Face%02d"),I),*Rigs[Q],false);
			auto* Mesh=StrandAssets::LoadMesh(this,{FString::Printf(TEXT("head_%02d%s.smesh"),I,Q ? TEXT("_mid") : TEXT(""))},Skin);
			HasHeads=Mesh!=nullptr;
			if (!Mesh) break;
			Keep.Add(Mesh);
			// The face starts above the shoulders. Include the displaced
			// head when a fighter ducks, rolls or falls at the view edge.
			Mesh->SetNegativeBoundsExtension(FVector(145,165,164));
			Mesh->SetPositiveBoundsExtension(FVector(145,165,30));
			Mesh->CalculateExtendedBounds();
			MakePool(*Pools[Q],Mesh,Skin,Most[Q],false,7);
		}
	}
}
void AStrandBattle::BuildHeroLooks()
{
	const FString Data=FPaths::ProjectContentDir()/TEXT("StrandData");
	const FStrandRig& Rig=CloseCombat.Palette;
    if(HasHeads && Town::IsSiege())
    {
        for(int32 K=0; K<2; ++K)
            DutyLooks[K].Open(this,K==0?0:7,Rig,[this,K](FStrandPool& Pool,UStaticMesh* Mesh,UMaterialInstanceDynamic* Mat)
            {
                Keep.Add(Mesh);
                Keep.Add(Mat);
                MakePool(Pool,Mesh,Mat,K==0?2:1,true,7);
            },true);
    }
	const bool bSiege=Town::IsSiege();      // where Aethan Flowers fights on foot
	for (int32 I=0; I<8 && HasHeads; ++I)
	{
		auto& Look=HeroLooks[I];
		auto File=[I](const TCHAR* Part){ return FString::Printf(TEXT("hero_%d_%s.smesh"),I,Part); };
		if (!FPaths::FileExists(Data/File(TEXT("head"))) || !FPaths::FileExists(Data/File(TEXT("armour")))) continue;
		const FHero& Who=bSiege ? SiegeHero(I) : Heroes[I];
		const int32 Kind=Who.Side*3+int32(Who.Kind);
		if (Who.Kind==EHeroKind::Rider || KindCrowds[Kind].IsEmpty() || !Crowds[KindCrowds[Kind][0]].Detailed) continue;
		auto Part=[&](FStrandPool& Pool,const TCHAR* Name,UMaterialInstanceDynamic* Mat)
		{
			auto* Mesh=StrandAssets::LoadMesh(this,{File(Name)},Mat);
			if (!Mesh) return false;
			Keep.Add(Mesh);
			// The whole body moves inside the shader: allow for a raised arm, a roll and a fall.
			Mesh->SetNegativeBoundsExtension(FVector(145,165,164));
			Mesh->SetPositiveBoundsExtension(FVector(145,165,60));
			Mesh->CalculateExtendedBounds();
			MakePool(Pool,Mesh,Mat,1,true,7);
			return true;
		};
		auto* Skin=Skinned(FString::Printf(TEXT("FaceHero%d"),I),Rig,false);
		Skin->SetScalarParameterValue(TEXT("Helmet"),FStrandHeroLook::Helmeted(I) ? 1.f : 0.f);
		Skin->SetScalarParameterValue(TEXT("HeroLook"),float(I+1));
		Look.Ready=Part(Look.Head,TEXT("head"),Skin) && Part(Look.Armour,TEXT("armour"),Skinned(TEXT("Close"),Rig,false,false,true));
		Look.HasDress=Look.Ready && FPaths::FileExists(Data/File(TEXT("dress"))) && Part(Look.Dress,TEXT("dress"),Skinned(TEXT("HeroCloth"),Rig,false));
		if (!Look.Ready) continue;
		// A soldier's shadow wears his helmet, so this one is cast by the parts themselves.
		const auto& Crowd=Crowds[KindCrowds[Kind][0]];
		auto Shade=[&](FStrandPool& Pool,const FStrandPool& From)
		{
			if (!From.Mesh) return;
			auto* Cast=MakePool(Pool,From.Mesh->GetStaticMesh(),From.Mesh->GetMaterial(0),1,true,7);
			Cast->SetBoundsScale(1.4f);
			Cast->SetCastHiddenShadow(true);
			Cast->SetHiddenInGame(true);
		};
		Look.Outfit.Open(this,I,Rig,[this](FStrandPool& Pool, UStaticMesh* Mesh, UMaterialInstanceDynamic* Mat)
		{
			Keep.Add(Mesh);
			Keep.Add(Mat);
			MakePool(Pool,Mesh,Mat,1,true,7);
		});
		Shade(Look.CoatShade,Crowd.Coat);
		Shade(Look.KitShade,Crowd.Kit);
		if (Crowd.HasBoards) Shade(Look.BoardShade,Crowd.Boards[(StyleOf(I)>>16)&3u]);
	}
}
void AStrandBattle::BuildArmies()
{
	CloseCombat.Open();
	Keep.Add(CloseCombat.Palette.Bones);
	Keep.Add(CloseCombat.MiddlePalette.Bones);
	BuildHeads();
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
		const FString Base=SoldierNames[K], Combat=Base+TEXT("_combat.sanim");
		FStrandRig Rig; if (StrandAssets::LoadRig(this, FPaths::FileExists(Data / Combat) ? Combat : Base+TEXT(".sanim"), Rig) && AddCrowd(SoldierNames[K], Skinned(K < 3 ? TEXT("Wardens") : TEXT("Levy"), Rig, false), Rig, 1.f)) KindCrowds[K] = {Crowds.Num() - 1};
	}
	BuildHeroLooks();
	bBeasts = true;
	for (int32 S = 0; S < 2; ++S) { if (StrandAssets::LoadRig(this, FString(DragonFiles[S]) + TEXT(".sanim"), DragonRigs[S])) Keep.Add(DragonRigs[S].Bones); if (!DragonRigs[S].Bones || !OpenBeast(S, DragonFiles[S])) bBeasts = false; }
	for (int32 S = 0; S < 2; ++S)
	{
		if (!DragonRigs[S].Bones) continue;
		const TCHAR* Files[] = {TEXT("_hide.smesh"), TEXT("_wingskin.smesh"), TEXT("_knight.smesh")};
		const TCHAR* Maps[] = {TEXT("_Hide"), TEXT("_WingSkin"), TEXT("_Knight")};
		const FBeastRoom Most; const float Long = bBeasts ? Beasts[S].Long : 38.f;
		const FBox Room(ToUnreal(Most.Low.X, Most.Low.Y, Most.Low.Z) * Long, ToUnreal(Most.High.X, Most.High.Y, Most.High.Z) * Long);
		for (int32 Q = 0; Q < 3; ++Q)
		{
			const FString Stem(DragonFiles[S]), Part(Files[Q]);
			UMaterialInstanceDynamic* M = Skinned(FString(S ? TEXT("Rust") : TEXT("Pale")) + Maps[Q], bBeasts ? Live[S].Rig : DragonRigs[S], false, true);
			UStaticMesh* Mesh = StrandAssets::LoadMesh(this, {Stem + Part, Stem + TEXT("_lod1") + Part, Stem + TEXT("_lod2") + Part}, M, Q<2 ? &HarnessSkin[S].Neck : nullptr);
			Keep.Add(Mesh);
			StrandAssets::Contain(Mesh, Room);      // one box for all three, so that head, body and rider are culled and change detail together
			MakePool(DragonPools[S][Q], Mesh, M, 1, true)->SetBoundsScale(2.f);      // only so that full detail lasts as far out as it did
			DragonPools[S][Q].bCarried=true;
            if(Town::IsSiege()) MakePool(ExtraMount[S][Q],Mesh,Skinned(FString(S?TEXT("Rust"):TEXT("Pale"))+Maps[Q],DragonRigs[S],false,true),1,true)->SetBoundsScale(2.f);
		}
		const FString TackFile = FString(DragonFiles[S]) + TEXT("_tack.smesh");
		UMaterialInstanceDynamic* Leather = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_StrandProp")), this);
		Keep.Add(Leather);
		for (const TCHAR* Kind : { TEXT("BaseColor"), TEXT("Normal"), TEXT("ORM") })
			Leather->SetTextureParameterValue(Kind, StrandAssets::Texture(FString(TEXT("T_Close_")) + Kind));
		if (UStaticMesh* Harness = StrandAssets::LoadMesh(this, {TackFile}, Leather))
		{
			Keep.Add(Harness);
			MakePool(Tack[S], Harness, Leather, 1, false);
			Tack[S].bCarried=Reins[S].bCarried=Hands[S].bCarried=true;
		}
		FStrandRig LineRig = HarnessSkin[S].Open();
		Keep.Add(LineRig.Bones);
		auto* Strap = Skinned(TEXT("Close"), LineRig, false, false, true);
		Strap->SetScalarParameterValue(TEXT("TrailRows"),1.f);
		const FString ReinFile = FString(DragonFiles[S]) + TEXT("_reins.smesh");
		if (auto* Line = StrandAssets::LoadMesh(this, {ReinFile}, Strap))
		{
			Keep.Add(Line);
			StrandAssets::Contain(Line, FBox(ToUnreal(-3.f, -4.f, -3.5f), ToUnreal(3.f, 4.f, 6.5f)));      // from hands well behind the saddle to a neck bent as far as it goes
			MakePool(Reins[S], Line, Strap, 1, false);
		}
		const FString HandName = S ? TEXT("rider_right") : TEXT("rider_left");
		FStrandRig Fingers;
		if (StrandAssets::LoadRig(this, HandName + TEXT(".sanim"), Fingers))
		{
			Keep.Add(Fingers.Bones);
			auto* Glove = Skinned(TEXT("Close"), Fingers, false, false, true);
			if (auto* Hand = StrandAssets::LoadMesh(this, {HandName + TEXT(".smesh")}, Glove))
			{
				Keep.Add(Hand);
				MakePool(Hands[S], Hand, Glove, 1, false)->SetBoundsScale(2.f);
			}
		}
	}
	BuildRiders();
    for (int32 S=0; S<2; ++S) {
        UE_LOG(LogTemp, Display, TEXT("Mount %s joints=%d livePose=%d seatedRider=%d"),DragonFiles[S],DragonRigs[S].Joints,int(bBeasts),int(RiderLooks[S].bReady));
        if (DragonRigs[S].Joints != FStrandSeat::First + FStrandSeat::Riders)
            UE_LOG(LogTemp, Warning, TEXT("Stand-in dragon %s. Restore the local full rig, clips, hide and wings before playtesting."), DragonFiles[S]);
    }
    Effects.Open(this, Keep);
	Scorpions = MakeShared<FStrandScorpions>(); Scorpions->Open(*this);
	Cavalry = MakeShared<FStrandCavalry>(); Cavalry->Open(*this);
	BuildSiege();
	auto* Silk = StrandAssets::Material(TEXT("M_FieldStandard"));
	UStaticMesh* Standard = BuildStandard(this, Silk);
	Keep.Add(Standard);
	MakePool(FlagPool, Standard, Silk, 160, true)->SetBoundsScale(1.18f);
	if (auto* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")))
		MakePool(DustPool, Plane, StrandAssets::Material(TEXT("M_FieldDust")), 320, false, 3);
}

// ---------------------------------------------------------------- every frame
// The rider who flies by himself: he lines up on a company, breathes on the way in, passes over it and comes round for another.
void AStrandBattle::FlyDemo(FHeroInput& In, float Dt)
{
	const FVec At = Dragons[Hero().Side]->Pos;
	const float Over = At.Y - HeightAt(At.X, At.Z);
	DemoAway -= Dt;
	auto Worth = [&](const FCompany& U) { return U.Side != Hero().Side && U.State < EState::Rout && U.Alive >= 24; };
	if (!Sim->Companies.empty() && (DemoPrey < 0 || !Worth(Sim->Companies[DemoPrey])))
	{
		DemoPrey = -1;
		float Best = 1e6f;
		for (int32 I = 0; I < int32(Sim->Companies.size()); ++I)
		{
			const FCompany& U = Sim->Companies[I];
			const float Off = FMath::Abs(FMath::UnwindRadians(FMath::Atan2(U.X - At.X, U.Z - At.Z) - Yaw));
			const float Cost = FMath::Abs(FMath::Sqrt(FMath::Square(U.X - At.X) + FMath::Square(U.Z - At.Z)) - 260.f) + 90.f * Off;
			if (Worth(U) && Cost < Best) { Best = Cost; DemoPrey = I; }
		}
	}
	if (DemoPrey < 0 || DemoAway > 0.f) { In.LookPitch = (FMath::Clamp((60.f - Over) * .012f, -.2f, .3f) - Pitch) * FMath::Min(1.f, Dt * 1.5f); return; }
	const FCompany& Prey = Sim->Companies[DemoPrey];
	const float A = Prey.X - At.X, C = Prey.Z - At.Z, Range = FMath::Sqrt(A * A + C * C);
	const float Turn = FMath::UnwindRadians(FMath::Atan2(A, C) - Yaw);
	const bool bNear = Range < 140.f && FMath::Abs(Turn) < .3f;
	const float Aim = bNear ? -FMath::Atan2(At.Y - HeightAt(Prey.X, Prey.Z), Range) : FMath::Clamp((45.f - Over) * .012f, -.3f, .3f);
	In.LookYaw = Turn * FMath::Min(1.f, Dt * 1.6f);
	In.LookPitch = (Aim - Pitch) * FMath::Min(1.f, Dt * 2.5f);
	In.bAttack = bNear;
	if (Range < 30.f) { DemoPrey = -1; DemoAway = 5.f; }
}

// -StrandShow=turn: a hard turn at 52 m/s with one long breath before each picture. low: passes at 14 m. land: comes down and walks.
void AStrandBattle::ShowRider(FHeroInput& In, float Dt, const FString& Show)
{
	FDragon& D=*Dragons[Hero().Side];
	const float Over=D.Pos.Y-HeightAt(D.Pos.X,D.Pos.Z);
	auto Level=[&](float Want){ return FMath::Clamp((Want-Over)*.022f,-.35f,.35f)-.1f; };
	static float Told=0.f, Asked=-9.f;
	if (DemoClock-Told>1.f)
	{
		Told=DemoClock;
		UE_LOG(LogTemp,Display,TEXT("StrandShow: %.1f s, %.1f m/s, %.1f m up, roll %.2f, stance %d, fire %d, kills %d"),DemoClock,D.Speed,Over,D.Roll,int32(Claws[D.Side].Stance),int32(D.bBreathing),D.FireKills);
	}
	if (Show==TEXT("turn"))
	{
		float Every=20.f; FParse::Value(FCommandLine::Get(),TEXT("StrandSample="),Every);
		In.bRun=D.Speed<52.f;
		In.LookYaw=FMath::UnwindRadians(D.Yaw+.75f-Yaw)*FMath::Min(1.f,Dt*4.f);
		In.LookPitch=(Level(34.f)-.06f-Pitch)*FMath::Min(1.f,Dt*2.5f);
		In.bAttack=FMath::Max(10.f,Every)-DemoShot<2.2f;
		return;
	}
	FlyDemo(In,Dt);
	In.bAttack=false;
	In.LookPitch=(Level(14.f)-Pitch)*FMath::Min(1.f,Dt*2.5f);
	if (Show!=TEXT("land")) return;
	if (D.bGrounded) { In.Forward=FMath::Fmod(DemoClock,8.f)<4.f ? .7f : 0.f; In.LookPitch=(-.12f-Pitch)*FMath::Min(1.f,Dt*2.f); In.bRun=false; }
	else
	{
		In.Forward=0.f;
		if (Claws[D.Side].Flies() && DemoClock>6.f && Over<30.f && DemoClock-Asked>1.2f) { Asked=DemoClock; Ask.bLand=true; }
	}
}

FHeroInput AStrandBattle::ReadInput(float Dt)
{
	FHeroInput In; APlayerController* PC = UGameplayStatics::GetPlayerController(this, 0); if (!PC) return In; auto Down = [PC](const FKey& K) { return PC->IsInputKeyDown(K); }; float DX = 0, DY = 0; PC->GetInputMouseDelta(DX, DY);
	const auto& Options=FStrandSettings::Get();
	const bool Guard=Down(EKeys::RightMouseButton) || Down(EKeys::Gamepad_LeftTrigger)
		|| PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis)>.18f;
	const bool bAim=Hero().Kind==EHeroKind::Bow && Guard;
	const bool Focus=Fighter && bFirstPerson && (Down(EKeys::C) || Down(EKeys::Gamepad_LeftShoulder));
	const float Fine=(bAim || Focus) ? .5f : (!Fighter && !Guard && (Down(EKeys::LeftMouseButton) || PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis)>.18f)) ? .78f : 1.f;
	// Mouse deltas are per frame, stick positions are angular rates.
	const auto Stick=[](float V) { return FMath::Sign(V)*FMath::Square(FMath::Max(0.f,(FMath::Abs(V)-.14f)/.86f)); };
	In.LookYaw = -Fine*(DX*.04f*Options.MouseScale() + Stick(PC->GetInputAnalogKeyState(EKeys::Gamepad_RightX))*2.7f*Dt*Options.StickScale());
	In.LookPitch = Fine*Options.InvertSign()*(DY*.04f*Options.MouseScale() + Stick(PC->GetInputAnalogKeyState(EKeys::Gamepad_RightY))*2.f*Dt*Options.StickScale());
	const bool ShowWings=bDemo && !Fighter && FParse::Param(FCommandLine::Get(),TEXT("StrandOrbit"));
	const bool Inspect=ShowWings || (!Fighter && !bDemo && Guard);
	if (bOrbit != Inspect)
	{
		bSnap = true;
		bOrbit = Inspect;
		OrbitAzimuth = Hero().Side ? 1.05f : -1.05f;
		OrbitElevation = .19f;
		OrbitDistance = Hero().Side ? 51.f : 44.f;
	}
	if (bOrbit)
	{
		OrbitAzimuth = FMath::UnwindRadians(OrbitAzimuth + .29f * In.LookYaw);
		OrbitElevation = FMath::Clamp(OrbitElevation + .29f * In.LookPitch, -1.18f, 1.32f);
		const float Zoom=PC->GetInputAnalogKeyState(EKeys::MouseWheelAxis)+
			9.f*Dt*(float(Down(EKeys::Gamepad_RightShoulder))-float(Down(EKeys::Gamepad_LeftShoulder)));
		OrbitDistance=FMath::Clamp(OrbitDistance*FMath::Pow(.84f,Zoom),4.1f,67.f);
		In.LookYaw = In.LookPitch = 0;
	}
	auto Dead = [](float V) { return FMath::Sign(V)*FMath::Clamp((FMath::Abs(V)-.14f)/.86f,0.f,1.f); };
	In.Forward = float(Down(EKeys::W)) - float(Down(EKeys::S)) + Dead(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY)); In.Right = float(Down(EKeys::D)) - float(Down(EKeys::A)) + Dead(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX));
	In.bAttack=Down(EKeys::LeftMouseButton) || Down(EKeys::Gamepad_RightTrigger)
		|| PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis)>.18f;
	In.bGuard=Guard;
	In.bRun=Down(EKeys::LeftShift) || Down(EKeys::Gamepad_LeftThumbstick);
	In.bDodge=PC->WasInputKeyJustPressed(EKeys::SpaceBar) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Right);
	In.bSlow=In.Forward<-.18f;
	In.Sway=Options.SwayScale();
	// R1 already chooses between two tasks in the siege, so there it lights an arrow only while the archer aims or draws.
	if (Fighter && Hero().Kind==EHeroKind::Bow)
		In.bFlame=PC->WasInputKeyJustPressed(EKeys::G) || (PC->WasInputKeyJustPressed(EKeys::Gamepad_RightShoulder) && (!Story || Guard || In.bAttack));
	auto Order = [&](const FKey& Key, EOrder O, const TCHAR* Text) { if (Fighter && !Fighter->IsDown() && PC->WasInputKeyJustPressed(Key)) { const int32 N = Fighter->Command(O); if (N > 0) SpokenOrder = O; Say(N ? FString::Printf(TEXT("%s: %d %s"), Text, N, N == 1 ? TEXT("company answers") : TEXT("companies answer")) : FString(TEXT("No company close enough to hear you"))); } };
	if (ShowWings)
	{
		// -StrandDemo=3 (or 7) -StrandOrbit -StrandWingTest. Repeatable
		// ground inspection with the normal locomotion and orbit camera.
		if (bBeasts && FParse::Param(FCommandLine::Get(),TEXT("StrandWingTest")))
		{
			FClaws& C=Claws[Hero().Side];
			FDragon& D=*Dragons[Hero().Side];
			static float Start=DemoClock;
			const float T=DemoClock-Start;
			if (T==0.f)
			{
				D.Pos={-30.f,HeightAt(-30.f,354.f)+C.Body.Rig->Stand*C.Body.Size,354.f};
				D.Speed=D.Yaw=D.Pitch=D.Roll=D.YawRate=Yaw=Pitch=0.f;
				D.Vel={};
				C.Stance=EStance::Ground;
				C.Clock=1.f;
				C.GroundAmount=1.f;
			}
			OrbitAzimuth=1.58f+.57f*(T-2.f);
			OrbitElevation=.16f+.075f*FMath::Sin(T);
			OrbitDistance=1.29f*C.Length;
			In=FHeroInput();
			In.Forward=T>2.5f && T<8.f ? .85f : 0.f;
			In.LookYaw=T>5.f && T<7.f ? Dt*.45f : 0.f;
			In.bRun=T>6.5f && T<8.f;
			Ask.bLand=T>=10.f && T<10.f+Dt;
			return In;
		}
		OrbitAzimuth=1.21f+.29f*DemoClock;
		OrbitElevation=.26f+.11f*FMath::Sin(.88f*DemoClock);
		OrbitDistance=Hero().Side ? 50.f : 43.f;
		In=FHeroInput();
		In.Forward=1.f;
		In.LookYaw=Dt*.24f;
		In.LookPitch=(.025f-Pitch)*Dt*1.5f;
		In.bRun=DemoClock<4.8f;
		return In;
	}
	if (bDemo && Story) return FHeroInput();
	static const bool bStand=FParse::Param(FCommandLine::Get(),TEXT("StrandStand"));
	if (bDemo && bStand && Fighter) { In=FHeroInput(); In.LookPitch=(-.08f-Fighter->LookPitch)*Dt*3.f; In.bGuard=FMath::Fmod(DemoClock,10.f)<5.f; return In; }      // -StrandStand: keeps his place, guards for five seconds of every ten
	if (bDemo) { In = FHeroInput(); In.Forward = 1.f; if (Hero().Kind == EHeroKind::Rider) { static const FString Show=[]{ FString T; FParse::Value(FCommandLine::Get(),TEXT("StrandShow="),T); return T; }(); if (Show.IsEmpty()) FlyDemo(In, Dt); else ShowRider(In, Dt, Show); return In; }
		else if (Fighter) { const int32 Foe = Sim->NearestFoe(Fighter->Pos.X, Fighter->Pos.Z, Hero().Side, 45.f); const bool bShoot = Hero().Kind == EHeroKind::Bow; if (Foe >= 0) { const float A = Sim->X[Foe] - Fighter->Pos.X, C = Sim->Z[Foe] - Fighter->Pos.Z; In.LookYaw = FMath::UnwindRadians(FMath::Atan2(A, C) - Fighter->LookYaw) * FMath::Min(1.f, Dt * 5.f); In.Forward = FMath::Sqrt(A * A + C * C) > (bShoot ? 20.f : 2.f) ? 1.f : 0.f; } In.LookPitch = (-0.08f - Fighter->LookPitch) * Dt * 3.f; if (Sim->Time < 90.f && Foe < 0) In.Right = 0.35f; }
		 In.bRun = FMath::Frac(Clock * 0.1f) < 0.5f; In.bAttack = FMath::Frac(Clock * 0.7f) < 0.75f;
		// -StrandFire: one long breath just before each picture, aimed a little down.
		static const bool bFire=FParse::Param(FCommandLine::Get(),TEXT("StrandFire"));
		if (bFire && !Fighter)
		{
			float Every=20.f; FParse::Value(FCommandLine::Get(),TEXT("StrandSample="),Every);
			In.bRun=false; In.bAttack=FMath::Max(10.f,Every)-DemoShot<2.2f; In.LookPitch=(-.16f-Pitch)*Dt*2.f;
		}
		return In; }
	if ((PC->WasInputKeyJustPressed(PowerElsewhere() ? EKeys::T : EKeys::R) || PC->WasInputKeyJustPressed(PowerElsewhere() ? EKeys::Gamepad_Special_Left : EKeys::Gamepad_FaceButton_Top)) && Sim->Deeds.Hero >= 0)
	{
		// What he can do for his own side, at the place he is looking at
		const FGift& Gift = Gifts[Sim->Deeds.Hero];
		const FVec From = Fighter ? Fighter->Pos : Dragons[Hero().Side]->Pos;
		const float Look = Fighter ? Fighter->LookYaw : Yaw, Ahead = Hero().Kind == EHeroKind::Bow ? 95.f : 35.f;
		if (Sim->UsePower(From.X + FMath::Sin(Look) * Ahead, From.Z + FMath::Cos(Look) * Ahead)) { Say(ANSI_TO_TCHAR(Gift.Name), 3.f); Shake = FMath::Max(Shake, .12f); }
		else if (Sim->Deeds.bUp) Say(Sim->Deeds.Working() ? FString(TEXT("Already at work")) : FString::Printf(TEXT("%s: not ready. Fight on to earn it."), ANSI_TO_TCHAR(Gift.Name)));
	}
	if (!Fighter && bBeasts) AskBeast(*PC);
	Order(EKeys::Gamepad_DPad_Up, EOrder::Charge, TEXT("Charge"));
	Order(EKeys::Gamepad_DPad_Left, EOrder::Follow, TEXT("Form on me"));
	Order(EKeys::Gamepad_DPad_Down, EOrder::Hold, TEXT("Hold the line"));
	Order(EKeys::Q, EOrder::Charge, TEXT("Charge")); Order(EKeys::F, EOrder::Follow, TEXT("Form on me")); if (!Cavalry->TakesHold()) Order(EKeys::E, EOrder::Hold, TEXT("Hold the line")); return In;
}
void AStrandBattle::PlayRider(float Dt, const FHeroInput& In)
{
	FDragon& D = *Dragons[Hero().Side]; Yaw = FMath::UnwindRadians(Yaw + In.LookYaw - (D.bGrounded ? 0.f : In.Right * Dt * 0.9f)); Pitch = FMath::Clamp(Pitch + In.LookPitch, -1.2f, 0.9f);
	// the breath goes where the centre of the view meets the ground
	const FVec Look = Heading(Yaw, Pitch);
	const FVec From = (bFirstPerson || InspectingMount()) ? RiderEye(D.Side) : FVec{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f};
    // Use the reticle's ray in both views. A near wall takes precedence over the ground behind it.
    FVec Target;
    Dragonfire::Trace(*Sim,From,Look,175.f,0.f,Target);
    Ask.bAt=true; Ask.At=Target;
    const FVec Mouth=D.Mouth();
    if ((Target-Mouth).Dot(Heading(D.Yaw,D.Pitch)) < 1.f) Target=Mouth+Look*70.f;
    D.Aim=Dragonfire::Direction(Mouth,Target);
	const int32 Before = Sim->PlayerKills; const float Health = D.Health; const float Throttle = In.bRun ? 1.35f : .5f+FMath::Clamp(In.Forward,-1.f,1.f)*(In.bSlow ? .45f : .4f);
	if (bBeasts) { Ask.WantYaw = Yaw; Ask.WantPitch = Pitch + 0.1f; Ask.Throttle = Throttle; Ask.Forward = In.Forward; Ask.Right = In.Right; Ask.bRun = In.bRun; Ask.bFire = In.bAttack; StepBeast(D.Side, Dt, true); }
	else D.Fly(*Sim, Dt, Yaw, Pitch + 0.1f, Throttle, In.bAttack, true);
	if (D.bBreathing) Shake = FMath::Max(Shake, 0.032f);
	if (!Story && D.Scald(*Dragons[1 - D.Side], Dt)) { MarkKind = 0; MarkLeft = 0.2f; } if (Sim->PlayerKills > Before) { MarkKind = 1; MarkLeft = 0.2f; } DragonHurt = FMath::Clamp(DragonHurt + (D.Health < Health ? 1.5f : -1.f) * Dt, 0.f, 0.6f);
	if (D.Down > 0.f && !bWasDown) { ++DragonFalls; Sim->Drain(D.Side, 3.f); Say(FString::Printf(TEXT("%s is hurt and pulls out of the fight. Hold on."), ANSI_TO_TCHAR(DragonNames[D.Side])), 4.f); } bWasDown = D.Down > 0.f;
}
// "-StrandDemo=0" to "=7" on the command line plays that person without anyone at the keys, takes a picture every 20 seconds
// and logs how long frames took. "-StrandDemo=-1" does the same at the menu.
void AStrandBattle::Demo(float Dt)
{
	if (!MotionFolder.IsEmpty() && Phase==EStrandPhase::Playing && MotionFrame<300 && DemoClock>=.65f)
		FScreenshotRequest::RequestScreenshot(MotionFolder/FString::Printf(TEXT("%04d.png"),MotionFrame++),false,false);
	if (Phase == EStrandPhase::Menu && DemoHero >= 0 && DemoClock > 8.f) Begin(DemoHero);
	const bool Warm=DemoClock>=8.f;
	DemoClock+=Dt;
	DemoShot+=Dt;
	// -StrandDo="20:command;40:command" gives console commands at those seconds. -StrandBurst="at,count,gap;..." takes pictures in a row.
	struct FTimed { float At; FString What; bool bDone=false; };
	static TArray<FTimed> Orders=[]
	{
		TArray<FTimed> Out; FString Text; TArray<FString> Parts;
		if (FParse::Value(FCommandLine::Get(),TEXT("StrandDo="),Text,false)) Text.ParseIntoArray(Parts,TEXT(";"));
		for (const FString& Part : Parts) { FString L,R; if (Part.Split(TEXT(":"),&L,&R)) Out.Add({FCString::Atof(*L),R}); }
		return Out;
	}();
	for (FTimed& O : Orders) if (!O.bDone && DemoClock>=O.At) { O.bDone=true; UE_LOG(LogTemp,Display,TEXT("StrandDo: %.1f s, %s"),DemoClock,*O.What); GEngine->Exec(GetWorld(),*O.What); }
	static TArray<float> Bursts=[]
	{
		TArray<float> Out; FString Text; TArray<FString> Sets,N;
		if (FParse::Value(FCommandLine::Get(),TEXT("StrandBurst="),Text,false)) Text.ParseIntoArray(Sets,TEXT(";"));
		for (const FString& Set : Sets) { Set.ParseIntoArray(N,TEXT(",")); if (N.Num()==3) for (int32 I=0; I<FCString::Atoi(*N[1]); ++I) Out.Add(FCString::Atof(*N[0])+I*FCString::Atof(*N[2])); }
		Out.Sort(); return Out;
	}();
	static int32 BurstAt=0;
	if (Bursts.IsValidIndex(BurstAt) && DemoClock>=Bursts[BurstAt])
	{
		UE_LOG(LogTemp,Display,TEXT("StrandBurst: picture %d at %.2f s"),BurstAt,DemoClock);
		FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Burst_%02d_%05.1fs.png"),BurstAt,DemoClock),true,false); ++BurstAt;
	}
	if (!Warm) { for (double& Cost : DemoCost) Cost=0; return; }
	DemoFrames.Add(Dt*1000.f);
	const double Now[4]={FPlatformTime::ToMilliseconds(GGameThreadTime),FPlatformTime::ToMilliseconds(GRenderThreadTime),
		FPlatformTime::ToMilliseconds(GRHIThreadTime),FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())};
	for (int32 I=0; I<4; ++I) DemoCost[I]+=Now[I];
	FDynamicResolutionStateInfos Info;
	GEngine->GetDynamicResolutionCurrentStateInfos(Info);
	const float Scale=Info.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction]*100.f;
	if (Scale>0.f) { MinResolution=FMath::Min(Scale,MinResolution); MaxResolution=FMath::Max(Scale,MaxResolution); ResolutionSum+=Scale; }
	if (!bDemoProfiled && DemoClock > (FParse::Param(FCommandLine::Get(),TEXT("StrandProfile")) ? 12.f : 95.f) && GEngine) { bDemoProfiled = true; GEngine->Exec(GetWorld(), TEXT("ProfileGPU")); }      // once, when the lines have met
	float SampleSeconds=20.f;
	FParse::Value(FCommandLine::Get(),TEXT("StrandSample="),SampleSeconds);
	if (DemoShot<FMath::Max(10.f,SampleSeconds)) return;
	DemoShot=0;
	if (DemoFrames.Num() > 20)
	{
		DemoFrames.Sort(); double Sum = 0; int32 Late = 0; for (const float F : DemoFrames) { Sum += F; Late += F > 1000.f/60.f; } const int32 N = DemoFrames.Num();
		UE_LOG(LogTemp, Display, TEXT("StrandDemo: hero %d, %.0f s in, %.1f frames a second, average %.2f ms, 99th percentile %.2f ms, worst %.2f ms, %.1f%% of frames late for 60"), DemoHero, DemoClock, N / Sum * 1000.0, Sum / N, DemoFrames[N * 99 / 100], DemoFrames.Last(), 100.f * Late / N);
	}
	if (const int32 N = DemoFrames.Num()) UE_LOG(LogTemp, Display, TEXT("StrandDemo: average ms: game %.2f, draw %.2f, RHI %.2f, GPU %.2f; of game: battle rules %.2f, armies %.2f, effects %.2f, sound %.2f"), DemoCost[0] / N, DemoCost[1] / N, DemoCost[2] / N, DemoCost[3] / N, DemoCost[4] / N, DemoCost[5] / N, DemoCost[6] / N, DemoCost[7] / N);
	if (MaxResolution>0 && !DemoFrames.IsEmpty())
		UE_LOG(LogTemp,Display,TEXT("StrandDemo: render scale min %.1f mean %.1f max %.1f"), MinResolution,ResolutionSum/DemoFrames.Num(),MaxResolution);
	MinResolution=100; MaxResolution=0; ResolutionSum=0;
	for (double& C : DemoCost) C = 0;
	DemoFrames.Reset();
	FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("StrandDemo_%d_%03d.png"), DemoHero, FMath::RoundToInt(DemoClock)), true, false);
}
void AStrandBattle::Tick(float Dt)
{
	Super::Tick(Dt);
    static const bool CastReview=FParse::Param(FCommandLine::Get(),TEXT("CastPhotos"));
    if(CastReview && Story && CastFrame%96==0)
    {
        const int32 Index=CastFrame/96;
        if(Index>=8) { FPlatformMisc::RequestExit(false); return; }
        // Mounted rider uses the live saddle rig, outside the standing comparison.
        if(Index==3) { CastFrame+=96; return; }
        Begin(Index);
        Fighter->Pos={-15,HeightAt(-15,465),465};
        Fighter->Yaw=Fighter->LookYaw=Yaw=2.74f;
        Story->Feet[Sim->Player]={};
        Sim->PlacePlayer(-15,465,Hero().Side);
        Sim->Y[Sim->Player]=Fighter->Pos.Y;
    }
    if(Phase!=EStrandPhase::Paused) Flock.Fly(Dt);
    if (bMapPreview) { DrawVillage(VillageTime+=Dt); StrandField::SurveyPlan(this, Camera, Dt, PlanFrame, bPlanWalk); return; }
	if (bMenuShot && Clock>=1.7f)
	{
		bMenuShot=false;
		FScreenshotRequest::RequestScreenshot(TEXT("StrandMenu.png"),true,false);
	}
	if (bMelee && !bDemo && Phase==EStrandPhase::Playing)
	{
		if (auto* PC=UGameplayStatics::GetPlayerController(this,0))
		{
			const FKey Keys[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight};
			for (int32 I=0; I<8; ++I)
				if (!Story && PC->WasInputKeyJustPressed(Keys[I])) { Begin(I); break; }
			// Render the battle first, then hold the simulation at entry so
			// the player cannot be cut down while switching to the game.
			if (bAwaitControl && !bSnap)
			{
				for (const FKey& Key : {EKeys::LeftMouseButton,EKeys::RightMouseButton,EKeys::W,EKeys::A,EKeys::S,EKeys::D,
					EKeys::C,EKeys::SpaceBar,EKeys::Enter,EKeys::Gamepad_RightTrigger,EKeys::Gamepad_LeftTrigger,EKeys::Gamepad_FaceButton_Bottom,
					EKeys::Gamepad_FaceButton_Left,EKeys::Gamepad_FaceButton_Top,EKeys::Gamepad_LeftShoulder,EKeys::Gamepad_RightShoulder})
					if (PC->IsInputKeyDown(Key)) { bAwaitControl=false; break; }
				if (FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX))>.3f ||
					FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY))>.3f) bAwaitControl=false;
				if (bAwaitControl && ++EntryFrames>=6)
				{
					if (EntryFrames==45 && FParse::Param(FCommandLine::Get(),TEXT("StrandEntryShot")))
						FScreenshotRequest::RequestScreenshot(TEXT("BridgeEntry.png"),true,false);
					return;
				}
			}
		}
	}
	if (bDemo && !Story) Demo(Dt);
	if (bAwaitControl) Dt=1.f/30.f;
	Dt = FMath::Min(Dt, 0.05f);
	const float Real=Dt;
	if (Phase==EStrandPhase::Playing) Dt*=Telling.Director.Slow;
	MessageLeft -= Dt; MarkLeft -= Dt; if (!Sim || !Dragons[0] || !Dragons[1]) return; Sound.Hold(Phase == EStrandPhase::Paused); if (Phase == EStrandPhase::Paused) return;
	Clock += Dt; Shake = FMath::Max(0.f, Shake - Dt * 1.6f); const bool bField = Phase != EStrandPhase::Menu, bPlaying = Phase == EStrandPhase::Playing, bRider = bField && Hero().Kind == EHeroKind::Rider;
	Sim->EarX = float(Eye.X) / 100.f; Sim->EarZ = float(Eye.Y) / 100.f; const double T0 = FPlatformTime::Seconds();
	const bool bHeld=bPlaying && Telling.Director.Holding();      // the scene before the horn: everybody stands and waits
	if (!bField) Troupe.Warm(); else if (!bHeld) Sim->Step(Dt); DemoCost[4] += (FPlatformTime::Seconds() - T0) * 1000.0;
	CaptionLeft -= Dt;
	bool bSurge = false;
	if (bPlaying)
	{
		SpokenOrder = EOrder::None;
		const bool bScene=Telling.Holds(UGameplayStatics::GetPlayerController(this,0),bDemo);
		FHeroInput In = bAwaitControl || bScene ? FHeroInput() : ReadInput(Real); if(Story && !bScene) SiegeInput(In,Dt);
		if (Fighter && Telling.Director.Scene>=EScene::Won && !Fighter->IsDown()) Fighter->Health=Hero().Health;      // nobody dies after the end
		if (bDemo) In.bFlame=Hero().Kind==EHeroKind::Bow && !Sim->Archery.Lit && FMath::Frac(Clock*.1f)<.3f;      // some of the archer's shots burn, so that the pictures show them
		if (Fighter && !bDemo)
		{
			// What he sees is what he aims at: the lens of the picture that is on the screen.
			const FVector Seen=Camera->GetComponentLocation()*.01, Ahead=Camera->GetForwardVector();
			In.Eye={float(Seen.X),float(Seen.Z),float(Seen.Y)};
			In.View={float(Ahead.X),float(Ahead.Z),float(Ahead.Y)};
			In.bEye=true;
		}
		bSurge = In.bRun && (!Fighter || In.Forward > 0.f);
		if (bHeld)
		{
			// They come round to where the fight takes over, also when the scene is left early.
			for (int32 S=0; S<2; ++S) FDirector::Fly(*Dragons[S],bRider && S==Hero().Side,Telling.Director.Holding() ? Telling.Director.Clock : FDirector::HornAt);
			if (bRider) { Yaw=FMath::UnwindRadians(Dragons[Hero().Side]->Yaw); Pitch=-.1f; }
		}
		else if (Fighter)
		{
			const int32 WasFallen = Fighter->Falls; if (Fighter->Draw > 0.f) LastDraw = Fighter->Draw;
			if(Story) Fighter->Update(Dt,In,*Dragons[1-Hero().Side]); else Cavalry->Play(*this, Dt, In);      // calls Fighter->Update while the player is on foot
			if (Hero().Kind == EHeroKind::Bow)
			{
				BowRecovery = Fighter->bLoosed ? 1.f : FMath::Max(0.f, BowRecovery - Dt/.25f);
				if (Fighter->IsDown()) BowRecovery = 0.f;
				const float Zoom = In.bGuard ? 1.f : FMath::Max(FMath::SmoothStep(.02f,.86f,Fighter->Draw), BowRecovery*LastDraw);
				BowZoom=FMath::Lerp(BowZoom,Zoom,1.f-FMath::Exp(-13.f*Dt));
			}
			Yaw = Fighter->LookYaw; Pitch = Fighter->LookPitch; if (Fighter->bLanded) { MarkKind = Fighter->LastHits.Killed > 0; MarkLeft = 0.2f; } if (Fighter->Falls > WasFallen) Say(TEXT("You have fallen. Another takes up your arms."), 4.4f);
			if (Fighter->bBlocked) Effects.Guard(*Fighter);
			BlockLoad=Fighter->bBlocked ? 1.f : BlockLoad*FMath::Exp(-12.f*Dt);
			StrikeLoad=Fighter->bLanded ? 1.f : StrikeLoad*FMath::Exp(-10.f*Dt);
		}
		else if(!Story || !bDemo) PlayRider(Dt, In);
	}
	if(!Story && !bHeld) { for (int32 S = 0; S < 2; ++S) if (!(bRider && S == Hero().Side)) { if (bBeasts) StepBeast(S, Dt, bRider); else Dragons[S]->Pilot(*Sim, Dt, *Dragons[1 - S], bRider && S != Hero().Side); }
		else if (!bPlaying) { if (bBeasts) { Ask = {}; Ask.WantYaw = Dragons[S]->Yaw; Ask.WantPitch = 0.1f; StepBeast(S, Dt, true); } else Dragons[S]->Fly(*Sim, Dt, Dragons[S]->Yaw, 0.1f, 0.5f, false, true); }
	}
	AdvanceFlight(Dt);
	if(!Story) Scorpions->Step(*this, Dt, bField && !bHeld);      // before the dragons' bodies, which flinch when a bolt goes in
	if(!Story) Cavalry->Step(*this, Dt, bField && !bHeld);
	if (bBeasts) ShowBeasts(Dt, bRider);
	const double S0 = FPlatformTime::Seconds();
	if (bPlaying && !Story && !bHeld)
	{
		const FUtterance Line = Dialogue->Update(Dt, *Sim, Fighter.Get(), *Dragons[0], *Dragons[1], bSurge, SpokenOrder);
		if (Line.Speech)
		{
			Caption = Line;
			const float Length = Sound.Speak(Line.Speech->Clip, Line.Speaker == HeroIndex ? 1.f : 0.78f);
			CaptionLeft = FMath::Max(2.3f, Length + 0.25f);
			Dialogue->Started(CaptionLeft);
			UE_LOG(LogTemp, Verbose, TEXT("Strand dialogue: %s (%.2fs)"), UTF8_TO_TCHAR(Line.Speech->Clip), Length);
		}
	}
	Tell(Real,bField,bRider);
	{ FEars Ears; Ears.Pos = {float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}; Ears.bField = bField; Ears.Fighter = bField ? Fighter.Get() : nullptr; Ears.Riding = bRider ? Hero().Side : -1; Ears.Mine = Hero().Side; Ears.TownFire = float(Effects.Cardmaker().Town.Alight) / FTownFire::Later; Sound.Tick(Dt, *Sim, *Dragons[0], *Dragons[1], Ears); }      // hears the events before they are cleared
	DemoCost[7] += (FPlatformTime::Seconds() - S0) * 1000.0; ReadEvents(); MoveCamera(Dt); const double T1 = FPlatformTime::Seconds(); DrawArmies(Dt); Cavalry->Draw(*this, Dt); const double T2 = FPlatformTime::Seconds(); DrawDragons(Dt); Gates.Show(*Sim, Dt); DrawVillage(Clock); if(Story) DrawSiege(); else if(!Town::IsSiege()) { DrawStorm(); Scorpions->Draw(*this); } CloudLayer.Frame(*Sim, Dragons, 2, Eye); Effects.bBowView = bFirstPerson && Fighter && Hero().Kind == EHeroKind::Bow; LightArrow(Dt); Effects.Frame(*Sim, *Dragons[0], *Dragons[1], Eye, Camera->GetForwardVector(), Dt); DemoCost[5] += (T2 - T1) * 1000.0; DemoCost[6] += (FPlatformTime::Seconds() - T2) * 1000.0;
	if (bPlaying && Sim->Winner >= 0 && Telling.Director.bOver) Phase = EStrandPhase::Over;
	if(bDemo && bField) Measure((T2-T1)*1000);
}
// What the scenes and the big moments need to know, and what changes while one is on.
void AStrandBattle::Tell(float Real, bool bField, bool bRider)
{
	if (bField)
	{
		const FDragon& Mine=*Dragons[Hero().Side];
		FPlayerView Me;
		Me.Pos=Fighter ? Fighter->Pos : Mine.Pos;
		Me.Yaw=Fighter ? Fighter->Yaw : Mine.Yaw;
		Me.Side=Hero().Side;
		Me.bRider=bRider;
		Me.bDown=Fighter && Fighter->IsDown();
		Me.Play=PlayView;
		Telling.Frame(Real,*Sim,*Dragons[0],*Dragons[1],Me);
		if (Telling.Director.bCut)
			if (auto* PC=UGameplayStatics::GetPlayerController(this,0); PC && PC->PlayerCameraManager) PC->PlayerCameraManager->SetGameCameraCutThisFrame();
	}
	const bool bScene=bField && Telling.Director.HasCamera();
	if (bScene==bInScene) return;
	bInScene=bScene;
	bSnap=true;
	if (bScene) { bKeptFirst=bFirstPerson; bFirstPerson=bOrbit=false; }
	else bFirstPerson=bKeptFirst;
}
static FString Capital(const char* Name) { FString S(ANSI_TO_TCHAR(Name)); if (!S.IsEmpty()) S[0] = FChar::ToUpper(S[0]); return S; }
void AStrandBattle::ReadEvents()
{
	const int32 Mine = Hero().Side;
	for (const FBattleEvent& E : Sim->Events)
	{
		const FVector Spot = ToUnreal(E.X, E.Y, E.Z); const float Far = FVector::Dist2D(Spot, Eye) / 100.f;
		Effects.Event(*Sim, E);
		if (Far<10.f) CloseCombat.Event(E);
		switch (E.Type)
		{
		case EEvent::PlayerArrow: MarkKind = E.bKilled; MarkLeft = 0.2f; break;
		case EEvent::PointTaken: Say(FString::Printf(TEXT("%s: %s"), ANSI_TO_TCHAR(Sim->Points[E.Index].Name), E.Side ? TEXT("held by the Greens") : TEXT("held by the Blacks"))); break;
		case EEvent::Rout: if (Far < 90.f) Say(E.Side == Mine ? TEXT("One of your companies is breaking") : TEXT("They are breaking")); break;
		case EEvent::Blow: case EEvent::ArrowStuck: case EEvent::Fall: case EEvent::Loose: case EEvent::ArrowHit: case EEvent::Kindled: break;      // for the effects and the sound
		case EEvent::GateShut: Say(FString::Printf(TEXT("%s is shut"), *Capital(Town::Portal[E.Index].Name))); break;
		case EEvent::GateFalls: if (E.Index < Town::CastleGate) Effects.TownBurns(FVec{Town::Portal[E.Index].X, E.Y, Town::Portal[E.Index].Z + 20.f}, 14); Say(FString::Printf(TEXT("%s has fallen"), *Capital(Town::Portal[E.Index].Name)), 4.f); Shake = FMath::Max(Shake, .35f * FMath::Clamp(1.f - Far / 120.f, 0.f, 1.f)); break;
		case EEvent::LineFalls:
			// Fire follows the attackers in: a few roofs by the gate, then the market, then the lanes below the castle.
			if (E.Index == AtWalls || E.Index == InMarket || E.Index == InCastle)
			{
				const Town::FPortal& G = Town::Portal[E.Index == InCastle ? Town::CastleGate : Town::MainGate];
				Effects.TownBurns(FVec{G.X, HeightAt(G.X, G.Z), E.Index == InMarket ? G.Z + 30.f : G.Z}, E.Index == AtWalls ? 5 : E.Index == InMarket ? 18 : 28);
			}
		{
			const TCHAR* const Orders[2][5] = {
				{TEXT(""), TEXT("The north field is ours. On to the gate road"), TEXT("The gate road is ours. Break down the gate"), TEXT("Into the town. Take the market square"), TEXT("The square is ours. Take the castle")},
				{TEXT(""), TEXT("The north field is lost. Fall back to the gate road"), TEXT("The gate road is lost. Man the walls"), TEXT("They are through. Hold the market square"), TEXT("The square is lost. Back to the castle")}};
			Say(Orders[Mine == Holder][FMath::Clamp(E.Index, 0, 4)], 4.f);
			break;
		}
		case EEvent::GateStruck: break;      // for the sound
		case EEvent::Charge: break;      // a horn belongs here once there is sound
		}
	}
	Sim->Events.clear();
}

// ---------------------------------------------------------------- drawing
// The flame on the arrow that the player is drawing. On a horse the body is posed elsewhere, so the place is worked out from his aim.
void AStrandBattle::LightArrow(float Dt)
{
	if (!Fighter || Fighter->IsDown() || Hero().Kind!=EHeroKind::Bow || Phase!=EStrandPhase::Playing) return;
	const float Vigour=Sim->Archery.Lit ? Sim->Archery.Flame : 0.f;
	if (Vigour<=0.f) return;
	const FFighter& F=*Fighter;
	if (Cavalry->Riding())
	{
		if (F.Draw<.22f) return;
		const FHorse& H=Cavalry->Player().Horse;
		Effects.Cardmaker().Torch(FVec{H.X,H.Y+2.45f,H.Z}+Heading(F.LookYaw,F.LookPitch)*.95f,Vigour,Dt);
	}
	else if (CloseCombat.Nocked) Effects.Cardmaker().Torch(CloseCombat.ArrowTip,Vigour,Dt);
}
// The player comes with the seed 2 and the hero's number, which is some soldier's number as well.
int32 AStrandBattle::HouseOf(int32 Who, float Seed) const
{
	if (Seed>1.5f) return HouseOfSide(Hero().Side);
	const int32 Job=Story ? Story->Cohort[Who] : -1;
	return Job>=0 ? HouseOfCohort(Job) : HouseOfCompany(Sim->Side[Who],Sim->Company[Who]);
}
void AStrandBattle::ShowSoldier(int32 Crowd, int32 Lod, const FVector& Spot, float Heading, float RowA, float RowB, float Blend, float Seed, float Hurt, int32 Who)
{
	auto& C=Crowds[Crowd];
	const int32 Suit=C.HasSuits ? InfantrySuit(StyleOf(Who)) : 0;
	// The sixth number holds which face and whose arms he has as well: twice the face, 64 for each house, plus how badly he was just hurt.
	const FVector3f Moved=CloseCombat.Back(*Sim,Who);
	if (Lod==FStrandCrowd::Vanishing) { if (Blend>.5f) RowA=RowB; Blend=0.f; }      // at twenty pixels one pose will do, and it is half the work
	const float D[9]={RowA,RowB,Blend,Heading,Seed,C.HasSuits ? 64.f*HouseOf(Who,Seed)+2.f*FaceOf(Who)+FMath::Clamp(Hurt,0.f,1.f) : Hurt,Moved.X,Moved.Y,Moved.Z};
	const bool bLone=C.HasLone && Sim->Bare(Who);
	if (Lod==FStrandCrowd::Between && FVector::DistSquared(Spot,Eye)<FMath::Square(LodRange[1]*100.f)) (bLone ? C.BetweenLoneShadow : C.BetweenShadow).Add(Spot,D);
	// Whoever finds his level full takes the next lighter one.
	constexpr int32 Next[FStrandCrowd::Levels]={1,2,3,FStrandCrowd::Levels,2,3};
	for (int32 L=Lod; L<FStrandCrowd::Levels; L=Next[L]) if ((bLone ? C.Lone : C.Pools)[L][FStrandCrowd::Suits(L)>1 ? Suit : 0].Add(Spot,D)) return;
}
// Beyond the last shadow-casting infantry LOD, project each standing
// soldier along the sun ray onto one shared ground mask. A bilinear splat
// at each height keeps the projected ranks moving smoothly between texels.
void AStrandBattle::UpdateRankShadow(float Dt)
{
	RankShadowTime -= Dt;
	if (RankShadowTime > 0.f && !bSnap) return;
	RankShadowTime = 1.f/15.f;
	constexpr float Scale = ShadowSize/ShadowSpan;
	constexpr int32 Steps = 7;
	const float PitchScale = Scale*1.72f/(Steps*FMath::Tan(FMath::DegreesToRadians(SunAltitude)));
	const float DX = FMath::Cos(FMath::DegreesToRadians(SunYaw))*PitchScale;
	const float DY = FMath::Sin(FMath::DegreesToRadians(SunYaw))*PitchScale;
	auto* Pixels = static_cast<uint8*>(FMemory::Malloc(ShadowSize*ShadowSize));
	FMemory::Memzero(Pixels,ShadowSize*ShadowSize);
	const FBattle& B = *Sim;
	for (int32 I=0; I<B.Count; ++I)
	{
		if (B.Out[I] || B.Dead[I]>0.f || B.Act[I]==EAct::Down || B.Y[I]<B.Tide) continue;
		float X = B.X[I]*Scale + (ShadowSize-1)*.5f;
		float Y = (B.Z[I]-ShadowZ)*Scale + (ShadowSize-1)*.5f;
		if (X<10 || Y<10 || X>=ShadowSize-10 || Y>=ShadowSize-10) continue;
		for (int32 J=0; J<Steps; ++J,X+=DX,Y+=DY)
		{
			const int32 U=int32(X), V=int32(Y);
			const float FX=X-U, FY=Y-V;
			uint8* P = Pixels+V*ShadowSize+U;
			const float Strength = J<2 ? 92.f : J==Steps-1 ? 82.f : 157.f;
			auto Deposit = [Strength](uint8& Target, float W)
			{
				Target = uint8(FMath::Min(255,int32(Target)+int32(Strength*W)));
			};
			Deposit(P[0],(1-FX)*(1-FY));
			Deposit(P[1],FX*(1-FY));
			Deposit(P[ShadowSize],(1-FX)*FY);
			Deposit(P[ShadowSize+1],FX*FY);
		}
	}
	static const FUpdateTextureRegion2D Region(0,0,0,0,ShadowSize,ShadowSize);
	RankShadow->UpdateTextureRegions(0,1,&Region,ShadowSize,1,Pixels,
		[](uint8* Data, const FUpdateTextureRegion2D*) { FMemory::Free(Data); });
}

// -StrandHide=soldiers,plants leaves them out of the picture, to see what each costs.
static bool bHeld=false;      // a test camera is on, so the player's own hands are left out
static bool Hides(const TCHAR* What)
{
	FString List; return FParse::Value(FCommandLine::Get(),TEXT("StrandHide="),List,false) && List.Contains(What);
}
// The clips of every kind of soldier, first with his shield and then without. A set without a clip uses the nearest it has.
void AStrandBattle::GatherClips()
{
	// A man without a shield has his own version of nearly every move. He falls like the others.
	struct FHands
	{
		const FStrandRig& Rig; bool bBoth;
		const FStrandClip& Clip(const TCHAR* Name) const
		{
			if (bBoth) if (const FStrandClip& Own=Rig.Clip(*(FString(Name)+TEXT("_2h"))); Own.Last>Own.First) return Own;
			return Rig.Clip(Name);
		}
		const FStrandClip& Clip(const TCHAR* Name,const FStrandClip& Otherwise) const { const FStrandClip& C=Clip(Name); return C.Last>C.First ? C : Otherwise; }
	};
	ClipSets.Reset();
	for (const FStrandCrowd& Crowd : Crowds) for (int32 Shieldless=0; Shieldless<2; ++Shieldless)
	{
		const FHands R{Crowd.Rig,Shieldless==1}; const FStrandClip &Idle = R.Clip(TEXT("Idle")), &Walk = R.Clip(TEXT("Walk")), &Hit = R.Clip(TEXT("Attack1"), R.Clip(TEXT("Attack"))), &Block = R.Clip(TEXT("Block"), Idle), &Parry = R.Clip(TEXT("Parry1"), Block), &Death = R.Clip(TEXT("DeathB"), R.Clip(TEXT("Death"))), &Reel = R.Clip(TEXT("StaggerB"), Block), &Down = R.Clip(TEXT("DownB"), Death), &Rise = R.Clip(TEXT("RiseB"), Down); FStrandClipSet& S = ClipSets.AddDefaulted_GetRef();
		S = {&Idle, &Walk, &R.Clip(TEXT("Run"), Walk), &Block, &R.Clip(TEXT("Ready"), Block), &R.Clip(TEXT("Back"), Walk), {&R.Clip(TEXT("StrafeL"), Walk), &R.Clip(TEXT("StrafeR"), Walk)}, {&Hit, &R.Clip(TEXT("Attack2"), Hit), &R.Clip(TEXT("Attack3"), Hit), &R.Clip(TEXT("Attack4"), Hit)}, {&Parry, &R.Clip(TEXT("Parry2"), Parry)}, &R.Clip(TEXT("Dodge"), Block),
			{&Reel, &R.Clip(TEXT("StaggerF"), Reel), &R.Clip(TEXT("StaggerL"), Reel), &R.Clip(TEXT("StaggerR"), Reel)}, {&Down, &R.Clip(TEXT("DownF"), Down)}, {&Rise, &R.Clip(TEXT("RiseF"), Rise)}, {&Death, &R.Clip(TEXT("DeathF"), Death), &R.Clip(TEXT("DeathL"), Death), &R.Clip(TEXT("DeathR"), Death)}, &Rise != &Down,
			&R.Clip(TEXT("Shoot"),R.Clip(TEXT("Attack"),Hit)), &R.Clip(TEXT("March"),Walk),
			{&R.Clip(TEXT("Bind1"),Hit),&R.Clip(TEXT("Bind2"),Hit),&R.Clip(TEXT("Bind3"),Hit)}, {}};
		for (int32 J=4; J<10; ++J)
		{
			S.Attack[J]=&R.Clip(*FString::Printf(TEXT("Attack%d"),J+1),*S.Attack[J-4]);
			S.Bind[J]=&R.Clip(*FString::Printf(TEXT("Bind%d"),J+1),*S.Bind[J-4]);
		}
		for (int32 J=2; J<4; ++J) S.Parry[J]=&R.Clip(*FString::Printf(TEXT("Parry%d"),J+1),Parry);
		for (int32 J=0; J<2; ++J) for (int32 K=0; K<4; ++K)
		{
			// The same four directions, but his knees go first, or the blow spins him round.
			const TCHAR* Ways[]={TEXT("B"),TEXT("F"),TEXT("L"),TEXT("R")};
			S.Dying[J][K]=&R.Clip(*FString::Printf(TEXT("Death%s%d"),Ways[K],J+2),*S.Death[K]);
		}
		const TCHAR* HeavyNames[]={TEXT("HeavyB"),TEXT("HeavyF"),TEXT("HeavyL"),TEXT("HeavyR")};
		for (int32 J=0; J<4; ++J) S.Heavy[J]=&R.Clip(HeavyNames[J],*S.Stagger[J]);
		S.Walk=&R.Clip(TEXT("Travel"),*S.Walk);
		S.Run=&R.Clip(TEXT("Charge"),*S.Run);
		S.Runs[0]=S.Run;
		for (int32 J=1; J<3; ++J) S.Runs[J]=&R.Clip(*FString::Printf(TEXT("Charge%d"),J+1),*S.Run);
		// With nobody near to fight he lowers his weapon, at rest and on the march.
		for (int32 J=0; J<3; ++J) S.Habit[J]=&R.Clip(*FString::Printf(TEXT("Rest%d"),J+1),Idle);
		S.Stroll=&R.Clip(TEXT("Stroll"),*S.Walk);
	}
}

void AStrandBattle::DrawArmies(float Dt)
{
	static const bool bNoSoldiers=bDemo && Hides(TEXT("soldiers")), bNoPlants=bDemo && Hides(TEXT("plants"));
	if ((bNoSoldiers || bNoPlants) && EntryFrames==0)
	{
		EntryFrames=1;
		TInlineComponentArray<UInstancedStaticMeshComponent*> All(this); int32 Hid=0;
		for (auto* C : All) if (C->ComponentHasTag(TEXT("Plant")) ? bNoPlants : bNoSoldiers) { C->SetVisibility(false); ++Hid; }
		UE_LOG(LogTemp,Display,TEXT("StrandHide: %d of %d instanced meshes"),Hid,All.Num());
	}
	if (bNoSoldiers) return;
	if(RankShadow) UpdateRankShadow(Dt);
	const FBattle& B = *Sim; using FClip = const FStrandClip*; using FSet = FStrandClipSet;
	if (ClipSets.Num()!=2*Crowds.Num()) GatherClips();
	auto SetOf=[&](int32 I)->const FSet& { const int32 Id=CrowdOf[I]; return ClipSets[2*Id+int32(Crowds[Id].HasLone && B.Bare(I))]; };
	const FVector Forward = Camera->GetForwardVector(); const float CosHalf = FMath::Cos(FMath::DegreesToRadians(FMath::Min(80.f, Camera->FieldOfView * 0.5f + 12.f)));
	// NPCs and the player share locomotion but have distinct attack banks.
	auto Legs = [&](const FSet& S, float StridePhase, float Amp, float Ready, float Seed, float& A, float& C, float& Mix, int32 Who=INDEX_NONE)
	{
		const float Stride = FMath::Frac(StridePhase / UE_TWO_PI), Tempo = .82f+.36f*FMath::Frac(Seed*13.7f), Breath = FMath::Frac(Clock * Tempo / S.Idle->Seconds + Seed * 7.f); A = Ready > 0.5f ? S.Ready->Row(FMath::Frac(Clock * Tempo / S.Ready->Seconds + Seed * 7.f)) : S.Idle->Row(Breath); C = A; Mix = 0.f;
		FClip Walk=S.Walk, Run=S.Run;
		if (Who!=INDEX_NONE)
		{
			if (Amp>.6f) Run=S.Runs[RunOf(Who)];
			float Through;
			const int32 Habit=HabitOf(Who,Clock,S.Habit[0]->Seconds,Through);
			const float Easy=S.Habit[Habit]->Row(Through);
			// Raise the weapon as the enemy comes near, instead of having it up from one frame to the next.
			if (Amp<=.02f && Ready<.98f)
			{
				C=S.Ready->Row(FMath::Frac(Clock*Tempo/S.Ready->Seconds+Seed*7.f));
				A=Easy; Mix=FMath::SmoothStep(.1f,.9f,Ready);
				return;
			}
			if (Ready<=.5f) { A=C=Easy; Walk=S.Stroll; }
		}
		if (Amp > 0.6f) { A = Walk->Row(Stride); C = Run->Row(Stride); Mix = FMath::GetRangePct(0.6f, 0.95f, FMath::Min(0.95f, Amp)); } else if (Amp > 0.02f) { C = Walk->Row(Stride); Mix = FMath::Min(1.f, Amp / 0.35f); }
	};
	// Match the direction of travel in the fighter's own frame, with a
	// continuous blend across diagonals while keeping both steps in phase.
	auto Footing=[&](const FSet& S,float PhaseAngle,float Amp,float Facing,float VX,float VZ,
		bool Guarded,float& A,float& C,float& Mix)
	{
		int32 Direction=0;
		if (Guarded && Amp>.025f && Amp<.48f && S.March!=S.Walk)
		{
			const float Sin=FMath::Sin(Facing), Cos=FMath::Cos(Facing);
			const float Along=VX*Sin+VZ*Cos, Across=VX*Cos-VZ*Sin;
			const float T=FMath::Frac(PhaseAngle/UE_TWO_PI);
			const float Side=FMath::Abs(Across)/(FMath::Abs(Across)+FMath::Abs(Along)+.0001f);
			const float ForwardStep=(Along<0.f ? S.Back : S.March)->Row(T);
			const float SideStep=S.Strafe[Across<0.f]->Row(T);
			// The two clips are already blended. Ignore the sign of a
			// vanishing component so it cannot repeatedly restart a transition.
			Direction=1;
			if (Amp<.29f)
			{
				C=Side>.5f ? SideStep : ForwardStep;
				Direction=Side>.5f ? 6+int32(Across<0.f) : 8+int32(Along<0.f);
				Mix=FMath::SmoothStep(0.f,.29f,Amp);
			}
			else
			{
				A=ForwardStep; C=SideStep; Mix=FMath::SmoothStep(.14f,.86f,Side);
			}
		}
		return FStrandStride{A,C,Mix,FMath::SmoothStep(.045f,.32f,Amp),Direction};
	};
	auto Way = [](float Fall) { const float F = FMath::UnwindRadians(Fall); return FMath::Abs(F) > 2.36f ? 0 : FMath::Abs(F) < 0.79f ? 1 : F > 0.f ? 2 : 3; };
	auto Pose = [&](const FSet& S, int32 I, float& A, float& C, float& Mix,FStrandStride& Base)
	{
		const float T = B.ActT[I]; const int32 W = Way(B.Fall[I]), Half = FMath::Abs(FMath::UnwindRadians(B.Fall[I])) < UE_HALF_PI ? 1 : 0; Legs(S, B.Phase[I], B.Amp[I], B.Ready[I], B.Seed[I], A, C, Mix, I);
		Base=Footing(S,B.Phase[I],B.Amp[I],B.Yaw[I],B.VX[I],B.VZ[I],B.Target[I]>=0 && B.Ready[I]>.5f,A,C,Mix);
		if (B.Ready[I]>.5f) Base.Direction+=16;
		auto Over=[&](float Row,float Weight)
		{
			Base.Action=B.Falling(I) ? 5 : B.Act[I]==EAct::Swing || B.Act[I]==EAct::Parry ? 1 :
				B.Act[I]==EAct::Loose ? 2 : 10+int32(B.Act[I]);
			if (Base.Action==1) Base.Variation=B.Act[I]==EAct::Parry ? 16+(B.Move[I]&3) : B.Move[I];
			if (Mix>.5f) A=C;
			C=Row; Mix=FMath::SmoothStep(0.f,1.f,Weight);
		};
		if (B.Falling(I)) { const int32 Manner=(I*7+I/5)%3; Over((Manner ? S.Dying[Manner-1] : S.Death)[W]->Row(B.Dead[I]), B.Dead[I] * 5.f); return; }
		switch (B.Act[I])
		{
		case EAct::Swing:
		{
			const int32 Action=FMath::Min<int32>(9,B.Move[I]), Foe=B.Target[I];
			const bool Checked=Action!=3 && (B.WasChecked(I) || (T<=.5f && Foe>=0 &&
				((Foe<B.Count && B.Act[Foe]==EAct::Parry && B.Target[Foe]==I)
				|| (Foe==B.Player && Fighter && Fighter->Guard>.5f && Fighter->Hero.Kind!=EHeroKind::Bow))));
			Over((Checked ? S.Bind[Action] : S.Attack[Action])->Row(T), FMath::Min(T,1.f-T)*7.f);
			break;
		}
		case EAct::Loose: Over(S.Shoot->Row(T),FMath::Min(T,1.f-T)*10.f); break;
		case EAct::Parry: Over(S.Parry[B.Move[I] & 3]->Row(T), FMath::Min(T, 1.f - T) * 8.f); break;
		case EAct::Dodge: Over(S.Dodge->Row(T), FMath::Min(T, 1.f - T) * 8.f); break;
		case EAct::Stagger: Over((B.Move[I] ? S.Heavy[W] : S.Stagger[W])->Row(T), FMath::Min(T * 14.f, (1.f - T) * 5.f)); break;
		case EAct::Down: Over(S.Down[Half]->Row(T * 2.6f), T * 12.f); break;
		case EAct::Rise: Over(S.Rise[Half]->Row(S.bRises ? T : 1.f - T), (1.f - T) * 6.f); break;
		default: break;
		}
	};
	// each soldier's look is theirs for the whole battle, whether drawn as crowd or in full
	if (CrowdOf.Num() != B.Count) { CrowdOf.Init(255, B.Count); LookOf.Init(-1, B.Count); for (int32 I = 0; I < B.Count; ++I) { const int32 K = B.Side[I] * 3 + B.Arm[I], N = KindLooks[K].Num(), Q = N ? FMath::Min(N - 1, int32(B.Seed[I] * N)) : 0; if (KindCrowds[K].Num()) CrowdOf[I] = uint8(KindCrowds[K][FMath::Min(Q, KindCrowds[K].Num() - 1)]); if (N) LookOf[I] = int8(KindLooks[K][Q]); } }
    auto DutyOf=[&](int32 I)->int32
    {
        if(!Story) return INDEX_NONE;
        // Two lead Wolves in the front ranks. The watch captain starts beside the wall engine.
        if((I==4 || I==124) && Story->Cohort[I]<2 && Story->Cohort[I]>=0 && DutyLooks[0].Count) return 0;
        if(I==B.Initial[0]+39 && Story->Cohort[I]==7 && DutyLooks[1].Count) return 1;
        return INDEX_NONE;
    };
	const UStrandCast& Settings = *GetDefault<UStrandCast>(); const bool bFull = Troupe.HasAny();
	if (bFull)
	{
		Near.Reset(); const float Edge = Settings.CloseRange * 100.f;
		for (int32 I = 0; I < B.Count; ++I)
		{
			if (B.Out[I] || DutyOf(I)!=INDEX_NONE || LookOf[I] < 0 || B.Posed(I) || (Story && Cavalry->Horsemen() && Story->Cohort[I]==3 && !B.Dead[I])) continue; const FVector To = ToUnreal(B.X[I], B.Y[I]+(Story && Story->Cohort[I]==3 && !B.Dead[I]?1.18f:0.f), B.Z[I]) - Eye; const float Far = float(To.Size()); if (Far > Edge * 1.15f || (Far > Edge && (!Troupe.BodyOf.IsValidIndex(I) || Troupe.BodyOf[I] == INDEX_NONE))) continue;
			const bool bBehind = Far > 300.f && FVector::DotProduct(To, Forward) < Far * CosHalf; Near.Add({I, LookOf[I], Far * (bBehind ? 2.5f : 1.f) * (B.Dead[I] >= 1.f ? 1.6f : 1.f)});      // those in view and still fighting come first
		}
		Troupe.Embody(Near, B.Count);
		for (const FStrandNear& N : Near)
		{
			const int32 I = N.Who, Body = Troupe.BodyOf[I]; if (Body == INDEX_NONE) continue; FStrandMoment M; M.Spot = ToUnreal(B.X[I], B.Y[I]+(Story && Story->Cohort[I]==3 && !B.Dead[I]?1.18f:0.f), B.Z[I]); M.Heading = Turns(B.Yaw[I]); M.Dead = B.Dead[I]; M.Ready = B.Ready[I]; M.Fall = B.Fall[I]; M.Swing = B.Act[I]==EAct::Swing ? (B.Move[I]>=4 ? B.Move[I]-4 : B.Move[I]) : 0; M.bLow = M.Swing==3;
			const float T = FMath::Max(0.001f, B.ActT[I]); switch (B.Act[I]) { case EAct::Swing: case EAct::Loose: M.Attack = T; break; case EAct::Parry: M.Parry = T; break; case EAct::Dodge: M.Dodge = 1.f - T; break; case EAct::Stagger: M.Stagger = T; break; case EAct::Down: M.Down = T; break; case EAct::Rise: M.Rise = T; break; default: break; }
			if (const int32 Foe = B.Target[I]; Foe >= 0) M.Look = FMath::Atan2(B.X[Foe] - B.X[I], B.Z[Foe] - B.Z[I]) - B.Yaw[I];
			 M.Health = B.Health[I]; M.Seed = B.Seed[I]; M.bBow = B.Arm[I] == Bow; Troupe.Play(Body, M, Dt, Clock);
		}
	}
	// Allocate the high-detail assemblies by distance, independent of army
	// ordering. Reserve a small margin for weapons crossing the frustum.
	struct FFront { int32 I; float Distance; };
	TArray<FFront,TInlineAllocator<160>> Front;
	auto BothHands=[&](int32 I){ return B.Posed(I) || B.Holding(I); };
	// Look is what decides his face, armour and shield: his number, or the hero's.
	auto Assemble=[&](FStrandCrowd& Crowd,int32 I,const FVector& Spot,float Row,float HeadingAngle,float Seed,float Hurt,bool Stowed,bool Lone=false)
	{
		const uint32 Style=StyleOf(I);
		const int32 V=Seed>1.5f ? int32(Style%3u) : InfantrySuit(Style);
		const float D[]={Row,Row,-float(HouseOf(I,Seed)),HeadingAngle,Seed,Hurt,1.f};      // one pose needs no blend, so a house below zero stands in its place
		const bool bOwnLook = Seed>1.5f && I>=0 && I<8 && HeroLooks[I].Ready;
		const int32 Duty=Seed>1.5f?INDEX_NONE:DutyOf(I);
		if (Duty==INDEX_NONE && (!bOwnLook || !HeroLooks[I].Outfit.Count)) Crowd.Coat.Add(Spot,D);
		Stowed=Stowed && Crowd.HasStow;
		if (Crowd.HasBoards && !Lone)
		{
			(Stowed ? Crowd.Slung : Crowd.Boards)[(Style>>16)&3u].Add(Spot,D);
			if (Stowed) Crowd.Rack.Add(Spot,D);
		}
		(Stowed || Lone ? Crowd.Hands : Crowd.Kit).Add(Spot,D);
		if (Stowed) Crowd.Stow.Add(Spot,D);
		else if (Lone) Crowd.Held.Add(Spot,D);
		if (bOwnLook)      // the player
		{
			auto& Own=HeroLooks[I];
			Own.Head.Add(Spot,D);
			if (Own.Outfit.Count) Own.Outfit.Add(Spot,D);
			else
			{
				Own.Armour.Add(Spot,D);
				if (Own.HasDress) Own.Dress.Add(Spot,D);
				Own.CoatShade.Add(Spot,D);
			}
			if (!Stowed)
			{
				Own.KitShade.Add(Spot,D);
				if (Own.BoardShade.Mesh) Own.BoardShade.Add(Spot,D);
			}
			return;
		}
        if(Duty!=INDEX_NONE)
        {
            Heads[Duty==0?13:10].Add(Spot,D);
            DutyLooks[Duty].Add(Spot,D);
            return;
        }
		(Lone ? Crowd.LoneShadow : Crowd.Shadow).Add(Spot,D);
		Heads[FaceOf(I)].Add(Spot,D);
		Crowd.Armour[V].Add(Spot,D);
	};
	// The same man made of the lighter parts, in the pose of the crowd.
	// A resting company is not a row of copies. Away from the fighting at arm's length each man turns a
	// little his own way, stands a hand's breadth out of line and rests his weight in one of several stances.
	// It grows with distance, so nobody shifts at the moment his lighter model takes over.
	auto Loosen=[&](const FSet& S,int32 I,FVector& Spot,float& Heading,float& A,float& C,float& Mix)
	{
		if (B.Dead[I]>0.f || B.Act[I]!=EAct::Ready || B.Ready[I]>.5f) return;
		const float Still=1.f-FMath::Clamp(B.Amp[I]/.08f,0.f,1.f);
		const float Weight=Still*FMath::SmoothStep(9.f,18.f,float((Spot-Eye).Size())*.01f);
		if (Weight<=0.f) return;
		const uint32 Own=StyleOf(I+7919);
		auto Part=[Own](int32 Shift){return float((Own>>Shift)&255u)/127.5f-1.f;};
		Heading+=Weight*.27f*Part(0);
		Spot+=Weight*FVector(17.f*Part(8),17.f*Part(16),0.f);
		// Men with habits of their own at rest already differ from each other, and keep their weapons down.
		if (B.Amp[I]>.02f || S.Habit[0]!=S.Idle) return;
		const FStrandClip* Stances[]={S.March,S.Ready,S.Walk,S.Back};
		C=Stances[(Own>>24)&3u]->Row(.5f+.5f*Part(4));
		Mix=Weight*(.10f+.13f*(1.f+Part(12)));
	};
	// Fade runs from 0 to 1 as he comes closer.
	auto Half=[&](int32 I,FVector Spot,float Fade)
	{
		const int32 Id=CrowdOf[I];
		auto& Crowd=Crowds[Id];
		float A,C,Mix;
		FStrandStride Base;
		Pose(SetOf(I),I,A,C,Mix,Base);
		float Heading=B.Yaw[I];
		Loosen(SetOf(I),I,Spot,Heading,A,C,Mix);
		if (B.Posed(I)) Heading=0.f;      // both ladders stand square to the wall, and a man in the claws has his turn in his pose
		const float Hurt=B.Act[I]==EAct::Stagger ? .18f*FMath::Max(0.f,1.f-4.f*B.ActT[I]) : 0.f;
		const float Row=float(CloseCombat.MiddleSoldier(B,I,Crowd.Rig,A,C,Mix,Heading,Dt,Clock));
		const float D[]={Row,Row,-float(HouseOf(I,B.Stamp[I])),Heading,B.Stamp[I],Hurt,Fade};
		const uint32 Style=StyleOf(I);
		const bool Solid=Fade>=1.f;
		auto& Parts=Crowd.Middle[Solid ? 0 : 1];
		Parts.Coat.Add(Spot,D);
		const bool Stowed=Crowd.HasStow && BothHands(I);
		const bool Lone=Crowd.HasLone && B.Bare(I);
		if (Crowd.HasBoards && !Lone)
		{
			(Stowed ? Parts.Slung : Parts.Boards)[(Style>>16)&3u].Add(Spot,D);
			if (Stowed) Parts.Rack.Add(Spot,D);
		}
		(Stowed || Lone ? Parts.Hands : Parts.Kit).Add(Spot,D);
		if (Stowed) Parts.Stow.Add(Spot,D);
		else if (Lone) Parts.Held.Add(Spot,D);
		Parts.Armour[InfantrySuit(Style)].Add(Spot,D);
		MiddleHeads[FaceOf(I)].Add(Spot,D);
		if (Solid && !B.Posed(I))      // the shadow only knows the clips
		{
			const float Clip[]={A,C,Mix,Heading,B.Stamp[I],0.f};
			(Lone ? Crowd.MiddleLoneShadow : Crowd.MiddleShadow).Add(Spot,Clip);
		}
	};
	auto Draw=[&](int32 I,int32 Lod,FVector Spot,bool Detailed)
	{
		const int32 Id=CrowdOf[I];
		auto& Crowd=Crowds[Id];
		float A,C,Mix;
		FStrandStride Base;
		Pose(SetOf(I),I,A,C,Mix,Base);
		float Heading=B.Yaw[I];
		Loosen(SetOf(I),I,Spot,Heading,A,C,Mix);
		if (B.Posed(I)) Heading=0.f;      // both ladders stand square to the wall, and a man in the claws has his turn in his pose
		const float Stamp=B.Stamp[I];
		const float Hurt=B.Act[I]==EAct::Stagger ? .18f*FMath::Max(0.f,1.f-4.f*B.ActT[I]) : 0.f;
		if (Detailed)
		{
			const float Row=float(CloseCombat.Soldier(B,I,Crowd.Rig,A,C,Mix,Base,Dt,Clock));
			Assemble(Crowd,I,Spot,Row,Heading,Stamp,Hurt,BothHands(I),Crowd.HasLone && B.Bare(I));
		}
		else ShowSoldier(Id,Lod,Spot,Heading,A,C,Mix,Stamp,Hurt,I);
	};
	auto Where=[&](int32 I)
	{
		FVec P=FStrandCloseCombat::Stands(B,I);
		if (Story && Story->Cohort[I]==3 && !B.Dead[I]) P.Y+=1.18f;      // in the saddle
		return At(P);
	};
	// Looking through a drawn bow brings faces nearer without moving the eye.
	const float Zoom=FMath::Clamp(FMath::Tan(FMath::DegreesToRadians(35.f))/FMath::Tan(FMath::DegreesToRadians(Camera->FieldOfView*.5f)),1.f,3.f);
	const bool bLighter=CrowdDetail.GetValueOnGameThread()!=0;
	auto Level=[&](int32 I,float Far)
	{
		if (!bLighter || !Crowds[CrowdOf[I]].HasBetween) return Far<LodRange[0] ? 0 : Far<LodRange[1] ? 1 : Far<LodRange[2] ? 2 : 3;
		return Far<LodRange[0] ? 0 : Far<FMath::Min(LodRange[1],BetweenFrom*Zoom) ? 1 : Far<BetweenTo*Zoom ? int32(FStrandCrowd::Between)
			: Far<LodRange[2] ? 2 : Far<VanishFrom*Zoom ? 3 : int32(FStrandCrowd::Vanishing);
	};
	const float Farthest=FaceDistance.GetValueOnGameThread()*Zoom;
	TArray<FFront,TInlineAllocator<512>> Middle;
	for (int32 I = 0; I < B.Count; ++I)
	{
		if ((Story && Cavalry->Horsemen() && Story->Cohort[I]==3 && !B.Dead[I]) || B.Out[I] || CrowdOf[I] == 255 || (bFull && Troupe.BodyOf[I] != INDEX_NONE)) continue; const FVector Spot = Where(I), To = Spot - Eye; const float Far = float(To.Size()) / 100.f;
		// Keep weapon reach beyond the view edge. At this sun angle
		// an off-camera infantry shadow can still extend about 7 m.
		const float Axial=float(FVector::DotProduct(To,Forward))*.01f;
		const bool Visible=Axial+2.8f>=Far*CosHalf;
		if (!Visible && Far>11.f) continue;
		if (!Visible && Far>3.5f) { Draw(I,1,Spot,false); continue; }
		// The crowd's own mesh has no pose for a ladder or for a dragon's claws, so such a man always wears one of the finer models.
		if (B.Posed(I) && Crowds[CrowdOf[I]].HasMiddle)
		{
			if (Far<30.f && Axial>-.95f && Crowds[CrowdOf[I]].Detailed) Front.Add({I,Far*.14f});
			else Middle.Add({I,0.f});
			continue;
		}
		// Whoever is already shown in full keeps his place unless another is clearly closer.
		const bool Kept=CloseCombat.Reactions.Contains(I);
		if (Far<CloseRange*(Kept ? 1.08f : 1.f) && Crowds[CrowdOf[I]].Detailed && Axial>-.95f)
		{
			const bool Center=Axial>Far*CosHalf;
			Front.Add({I,Far*(Center ? 1.f : 1.5f)*(B.Dead[I]>=1.f ? 1.35f : 1.f)*(Kept ? .88f : 1.f)});
		}
		else if (Far<Farthest && Crowds[CrowdOf[I]].HasMiddle) Middle.Add({I,Far});
		else Draw(I,Level(I,Far),Spot,false);
	}
	Front.Sort([](const FFront& L,const FFront& R){return L.Distance<R.Distance;});
	for (int32 J=0; J<Front.Num(); ++J)
	{
		const int32 I=Front[J].I;
		// A packed file can put over five million skinned triangles
		// inside eight metres. Preserve every close contact and prioritize
		// faces and hands in the sightline over a fighter six ranks back.
		const bool Detailed=J<FStrandCloseCombat::Capacity && (J<20 || Front[J].Distance<4.5f);
		if (!Detailed && Crowds[CrowdOf[I]].HasMiddle && Farthest>0.f)
			Middle.Add({I,0.f});
		else Draw(I,0,Where(I),Detailed);
	}
	// In a packed field the middle distance would run out of soldiers before
	// it reaches its full depth. Draw the edge in smoothly instead of letting
	// the last few come and go.
	Middle.Sort([](const FFront& L,const FFront& R){return L.Distance<R.Distance;});
	const float Reach=Middle.Num()>FStrandCloseCombat::MiddleCapacity ? Middle[FStrandCloseCombat::MiddleCapacity-1].Distance : Farthest;
	if (Reach<MiddleEdge-FadeBand) MiddleEdge=Reach;
	else MiddleEdge=FMath::Min(Farthest,MiddleEdge+(Reach-MiddleEdge)*(1.f-FMath::Exp(-(Reach<MiddleEdge ? 9.f : 1.6f)*Dt)));
	for (int32 J=0; J<Middle.Num(); ++J)
	{
		const int32 I=Middle[J].I;
		const float Far=Middle[J].Distance;
		const FVector Spot=Where(I);
		const float Fade=J<FStrandCloseCombat::MiddleCapacity ? Far<CloseRange ? 1.f : FMath::Clamp((MiddleEdge-Far)/FadeBand,0.f,1.f) : 0.f;
		if (Fade>0.f) Half(I,Spot,Fade);
		// The crowd's version stays underneath until he is fully there.
		// Beyond the capacity the crowd is too dense for its most detailed mesh.
		if (Fade<1.f) Draw(I,FMath::Max(Level(I,Far),int32(J>=FStrandCloseCombat::MiddleCapacity)),Spot,false);
	}
	FStrandBody* Star = nullptr; const int32 Kind = Hero().Side * 3 + int32(Hero().Kind);
	if (!bFirstPerson && Fighter && !Cavalry->HidesPlayer() && !(Story && Story->Mounted && Cavalry->Horsemen() && !bFirstPerson) && !B.Climbing(B.Player) && Phase != EStrandPhase::Menu) { Star = Troupe.Star(StarPlayer, HeroRoles[HeroIndex]); if (!Star) Star = Troupe.Star(StarPlayer, SoldierNames[Kind]); }
	if (Star)
	{
		const FFighter& F = *Fighter; FStrandMoment M; M.Spot = At(F.Pos+FVec{0,Story && Story->Mounted?1.18f:0.f,0}); M.Heading = Turns(F.Yaw); M.Attack = F.Attack; M.Swing = F.Combo; M.Dead = F.Dead; M.Ready = 1.f; M.Fall = F.HitFrom + UE_PI - F.Yaw; M.Look = F.LookYaw - F.Yaw; M.Draw = F.Draw; M.Guard = F.Guard; M.Dodge = F.Dodging(); M.Health = F.Health / Hero().Health; M.Seed = 0.42f; M.bBow = F.Hero.Kind == EHeroKind::Bow; Troupe.Play(*Star, M, Dt, Clock);
	}
	else Troupe.HideStar(StarPlayer);
	if (!Star && Fighter && !Cavalry->HidesPlayer() && !(Story && Story->Mounted && Cavalry->Horsemen() && !bFirstPerson) && !(Story && Story->Engine) && Phase != EStrandPhase::Menu && KindCrowds[Kind].Num())
	{
		const FFighter& F = *Fighter; const int32 Crowd = KindCrowds[Kind][0]; FSet S = ClipSets[2*Crowd];
		// First-person equipment uses only the original animation rows.
		if (bFirstPerson && !Crowds[Crowd].Grip.Bank.Poses.IsEmpty())
		{
			S.Walk=&Crowds[Crowd].Rig.Clip(TEXT("Walk"),*S.Walk);
			S.Run=&Crowds[Crowd].Rig.Clip(TEXT("Run"),*S.Run);
			S.Shoot=&Crowds[Crowd].Rig.Clip(TEXT("Attack"),*S.Shoot);
			for (auto& Attack : S.Attack) Attack=S.Shoot;
			if (S.Dodge->Last>=Crowds[Crowd].Grip.Bank.Rows) S.Dodge=S.Block;
		}
		float A, C, Mix; Legs(S, F.Phase, F.Amp, bFirstPerson ? 0.f : 1.f, 0.42f, A, C, Mix);
		const FVec Velocity=F.Velocity();
		FStrandStride Base=Footing(S,F.Phase,F.Amp,F.Yaw,Velocity.X,Velocity.Z,
			!bFirstPerson && (F.Guard>.05f || F.Attack>0.f || F.Draw>0.f),A,C,Mix);
		if (!bFirstPerson || F.IsDown()) Crowds[Crowd].Grip.Reset();
		if (F.Dead > 0.f) { Base.Action=5; C = S.Death[Way(F.HitFrom + UE_PI - F.Yaw)]->Row(F.Dead); Mix = FMath::Min(1.f, F.Dead * 5.f); }
		else if (F.Dodging() > 0.f && S.Dodge != S.Block)
		{
			Base.Action=3;
			const float T = 1.f - F.Dodging();
			C = S.Dodge->Row(T);
			Mix = FMath::Min(1.f, FMath::Min(T, 1.f-T)*7.f);
		}
		else if (F.Attack > 0.f)
		{
			Base.Action=1; Base.Variation=F.Combo;
			C=S.Attack[F.Combo%3]->Row(F.Attack);
			Mix=FMath::SmoothStep(0.f,.145f,FMath::Min(F.Attack,1.f-F.Attack));
		}
		else if (F.Hero.Kind == EHeroKind::Bow)
		{
			// Keep the hand, bow limbs, string and nock on the same animation sample.
			if (BowRecovery > 0.f)
			{
				Base.Action=2;
				const float Release = 1.f - BowRecovery;
				const float Frame = .62f + Release*.38f;
				C = S.Shoot->Row(Frame);
				Mix = 1.f - FMath::SmoothStep(.86f,1.f,Release);
				if (Frame < .666f)
				{
					Base.Action=4;
					A = S.Shoot->Row(LastDraw*.62f);
					C = S.Shoot->Row(.666f);
					Mix = FMath::SmoothStep(.62f,.666f,Frame);
				}
			}
			else if (F.Draw > 0.f)
			{
				Base.Action=2;
				C = S.Shoot->Row(F.Draw*.62f);
				Mix = FMath::SmoothStep(0.f,.12f,F.Draw);
			}
		}
		else if (F.Guard > 0.05f) { Base.Action=1; Base.Variation=16; C = (bFirstPerson ? S.Block : S.Parry[0])->Row(.45f); Mix = F.Guard; }
		if (B.Climbing(B.Player) && Crowds[Crowd].HasStow)
		{
			const float Row=float(CloseCombat.ThirdPerson(B,F,Crowds[Crowd].Rig,A,C,Mix,Base,Dt,Clock));
			const FVector Spot=At(B.Stands(B.Player));
			if (!bFirstPerson) Assemble(Crowds[Crowd],HeroIndex,Spot,Row,0.f,2.f,F.Hurt,true);
			else
			{
				// Through his own eyes: everything below the neck.
				const float D[]={Row,Row,0.f,0.f,2.f,F.Hurt,1.f};
				Crowds[Crowd].Grip.Reset();
				Crowds[Crowd].Coat.Add(Spot,D);
				Crowds[Crowd].Hands.Add(Spot,D);
				if (HeroLooks[HeroIndex].Ready && !FStrandHeroLook::Helmeted(HeroIndex)) HeroLooks[HeroIndex].Armour.Add(Spot,D);      // there is no helmet to look out of
				else Crowds[Crowd].Bare[StyleOf(HeroIndex)%3u].Add(Spot,D);
				Crowds[Crowd].Shadow.Add(Spot,D);
			}
		}
		else if (bFirstPerson)
		{
			// Rotate around the eyes, keeping the grip in frame as the player looks up or down.
			const FQuat View = FRotationMatrix::MakeFromYZ(Camera->GetForwardVector(), Camera->GetUpVector()).ToQuat();
			const float Carry=F.Hero.Kind==EHeroKind::Blade ? 7.f*(1.f-F.Guard) : 0.f;
			const FVector Origin = Eye - View.RotateVector(FVector(0,-22,161+Carry));
			float PoseData[6] = {A, C, Mix, 0.f, 2.f, F.Hurt};
			if (!F.IsDown())
			{
				// Brace the shield during guard, load the striking
				// hand on impact, and let the bow fingers uncurl at release.
				const float Effort=.08f+.12f*F.Amp+.14f*F.Hurt;
				const float Swing=FMath::SmoothStep(0.f,.30f,F.Attack)*(1.f-FMath::SmoothStep(.60f,1.f,F.Attack));
				float Left=Effort+.64f*F.Guard+BlockLoad+.22f*Swing;
				float Right=Effort+.77f*Swing+.3f*F.Guard+StrikeLoad;
				if (F.Hero.Kind==EHeroKind::Bow)
				{
					Left=Effort+.58f*F.Draw+.34f*BowRecovery;
					Right=Effort+.92f*FMath::SmoothStep(0.f,.76f,F.Draw);
				}
				else if (F.Hero.Kind==EHeroKind::Spear)
					Left+=.44f*Swing+.60f*StrikeLoad;
				auto& Grip=Crowds[Crowd].Grip;
				if (!Grip.Bank.Poses.IsEmpty())
					CloseCombat.Player(B,F,Grip,PoseData,Dt,Left,Right,Origin,Camera->GetForwardVector());
				if (!bHeld) Crowds[Crowd].Arms.Add(Origin, PoseData, View);
				if (!bHeld) Crowds[Crowd].Weapon.Add(Origin, PoseData, View);
			}
		}
		else if (Crowds[Crowd].Detailed)
		{
			const float Row=float(CloseCombat.ThirdPerson(B,F,Crowds[Crowd].Rig,A,C,Mix,Base,Dt,Clock));
			Assemble(Crowds[Crowd],HeroIndex,At(F.Pos+FVec{0,Story && Story->Mounted?1.18f:0.f,0}),Row,F.Yaw,2.f,F.Hurt,BothHands(B.Player));
		}
		else ShowSoldier(Crowd, 0, At(F.Pos+FVec{0,Story && Story->Mounted?1.18f:0.f,0}), F.Yaw, A, C, Mix, 2.f, F.Hurt, HeroIndex);
	}
	CloseCombat.Finish(B,Dt,Clock,Effects);
	for (int32 I=0; I<FaceCount && HasHeads; ++I)
	{
		Heads[I].Flush();
		MiddleHeads[I].Flush();
	}
	for (auto& Look : HeroLooks) Look.Outfit.Flush();
	for (auto& Clothes : DutyLooks) Clothes.Flush();
	for (auto& Look : HeroLooks) for (FStrandPool* P : {&Look.Head,&Look.Armour,&Look.Dress,&Look.CoatShade,&Look.KitShade,&Look.BoardShade}) P->Flush();
	for (FStrandCrowd& Crowd : Crowds)
	{
		for (auto& Suits : Crowd.Pools) for (FStrandPool& P : Suits) P.Flush();
		Crowd.BetweenShadow.Flush();
		if (Crowd.Detailed)
		{
			Crowd.Coat.Flush();
			if (Crowd.HasBoards) for (auto& Board : Crowd.Boards) Board.Flush();
			Crowd.Kit.Flush();
			Crowd.Shadow.Flush();
			for (auto& P : Crowd.Armour) P.Flush();
		}
		if (Crowd.HasStow)
		{
			auto Slung=[&](auto& Set){ Set.Hands.Flush(); Set.Stow.Flush(); if (Crowd.HasBoards) for (auto& P : Set.Slung) P.Flush(); };
			Slung(Crowd);
			if (Crowd.HasMiddle) for (auto& Set : Crowd.Middle) Slung(Set);
			for (auto& P : Crowd.Bare) P.Flush();
			if (Crowd.HasBoards)
			{
				Crowd.Rack.Flush();
				if (Crowd.HasMiddle) for (auto& Set : Crowd.Middle) Set.Rack.Flush();
			}
		}
		if (Crowd.HasMiddle)
		{
			for (auto& Set : Crowd.Middle)
			{
				Set.Coat.Flush();
				Set.Kit.Flush();
				for (auto& P : Set.Armour) P.Flush();
				if (Crowd.HasBoards) for (auto& P : Set.Boards) P.Flush();
			}
			Crowd.MiddleShadow.Flush();
		}
		if (Crowd.HasLone)
		{
			for (auto& Suits : Crowd.Lone) for (FStrandPool& P : Suits) P.Flush();
			Crowd.BetweenLoneShadow.Flush();
			if (Crowd.Detailed) { Crowd.Held.Flush(); Crowd.LoneShadow.Flush(); }
			if (Crowd.HasMiddle)
			{
				for (auto& Set : Crowd.Middle) Set.Held.Flush();
				Crowd.MiddleLoneShadow.Flush();
			}
		}
		Crowd.Arms.Flush();
		Crowd.Weapon.Flush();
	}
	int32 Id = 0;
	for (const FCompany& U : B.Companies)
	{
		++Id;
		// Two broad, soft plumes per moving company, independent of the
		// close-up footfalls. Suppress dust on the tidal flats and near the eye.
		if (DustPool.Mesh && U.State != EState::Gone && U.Alive > 0)
		{
			const float Activity = U.State == EState::Form ? FMath::Clamp(U.Speed*.32f,0.f,1.f) : .86f;
			const float Weight = Activity * FMath::Sqrt(U.Alive/150.f);
			for (int32 J=0; J<2 && Weight>.01f; ++J)
			{
				const float PlumePhase = Id*2.43f + J*4.89f;
				const float X = U.X + (J ? 6.f : -5.f) + 2.f*FMath::Cos(PlumePhase);
				const float Z = U.Z + 5.f*FMath::Sin(PlumePhase);
				const float Y = HeightAt(X,Z);
				const float Dry = FMath::SmoothStep(B.Tide+.22f,B.Tide+2.8f,Y);
				const FVector Spot = ToUnreal(X,Y+1.1f+.57f*J,Z);
				const FVector ToEye = Eye-Spot;
				if (Dry<=0.f || ToEye.SizeSquared()<800.*800.) continue;
				const auto Face = FRotationMatrix::MakeFromZX(ToEye,Camera->GetRightVector()).ToQuat();
				const float Seed = .5f+.5f*FMath::Sin(PlumePhase*21.f);
				const float Plume[3] = {Seed,.38f*Dry*Weight,1.f-Seed};
				const float Height = 4.5f + 2.f*Seed + 9.f*FMath::Abs(float(ToEye.GetSafeNormal().Z));
				DustPool.Add(Spot,Plume,Face,FVector(25.f+Seed*9.f,Height,1));
			}
		}
		if (U.State >= EState::Rout || U.bTold) continue;
		const float D[6] = {float(U.Side), Id * .37f, float(HouseOfCompany(U.Side, Id-1)), 0, 0, 0};
		// The banner goes with the man who carries it, and with the next one when he falls. No two poles are the same height or quite upright.
		float X = U.X, Z = U.Z, Foot = HeightAt(X, Z);
		for (int32 M = U.First, End = FMath::Min(U.First + 12, U.First + U.Men); M < End; ++M) if (B.Dead[M] == 0.f && !B.Out[M]) { X = B.X[M]; Z = B.Z[M]; Foot = B.Y[M]; break; }
		const float Tall = 1.f + .24f*FMath::Sin(Id*2.39f);
		const FRotator Turn(5.f*FMath::Sin(Id*3.1f),25.f+12.f*FMath::Sin(Id*1.73f),6.f*FMath::Sin(Id*4.7f+.4f*B.Time));
		FlagPool.Add(ToUnreal(X,Foot,Z),D,Turn.Quaternion(),FVector(.85f+.15f*Tall,.85f+.15f*Tall,Tall));
	}
	FlagPool.Flush();
	DustPool.Flush();
}
void AStrandBattle::AdvanceFlight(float Dt)
{
	for (int S=0; S<2; ++S)
	{
		const auto& D = *Dragons[S];
		const auto& Fly = DragonRigs[S].Clip(TEXT("Fly"));
		const float Dive = FMath::SmoothStep(.19f, .71f, -D.Pitch);
		const float OldRate=Tempo[S].Position;
		const float Rate=Tempo[S].Follow(.66f+.50f*D.FlapAmount,9.f,Dt);
		DragonClip[S]=FMath::Frac(DragonClip[S]+.5f*(OldRate+Rate)*Dt*(S ? .89f : 1.05f)/Fly.Seconds);
		// FX and the existing wingbeat sample trigger on the downward stroke.
		Dragons[S]->Flap=UE_TWO_PI*FMath::Frac(DragonClip[S]+.55f);
		// A signed weight passes through the level glide when entering a stoop.
		const float Effort = FMath::SmoothStep(.34f, .72f, D.FlapAmount);
		const float Want = Effort * (1.f-Dive) - Dive;
		const float Load=Stroke[S].Follow(Want,8.8f,Dt);
		// Zero the slope where the second clip changes from dive to flap.
		DragonBlend[S]=Load*FMath::SmoothStep(0.f,.24f,FMath::Abs(Load));
		Jaw[S]=FMath::Clamp(MouthOpen[S].Follow(D.bBreathing ? 1.f : 0.f,D.bBreathing ? 32.f : 13.f,Dt),0.f,1.f);
	}
}

void AStrandBattle::DrawDragons(float Dt)
{
	for (int32 S = 0; S < 2; ++S)
	{
		if(Story && !Story->Sky[S].Flying) {
            for(auto& Pool:DragonPools[S]) Pool.Flush();
            Tack[S].Flush(); Reins[S].Flush(); Troupe.HideStar(StarDragon+S); Troupe.HideStar(StarRider+S); HideRider(S);
            continue;
        }
        const FDragon& D = *Dragons[S]; const FStrandRig& R = DragonRigs[S]; const FStrandRig& Now = bBeasts ? Live[S].Rig : R; FStrandBody* Body = Troupe.Star(StarDragon + S, DragonFiles[S]); if (!R.Bones && !Body) continue;
		const FStrandClip& Fly = R.Clip(TEXT("Fly"));
		const FStrandClip& Glide = R.Clip(TEXT("Glide"));
		const FStrandClip& FlightClip = DragonBlend[S] < 0.f ? R.Clip(TEXT("Dive")) : Fly;
		// A living body is already posed: its rig has the one row, so every index but the side's is 0.
		const float Posed[6] = {0, 0, 0, 0, 0, float(S)}, Clipped[6] = {Glide.Row(DragonClip[S]), FlightClip.Row(DragonClip[S]), FMath::Abs(DragonBlend[S]),
			Jaw[S], R.Clip(TEXT("Breathe")).First - Glide.First, float(S)};
		const float* V = bBeasts ? Posed : Clipped;
		// heading, then climb about the wing axis, then bank about the spine; the material is told to add no yaw of its own
		const FQuat Turn = MountRotation(D);
		if (Body)
		{
			Troupe.PlayDragon(*Body, FTransform(Turn, At(D.Pos)), DragonClip[S], FMath::Clamp((D.FlapAmount - 0.35f) * 2.6f, 0.f, 1.f), FMath::Clamp((-D.Pitch - 0.25f) * 5.f, 0.f, 1.f), Jaw[S], Clock);
			if (bFirstPerson && !InspectingMount() && Phase != EStrandPhase::Menu && !Fighter && Hero().Side == S) Troupe.HideStar(StarRider + S);
			else if (FStrandBody* Rider = Troupe.Star(StarRider + S, HeroRoles[S * 4 + 3])) { if (FStrandBody* Mount = Troupe.Star(StarDragon + S, DragonFiles[S])) Troupe.PlayRider(*Rider, *Mount, Clock); } continue;      // asked for again: adding the rider may have moved the dragon's record
		}
		const FVector Spot = At(D.Pos) - Turn.RotateVector(FVector(0, 0, DragonHip * 100.f));
		if (Tack[S].Mesh)
		{
			if (!R.Saddle.IsEmpty() && FVector::DistSquared(At(D.Pos), Eye) < FMath::Square(6800.0))
			{
				const FTransform Seat = SeatOf(S);
				const FVector Origin = Spot + Turn.RotateVector(Seat.GetTranslation());
				const FQuat Basis = Turn * Seat.GetRotation();
				const FTransform Neck = bBeasts ? Live[S].Collar : Seat;      // the harness lies on the neck and goes where it goes
				Tack[S].Add(Spot + Turn.RotateVector(Neck.GetTranslation()),V,Turn * Neck.GetRotation());
				const bool Mounted = bFirstPerson && !InspectingMount() && !Fighter && Phase != EStrandPhase::Menu && Hero().Side == S;
				auto& Skin = HarnessSkin[S];
				const float StrokeLoad = FMath::Cos(UE_TWO_PI*DragonClip[S])*D.FlapAmount;
				const float K = S ? 1.39f/1.18f : 1.f;
				for (int I=0; I<2; ++I)
				{
					const FVec Ring=FRein::Ring(I*2-1,K);
					const FVector Made=ToUnreal(Ring.X,Ring.Y,Ring.Z), Moved=(Seat.InverseTransformPosition(Neck.TransformPosition(Made))-Made)*.01;
					Skin.Lines[I].Slip={float(Moved.X),float(Moved.Z),float(Moved.Y)};
				}
				for (auto& Line : Skin.Lines) Line.Back = {.02f, 1.6f*K-1.36f, -2.8f*K-.07f};      // the hands stay in front of RiderEye
				Skin.Step(Dt,D,Basis,StrokeLoad,Mounted,Now,Seat,V);
				const float Row[6] = {};
				Reins[S].Add(Origin,Row,Basis);
				if (Mounted) for (int I=0; I<2; ++I)
				{
					const auto& Line = Skin.Lines[I];
					const FVec& P = Line.Pos[0];
					const float Grip[6] = {16.f*Skin.Squeeze[I],0,0,0,0,0};
					const FQuat Inward(FVector::ForwardVector,(I==0 ? .24 : -.24) * (1. + .45*Line.Pressure));
					Hands[I].Add(Origin + Basis.RotateVector(ToUnreal(P.X,P.Y,P.Z)),Grip,Basis*Inward);
				}
			}
			else HarnessSkin[S].Reset();
			Reins[S].Flush();
			Tack[S].Flush();
		}
		const bool bEyes = bFirstPerson && !InspectingMount() && !Fighter && Phase != EStrandPhase::Menu && Hero().Side == S;
		const bool bOwn = ShowRider(S, Spot, Turn, bEyes);
		for (int32 Q = 0; Q < 3; ++Q)
		{
			FStrandPool& Pool = DragonPools[S][Q];
			const bool HideKnight = Q == 2 && (bEyes || bOwn);
			if (!HideKnight) Pool.Add(Spot, V, Turn);
			Pool.Flush();
		}
	}
	for (auto& Hand : Hands) Hand.Flush();
	// The low sun throws a dragon's shadow three or four times its height away. What tells how high it flies is the sky it hides
	// from the ground straight below: wide and faint from far up, dark and close as it comes down.
	static const FName Under[2]={TEXT("Under0"),TEXT("Under1")};
	for (int32 S=0; S<2 && Sand; ++S)
	{
		const FDragon& D=*Dragons[S];
		const float Span=D.Side ? 17.f : 14.f, High=FMath::Max(0.f,D.Pos.Y-HeightAt(D.Pos.X,D.Pos.Z));
		Sand->SetVectorParameterValue(Under[S],FLinearColor(D.Pos.X,D.Pos.Z,Span*.62f+High*.42f,.78f/(1.f+FMath::Square(High/26.f))));
	}
}
// -StrandWatch=rest, march, volley, burnt, horse or riders finds one of them every five seconds and photographs it.
void AStrandBattle::WatchView(FVec& Want, FVec& Look, float& Fov, const FString& What)
{
	constexpr float Hold=5.f;
	static int32 Set=-1, Taken=-1, Last=-1; static FVec At{0,0,0}, To{0,0,0}; static bool bFound=false;
	static float BurntAt=-1.f; static int32 Kills=0; static FVec Burnt{0,0,0};
	const FBattle& B=*Sim;
	for (const auto& D : Dragons) if (What==TEXT("burnt") && D->bScorching && D->FireKills>=Kills+4 && (BurntAt<0.f || DemoClock-BurntAt>9.f)) { Kills=D->FireKills; BurntAt=DemoClock; Burnt=D->Hit; }
	auto Frame=[&](const FVec& Eye_, const FVec& Mark) { At=Eye_; At.Y=FMath::Max(At.Y,HeightAt(At.X,At.Z)+1.f); To=Mark; bFound=true; };
	auto Done=[&](int32 Who, float Side, float Extra) { UE_LOG(LogTemp,Display,TEXT("StrandWatch: %s %d, side %.0f, %.1f, at %.0f %.0f"),*What,Who,Side,Extra,To.X,To.Z); };
	if (DemoClock<10.f) return;
	const int32 Now=int32((DemoClock-10.f)/Hold);
	if (What==TEXT("burnt"))
	{
		if (BurntAt<0.f) return;
		Frame(Burnt+FVec{13.f,5.f,-13.f},Burnt+FVec{0,.8f,0});
		const int32 Shot=int32(BurntAt*10.f)*4+FMath::Min(3,int32((DemoClock-BurntAt)/1.5f));
		if (Shot!=Taken && DemoClock-BurntAt>.4f) { Taken=Shot; Done(Kills,0,DemoClock-BurntAt); FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Watch_burnt_%05.1f_after%.1f.png"),BurntAt,DemoClock-BurntAt),false,false); }
	}
	else if (Now!=Set)
	{
		Set=Now; bFound=false;
		if (What==TEXT("horse") || What==TEXT("riders"))
		{
			const FCavalry* Horse=Cavalry->Horsemen(); if (!Horse || Horse->Riders.empty()) return;
			if (What==TEXT("horse"))
			{
				const int32 N=int32(Horse->Riders.size()); int32 Who=-1;
				for (int32 I=1; I<=N && Who<0; ++I) { const FRider& R=Horse->Riders[(Last+I*17)%N]; if (R.Fights() && !R.bAway) Who=(Last+I*17)%N; }
				if (Who<0) return; Last=Who;
				const FHorse& H=Horse->Riders[Who].Horse; const FVec Mid{H.X,H.Y+1.5f,H.Z};
				Frame(Mid+Heading(H.Yaw+.75f,0)*(4.6f+H.Speed*.9f)+FVec{0,.3f,0},Mid); Done(Who,Horse->Riders[Who].Side,H.Speed);
			}
			else
			{
				const int32 Mine=Set%3; FVec Mid{0,0,0}; int32 N=0;
				for (const FRider& R : Horse->Riders) if (R.Fights() && (Mine==2 || R.Side==Mine)) { Mid=Mid+FVec{R.Horse.X,R.Horse.Y,R.Horse.Z}; ++N; }
				if (!N) return; Mid=Mid*(1.f/N); const float Off=Mine==2 ? 150.f : 48.f;
				Frame(Mid+FVec{-Off*.8f,Off*.35f,-Off*.6f},Mid); Done(N,Mine,Off);
			}
		}
		else
		{
			const int32 N=int32(B.Companies.size()); int32 Who=-1;
			for (int32 I=1; I<=N && Who<0; ++I)
			{
				const int32 K=(Last+I*13+N)%N; const FCompany& U=B.Companies[K]; const float V=FMath::Sqrt(U.VX*U.VX+U.VZ*U.VZ);
				if (U.State!=EState::Form || U.Alive<70 || U.bPost || U.Zone || FMath::Abs(U.X)<30.f) continue;
				if (What==TEXT("rest") ? V<.15f && U.NearFoe>70.f && U.Side==Set%2 : What==TEXT("march") ? V>.8f && U.Arm==Spear : U.Arm==Bow && U.NearFoe<140.f) Who=K;
			}
			if (Who<0) return; Last=Who;
			const FCompany& U=B.Companies[Who]; const FVec Mid{U.X,HeightAt(U.X,U.Z)+1.3f,U.Z}, Ahead=Heading(U.Yaw,0), Across=Heading(U.Yaw+UE_HALF_PI,0);
			if (What==TEXT("volley")) Frame(Mid+Ahead*-26.f+Across*16.f+FVec{0,5.f,0},Mid+Ahead*30.f+FVec{0,7.f,0});
			else { const FVec Eye_=Mid+Ahead*(U.Front+(What==TEXT("march") ? 9.f : 4.f))+Across*(U.HalfWide*.55f); Frame(FVec{Eye_.X,HeightAt(Eye_.X,Eye_.Z)+1.75f,Eye_.Z},Mid+Ahead*(U.Front*.6f)); }
			Done(Who,U.Side,U.VX*U.VX+U.VZ*U.VZ);
		}
	}
	if (!bFound) return;
	Want=At; Look=(To-At).Unit(); Fov=62.f; bSnap=bHeld=true;
	if (What==TEXT("burnt")) return;
	const float In=FMath::Fmod(DemoClock-10.f,Hold); const int32 Shot=Set*2+(In>3.4f ? 1 : 0);
	if (In>2.2f && Shot!=Taken) { Taken=Shot; FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Watch_%s_%02d_%d.png"),*What,Set,Shot&1),false,false); }
}
// Unattended runs can hold the camera in one place, or photograph soldiers.
// -StrandView=x,height above ground,z,yaw,pitch (metres and degrees)
// -StrandFaces photographs two soldiers of each army from 3, 8, 25 and 100 metres.
void AStrandBattle::TestView(FVec& Want, FVec& Look, float& Fov)
{
	static const TArray<float> Place=[]
	{
		TArray<float> Out; FString Text; TArray<FString> Parts;
		if (FParse::Value(FCommandLine::Get(),TEXT("StrandView="),Text,false)) Text.ParseIntoArray(Parts,TEXT(","));
		for (const FString& Part : Parts) Out.Add(FCString::Atof(*Part));
		return Out;
	}();
	static const bool bFaces=FParse::Param(FCommandLine::Get(),TEXT("StrandFaces"));
	if (Place.Num()==5)
	{
		Want={Place[0],HeightAt(Place[0],Place[2])+Place[1],Place[2]};
		Look=Heading(FMath::DegreesToRadians(Place[3]),FMath::DegreesToRadians(Place[4]));
		Fov=62.f; bSnap=bHeld=true;
		return;
	}
	static const FString Watch=[]{ FString T; FParse::Value(FCommandLine::Get(),TEXT("StrandWatch="),T); return T; }();
	if (!Watch.IsEmpty()) { WatchView(Want,Look,Fov,Watch); return; }
	if (!bFaces || DemoClock<10.f) return;
	constexpr float Metres[]={3.f,8.f,25.f,100.f}, Hold=2.5f;
	static int32 Who=-1, Group=-1, Taken=-1; static float Way=0.f;
	const FBattle& B=*Sim;
	const int32 Shot=int32((DemoClock-10.f)/Hold), Set=Shot/4;
	if (Set>3) return;
	if (Set!=Group || Who<0 || B.Dead[Who]>0.f || B.Out[Who])
	{
		// Someone on his feet with nobody in the way of the longest view.
		Who=-1; Group=Set;
		for (int32 Try=0; Try<B.Count && Who<0; ++Try)
		{
			const int32 I=int32((int64(Try)*7919+Set*5003)%B.Count);
			if (B.Out[I] || B.Dead[I]>0.f || B.Act[I]==EAct::Down || B.Act[I]==EAct::Rise || B.Side[I]!=Set%2 || B.Arm[I]!=Set/2 || FMath::Abs(B.X[I])<35.f) continue;      // clear of the bridge
			const float S=FMath::Sin(B.Yaw[I]), C=FMath::Cos(B.Yaw[I]);
			bool Open=true;
			B.Near(B.X[I]+S*13.f,B.Z[I]+C*13.f,14.f,[&](int K,float)
			{
				if (K==I || !Open) return;
				const float U=B.X[K]-B.X[I], V=B.Z[K]-B.Z[I], Along=U*S+V*C;
				if (Along>.2f && FMath::Abs(U*C-V*S)<.5f+.03f*Along) Open=false;
			});
			if (Open) { Who=I; Way=B.Yaw[I]; }
		}
		if (Who<0) return;
	}
	const float D=Metres[Shot%4];
	const FVec Face{B.X[Who],B.Y[Who]+1.6f,B.Z[Who]};
	Want=Face+FVec{FMath::Sin(Way),0.f,FMath::Cos(Way)}*D; Want.Y=FMath::Max(Face.Y,HeightAt(Want.X,Want.Z)+1.6f)+(D>50.f ? 6.f : 0.f);
	Look=(Face-Want).Unit(); Fov=62.f; bSnap=bHeld=true;
	if (Shot!=Taken && FMath::Fmod(DemoClock-10.f,Hold)>1.8f)
	{
		Taken=Shot;
		UE_LOG(LogTemp,Display,TEXT("StrandFaces: soldier %d side %d arm %d at %.0f m"),Who,int32(B.Side[Who]),int32(B.Arm[Who]),D);
		FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Face_%d_%02dm.png"),Set,int32(D)),false,false);
	}
}
// The ground fog thins away as the eye climbs out of the top of the cloud.
void AStrandBattle::ClearFog()
{
	const float Above=CloudAbove(float(Eye.Z)*.01f);
	if (!GroundFog || FMath::Abs(Above-FogClear)<(Above<=0.f || Above>=1.f ? 1e-4f : .01f)) return;
	FogClear=Above;
	GroundFog->SetFogDensity(FogDeep*(1.f-Above));
	GroundFog->SetSecondFogDensity(FogLow*(1.f-Above));
}
// Blur rises in a sprint, a blow taken and a fast flight, and is held back
// while the view turns. See Core/StrandBlur.h.
static TAutoConsoleVariable<float> CVarBlur(TEXT("Strand.Blur"),1.f,TEXT("Motion blur, on top of the player's own setting. 0 none, 1 as made, 2 twice as strong."));
void AStrandBattle::BlurFrame(float Dt)
{
	FBlurSense S;
	S.Yaw=Yaw;
	S.Pitch=Pitch;
	FVec Spot;
	if (Phase==EStrandPhase::Menu || bInScene || bSnap || bAwaitControl || InspectingMount()) Blur.Reset();
	else
	{
		if (Fighter)
		{
			Spot=Fighter->Pos;
			S.Walk=Hero().Speed*.95f;
			S.Run=Hero().Speed*1.4f;
			S.Hurt=FMath::Max(Fighter->Hurt,Fighter->Shake);
			S.bStriking=Fighter->Attack>0.f;
		}
		else
		{
			const FDragon& D=*Dragons[Hero().Side];
			Spot=D.Pos;
			S.bFlying=true;
			S.Walk=20.f;
			S.Run=64.f;
			S.Hurt=FMath::Max(Shake,DragonHurt);
		}
		S.X=Spot.X; S.Y=Spot.Y; S.Z=Spot.Z;
		Blur.Step(S,Dt);
	}
	FPostProcessSettings& Post=Camera->PostProcessSettings;
	Post.bOverride_MotionBlurAmount=Post.bOverride_MotionBlurMax=true;
	Post.MotionBlurMax=Fighter ? 1.45f : 1.75f;      // no smear longer than this share of the picture's width, in percent
	Post.MotionBlurAmount=FMath::Clamp(Blur.Amount*(Fighter ? .68f : .48f)*FStrandSettings::Get().BlurScale()*CVarBlur.GetValueOnGameThread(),0.f,1.f);
}
void AStrandBattle::MoveCamera(float Dt)
{
	const bool bAtEyes = bFirstPerson && !InspectingMount() && Phase != EStrandPhase::Menu;
	FPostProcessSettings& Post = Camera->PostProcessSettings;
	BlurFrame(Dt);
	Post.bOverride_DepthOfFieldFocalDistance = bAtEyes;
	Post.DepthOfFieldFocalDistance = 0.f;
	FVec Want, Look; float Fov = 62.f, Follow = 22.f; const auto& Show=Telling.Director; const float Jolt = (Fighter ? FMath::Max(Fighter->Shake,Show.Jolt) * 0.32f : FMath::Max(Shake,.5f*Show.Jolt) * 1.4f);
	if (Phase == EStrandPhase::Menu) { const float A = Clock * 0.035f; Want = {-145.f + FMath::Sin(A)*35.f, 99.f, 491.f + FMath::Cos(A)*22.f}; Look = (FVec{22.f, 14.f, 735.f} - Want).Unit(); Fov = 56.f; Follow = 60.f; }
	else if (InspectingMount())
	{
		const FDragon& D = *Dragons[Hero().Side];
		const float Wide = FMath::SmoothStep(7.f, 34.f, OrbitDistance);
		const float Forward = FMath::Lerp(D.Side ? 9.52f : 8.2f, 0.f, Wide);
		const FVec Target = D.Pos + Heading(D.Yaw,D.Pitch)*Forward + FVec{0,.55f,0};
		const float RearArc = FMath::SmoothStep(1.55f, 2.8f, FMath::Abs(OrbitAzimuth));
		const float SafeOrbit = FMath::Max(OrbitElevation, FMath::Lerp(-1.18f, .57f, RearArc*(1.f-Wide)));
		Want = Target + Heading(D.Yaw + OrbitAzimuth, SafeOrbit)*OrbitDistance;
		Want.Y = FMath::Max3(Want.Y, HeightAt(Want.X,Want.Z)+.55f, Sim->Tide+.55f);
		Look = (Target-Want).Unit();
		Fov = 45.f + 16.f*Wide;
		bSnap = true;
	}
	else if (Fighter && Cavalry->View(*this, Dt, Want, Look, Fov, Follow)) {}      // in the saddle
	else if (bFirstPerson)
	{
		Look = Heading(Yaw, Pitch);
		if (Fighter)
		{
			const float Aim=Hero().Kind==EHeroKind::Bow ? BowZoom : 0.f;
			const float Height = FMath::Lerp(1.65f, .55f, FMath::Clamp(Fighter->Dead * 2.f, 0.f, 1.f));
			const float Stride = Fighter->Phase;
			const float Sway = Fighter->Amp * (1.f-.85f*Aim);
			const float Dip = .13f * FMath::Sin(UE_PI * Fighter->Dodging());
			const float Bob=Height-Dip-.018f*Sway*FMath::Cos(2.f*Stride);
			const float Side=.014f*Sway*FMath::Sin(Stride);
			if (bSnap) { CameraBob.Reset(Bob); CameraSide.Reset(Side); }
			Want=Fighter->Pos+FVec{0,CameraBob.Follow(Bob,36.f,Dt),0}
				+Heading(Yaw+UE_HALF_PI,0.f)*CameraSide.Follow(Side,25.f,Dt);
			Fov = FMath::Lerp(90.f,46.f,BowZoom);
			// Hold C to inspect an exchange at game speed. Only the lens
			// changes, so the hands and contact surfaces stay together.
			auto* Viewer=UGameplayStatics::GetPlayerController(this,0);
			if (Viewer && (Viewer->IsInputKeyDown(EKeys::C) || Viewer->IsInputKeyDown(EKeys::Gamepad_LeftShoulder)) && !Fighter->IsDown()) Fov=34.f;
		}
		else
		{
			const FDragon& D = *Dragons[Hero().Side];
			Want = RiderEye(D.Side);
			Fov = 94.f + D.Speed * .1f;
		}
	}
	else if (Fighter)
	{
		const float Aim=Hero().Kind==EHeroKind::Bow ? BowZoom : 0.f;
		const float Back=FMath::Lerp(4.7f,2.2f,Aim), Beside=.62f+.12f*Aim, H=1.79f+.06f*Aim;
		Look = Heading(Yaw, Pitch); Want = Fighter->Pos + Look * -Back + FVec{-FMath::Cos(Yaw) * Beside, H, FMath::Sin(Yaw) * Beside}; float X = Want.X, Z = Want.Z; if (Ground::Clear(X, Z, 0.3f)) { Want.X = X; Want.Z = Z; } Fov=66.f-24.f*Aim;
	}
	else
	{
		const FDragon& D=*Dragons[Hero().Side];
		Look=Heading(Yaw,Pitch);
		// Keep the bank and both tips in frame. Project the boom along
		// the view's up axis so a steep dive cannot bury the camera.
		const FVec Up=Heading(Yaw,Pitch+UE_HALF_PI);
		const float Walk=GroundView=FMath::Lerp(GroundView,D.bGrounded ? 1.f : 0.f,1.f-FMath::Exp(-1.8f*Dt));
		const float Boom=((D.Side ? 45.f : 39.f)+D.Speed*.105f)*(1.f-.34f*Walk);
		// Swing outside the raised wing so it doesn't mask the reticle in a bank.
		const FVec Right{-FMath::Cos(Yaw),0.f,FMath::Sin(Yaw)};
		const float Offset=-.19f*FMath::Sin(D.Roll)*FMath::SmoothStep(.12f,.95f,FMath::Abs(D.Roll));
		Want=D.Pos-Look*Boom+Up*(Boom*(.225f-.025f*Walk))+Right*(Boom*Offset);
		Fov=61.f+D.Speed*.14f;
		Follow=12.f;
	}
	if (FRungs On; bAtEyes && !bDemo && Fighter && Sim->OnRungs(Sim->Player,On))
	{
		// His eyes are nearer the rungs than those of a man who stands. Come and go gently at both ends.
		const FVec Seen=Sim->Stands(Sim->Player)+FClimb::Eye(On.Rung,1.05f,On.Long)-FClimb::Origin(On.Rung,On.Long);
		Want=FClimb::Mix(Want,{On.X,Seen.Y,Seen.Z},FClimb::Ease(0,.04f,On.Rung)*(1-FClimb::Ease(.95f,1,On.Rung)));
	}
	if(Story) SiegeView(Want,Look,Fov); else if (bDemo && Phase==EStrandPhase::Playing) TestView(Want,Look,Fov);
	// Fixed siege survey for comparing the same viewpoints across environment builds.
	static const bool bSurvey = FParse::Param(FCommandLine::Get(), TEXT("SiegeScenery"));
	if (bSurvey && Story)
	{
		struct FSurveyView { FVec From, Target; float LensAngle; const TCHAR* Name; };
		static constexpr FSurveyView Views[] = {
			{{-277,60,364},{-60,22,700},60,TEXT("Valley")},
			{{-20,75,755},{-20,11,835},58,TEXT("Market")},
			{{-14,14.5f,774},{-20,13,830},66,TEXT("Stalls")},
			{{40,30,330},{110,16,235},62,TEXT("Camp")},
			{{-165,21,470},{-215,13,640},62,TEXT("RamRoad")},
			{{-292,13,814},{-259,13,839},64,TEXT("SideGate")},
			{{18,19,566},{0,22,634},50,TEXT("Gate")},
			{{-48,40,622},{-30,12,740},58,TEXT("Quarter")},
			{{-2,12.7f,663},{-7,14,728},70,TEXT("HighStreet")},
			{{-50,14,798},{-62,15,779},66,TEXT("Sept")},
			{{118,46,742},{172,38,777},60,TEXT("Castle")},
			{{141,48,766},{155,38,790},58,TEXT("CastleCorner")},
			{{61,29,619},{79,24,633},58,TEXT("WallTower")},
			{{-545,26,785},{-600,5,832},62,TEXT("Ford")},
			{{-8,15,946},{-20,13,971},66,TEXT("Stable")},
			{{0,34,596},{0,14,430},72,TEXT("Muster")},
			{{0,150,600},{0,95,-900},62,TEXT("Rim")}
		};
        constexpr int32 Own=int32(UE_ARRAY_COUNT(Views));
        static int32 Frame=0;
        constexpr int32 Hold=48;
        const int32 Index=Frame/Hold;
        const TCHAR* Title=nullptr;
        FVec Target{};
        static const bool Kit=FParse::Param(FCommandLine::Get(),TEXT("KitReview"));
        if(Kit)
        {
            // Follow the first real shot after the uniform pass. Wait for
            // engine fire rather than manufacturing a projectile for the photo.
            if(Index>=14)
            {
                static int32 FiredAt=-1;
                Want={53.6f,22.4f,637.1f}; Target={50,20.15f,635}; Fov=62;
                if(Story->BoltLife>0.f)
                {
                    const auto V=Story->BoltV.Unit();
                    Target=Story->Bolt+V*.21f;
                    Want=Target+FVec{V.Z*4.4f,1.24f,-V.X*4.4f};
                    Fov=59;
                    if(FiredAt<0) FiredAt=Frame;
                    if(Frame==FiredAt+8)
                    {
                        UE_LOG(LogTemp,Display,TEXT("KIT_PROJECTILE phase=%d life=%.3f"),Story->Stage,Story->BoltLife);
                        Title=TEXT("P14");
                    }
                }
                if((FiredAt>=0 && Frame>FiredAt+12) || Index>=21)
                { FPlatformMisc::RequestExit(false); return; }
            }
            else if(!KitReview::Shot(*Story,Flock,Index,Frame%Hold==0,Want,Target,Fov,Title))
            { FPlatformMisc::RequestExit(false); return; }
        }
        else if(Index<Own)
        {
            Want=Views[Index].From; Target=Views[Index].Target; Fov=Views[Index].LensAngle; Title=Views[Index].Name;
        }
        else if(Index==Own || Index==Own+1)
        {
            const int32 Who=Index==Own ? 4 : Sim->Initial[0]+39;
            Target={Sim->X[Who],Sim->Y[Who]+1.16f,Sim->Z[Who]};
            Want=Index==Own ? Target+Heading(Sim->Yaw[Who]+.33f,0)*3.3f+FVec{0,.28f,0}
                : Target+FVec{1.52f,.48f,-1.82f};
            Fov=Index==Own ? 50 : 64; Title=Index==Own ? TEXT("Wolf") : TEXT("Captain");
        }
        else if(const auto* P=StrandField::Lookout(Index-Own-2))
        {
            const float X=Place::X(P->X),Z=Place::Z(P->Z);
            Want={X,P->Y==0 ? HeightAt(X,Z)+1.72f : P->Y+Place::Lift,Z};
            Target={Place::X(P->TX),P->TY+Place::Lift,Place::Z(P->TZ)};
            Fov=P->Fov; Title=P->Title;
        }
        else { FPlatformMisc::RequestExit(false); return; }
        Look=(Target-Want).Unit(); bSnap=bHeld=true;
        if(Title && ((Kit && Index>=14) || Frame%Hold==Hold-4))
            FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Scenery_%s.png"),Title),false,false);
        ++Frame;
    }
	if(Story && Fighter && FParse::Param(FCommandLine::Get(),TEXT("CastPhotos")))
    {
        const int32 Photo=CastFrame%96;
        const bool Rear=Photo>=48;
        const FVec Centre=Fighter->Pos+FVec{0,1.05f,0};
        Want=Centre+Heading(Fighter->Yaw+(Rear?3.78f:-.36f),0)*4.15f+FVec{0,.27f,0};
        Look=(Centre-Want).Unit();
        Fov=56;
        bSnap=bHeld=true;
        if(Photo%48==46)
            FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Scenery_H%02d%s"),1+CastFrame/96,Rear?TEXT("Back"):TEXT("Front")),false,false);
        ++CastFrame;
    }
	Want.Y = FMath::Max3(Want.Y, HeightAt(Want.X, Want.Z) + 0.35f, Sim->Tide + 0.35f);
	PlayView={Want,Look,Fov+10.f};
	// A fixed survey is independent of the player and can be hundreds of
    // metres away. Only a gameplay camera should collide along the player boom.
    if(bSurvey && Story)
    {
        Eye=At(Want);
        Camera->SetWorldLocationAndRotation(Eye,FVector(Look.X,Look.Z,Look.Y).Rotation());
        Camera->SetFieldOfView(Fov);
        bSnap=false;
        ClearFog();
        return;
    }
	if (bInScene)
	{
		Telling.Look(Camera,Eye);
		bSnap=false;
		LastJolt=0.f;
		ClearFog();
		Post.bOverride_SceneColorTint=true;
		Post.SceneColorTint=FLinearColor::White;
		return;
	}
	Fov+=Show.Widen;
	const FVector Goal=At(Want), Dir(Look.X,Look.Z,Look.Y);
	if (bSnap || bAwaitControl)
	{
		CameraKick.Reset(0.f);
		LastJolt=Jolt;
		Lens.Reset(Fov+10.f);
	}
	// Follow translation without letting the camera lag several metres in a dive.
    const FVector Advect = !Fighter && !bAtEyes && !InspectingMount() && Phase==EStrandPhase::Playing
        ? At(Dragons[Hero().Side]->Vel)*Dt : FVector::ZeroVector;
    Eye=(bSnap || bAtEyes) ? Goal : FMath::Lerp(Eye+Advect,Goal,1.f-FMath::Exp(-Follow*Dt));
    if (!bAtEyes && Phase==EStrandPhase::Playing && !bDemo && !(Story && Story->Engine))
    {
        const FVec Pivot=Fighter ? Fighter->Pos+FVec{0,Story && Story->Mounted ? 2.8f : 1.64f,0} : Dragons[Hero().Side]->Pos;
        const FVec To{float(Eye.X*.01),float(Eye.Z*.01),float(Eye.Y*.01)};
        float T;
        if (Dragonfire::Obstructed(*Sim,Pivot,To,T))
            Eye=At(Pivot+(To-Pivot)*FMath::Max(.02f,T-.22f/FMath::Max(.25f,(To-Pivot).Length())));
    }
	bSnap=false;
	// One bounded displacement per impact. The same origin drives the
	// hands and the lens, with no random per-frame displacement.
	CameraKick.Speed+=FMath::Max(0.f,Jolt-LastJolt)*810.f;
	LastJolt=Jolt;
	const float Kick=FMath::Clamp(CameraKick.Follow(0.f,21.f,Dt),0.f,3.5f);
	const FVector Recoil=(FVector::UpVector-Dir*.6)*Kick;
	if (bAtEyes) Eye+=Recoil;
	Camera->SetWorldLocationAndRotation(bAtEyes ? Eye : Eye+Recoil,Dir.Rotation());
	Camera->SetFieldOfView(Lens.Follow(Fov+10.f,17.f,Dt));
	ClearFog();
	const float Red = Fighter ? FMath::Max(Fighter->Hurt, 0.35f - Fighter->Health / Hero().Health) : DragonHurt; Camera->PostProcessSettings.bOverride_SceneColorTint = true; Camera->PostProcessSettings.SceneColorTint = FMath::Lerp(FLinearColor::White, FLinearColor(1.f, 0.45f, 0.4f), Phase == EStrandPhase::Menu ? 0.f : FMath::Clamp(Red, 0.f, 0.8f));
}

#include "Core/StrandClimb.h"
#include "StrandAssault.inl"
