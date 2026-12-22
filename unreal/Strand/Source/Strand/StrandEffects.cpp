#include "StrandEffects.h"
#include "Components/DecalComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "StrandAssets.h"

using namespace Strand;

namespace
{
const TCHAR* SheetMaterials[] = {TEXT("M_FxSmoke"), TEXT("M_FxFire"), TEXT("M_FxDrop"), TEXT("M_FxSpark")};      // in the order of ESheet
constexpr float LightCandela = 900.f, ArrowHalf = 0.0045f;      // half the thickness of a shaft
const FTransform Parked(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector);

FVector Way(const FVec& V) { return FVector(V.X, V.Z, V.Y); }      // the battle's axes to Unreal's, still in metres
FLinearColor LightOf(float Tint) { const FVec& C = FireColours[FMath::Clamp(FMath::RoundToInt32(Tint), 0, int32(EFire::Count) - 1)].Light; return FLinearColor(C.X, C.Y, C.Z); }
FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }

UStaticMesh* CardMesh(UObject* Outer, UMaterialInterface* Material)
{
	TArray<TArray<FStrandVertex>> V; TArray<TArray<uint32>> I; TArray<FStrandVertex>& Out = V.AddDefaulted_GetRef(); for (int32 K = 0; K < 4; ++K) { FStrandVertex Q{}; Q.UV = FVector2f(K & 1, K >> 1); Q.P = FVector3f(Q.UV.X - 0.5f, 0.f, Q.UV.Y - 0.5f); Q.N = FVector3f(0, 1, 0); Q.Shade = 1.f; Out.Add(Q); } I.Add({0, 2, 1, 1, 2, 3});
	UStaticMesh* M = StrandAssets::BuildMesh(Outer, V, I, Material);
	// the material carries each card anywhere on the field from here, so the mesh has to count as being everywhere
	const FVector Field(HalfW * 110.f, HalfD * 130.f, 45000.f); M->SetPositiveBoundsExtension(Field); M->SetNegativeBoundsExtension(Field); M->CalculateExtendedBounds(); return M;
}
// 0.8 m, pointing along the battle's y: a shaft, a head and three feathers. The whole number in UV.x tells the material which.
UStaticMesh* ArrowMesh(UObject* Outer, UMaterialInterface* Material)
{
	TArray<TArray<FStrandVertex>> V; TArray<TArray<uint32>> I; TArray<FStrandVertex>& Out = V.AddDefaulted_GetRef(); TArray<uint32>& Idx = I.AddDefaulted_GetRef();
	auto Add = [&](float X, float Y, float Z, const FVector3f& N, float Part, float Along) { FStrandVertex Q{}; Q.P = FVector3f(X, Y, Z); Q.N = N; Q.UV = FVector2f(Part + 0.5f, Along); Q.Shade = 1.f; return uint32(Out.Add(Q)); };
	auto Tube = [&](float Y0, float R0, float Y1, float R1, float Part) { constexpr int32 Sides = 5; const uint32 First = Out.Num(); for (int32 K = 0; K <= Sides; ++K) { const float A = K * UE_TWO_PI / Sides, S = FMath::Sin(A), C = FMath::Cos(A); Add(S * R0, Y0, C * R0, FVector3f(S, 0, C), Part, 0.f); Add(S * R1, Y1, C * R1, FVector3f(S, 0, C), Part, 1.f); } for (uint32 K = 0; K < Sides; ++K) { const uint32 A = First + K * 2; Idx.Append({A, A + 1, A + 2, A + 2, A + 1, A + 3}); } };
	Tube(-0.4f, ArrowHalf, 0.36f, ArrowHalf, 0); Tube(0.33f, 0.006f, 0.355f, 0.011f, 1); Tube(0.355f, 0.011f, 0.42f, 0.0005f, 1);
	for (int32 K = 0; K < 3; ++K) { const float A = K * UE_TWO_PI / 3, S = FMath::Sin(A), C = FMath::Cos(A); const FVector3f N(C, 0, -S); const uint32 F = Add(S * 0.004f, -0.385f, C * 0.004f, N, 2, 0.f); Add(S * 0.021f, -0.375f, C * 0.021f, N, 2, 0.1f); Add(S * 0.018f, -0.29f, C * 0.018f, N, 2, 0.8f); Add(S * 0.004f, -0.255f, C * 0.004f, N, 2, 1.f); Idx.Append({F, F + 1, F + 2, F, F + 2, F + 3}); }
	return StrandAssets::BuildMesh(Outer, V, I, Material);
}
}

UInstancedStaticMeshComponent* FStrandEffects::Pool(UStaticMesh* Mesh, UMaterialInterface* Material, int32 Count, int32 NumFloats)
{
	UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(Owner); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(Owner->GetRootComponent()); C->SetStaticMesh(Mesh); C->SetMaterial(0, Material); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(false); C->SetCanEverAffectNavigation(false); C->SetGenerateOverlapEvents(false);
	C->SetAffectDynamicIndirectLighting(false); C->SetAffectDistanceFieldLighting(false); C->bReceivesDecals = false; C->SetNumCustomDataFloats(NumFloats); TArray<FTransform> Start; Start.Init(NumFloats ? FTransform::Identity : Parked, Count); C->AddInstances(Start, false, true); C->RegisterComponent(); return C;
}
void FStrandEffects::Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& Keep)
{
	Owner = InOwner; FVector Sun(0.463, 0.871, 0.165); if (const UDirectionalLightComponent* L = Owner->FindComponentByClass<UDirectionalLightComponent>()) Sun = -L->GetForwardVector();
	for (int32 S = 0; S < Sheets; ++S)
	{
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(SheetMaterials[S]), Owner); M->SetVectorParameterValue(TEXT("Sun"), FLinearColor(Sun)); UStaticMesh* Mesh = CardMesh(Owner, M); Keep.Add(M); Keep.Add(Mesh); Skins[S] = M;
		Cards[S] = Pool(Mesh, M, FFx::Room[S], Floats); Cards[S]->SetTranslucentSortPriority(10 + S); TArray<float> Never; Never.SetNumZeroed(Floats); Never[6] = -1e6f; Never[7] = 1.f; for (int32 I = 0; I < FFx::Room[S]; ++I) Cards[S]->SetCustomData(I, Never, I == FFx::Room[S] - 1);      // born long ago, so not drawn
	}
	UMaterialInterface* Skin = StrandAssets::Material(TEXT("M_FxArrow")); UStaticMesh* Arrow = ArrowMesh(Owner, Skin); Keep.Add(Arrow); Flying = Pool(Arrow, Skin, FBattle::MaxArrows, 0); Stuck = Pool(Arrow, Skin, MaxStuck, 0); Shafts.Init(Parked, FBattle::MaxArrows);
	for (int32 I = 0; I < FFx::MaxGlows; ++I) { UPointLightComponent* L = NewObject<UPointLightComponent>(Owner); L->SetMobility(EComponentMobility::Movable); L->SetupAttachment(Owner->GetRootComponent()); L->SetIntensityUnits(ELightUnits::Candelas); L->SetCastShadows(false); L->SetSourceRadius(120.f); L->SetVisibility(false); L->RegisterComponent(); Lights.Add(L); }
	for (int32 K = 0; K < 2; ++K) for (int32 I = 0; I < (K ? MaxBlood : MaxMarks); ++I)
	{
		FMark M; M.Skin = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_FxScorch")), Owner); M.Skin->SetScalarParameterValue(TEXT("Blood"), float(K)); Keep.Add(M.Skin); UDecalComponent* D = M.Decal = NewObject<UDecalComponent>(Owner); D->SetMobility(EComponentMobility::Movable); D->SetupAttachment(Owner->GetRootComponent()); D->SetDecalMaterial(M.Skin); D->SetFadeScreenSize(K ? 0.012f : 0.004f); D->SetSortOrder(K); D->SetVisibility(false); D->RegisterComponent(); Marks[K].Add(M);
	}
}
void FStrandEffects::Reset()
{
	Fx.Reset(); Fx.Now += 60.f;      // everything still in the air is long over in the new battle
	if (!Owner) return; for (TArray<FMark>& Kind : Marks) for (FMark& M : Kind) { M.Until = 0; M.Decal->SetVisibility(false); }
	NextStuck = 0; TArray<FTransform> None; None.Init(Parked, MaxStuck); Stuck->BatchUpdateInstancesTransforms(0, None, true, true, true);
}
void FStrandEffects::Guard(const FFighter& F) { const FVec Face = Heading(F.LookYaw, 0); Fx.Guard(F.Pos + Face * 0.7f + FVec{0, 1.35f, 0}, Face * -1.f); }
void FStrandEffects::Event(const FBattle& Battle, const FBattleEvent& E)
{
	Fx.Event(Battle, E, FVec{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}); if (E.Type != EEvent::ArrowStuck || !Stuck) return;
	const FVector Dir = Way({E.VX, E.VY, E.VZ}).GetSafeNormal(); Stuck->UpdateInstanceTransform(NextStuck, FTransform(FRotationMatrix::MakeFromZ(Dir).ToQuat(), ToUnreal(E.X, E.Y, E.Z) - Dir * 26.f), true, false, true); NextStuck = (NextStuck + 1) % MaxStuck; bStuckMoved = true;
}
void FStrandEffects::Leave(const FScorch& Mark)
{
	const int32 K = Mark.bBlood; FMark& M = Marks[K][NextMark[K]]; NextMark[K] = (NextMark[K] + 1) % Marks[K].Num(); const float Stay = K ? 70.f : 150.f, Half = Mark.Size * 50.f; M.Until = Mark.Birth + Stay;
	M.Skin->SetScalarParameterValue(TEXT("Birth"), Mark.Birth); M.Skin->SetScalarParameterValue(TEXT("Stay"), Stay); M.Skin->SetScalarParameterValue(TEXT("Tint"), Mark.Tint); M.Decal->DecalSize = FVector(150.f, Half, Half); M.Decal->SetWorldLocationAndRotation(At(Mark.At), FRotator(-90.f, FMath::RadiansToDegrees(Mark.Turn), 0.f)); M.Decal->SetVisibility(true); M.Decal->MarkRenderStateDirty();
}
void FStrandEffects::Arrows(const FBattle& Battle, const FVector& Look)
{
	const FBattle::FArrows& A = Battle.Arrows; int32 Used = 0;
	for (int32 I = 0; I < FBattle::MaxArrows; ++I)
	{
		if (!A.On[I]) continue; const FVector Spot = ToUnreal(A.X[I], A.Y[I], A.Z[I]), To = Spot - Eye; const double Far = To.Size(); if (Far > 45000.0 || (Far > 600.0 && FVector::DotProduct(To, Look) < Far * 0.3)) continue;
		const float Thick = FMath::Clamp(float(Far) * 0.01f * 0.0004f / ArrowHalf, 1.f, 7.f);      // far arrows are drawn thicker, or a volley would shimmer away between pixels
		Shafts[Used++] = FTransform(FRotationMatrix::MakeFromZ(Way({A.VX[I], A.VY[I], A.VZ[I]})).ToQuat(), Spot, FVector(Thick, Thick, 1.f));
	}
	const int32 Touch = FMath::Max(Used, WereFlying); for (int32 I = Used; I < Touch; ++I) Shafts[I] = Parked; WereFlying = Used; if (Touch) Flying->BatchUpdateInstancesTransforms(0, MakeArrayView(Shafts.GetData(), Touch), true, true, true);
	if (bStuckMoved) { Stuck->MarkRenderInstancesDirty(); bStuckMoved = false; }
}
void FStrandEffects::Frame(const FBattle& Battle, const FDragon& Pale, const FDragon& Rust, const FVector& InEye, const FVector& Look, float Dt)
{
	const FBreather Both[2] = {{&Pale, DragonFires[0].Fire, 1.f}, {&Rust, DragonFires[1].Fire, 1.2f}}; Frame(Battle, MakeArrayView(Both), InEye, Look, Dt);
}
void FStrandEffects::Frame(const FBattle& Battle, TConstArrayView<FBreather> Dragons, const FVector& InEye, const FVector& Look, float Dt)
{
	if (!Owner) return; Eye = InEye; Fx.Step(Battle, Dragons.GetData(), Dragons.Num(), FVec{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}, FVec{float(Look.X), float(Look.Z), float(Look.Y)}, Dt);
	for (int32 S = 0; S < Sheets; ++S)
	{
		Skins[S]->SetScalarParameterValue(TEXT("Now"), Fx.Now); std::vector<FCard>& New = Fx.New[S]; if (New.empty()) continue;
		for (const FCard& C : New)
		{
			const FVector3f P(Way(C.At)), V(Way(C.Vel)); const float D[Floats] = {P.X, P.Y, P.Z, V.X, V.Y, V.Z, C.Birth, C.Life, C.Seed, C.Size0, C.Size1, C.Floor, C.Lift, C.Drag, C.Strength, C.Tint, float(C.Look), 0.f};
			Cards[S]->SetCustomData(NextCard[S], MakeArrayView(D, Floats), false); NextCard[S] = (NextCard[S] + 1) % FFx::Room[S];
		}
		Cards[S]->MarkRenderInstancesDirty(); New.clear();
	}
	for (const FScorch& M : Fx.Marks) Leave(M); Fx.Marks.clear();
	for (TArray<FMark>& Kind : Marks) for (FMark& M : Kind) if (M.Until > 0.f) { if (Fx.Now >= M.Until) { M.Until = 0; M.Decal->SetVisibility(false); } else M.Skin->SetScalarParameterValue(TEXT("Now"), Fx.Now); }
	for (int32 I = 0; I < Lights.Num(); ++I)
	{
		const bool bOn = I < int32(Fx.Glows.size()); if (Lights[I]->IsVisible() != bOn) Lights[I]->SetVisibility(bOn); if (!bOn) continue; const FGlow& G = Fx.Glows[I];
		Lights[I]->SetWorldLocation(At(G.At)); Lights[I]->SetIntensity(LightCandela * G.Power); Lights[I]->SetAttenuationRadius(G.Reach * 100.f); Lights[I]->SetLightColor(LightOf(G.Tint));
	}
	Arrows(Battle, Look);
}
