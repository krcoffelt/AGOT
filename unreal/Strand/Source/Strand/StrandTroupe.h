// The full characters near the camera. Bodies are pooled: a soldier who comes close borrows one, and gives it back on leaving.
#pragma once
#include "CoreMinimal.h"
#include "StrandCast.h"

class AActor;
class UStrandAnim;
class USkeletalMeshComponent;

// what one person is doing this frame, in the battle's terms
struct FStrandMoment
{
	FVector Spot = FVector::ZeroVector; float Heading = 0;                    // Unreal position and yaw in degrees
	float Attack = 0, Dead = 0, Draw = 0, Guard = 0, Dodge = 0, Hurt = 0;     // fractions of each action; Dodge runs from 1 down to 0
	float Health = 1, Seed = 0; int32 Swing = -1; bool bBow = false;          // Swing: which attack, or -1 for any
	float Parry = 0, Stagger = 0, Down = 0, Rise = 0, Fall = 0, Look = 0, Ready = 0;      // Fall: the way he was thrown and Look: where his opponent is, in radians from his heading, left positive
	bool bLow = false;                                                        // striking at someone on the ground
};

struct FStrandLoadedMove { UAnimSequence* Clip = nullptr; float From = 0, To = 1, Hit = 0.5f, Seconds = 1; float At(float Fraction) const { return FMath::Lerp(From, To, FMath::Clamp(Fraction, 0.f, 1.f)) * Seconds; } float Blow(float Fraction, float Split = 0.5f) const { return (Fraction < Split ? FMath::Lerp(From, Hit, Fraction / Split) : FMath::Lerp(Hit, To, (Fraction - Split) / (1.f - Split))) * Seconds; } };
struct FStrandLoadedLook
{
	FStrandLook Def; UClass* Blueprint = nullptr; USkeletalMesh* Body = nullptr; TArray<USkeletalMesh*> Parts; TArray<TPair<UStaticMesh*, FStrandHeld>> Held;
	FStrandLoadedMove Idle, Walk, Run, Block, Dodge, Ride, Fly, Glide, Dive, Breathe, Finish, Ready, Back, StrafeL, StrafeR; TArray<FStrandLoadedMove> Attacks, Deaths, Hits, Parries, Downs, Rises; float WalkStride = 1.5f, RunStride = 3.2f, BackStride = 1.5f, SideStride = 1.5f; FName Waist, Chest, Head;
};
struct FStrandBody
{
	AActor* Actor = nullptr; USkeletalMeshComponent* Mesh = nullptr; UStrandAnim* Anim = nullptr; int32 Look = -1, Who = INDEX_NONE;
	FVector Last = FVector::ZeroVector; float Speed = 0, Cycle = 0, DeadFor = 0, Loose = 0, Flinch = 0, WasHealth = 1, WasAttack = 0, WasDraw = 0; int32 Swing = 0; bool bNew = true, bStill = false, bLimp = false;
	FVector Lean = FVector::ZeroVector, LeanSpeed = FVector::ZeroVector, Velocity = FVector::ZeroVector; FTransform MeshRest; float WasKnock = 0;
};
struct FStrandNear { int32 Who, Look; float Cost; };

class FStrandTroupe
{
public:
	void Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep);
	void Release();                                                     // everyone goes home; the bodies are kept for the next battle
	void Warm();                                                        // makes one spare body, to be called while the menu shows
	int32 LookFor(FName Role, float Seed) const;                        // INDEX_NONE when nothing outside plays this role
	const TArray<int32>* LooksFor(FName Role) const { return ByRole.Find(Role); }
	const FStrandLook& Def(int32 Look) const { return Looks[Look].Def; }
	bool HasAny() const { return Looks.Num() > 0; }

	// hands bodies to the most deserving of these soldiers. Afterwards BodyOf[soldier] is a body, or INDEX_NONE for the crowd.
	void Embody(TArray<FStrandNear>& Near, int32 Soldiers);
	void Play(int32 Body, const FStrandMoment& M, float Dt, float Clock);
	TArray<int32> BodyOf;

	// the player, the dragons and their riders each keep a body of their own
	FStrandBody* Star(int32 Slot, FName Role);
	void HideStar(int32 Slot);
	void Play(FStrandBody& B, const FStrandMoment& M, float Dt, float Clock);
	void PlayDragon(FStrandBody& B, const FTransform& Chest, float Fly, float FlyWeight, float DiveWeight, float BreatheWeight, float Clock);
	void PlayRider(FStrandBody& Rider, const FStrandBody& Dragon, float Clock);

private:
	bool Make(int32 Look, FStrandBody& Out);
	void Show(FStrandBody& B, bool bShow);
	AActor* Owner = nullptr; TArray<FStrandLoadedLook> Looks; TMap<FName, TArray<int32>> ByRole; TArray<FStrandBody> Bodies; TMap<int32, FStrandBody> Stars; int32 Limit = 0, NextWarm = 0, Limp = 0, LimpLimit = 0;
	bool GoLimp(FStrandBody& B, const FVector& Push);
};
