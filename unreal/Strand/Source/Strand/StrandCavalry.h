// Horses and riders in the game: draws what Core/StrandHorse, StrandSeat and StrandSaddle work out, both squadrons and the player's own
// horse, and turns what happens into sound, dust and words. The models come from tools/horse. Without them there are no horses.
#pragma once
#include "CoreMinimal.h"
#include "Core/StrandSaddle.h"
#include "Core/StrandTumble.h"
#include "StrandBattle.h"

class UMaterialInstanceDynamic;

class FStrandCavalry
{
public:
	void Open(AStrandBattle& Game);                          // once, after the armies are built
	void Muster(AStrandBattle& Game);                        // for each new battle
	void Play(AStrandBattle& Game, float Dt, const Strand::FHeroInput& In);      // the player's frame, on foot or mounted: calls FFighter::Update itself
	void Step(AStrandBattle& Game, float Dt, bool bField);   // the squadrons, before the sounds and the effects read the events
	bool View(AStrandBattle& Game, float Dt, Strand::FVec& Want, Strand::FVec& Look, float& Fov, float& Follow);      // false: the camera is not ours now
	void Draw(AStrandBattle& Game, float Dt);
	bool Horsemen() const { return bReady; }      // the siege's riders have real horses. Without the models it puts simple ones under them
	bool HidesPlayer() const { return bReady && (Saddle.State > Strand::EMount::Reach || bBody); }      // drawn here, on the horse or thrown from it
	int32 Offer() const { return bReady ? Saddle.Offer : -1; }
	bool Riding() const { return bReady && Saddle.Mounted(); }
	bool TakesHold() const { return Offer() >= 0 || Riding(); }      // E means the horse and not "Hold the line"
	const Strand::FSaddle& Player() const { return Saddle; }

private:
	enum { Coats = 12, Builds = 3, BodyLods = 4, Lods = 3, Kits = 5, Most = 150, Men = 19, Folk = 8 };
	enum EKit { HarnessBlacks, HarnessGreens, Scales, Plate, Silver };
	struct FParts { FStrandPool Coat, Kit, Boards[4], Armour[3], Head[Folk]; bool bOn = false, bBoards = false; };
	struct FKind { FParts Near, Middle; FStrandPool Far[3][3], Last, Shade, Bare[3]; int32 Suits = 1; bool bOn = false; };      // one of the six kinds of soldier, in the saddle. Bare: his armour without the helmet, seen from inside it
	struct FFallen { Strand::FTumble Body; float Mat[Men * 12]; Strand::FVec At; float Yaw = 0; bool bDown = false; };
	// Where a horse or a rider was drawn a frame ago, and how he was posed: for the motion vectors, as FStrandCloseCombat::FTrail does it for men on foot.
	struct FStep { FVector3f At = FVector3f::ZeroVector; float Yaw = 0, Tall = 1; bool bNow = false, bWas = false; FVector3f WasAt = FVector3f::ZeroVector; float WasYaw = 0; };
	static void Trail(TArray<FStep>& Steps, TArray<float>& Mats, TArray<float>& Last, int32 Joints, int32 Used);
	struct FBeat { Strand::EHorseMove Move = Strand::EHorseMove::Idle; float At = 0, Snort = 0; };
	UMaterialInstanceDynamic* Skin(AStrandBattle& Game, const TCHAR* Surface, const FString& Set, const FStrandRig& Rig);
	void OpenKind(AStrandBattle& Game, int32 K);
	void Pose(const Strand::FHorse& H, const Strand::FSeat& Seat, float Seed, float Dt, int32 Row, bool bRider, float Drawn, bool bArrow);
	void ShowHorse(const Strand::FHorse& H, int32 Coat, int32 Armour, int32 Side, float Seed, float Size, int32 Row, const FVector& Eye);
	void ShowMan(int32 Kind, int32 Who, const FVector& Spot, float Yaw, float Size, int32 Row, float Hurt, const FVector& Eye, bool bInside, int32 Hero = -1);
	void Hooves(AStrandBattle& Game, const Strand::FHorse& H, FBeat& Beat, float Seed, float Dt, bool bMine);
	Strand::FCombatant Body(FFallen& F, int32 Side) const;
	void PosePlayer(AStrandBattle& Game, float Dt);
	bool bReady = false, bSaddled = false, bBody = false;
	TUniquePtr<Strand::FCavalry> Rules; Strand::FSaddle Saddle;
	FStrandRig Rows, Horses, Riders;      // the clips, kept on the processor; this frame's horses; this frame's riders
	Strand::FHorseRows Clips; TArray<float> HorseMats, RiderMats, Aims, Moods;
	FStrandPool Body_[Coats][BodyLods], Mane[Coats][Lods], Tail[Coats][Lods], Tack[Kits][Builds][Lods]; FKind Kinds[6];
	FStrandPool HeroHead[8], HeroArmour[8], HeroDress[8];      // the player's own look, in the saddle
	TArray<FStep> HorseSteps, RiderSteps; TArray<float> HorseLast, RiderLast;
	TArray<FFallen> Fallen; TArray<FBeat> Beats;
	Strand::FV3 EyeAt; bool bEyeKnown = false; float Idle = 0, Clock = 0, Told = 0, Square = 0;
};
