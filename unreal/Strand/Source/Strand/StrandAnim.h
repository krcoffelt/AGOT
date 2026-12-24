// Poses one outside character from the battle's own clock: no animation Blueprint is needed, so any skeleton with clips will do.
#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "StrandAnim.generated.h"

class UAnimSequence;

// one clip held at one moment. Layers are laid over each other in order.
USTRUCT()
struct FStrandLayer
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<UAnimSequence> Clip = nullptr;
	float Seconds = 0.f, Weight = 0.f, Legs = 1.f;      // Legs: how much of the weight reaches the bones below the waist
};

UCLASS(Transient, NotBlueprintable)
class UStrandAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	UPROPERTY(Transient) TArray<FStrandLayer> Layers;
	FName Waist, Chest, Head; FVector Lean = FVector::ZeroVector; float Look = 0.f;      // Lean: the way the torso tips, in the body's own axes (a tangent); Look: how far the head turns, in radians
protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
};

USTRUCT()
struct FStrandAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()
	FStrandAnimProxy() {}
	FStrandAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
protected:
	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;      // game thread: copies the layers
	virtual bool Evaluate(FPoseContext& Output) override;                              // worker thread: builds the pose
private:
	TArray<FStrandLayer, TInlineAllocator<8>> Now; FName Waist, Chest, Head; FVector Lean = FVector::ZeroVector; float Look = 0.f;
};
