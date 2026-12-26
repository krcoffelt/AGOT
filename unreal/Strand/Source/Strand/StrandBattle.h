// The one actor that runs the battle: steps the simulation, draws both armies, the dragons, the tide and the field, and moves the camera.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandBlur.h"
#include "Core/StrandHeroes.h"
#include "Core/StrandResponse.h"
#include "Core/StrandDialogue.h"
#include "Core/StrandFaces.h"
#include "GameFramework/Actor.h"
#include "StrandAssets.h"
#include "StrandReinSkin.h"
#include "StrandCloseCombat.h"
#include "StrandClouds.h"
#include "StrandEffects.h"
#include "StrandField.h"
#include "StrandSound.h"
#include "StrandStory.h"
#include "StrandTroupe.h"
#include "StrandMounts.h"
#include "Core/StrandSiege.h"
#include "StrandFlock.h"
#include "StrandWardrobe.h"
#include "StrandBattle.generated.h"

class UCameraComponent;
class UExponentialHeightFogComponent;
class APlayerController;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UStaticMeshComponent;

UENUM()
enum class EStrandPhase : uint8 { Menu, Playing, Paused, Over };

// a pool of instances drawn with one mesh. Spare instances are parked at zero size, so nothing is added or removed mid-battle.
struct FStrandPool
{
	UInstancedStaticMeshComponent* Mesh = nullptr; TArray<FTransform> Where; TArray<float> Data; int32 Used = 0, LastUsed = 0, Floats = 6; bool bCarried = false;      // bCarried: one thing that travels with the camera or fast through the air
	bool Add(const FVector& At, const float* Values, const FQuat& Turn = FQuat::Identity, const FVector& Size = FVector::OneVector);
	void Flush();
};
// Where every move of one kind of soldier is in his bank of clips.
struct FStrandClipSet
{
	using FClip = const FStrandClip*;
	FClip Idle, Walk, Run, Block, Ready, Back, Strafe[2], Attack[10], Parry[4], Dodge, Stagger[4], Down[2], Rise[2], Death[4]; bool bRises; FClip Shoot, March, Bind[10], Heavy[4], Dying[2][4], Habit[3], Stroll, Runs[3];
};
// one kind of soldier as the distant crowd draws them, at four levels of detail
struct FStrandCrowd
{
	FStrandRig Rig;
	FStrandGrip Grip;
	// By level of detail, and by which of the three suits of armour a soldier wears.
	// Levels 0 to 3 go from near to far; 4 stands between 1 and 2, and 5 comes after 3.
	static constexpr int32 Levels=6, Between=4, Vanishing=5;
	static int32 Suits(int32 Level) { return Level==3 || Level==Vanishing ? 1 : 3; }
	FStrandPool Pools[Levels][3], Arms, Weapon;
	bool HasSuits=false, HasBetween=false;
	FStrandPool BetweenShadow, BetweenLoneShadow;
	// Near soldiers keep one look throughout a fight. Their four material
	// groups share the animation texture and all six instance parameters.
	FStrandPool Coat, Kit, Armour[3], Shadow, Boards[4];
	bool HasBoards=false;
	// For men who need both hands: gauntlets alone, the weapon put away, and the shield on the back. Bare is armour without its
	// helmet, for a player who looks down at himself on a ladder.
	FStrandPool Hands, Stow, Rack, Slung[4], Bare[3];      // Rack is the back and rim of a slung shield
	bool HasStow=false;
	// Men who have no shield: the distant crowd again, their weapon for close by, and their shadow.
	FStrandPool Lone[Levels][3], Held, LoneShadow, MiddleLoneShadow;
	bool HasLone=false;
	bool Detailed=false;
	// Lighter copies of the same parts for the middle distance, solid and fading in.
	struct FMiddle { FStrandPool Coat, Kit, Armour[3], Boards[4], Hands, Stow, Rack, Held, Slung[4]; } Middle[2];
	FStrandPool MiddleShadow;
	bool HasMiddle=false;
};

// What makes one of the eight playable people unlike a soldier of the same kind: a head, armour and cloth of their own over the
// tunic of their army. The files are hero_N_head, hero_N_armour and hero_N_dress; without them the player looks like a soldier.
struct FStrandHeroLook
{
	FStrandPool Head, Armour, Dress;
	TStrandWardrobe<FStrandPool> Outfit;
	FStrandPool CoatShade, KitShade, BoardShade;      // the shared parts, for the shadow only
	bool Ready=false, HasDress=false;
	static bool Helmeted(int32 Hero) { return Hero==1; }      // Pate has kept his kettle hat; the others fight bareheaded
};

// A playable dragon rider in the saddle, in his own clothes: coat, hands, armour, dress, cloak and head.
struct FStrandRiderLook { FStrandLiveRig Body; FStrandPool Parts[6], Saddle; bool bReady = false; };

UCLASS()
class AStrandBattle : public AActor
{
	GENERATED_BODY()
public:
	AStrandBattle();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float Dt) override;

	void Begin(int32 HeroIndex);
	void ToMenu();
	bool PowerElsewhere() const { return Story && Fighter; }      // on foot in the siege R and Triangle have other work: T and Create call the power
	void ChangeBattle();      // between the siege and the open battle
	void SetPaused(bool bPause);
	void Say(const FString& Text, float Seconds = 2.6f) { Message = Text; MessageLeft = Seconds; }

	EStrandPhase Phase = EStrandPhase::Menu;
	int32 HeroIndex = 0, MarkKind = 0; float MarkLeft = 0, MessageLeft = 0; FString Message;
	TUniquePtr<Strand::FBattle> Sim; TUniquePtr<Strand::FFighter> Fighter; TUniquePtr<Strand::FDragon> Dragons[2];
	const Strand::FHero& Hero() const { return Strand::Town::IsSiege()?Strand::SiegeHero(HeroIndex):Strand::Heroes[HeroIndex]; }
	FStrandSound Sound;
	Strand::FUtterance Caption;
	float CaptionLeft = 0;
	bool IsDemo() const { return bDemo; }
	bool IsMelee() const { return bMelee; }
	bool AwaitingControl() const { return bAwaitControl; }
	bool FirstPerson() const { return bInScene ? bKeptFirst : bFirstPerson; }
	const UCameraComponent* View() const { return Camera; }
	bool InspectingMount() const { return bOrbit && Phase == EStrandPhase::Playing; }
	void ToggleView() { bool& Eyes=bInScene ? bKeptFirst : bFirstPerson; Eyes=!Eyes; bSnap = true; }
	FStrandStory Telling;      // the opening, the moments and the last scene. Story is the siege
	bool Grounded() const { return bBeasts && Dragons[Hero().Side] && Dragons[Hero().Side]->bGrounded; }
	bool CanBite() const { return bBeasts; }
	bool Carrying() const;                                 // the player's dragon has someone in its claws
	int32 LandingOffer() const { return bBeasts && !Fighter ? BeastOffer : 0; }      // what F or Circle would do for the player's dragon now: 1 land, 2 take off, 0 nothing
	const class FStrandCavalry* Horse() const { return Cavalry.Get(); }
	int32 Falls() const { return Fighter ? Fighter->Falls : DragonFalls; }

private:
	friend class FStrandCavalry; TSharedPtr<class FStrandCavalry> Cavalry;      // horses and riders, StrandCavalry.cpp
	friend class FStrandScorpions; TSharedPtr<class FStrandScorpions> Scorpions;      // on the castle, StrandScorpions.cpp
	bool bMenuShot=false;
	bool bOrbit = false;
	float OrbitAzimuth = 0.f, OrbitElevation = .19f, OrbitDistance = 6.5f;
	TUniquePtr<Strand::FDialogue> Dialogue;
	Strand::EOrder SpokenOrder = Strand::EOrder::None;
	void Muster();
	void BuildField();
    FStrandFlock Flock;
    int32 CastFrame=0;
    bool bMapPreview=false, bPlanWalk=false;
    int32 PlanFrame=0;
	void BuildArmies();
    TUniquePtr<Strand::FSiege> Story;
    FStrandPool Props[11], ExtraMount[2][3];
    void BuildSiege();
    void SiegeInput(Strand::FHeroInput& In,float Dt);
    void SiegeView(Strand::FVec& Want,Strand::FVec& Look,float& Fov);
    void DrawSiege();
    void DrawStorm();
    bool bWallSaid=false;
    void Measure(double Crowd);
    int32 LastStage=0, TourTicks=0, SiegeShot=0, Film=0;
    double LastTime=0;
    float EndAge=0;
    TArray<float> Frames, CrowdMs;
    bool bFilm=false;
	UInstancedStaticMeshComponent* MakePool(FStrandPool& Pool, UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, bool bShadow, int32 Floats = 6);
	UStaticMeshComponent* Place(UStaticMesh* Mesh, const FTransform& At);
	UMaterialInstanceDynamic* Skinned(const FString& Set, const FStrandRig& Rig, bool bTwoSided, bool bMount = false, bool bClose = false, bool bFade = false);
	Strand::FHeroInput ReadInput(float Dt);
	void PlayRider(float Dt, const Strand::FHeroInput& In);
	void ReadEvents();
	void LightArrow(float Dt);
	void GatherClips();
	TArray<FStrandClipSet> ClipSets;      // two for each of Crowds: with a shield, and without
	void DrawArmies(float Dt);
	void AdvanceFlight(float Dt);
	// the dragons' bodies, in StrandMounts.cpp
	bool OpenBeast(int32 S, const FString& Name);
	void BindBeasts();
	void AskBeast(const APlayerController& PC);
	void StepBeast(int32 S, float Dt, bool bRider);
	void ShowBeasts(float Dt, bool bRider);
	bool TooHighToLand(int32 S) const;
	FTransform SeatOf(int32 S) const;
	Strand::FVec RiderEye(int32 S) const;
	bool bBeasts = false; Strand::FBeastRig Beasts[2]; FStrandLiveRig Live[2]; Strand::FClaws Claws[2]; std::vector<Strand::FClaws*> AllClaws; Strand::FBeastWorld BeastField; Strand::FClawInput Ask; int32 BeastOffer = 0; float OfferClock = 0;
	void DrawDragons(float Dt);
	void MoveCamera(float Dt);
	void Tell(float Real, bool bField, bool bRider);
	bool bInScene=false, bKeptFirst=false;      // a scene shows the player from outside. bKeptFirst: he looked out of his own eyes before it
	Strand::FView PlayView;      // where the camera would be without a scene
	void BlurFrame(float Dt);
	Strand::FBlur Blur;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> GroundFog;
	float FogClear=0.f;
	void ClearFog();
	bool bFirstPerson = false, bMelee = false, bAwaitControl = false;
	FString MotionFolder;
	int32 MotionFrame=0;
	float BlockLoad=0.f, StrikeLoad=0.f;
	int32 EntryFrames=0;
	bool AddCrowd(const FString& Files, UMaterialInstanceDynamic* Material, const FStrandRig& Rig, float Share);
	void BuildHeads();
    void OpenVillage();
    void DrawVillage(float Seconds);
    bool VillageReady=false;
    float VillageTime=0;
    TArray<Strand::FVec> LastEvac;
    TArray<float> EvacYaw;
    FStrandRig VillageRig;
    // Townspeople by distance: whole up to 9 m, lighter up to 28 m, lightest up to 80 m, and the same without a shadow beyond.
    static constexpr int32 VillageLevels=4;
    FStrandPool Neighbours[VillageLevels][4], FacesInTown[2][8], WorkersInTown[4];
    int32 WorkersShown=-1;      // what WorkersInTown was last filled for
	void BuildHeroLooks();
	void BuildRiders();
	bool ShowRider(int32 S, const FVector& Spot, const FQuat& Turn, bool bUnseen);
	void HideRider(int32 S);      // ends the frame for his parts: what was not added since the last time is not drawn
	int32 HouseOf(int32 Who, float Seed) const;
	void ShowSoldier(int32 Crowd, int32 Lod, const FVector& At, float Yaw, float RowA, float RowB, float Blend, float Seed, float Hurt, int32 Who);
	void TestView(Strand::FVec& Want, Strand::FVec& Look, float& Fov);      // unattended runs only

	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Sand;
	UPROPERTY() TObjectPtr<UTexture2D> RankShadow;
	float RankShadowTime = 0.f;
	void UpdateRankShadow(float Dt);
	UPROPERTY() TArray<TObjectPtr<UObject>> Keep;      // everything built at start-up, held against garbage collection
	TArray<FStrandCrowd> Crowds; TArray<int32> KindCrowds[6], KindLooks[6]; FStrandTroupe Troupe; TArray<FStrandNear> Near; TArray<uint8> CrowdOf; TArray<int8> LookOf;
	FStrandRig DragonRigs[2]; FStrandPool DragonPools[2][3], FlagPool, DustPool;
	FStrandPool Tack[2], Reins[2], Hands[2];
	FStrandReinSkin HarnessSkin[2];
	FStrandCloseCombat CloseCombat;
	// One mesh a face, shared by every kind of soldier in both armies.
	FStrandPool Heads[Strand::FaceCount], MiddleHeads[Strand::FaceCount];
	bool HasHeads=false;
	FStrandHeroLook HeroLooks[8];
	TStrandWardrobe<FStrandPool> DutyLooks[2];
	FStrandRiderLook RiderLooks[2]; FStrandSeat RiderSeat;
	float MiddleEdge=0.f;      // metres; how far out the middle distance reaches just now
	float BowRecovery = 0.f, BowZoom = 0.f, LastDraw = 0.f;
	StrandField::FGates Gates;
	FStrandClouds CloudLayer;      // the cloud the dragons fight in
	FStrandEffects Effects;      // fire, sparks, blood, arrows, mud and dust
	float Clock = 0, Yaw = 0, Pitch = 0, Shake = 0, DragonHurt = 0, DragonClip[2] = {0, 0}, DragonBlend[2] = {0, 0}, Jaw[2] = {0, 0}; int32 DragonFalls = 0; bool bSnap = true, bWasDown = false;
	FVector Eye = FVector::ZeroVector;
	Strand::FResponse Stroke[2], Tempo[2], MouthOpen[2], Lens, CameraKick, CameraBob, CameraSide;
	float LastJolt=0.f, GroundView=0.f;
	void Demo(float Dt); void FlyDemo(Strand::FHeroInput& In, float Dt); void ShowRider(Strand::FHeroInput& In, float Dt, const FString& Show); void WatchView(Strand::FVec& Want, Strand::FVec& Look, float& Fov, const FString& What); int32 DemoPrey = -1; float DemoAway = 0; bool bDemo = false; int32 DemoHero = -1; float DemoClock = 0, DemoShot = 0; TArray<float> DemoFrames; double DemoCost[8] = {};
	double ResolutionSum=0;
	float MinResolution=100, MaxResolution=0; bool bDemoProfiled = false;      // unattended runs, see Demo()
};
