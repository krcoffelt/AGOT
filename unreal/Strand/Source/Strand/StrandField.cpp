#include "StrandField.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/StrandGround.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StrandAssets.h"

using namespace Strand;

DEFINE_LOG_CATEGORY_STATIC(LogStrandField, Log, All);

namespace
{
// The painted sky's sun stands here, so the light must come from here too. See tools/battlefield/sky.cpp
const FRotator SunTurn(-9.5f, -118.f, 0.f);
constexpr float Bare = 0.45f;      // how much of the trampled middle has to be under a thing before grass gives up
float Turns(float YawRadians) { return -FMath::RadiansToDegrees(YawRadians); }      // battle heading to Unreal yaw
}

template <typename T> T* FStrandField::Make() { T* C = NewObject<T>(Owner); C->SetMobility(EComponentMobility::Movable); C->SetupAttachment(Owner->GetRootComponent()); return C; }

UStaticMesh* FStrandField::Piece(const FString& Name)
{
	UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Strand/Field/SM_%s.SM_%s"), *Name, *Name), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!M) UE_LOG(LogStrandField, Error, TEXT("SM_%s is missing. Open the project in the editor once, or type Strand.BuildField in its console."), *Name);
	return M;
}
FTransform FStrandField::On(float X, float Z, float Heading, float Size, float Sink, bool bLean) const
{
	FQuat Q(FRotator(0.f, Turns(Heading), 0.f));
	if (bLean) { const float E = 0.6f; const FVector N = FVector(HeightAt(X - E, Z) - HeightAt(X + E, Z), HeightAt(X, Z - E) - HeightAt(X, Z + E), 2.f * E).GetSafeNormal(); Q = FQuat::FindBetweenNormals(FVector::UpVector, N) * Q; }
	return FTransform(Q, ToUnreal(X, HeightAt(X, Z) - Sink, Z), FVector(Size));
}
void FStrandField::Many(const TCHAR* Name, const TArray<FTransform>& Where, float Far, bool bShadow, float Sway)
{
	UStaticMesh* Mesh = Where.Num() ? Piece(Name) : nullptr; if (!Mesh) return;
	UInstancedStaticMeshComponent* C = Make<UInstancedStaticMeshComponent>(); C->SetStaticMesh(Mesh); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(bShadow); C->SetCanEverAffectNavigation(false); C->SetGenerateOverlapEvents(false);
	if (Far > 0.f) { C->SetCullDistances(int32(Far * 70.f), int32(Far * 100.f)); C->SetAffectDistanceFieldLighting(false); }
	C->SetWorldPositionOffsetDisableDistance(FMath::Max(1, int32(Sway * 100.f))); C->ShadowCacheInvalidationBehavior = EShadowCacheInvalidationBehavior::Static;      // swaying grass must not redraw every shadow
	C->AddInstances(Where, false, true); C->RegisterComponent();
}

void FStrandField::Open(AActor* InOwner, TArray<TObjectPtr<UObject>>& InKeep)
{
	Owner = InOwner; Keep = &InKeep; const double Start = FPlatformTime::Seconds();
	Light(); Ground(); Bridge(); Things(); Wreckage(); Growth(); Burn(); Frame(TideLow, FVector::ZeroVector, 0.f);
	UE_LOG(LogStrandField, Display, TEXT("The field took %.2f s to set out"), FPlatformTime::Seconds() - Start);
}
void FStrandField::Frame(float Tide, const FVector& Eye, float Now)
{
	if (FMath::Abs(Tide - LastTide) >= 0.0005f) { LastTide = Tide; for (UMaterialInstanceDynamic* M : Tidal) M->SetScalarParameterValue(TEXT("Tide"), Tide); }
	for (FSheet& S : Sheets)
	{
		const FVector To = (Eye - S.Foot).GetSafeNormal2D(); if (To.IsNearlyZero()) continue;
		const FVector Right(To.Y, -To.X, 0.f); if (S.bLeans && FMath::Abs(Right.X) > 0.2f) S.bMirror = Right.X < 0.f;      // the wind blows towards +x, whichever side it is seen from
		const float Side = S.bMirror ? -1.f : 1.f, Off = (0.5f - S.FootAt) * S.Wide * Side; const FQuat Turn = FRotationMatrix::MakeFromXY(Right, FVector::DownVector).ToQuat();
		S.Plane->SetWorldTransform(FTransform(Turn, S.Foot + Right * (Off * 100.f) + FVector(0, 0, S.Tall * 50.f), FVector(S.Wide * Side, S.Tall, 1.f)));
	}
	for (const FGlow& G : Glows) G.Lamp->SetIntensity(G.Strength * (0.8f + 0.2f * FMath::PerlinNoise1D(Now * 5.f + G.Seed)));
}
bool FStrandField::View(FVector& Eye, FVector& Look, float& Fov) const
{
	static const int32 Which = [] { int32 N = 0; FParse::Value(FCommandLine::Get(), TEXT("StrandView="), N); return N; }();
	// where the camera stands, how far above the ground, and what it looks at: metres in battle axes
	struct FSpot { float X, Z, Up, ToX, ToY, ToZ, Fov; }; static const FSpot Spots[5] = {{66, 236, 2.f, -10, 7, 60, 68}, {-92, -286, 2.2f, -38, 12, -170, 66}, {-19, 44, 1.7f, 4, 6, 110, 74}, {-190, 60, 24.f, 20, 2, 60, 62}, {-34, -128, 1.8f, 6, 8, 20, 68}};
	if (Which < 1 || Which > 5) return false; const FSpot& S = Spots[Which - 1];
	Eye = ToUnreal(S.X, HeightAt(S.X, S.Z) + S.Up, S.Z); Look = (ToUnreal(S.ToX, S.ToY, S.ToZ) - Eye).GetSafeNormal(); Fov = S.Fov; return true;
}

// ---------------------------------------------------------------- sky, light and air
void FStrandField::Light()
{
	// a low sun under a storm: warm from the sea, cold from everywhere else
	UDirectionalLightComponent* Sun = Make<UDirectionalLightComponent>(); Sun->SetWorldRotation(SunTurn); Sun->SetIntensity(9.f); Sun->SetLightColor(FLinearColor(1.f, 0.73f, 0.47f)); Sun->SetLightSourceAngle(1.2f); Sun->SetEnableLightShaftBloom(true); Sun->SetBloomScale(0.12f); Sun->SetVolumetricScatteringIntensity(1.6f); Sun->RegisterComponent();
	if (UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")))
	{
		UStaticMeshComponent* Dome = Make<UStaticMeshComponent>(); Dome->SetStaticMesh(Ball); Dome->SetMaterial(0, StrandAssets::Material(TEXT("M_FieldSky"))); Dome->SetWorldScale3D(FVector(60000.f)); Dome->SetCollisionEnabled(ECollisionEnabled::NoCollision); Dome->SetCastShadow(false); Dome->SetAffectDistanceFieldLighting(false); Dome->SetAffectDynamicIndirectLighting(false); Dome->RegisterComponent();
	}
	USkyLightComponent* Sky = Make<USkyLightComponent>(); Sky->bRealTimeCapture = true; Sky->SetIntensity(1.15f); Sky->RegisterComponent();
	UExponentialHeightFogComponent* Fog = Make<UExponentialHeightFogComponent>(); Fog->SetWorldLocation(ToUnreal(0, 1.f, 0));
	Fog->SetFogDensity(0.013f); Fog->SetFogHeightFalloff(0.08f); Fog->SetSecondFogDensity(0.008f); Fog->SetSecondFogHeightFalloff(0.6f);      // the second lies on the ground and is half gone at about 17 m
	 Fog->SetFogMaxOpacity(0.94f);
	Fog->SetFogInscatteringColor(FLinearColor(0.17f, 0.21f, 0.26f)); Fog->SetDirectionalInscatteringColor(FLinearColor(1.5f, 0.86f, 0.42f)); Fog->SetDirectionalInscatteringExponent(7.f); Fog->SetDirectionalInscatteringStartDistance(6000.f);
	Fog->SetVolumetricFog(true); Fog->SetVolumetricFogScatteringDistribution(0.55f); Fog->SetVolumetricFogExtinctionScale(1.5f); Fog->SetVolumetricFogDistance(14000.f); Fog->RegisterComponent();

	UPostProcessComponent* Post = Make<UPostProcessComponent>(); Post->bUnbound = true; FPostProcessSettings& P = Post->Settings;
	P.bOverride_BloomIntensity = true; P.BloomIntensity = 0.55f; P.bOverride_VignetteIntensity = true; P.VignetteIntensity = 0.42f; P.bOverride_FilmGrainIntensity = true; P.FilmGrainIntensity = 0.1f; P.bOverride_MotionBlurAmount = true; P.MotionBlurAmount = 0.25f;
	P.bOverride_AutoExposureMinBrightness = true; P.AutoExposureMinBrightness = -1.f; P.bOverride_AutoExposureMaxBrightness = true; P.AutoExposureMaxBrightness = 3.f; P.bOverride_AutoExposureBias = true; P.AutoExposureBias = 0.25f;      // in EV100, to suit a sun of 9 lux
	P.bOverride_AmbientOcclusionIntensity = true; P.AmbientOcclusionIntensity = 0.55f; P.bOverride_ColorContrastShadows = true; P.ColorContrastShadows = FVector4(1.f, 1.f, 1.f, 1.06f); P.bOverride_ColorSaturation = true; P.ColorSaturation = FVector4(1.f, 1.f, 1.f, 0.94f);
	P.bOverride_ColorGainShadows = true; P.ColorGainShadows = FVector4(0.95f, 1.f, 1.07f, 1.f); P.bOverride_ColorGainHighlights = true; P.ColorGainHighlights = FVector4(1.05f, 1.f, 0.94f, 1.f); Post->RegisterComponent();
}

// ---------------------------------------------------------------- the land and the sea
void FStrandField::Ground()
{
	auto Tide = [this](const TCHAR* Name) { UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(Name), Owner); Keep->Add(M); Tidal.Add(M); return M; };
	auto Place = [this](UStaticMesh* Mesh, UMaterialInterface* Material) { UStaticMeshComponent* C = Make<UStaticMeshComponent>(); C->SetStaticMesh(Mesh); if (Material) C->SetMaterial(0, Material); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); return C; };
	UMaterialInterface* Land = Tide(TEXT("M_FieldGround"));
	for (int32 J = 0; J < 8; ++J) for (int32 I = 0; I < 12; ++I) if (UStaticMesh* M = Piece(FString::Printf(TEXT("Ground_%d_%d"), I, J))) Place(M, Land)->RegisterComponent();
	if (UStaticMesh* M = Piece(TEXT("GroundFar"))) Place(M, Land)->RegisterComponent();
	if (UStaticMesh* M = Piece(TEXT("Sea"))) { UStaticMeshComponent* C = Place(M, Tide(TEXT("M_FieldWater"))); C->SetCastShadow(false); C->SetAffectDistanceFieldLighting(false); C->SetBoundsScale(1.1f); C->RegisterComponent(); }
	// what falling bodies land on
	for (int32 J = 0; J < 4; ++J) for (int32 I = 0; I < 5; ++I) if (UStaticMesh* M = Piece(FString::Printf(TEXT("GroundSolid_%d_%d"), I, J)))
	{
		UStaticMeshComponent* C = Place(M, nullptr); C->SetHiddenInGame(true); C->SetCastShadow(false); C->SetAffectDistanceFieldLighting(false); C->SetAffectDynamicIndirectLighting(false); C->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics); C->SetCollisionObjectType(ECC_WorldStatic); C->SetCollisionResponseToAllChannels(ECR_Block); C->RegisterComponent();
	}
}

// ---------------------------------------------------------------- the sea-bridge: a pier every 24 m, with a span between two whole piers unless it has fallen
void FStrandField::Bridge()
{
	const TSet<int32> Fallen = {-8, -7, -1, 0, 8, 9, 10, 15, 19, 20, 22}; FRandomStream R(5); const int32 K0 = FMath::CeilToInt(BridgeZ0 / BridgeStep), K1 = FMath::FloorToInt(BridgeZ1 / BridgeStep);
	TArray<FTransform> Pier, PierBroken, Span, SpanBroken, Rubble[2];
	auto Turned = [](float X, float Y, float Z, float Heading) { return FTransform(FRotator(0.f, Turns(Heading), 0.f), ToUnreal(X, Y, Z)); };
	for (int32 K = K0; K <= K1; ++K)
	{
		const float Z = K * BridgeStep; const bool bNext = K < K1 && !Fallen.Contains(K), bLast = K > K0 && !Fallen.Contains(K - 1), bFlip = R.FRand() < 0.5f;
		(bNext || bLast ? Pier : PierBroken).Add(Turned(0, 0, Z, bFlip ? UE_PI : 0.f)); if (K == K1) continue;
		if (bNext) { Span.Add(Turned(0, 0, Z + 12.f, bFlip ? UE_PI : 0.f)); continue; }
		if (bLast) SpanBroken.Add(Turned(0, 0, Z + 12.f, 0.f)); else if (K + 1 < K1 && !Fallen.Contains(K + 1) && R.FRand() < 0.6f) SpanBroken.Add(Turned(0, 0, Z + 12.f, UE_PI));
		for (int32 Q = 0; Q < 2; ++Q) { const float X = R.FRandRange(-3.f, 3.f), RZ = Z + 7.5f + Q * 8.5f; Rubble[Q].Add(On(X, RZ, R.FRand() * UE_TWO_PI, R.FRandRange(0.85f, 1.2f), 0.25f)); }
	}
	Many(TEXT("pier"), Pier); Many(TEXT("pier_broken"), PierBroken); Many(TEXT("span"), Span); Many(TEXT("span_broken"), SpanBroken); Many(TEXT("rubble_a"), Rubble[0]); Many(TEXT("rubble_b"), Rubble[1]);
}

// ---------------------------------------------------------------- everything men walk around, and rock beyond the fight
void FStrandField::Things()
{
	FRandomStream R(11); TArray<FTransform> Tower, Wall, WreckLong, WreckRibs, Rock[4], Cobble[6], Engine, Wagon, Stakes; int32 Carts = 0;
	for (const FSolid& S : Solids())
	{
		const FTransform T = On(S.X, S.Z, S.Yaw);
		switch (S.Kind)
		{
		case ESolid::Tower: Tower.Add(T); break;
		case ESolid::Wall: Wall.Add(T); break;
		case ESolid::WreckLong: WreckLong.Add(T); Fires.Add({T.GetLocation() + FVector(0, 0, 20), 3.4f, 45.f, true}); break;
		case ESolid::WreckRibs: WreckRibs.Add(T); break;
		case ESolid::Rock: Rock[R.RandHelper(4)].Add(On(S.X, S.Z, S.Yaw, S.Size * 1.15f, S.Size * 0.12f)); break;
		case ESolid::Engine: Engine.Add(T); break;
		case ESolid::Wagon: Wagon.Add(On(S.X, S.Z, S.Yaw, 1.f, 0.05f, true)); if (++Carts % 2) Fires.Add({T.GetLocation() + FVector(0, 0, 70), 2.4f, 18.f, false}); break;
		case ESolid::Stakes: Stakes.Add(On(S.X, S.Z, S.X > 0 ? 0.f : UE_PI, 1.f, 0.1f)); break;
		}
		UBoxComponent* Box = Make<UBoxComponent>(); Box->SetBoxExtent(FVector(S.HalfX, S.HalfZ, S.Kind == ESolid::Tower ? 9.f : S.Kind == ESolid::Rock ? S.Size * 0.8f : 1.1f) * 100.f); Box->SetWorldTransform(T); Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics); Box->SetCollisionObjectType(ECC_WorldStatic); Box->SetCollisionResponseToAllChannels(ECR_Block); Box->SetGenerateOverlapEvents(false); Box->RegisterComponent();
	}
	// boulders under the headlands, and stacks standing out in the sea
	for (int32 I = 0; I < 420; ++I) { const float Side = R.FRand() < 0.5f ? -1.f : 1.f, X = Side * R.FRandRange(840.f, 1080.f), Z = R.FRandRange(-420.f, 560.f); const FGroundMix G = GroundMix(X, Z); if (G.Turf > 0.3f && R.FRand() < 0.8f) continue; const float S = 0.8f + 4.5f * FMath::Pow(R.FRand(), 3.f); Rock[R.RandHelper(4)].Add(On(X, Z, R.FRand() * UE_TWO_PI, S, S * 0.2f)); }
	const float Stacks[9][4] = {{-640, 720, 30, 0}, {-760, 690, 20, 1}, {-560, 860, 15, 3}, {720, 700, 26, 1}, {830, 780, 38, 0}, {610, 900, 14, 3}, {-1050, 980, 46, 1}, {1180, 1150, 52, 3}, {-300, 1500, 24, 0}};
	for (const auto& S : Stacks) Rock[int32(S[3])].Add(FTransform(FRotator(0.f, R.FRand() * 360.f, 0.f), ToUnreal(S[0], -8.f, S[1]), FVector(S[2], S[2], S[2] * 1.5f)));
	// stones on the shingle and shed from the causeway
	// They lie in drifts, as the sea sorts them: one or two big ones, a skirt of smaller, and bare ground between. Most are half buried.
	for (int32 D = 0; D < 44000; ++D)
	{
		const float CX = R.FRandRange(-620.f, 620.f), CZ = R.FRandRange(-60.f, 420.f); if (R.FRand() > GroundMix(CX, CZ).Shingle) continue;
		const float Big = 0.13f + 0.42f * FMath::Pow(R.FRand(), 2.f), Long = R.FRandRange(1.f, 6.f), Turn = R.FRandRange(-0.5f, 0.5f); const int32 Count = 3 + int32(34.f * FMath::Square(R.FRand()));
		for (int32 I = 0; I < Count; ++I)
		{
			const float A = R.FRand() * UE_TWO_PI, Out = I ? FMath::Sqrt(-FMath::Loge(1.f - 0.97f * R.FRand())) : 0.f, U = FMath::Cos(A) * Out * Long, V = FMath::Sin(A) * Out * (0.5f + Long * 0.25f), X = CX + U * FMath::Cos(Turn) - V * FMath::Sin(Turn), Z = CZ + U * FMath::Sin(Turn) + V * FMath::Cos(Turn);
			if (GroundMix(X, Z).Shingle < 0.12f) continue; const float S = I ? FMath::Max(0.05f, Big * R.FRandRange(0.25f, 0.95f) / (1.f + Out * 0.35f)) : Big;
			FTransform T = On(X, Z, R.FRand() * UE_TWO_PI, S, S * R.FRandRange(-0.1f, 0.34f), true); T.SetRotation(T.GetRotation() * FQuat(R.GetUnitVector(), R.FRandRange(0.f, 0.6f))); T.SetScale3D(FVector(S * R.FRandRange(0.7f, 1.3f), S * R.FRandRange(0.7f, 1.3f), S * R.FRandRange(0.6f, 1.2f))); Cobble[R.RandHelper(6)].Add(T);
		}
	}
	Many(TEXT("tower"), Tower); Many(TEXT("wall"), Wall); Many(TEXT("wreck_long"), WreckLong); Many(TEXT("wreck_ribs"), WreckRibs); Many(TEXT("engine"), Engine); Many(TEXT("wagon"), Wagon); Many(TEXT("stakes"), Stakes);
	const TCHAR* Rocks[4] = {TEXT("rock_a"), TEXT("rock_b"), TEXT("rock_c"), TEXT("rock_d")}; for (int32 I = 0; I < 4; ++I) Many(Rocks[I], Rock[I]);
	const TCHAR* Cobbles[6] = {TEXT("cobble_a"), TEXT("cobble_b"), TEXT("cobble_c"), TEXT("cobble_d"), TEXT("cobble_e"), TEXT("cobble_f")}; for (int32 I = 0; I < 6; ++I) Many(Cobbles[I], Cobble[I], 200.f);
}

// ---------------------------------------------------------------- what the morning's fighting has left lying about
void FStrandField::Wreckage()
{
	FRandomStream R(23); const TCHAR* Names[9] = {TEXT("shield_teal"), TEXT("shield_rust"), TEXT("shield_split"), TEXT("spear"), TEXT("spear"), TEXT("helmet"), TEXT("sword"), TEXT("barrel"), TEXT("driftwood")}; const float Share[9] = {0.12f, 0.16f, 0.1f, 0.2f, 0.18f, 0.12f, 0.1f, 0.01f, 0.01f}; TArray<FTransform> Lies[9];
	for (int32 I = 0; I < 5200; ++I)
	{
		// it lies in drifts, thickest where the lines met
		const float X = R.FRandRange(-1.f, 1.f) * R.FRandRange(20.f, 230.f), Z = R.FRandRange(-330.f, 340.f); if (std::abs(X) < 6.f && PierExists(FMath::RoundToInt(Z / BridgeStep))) continue;
		if (FMath::PerlinNoise2D(FVector2D(X, Z) * 0.031f) < R.FRandRange(-0.1f, 0.55f)) continue;
		float Pick = R.FRand(); int32 K = 0; while (K < 8 && (Pick -= Share[K]) > 0.f) ++K;
		FTransform T = On(X, Z, R.FRand() * UE_TWO_PI, 1.f, K == 3 || K == 4 ? 0.f : 0.015f, true); const float Tip = K < 3 ? R.FRandRange(-24.f, 24.f) : 0.f;
		if (K == 3 && R.FRand() < 0.4f) T.SetRotation(T.GetRotation() * FQuat(FRotator(0.f, 0.f, R.FRandRange(-75.f, -50.f))));      // driven into the ground
		else if (K == 6) { if (R.FRand() < 0.35f) T.SetRotation(T.GetRotation() * FQuat(FRotator(R.FRandRange(-20.f, 20.f), 0.f, R.FRandRange(-20.f, 20.f)))); else { T.SetRotation(T.GetRotation() * FQuat(FRotator(90.f, 0.f, 0.f))); T.AddToTranslation(FVector(0, 0, 3.f)); } }
		else T.SetRotation(T.GetRotation() * FQuat(FRotator(Tip, 0.f, Tip * 0.6f))); Lies[K].Add(T);
	}
	Lies[3].Append(Lies[4]); Lies[4].Reset(); for (int32 K = 0; K < 9; ++K) Many(Names[K], Lies[K], K < 7 ? 160.f : 0.f);
	TArray<FTransform> Standards[2];
	for (int32 I = 0; I < 26; ++I) { const int32 S = I & 1; const float X = (S ? 1.f : -1.f) * R.FRandRange(-60.f, 340.f), Z = R.FRandRange(-310.f, 290.f); if (std::abs(X) < 9.f) continue; FTransform T = On(X, Z, R.FRand() * UE_TWO_PI); T.SetRotation(T.GetRotation() * FQuat(FRotator(R.FRandRange(-24.f, 24.f), 0.f, R.FRandRange(-24.f, 24.f)))); Standards[S].Add(T); }
	Many(TEXT("standard_teal"), Standards[0], 0.f, true, 120.f); Many(TEXT("standard_rust"), Standards[1], 0.f, true, 120.f);
}

// ---------------------------------------------------------------- what grows: marram on the dunes and the mound, salt turf on the marsh, reeds by its pools
void FStrandField::Growth()
{
	FRandomStream R(37); TArray<FTransform> Marram[2], Salt, Reeds;
	auto Grow = [&](TArray<FTransform>& To, float X, float Z, float Size) { To.Add(On(X, Z, R.FRand() * UE_TWO_PI, Size * R.FRandRange(0.75f, 1.25f), 0.02f, true)); };
	for (int32 I = 0; I < 520000; ++I)
	{
		const float X = R.FRandRange(-560.f, 560.f), Z = R.FRandRange(-600.f, -60.f), P = FMath::PerlinNoise2D(FVector2D(X, Z) * 0.09f); if (Z < -470.f && R.FRand() < 0.35f) continue;
		const FGroundMix G = GroundMix(X, Z); const float Over = HeightAt(X, Z) - WaterTable(X, Z);
		if (Over > 0.02f && Over < 0.5f && Z < -110.f && P > 0.22f && G.Churn < 0.4f) { if (R.FRand() < 0.4f) Grow(Reeds, X, Z, 1.f); continue; }
		if (G.Turf < 0.25f + R.FRand() * 0.6f || G.Churn > Bare + R.FRand() * 0.4f) continue;
		const bool bDune = Z < -400.f || FMath::Square(X - MoundX) + FMath::Square(Z - MoundZ) < 80.f * 80.f; if (bDune ? P > -0.15f && R.FRand() < 0.6f : P > 0.38f && R.FRand() < 0.4f) Grow(Marram[R.RandHelper(2)], X, Z, bDune ? 1.f : 0.7f); else if (!bDune) Grow(Salt, X, Z, 1.f);
	}
	UE_LOG(LogStrandField, Display, TEXT("%d clumps of marram, %d of salt turf, %d of reeds"), Marram[0].Num() + Marram[1].Num(), Salt.Num(), Reeds.Num());
	Many(TEXT("marram_a"), Marram[0], 210.f, true, 35.f); Many(TEXT("marram_b"), Marram[1], 210.f, true, 35.f); Many(TEXT("saltgrass"), Salt, 75.f, false, 20.f); Many(TEXT("reeds"), Reeds, 210.f, true, 35.f);
}

// ---------------------------------------------------------------- what is still burning
void FStrandField::Burn()
{
	// and the camps far behind each army, which make the field feel larger than the fight
	for (const FVector& P : {FVector(-520, 0, -250), FVector(-610, 0, 40), FVector(560, 0, -190), FVector(690, 0, -60), FVector(470, 0, -330)}) Fires.Add({ToUnreal(float(P.X), HeightAt(float(P.X), float(P.Z)), float(P.Z)), 0.f, 95.f, true});
	UStaticMesh* Flat = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")); if (!Flat) return; FRandomStream R(41);
	auto Hang = [&](const TCHAR* Material, const FVector& Foot, float Wide, float Tall, float FootAt, bool bLeans, float Strength)
	{
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(Material), Owner); Keep->Add(M); M->SetScalarParameterValue(TEXT("Offset"), R.FRand()); M->SetScalarParameterValue(TEXT("Strength"), Strength); if (Tall > 60.f) M->SetScalarParameterValue(TEXT("Speed"), 0.07f);
		UStaticMeshComponent* C = Make<UStaticMeshComponent>(); C->SetStaticMesh(Flat); C->SetMaterial(0, M); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(false); C->SetAffectDistanceFieldLighting(false); C->SetAffectDynamicIndirectLighting(false); C->SetTranslucentSortPriority(bLeans ? 0 : 1); C->RegisterComponent();
		Sheets.Add({C, Foot, Wide, Tall, FootAt, bLeans, false});
	};
	for (const FFire& F : Fires)
	{
		Hang(F.bDark ? TEXT("M_FxSmokeColumn") : TEXT("M_FxSmokeWisp"), F.Foot, F.Smoke * 0.5f, F.Smoke, 0.23f, true, F.Smoke > 60.f ? 0.7f : 0.92f); if (F.Flame <= 0.f) continue;
		for (int32 I = 0; I < 3; ++I) { const float H = F.Flame * R.FRandRange(0.6f, 1.1f); Hang(TEXT("M_FxStandingFire"), F.Foot + FVector(R.FRandRange(-1.f, 1.f), R.FRandRange(-1.f, 1.f), 0.f) * F.Flame * 45.f - FVector(0, 0, H * 5.f), H, H, 0.5f, false, 1.f); }
		UPointLightComponent* L = Make<UPointLightComponent>(); L->SetWorldLocation(F.Foot + FVector(0, 0, F.Flame * 50.f)); L->SetIntensityUnits(ELightUnits::Candelas); L->SetLightColor(FLinearColor(1.f, 0.42f, 0.12f)); L->SetAttenuationRadius(F.Flame * 600.f); L->SetSourceRadius(F.Flame * 25.f); L->SetCastShadows(false); L->SetVolumetricScatteringIntensity(1.5f); L->MaxDrawDistance = 26000.f; L->MaxDistanceFadeRange = 5000.f; L->RegisterComponent(); Glows.Add({L, F.Flame * 16.f, R.FRand() * 90.f});
	}
}
