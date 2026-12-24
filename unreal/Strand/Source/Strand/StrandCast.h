// Who plays whom: the outside characters, their animations and their weapons, all chosen in Project Settings > Game > Strand Cast.
// The choices are saved as plain asset names in Config/DefaultStrand.ini. The assets themselves are never part of the repository.
#pragma once
#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "StrandCast.generated.h"

class UAnimSequence;
class USkeletalMesh;
class UStaticMesh;
class UTexture2D;

// one animation, or the useful stretch of a longer one
USTRUCT()
struct FStrandMove
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, Category = Move) TSoftObjectPtr<UAnimSequence> Clip;
	/** Where the useful part starts and ends, as fractions of the clip. */
	UPROPERTY(EditAnywhere, Category = Move) float From = 0.f;
	UPROPERTY(EditAnywhere, Category = Move) float To = 1.f;
	/** The fraction at which a blow lands or an arrow leaves the string. It is lined up with the moment the battle counts the hit. */
	UPROPERTY(EditAnywhere, Category = Move) float Contact = 0.5f;
};

// everything one kind of fighter can do, on one skeleton. Only Idle is required; whatever is missing falls back to it.
USTRUCT()
struct FStrandMoves
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, Category = Moves) FName Name;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Idle;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Walk;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Run;
	/** For a bow: the whole draw and release, with Contact at the release. */
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Attacks;
	/** A blow at someone on the ground. */
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Finish;
	/** Standing ready to fight: weight low, weapon up. */
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Ready;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Back;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove StrafeL;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove StrafeR;
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Parries;
	/** The next lists go by the way the man is thrown: backward, forward, left, right. Shorter lists are fine. */
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Hits;
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Downs;
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Rises;
	UPROPERTY(EditAnywhere, Category = Moves) TArray<FStrandMove> Deaths;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Block;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Dodge;
	/** Seated on a dragon. */
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Ride;
	/** Dragons only: Idle is not used by them. */
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Fly;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Glide;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Dive;
	UPROPERTY(EditAnywhere, Category = Moves) FStrandMove Breathe;
	/** Metres covered by one loop of the walk and of the run, so that feet do not slide. */
	UPROPERTY(EditAnywhere, Category = Moves) float WalkStride = 1.5f;
	UPROPERTY(EditAnywhere, Category = Moves) float RunStride = 3.2f;
	/** The same for backing away and for stepping sideways. 0 means the walk's. */
	UPROPERTY(EditAnywhere, Category = Moves) float BackStride = 0.f;
	UPROPERTY(EditAnywhere, Category = Moves) float SideStride = 0.f;
	/** The lowest spine bone. Above it a blow plays while the legs keep walking. */
	UPROPERTY(EditAnywhere, Category = Moves) FName Waist = TEXT("spine_01");
	/** These bend with blows and turns, and watch the opponent. */
	UPROPERTY(EditAnywhere, Category = Moves) FName Chest = TEXT("spine_03");
	UPROPERTY(EditAnywhere, Category = Moves) FName Head = TEXT("head");
};

USTRUCT()
struct FStrandHeld
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, Category = Held) TSoftObjectPtr<UStaticMesh> Mesh;
	/** Socket or bone. */
	UPROPERTY(EditAnywhere, Category = Held) FName Socket = TEXT("hand_r");
	UPROPERTY(EditAnywhere, Category = Held) FTransform Offset;
};

// one person (or dragon) as the camera sees them
USTRUCT()
struct FStrandLook
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, Category = Look) FName Name;
	/** What this look can play: wardens_swordsman, wardens_spearman, wardens_archer, levy_swordsman, levy_spearman, levy_archer, hero_marr, hero_teck, hero_quill, hero_sallow, hero_roe, hero_thatch, hero_ames, hero_oster, dragon_pale, dragon_rust. Several looks can share a role: soldiers are then mixed. */
	UPROPERTY(EditAnywhere, Category = Look) TArray<FName> Roles;
	/** The name of a set in Moves. */
	UPROPERTY(EditAnywhere, Category = Look) FName Moves;
	/** Either a character Blueprint, such as a MetaHuman... */
	UPROPERTY(EditAnywhere, Category = Look) TSoftClassPtr<AActor> Blueprint;
	/** ...whose component of this name is the one to animate... */
	UPROPERTY(EditAnywhere, Category = Look) FName BodyPart = TEXT("Body");
	/** ...or a skeletal mesh, with any separate head, armour and clothes that share its skeleton. */
	UPROPERTY(EditAnywhere, Category = Look) TSoftObjectPtr<USkeletalMesh> Body;
	UPROPERTY(EditAnywhere, Category = Look) TArray<TSoftObjectPtr<USkeletalMesh>> Parts;
	UPROPERTY(EditAnywhere, Category = Look) TArray<FStrandHeld> Held;
	UPROPERTY(EditAnywhere, Category = Look) float Size = 1.f;
	/** Degrees to add if the model does not face +Y as Unreal characters do. */
	UPROPERTY(EditAnywhere, Category = Look) float Turn = 0.f;
	/** Dragons only: the bone or socket the rider sits on, and the height of the chest above the model's origin in metres. */
	UPROPERTY(EditAnywhere, Category = Look) FName Seat = TEXT("saddle");
	/** Moves the rider from that bone, in centimetres along the dragon: left, forward, up. */
	UPROPERTY(EditAnywhere, Category = Look) FVector SeatOffset = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = Look) float ChestHeight = 4.7f;

	/** The version for the distant crowd: one mesh with one material. Empty means Body. Run Strand.BakeCrowd after changing it. */
	UPROPERTY(EditAnywhere, Category = Crowd) TSoftObjectPtr<USkeletalMesh> Crowd;
	/** The first detail level to use for the crowd; the lighter ones follow. */
	UPROPERTY(EditAnywhere, Category = Crowd) int32 CrowdLod = 1;
	UPROPERTY(EditAnywhere, Category = Crowd) TSoftObjectPtr<UTexture2D> CrowdColour;
	UPROPERTY(EditAnywhere, Category = Crowd) TSoftObjectPtr<UTexture2D> CrowdNormal;
	/** Occlusion, roughness and metal in red, green and blue. */
	UPROPERTY(EditAnywhere, Category = Crowd) TSoftObjectPtr<UTexture2D> CrowdORM;
};

UCLASS(Config = Strand, DefaultConfig, meta = (DisplayName = "Strand Cast"))
class UStrandCast : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	virtual FName GetCategoryName() const override { return TEXT("Game"); }
	const FStrandMoves* MovesOf(const FStrandLook& Look) const { return Moves.FindByPredicate([&Look](const FStrandMoves& M) { return M.Name == Look.Moves; }); }

	/** The most full characters on screen at once, the player aside. The first number to lower if the frame rate falls. */
	UPROPERTY(Config, EditAnywhere, Category = Detail, meta = (ClampMin = 0, ClampMax = 200)) int32 CloseBodies = 60;
	/** Metres from the camera within which soldiers become full characters. */
	UPROPERTY(Config, EditAnywhere, Category = Detail, meta = (ClampMin = 5, ClampMax = 80)) float CloseRange = 25.f;
	/** The most people falling as ragdolls at once. They need a physics asset and ground that collides. */
	UPROPERTY(Config, EditAnywhere, Category = Detail, meta = (ClampMin = 0, ClampMax = 60)) int32 Ragdolls = 14;
	UPROPERTY(Config, EditAnywhere, Category = Cast) TArray<FStrandMoves> Moves;
	UPROPERTY(Config, EditAnywhere, Category = Cast) TArray<FStrandLook> Looks;
};

namespace StrandCrowdFiles
{
	inline FString Stem(const FStrandLook& Look) { return TEXT("cast_") + Look.Name.ToString().ToLower(); }
}
