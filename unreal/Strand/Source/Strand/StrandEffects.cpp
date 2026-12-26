#include "StrandEffects.h"
#include "Core/StrandContact.h"
#include "Components/DecalComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "StrandAssets.h"
#include "StrandField.h"

#if __has_include("Core/StrandCloud.h")
#include "Core/StrandCloud.h"
#else      // until the clouds are merged: clear air
namespace Strand { static float CloudBetween(const FVec&, const FVec&, float) { return 0.f; } }
#endif

using namespace Strand;

static TAutoConsoleVariable<float> CVarHaze(TEXT("Strand.Haze"), 1.f, TEXT("How thick the battle's dust, smoke and ground mist are. 0 none, 1 as made, 2 twice as dense."));

namespace
{
const TCHAR* SheetMaterials[] = {TEXT("M_FxSmoke"), TEXT("M_FxSmoke"), TEXT("M_FxFire"), TEXT("M_FxDrop"), TEXT("M_FxSpark")};      // in the order of ESheet
const FLinearColor LightColour[2] = {FLinearColor(1.f, .54f, .16f), FLinearColor(1.f, 0.42f, 0.12f)};
constexpr float LightCandela = 900.f, ArrowHalf = 0.0045f;      // half the thickness of a shaft
const FTransform Parked(FQuat::Identity, FVector(0, 0, -1e5), FVector::ZeroVector);

FVector Way(const FVec& V) { return FVector(V.X, V.Z, V.Y); }      // the battle's axes to Unreal's, still in metres
FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }

UStaticMesh* CardMesh(UObject* Outer, UMaterialInterface* Material)
{
	TArray<TArray<FStrandVertex>> V; TArray<TArray<uint32>> I; TArray<FStrandVertex>& Out = V.AddDefaulted_GetRef(); for (int32 K = 0; K < 4; ++K) { FStrandVertex Q{}; Q.UV = FVector2f(K & 1, K >> 1); Q.P = FVector3f(Q.UV.X - 0.5f, 0.f, Q.UV.Y - 0.5f); Q.N = FVector3f(0, 1, 0); Q.Shade = 1.f; Out.Add(Q); } I.Add({0, 2, 1, 1, 2, 3});
	UStaticMesh* M = StrandAssets::BuildMesh(Outer, V, I, Material);
	// the material carries each card anywhere on the field from here, so the mesh has to count as being everywhere
	const FVector Field(HalfW * 110.f, HalfD * 130.f, 45000.f); M->SetPositiveBoundsExtension(Field); M->SetNegativeBoundsExtension(Field); M->CalculateExtendedBounds(); return M;
}

// An oak shard, one metre long before scaling. Hard edges and two uneven
// points catch light as it spins. All the broken boards share one mesh.
UStaticMesh* SplinterMesh(UObject* Outer, UMaterialInterface* Wood)
{
	TArray<TArray<FStrandVertex>> V;
	TArray<TArray<uint32>> I;
	auto& Vertices = V.AddDefaulted_GetRef();
	auto& Indices = I.AddDefaulted_GetRef();
	auto Face = [&](FVector3f A, FVector3f B, FVector3f C, float Shade)
	{
		const FVector3f Normal = FVector3f::CrossProduct(B-A, C-A).GetSafeNormal();
		for (const FVector3f& P : {A,B,C})
		{
			FStrandVertex Q{};
			Q.P = P;
			Q.N = Normal;
			Q.UV = FVector2f(P.X+.5f, (P.Y+P.Z)*.16f);
			Q.Shade = Shade;
			Indices.Add(Vertices.Add(Q));
		}
	};
	const FVector3f End[] = {{-.46f,-.5f,-.3f},{-.37f,.5f,-.3f},{-.48f,.5f,.3f},{-.43f,-.5f,.3f}};
	const FVector3f Tip[] = {{.5f,-.36f,-.17f},{.18f,.28f,-.22f},{.41f,.34f,.21f},{.32f,-.41f,.18f}};
	for (int32 A = 0; A < 4; ++A)
	{
		const int32 B = (A+1)%4;
		Face(End[A],End[B],Tip[B],.62f);
		Face(End[A],Tip[B],Tip[A],.62f);
	}
	Face(End[0],End[2],End[1],.36f);
	Face(End[0],End[3],End[2],.36f);
	Face(Tip[0],Tip[1],Tip[2],1.f);
	Face(Tip[0],Tip[2],Tip[3],.87f);
	return StrandAssets::BuildMesh(Outer, V, I, Wood);
}
// 0.8 m, pointing along the battle's y: a shaft, a head and three feathers. The whole number in UV.x tells the material which.
// Bare is only the shaft, a stroke for arrows so far away that head and feathers are smaller than a pixel.
UStaticMesh* ArrowMesh(UObject* Outer, UMaterialInterface* Material, bool bBare = false)
{
	TArray<TArray<FStrandVertex>> V; TArray<TArray<uint32>> I; TArray<FStrandVertex>& Out = V.AddDefaulted_GetRef(); TArray<uint32>& Idx = I.AddDefaulted_GetRef();
	auto Add = [&](float X, float Y, float Z, const FVector3f& N, float Part, float Along) { FStrandVertex Q{}; Q.P = FVector3f(X, Y, Z); Q.N = N; Q.UV = FVector2f(Part + 0.5f, Along); Q.Shade = 1.f; return uint32(Out.Add(Q)); };
	auto Tube = [&](float Y0, float R0, float Y1, float R1, float Part) { constexpr int32 Sides = 5; const uint32 First = Out.Num(); for (int32 K = 0; K <= Sides; ++K) { const float A = K * UE_TWO_PI / Sides, S = FMath::Sin(A), C = FMath::Cos(A); Add(S * R0, Y0, C * R0, FVector3f(S, 0, C), Part, 0.f); Add(S * R1, Y1, C * R1, FVector3f(S, 0, C), Part, 1.f); } for (uint32 K = 0; K < Sides; ++K) { const uint32 A = First + K * 2; Idx.Append({A, A + 1, A + 2, A + 2, A + 1, A + 3}); } };
	if (bBare) { Tube(-0.4f, ArrowHalf * 0.4f, 0.1f, ArrowHalf, 0); Tube(0.1f, ArrowHalf, 0.4f, ArrowHalf, 0); return StrandAssets::BuildMesh(Outer, V, I, Material); }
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
	Fx.Town.Build(StrandField::Homes());
	Owner = InOwner; FVector Sun(-0.63, 0.74, 0.22); if (const UDirectionalLightComponent* L = Owner->FindComponentByClass<UDirectionalLightComponent>()) Sun = -L->GetForwardVector();
	if (auto* Wood = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Strand/Town/M_KitWood.M_KitWood")))
	{
		UStaticMesh* Mesh = SplinterMesh(Owner, Wood);
		Keep.Add(Mesh);
		Splinters = Pool(Mesh, Wood, FFx::MaxTimber, 0);
		Splinters->SetVisibility(false);
		TimberPoses.Reserve(FFx::MaxTimber);
	}
	for (int32 S = 0; S < Sheets; ++S)
	{
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(StrandAssets::Material(SheetMaterials[S]), Owner); M->SetVectorParameterValue(TEXT("Sun"), FLinearColor(Sun)); UStaticMesh* Mesh = CardMesh(Owner, M); Keep.Add(M); Keep.Add(Mesh); Skins[S] = M;
		Cards[S] = Pool(Mesh, M, FFx::Room[S], Floats); Cards[S]->SetTranslucentSortPriority(10 + S); TArray<float> Never; Never.SetNumZeroed(Floats); Never[6] = -1e6f; Never[7] = 1.f; for (int32 I = 0; I < FFx::Room[S]; ++I) Cards[S]->SetCustomData(I, Never, I == FFx::Room[S] - 1);      // born long ago, so not drawn
	}
	UMaterialInterface* Skin = StrandAssets::Material(TEXT("M_FxArrow")); UStaticMesh* Arrow = ArrowMesh(Owner, Skin); Keep.Add(Arrow); Flying = Pool(Arrow, Skin, FBattle::MaxArrows, 0); Stuck = Pool(Arrow, Skin, MaxStuck, 0); Shafts.Init(Parked, FBattle::MaxArrows);
	UStaticMesh* Stroke = ArrowMesh(Owner, Skin, true); Keep.Add(Stroke); Streaks = Pool(Stroke, Skin, FBattle::MaxArrows, 0); Strokes.Init(Parked, FBattle::MaxArrows);
	for (int32 I = 0; I < FFx::MaxGlows; ++I) { UPointLightComponent* L = NewObject<UPointLightComponent>(Owner); L->SetMobility(EComponentMobility::Movable); L->SetupAttachment(Owner->GetRootComponent()); L->SetIntensityUnits(ELightUnits::Candelas); L->SetCastShadows(false); L->SetSourceRadius(120.f); L->SetVisibility(false); L->RegisterComponent(); Lights.Add(L); }
	for (int32 K = 0; K < 2; ++K) for (int32 I = 0; I < (K ? MaxBlood : MaxMarks); ++I)
	{
		FMark M; M.Skin = UMaterialInstanceDynamic::Create(StrandAssets::Material(TEXT("M_FxScorch")), Owner); M.Skin->SetScalarParameterValue(TEXT("Blood"), float(K)); Keep.Add(M.Skin); UDecalComponent* D = M.Decal = NewObject<UDecalComponent>(Owner); D->SetMobility(EComponentMobility::Movable); D->SetupAttachment(Owner->GetRootComponent()); D->SetDecalMaterial(M.Skin); D->SetFadeScreenSize(K ? 0.012f : 0.004f); D->SetSortOrder(K); D->SetVisibility(false); D->RegisterComponent(); Marks[K].Add(M);
	}
}
void FStrandEffects::Reset()
{
	Impacts.Reset(); bGuarded = false; Scatter = Strand::FRandom{51731};
	Fx.Reset(); Fx.Now += 60.f;      // everything still in the air is long over in the new battle
	if (Splinters) Splinters->SetVisibility(false);
	if (!Owner) return; for (TArray<FMark>& Kind : Marks) for (FMark& M : Kind) { M.Until = 0; M.Decal->SetVisibility(false); }
	NextStuck = 0; TArray<FTransform> None; None.Init(Parked, MaxStuck); Stuck->BatchUpdateInstancesTransforms(0, None, true, true, true);
}
void FStrandEffects::DrawTimber()
{
	if (!Splinters) return;
	if (Fx.Timber.empty())
	{
		if (Splinters->IsVisible()) Splinters->SetVisibility(false);
		return;
	}
	TimberPoses.Reset();
	for (const auto& T : Fx.Timber)
	{
		const float Age = Fx.Now - T.Birth;
		const float Turn = Age * T.Spin;
		const float Fade = FMath::Min(1.f, (T.Life - Age) * 8.f);
		TimberPoses.Emplace(FRotator(85.f + Turn, T.Yaw + Turn*.28f, Turn*.76f),
			At(T.Position(Age)), FVector(T.Length, T.Width, T.Width)*Fade);
	}
	while (TimberPoses.Num() < FFx::MaxTimber) TimberPoses.Add(Parked);
	Splinters->BatchUpdateInstancesTransforms(0, TimberPoses, true, true, true);
	if (!Splinters->IsVisible()) Splinters->SetVisibility(true);
}
void FStrandEffects::Guard(const FFighter& F)
{
	// A block is also reported as a blow. Leave one burst for both events.
	bGuarded = true;
	GuardSpot = F.Pos + Heading(F.LookYaw, F.LookPitch) * .68f + FVec{0, 1.42f, 0};
}
void FStrandEffects::Event(const FBattle& Battle, const FBattleEvent& E)
{
	const bool bClash = E.Type == EEvent::Blow && (E.Met == EMet::Shield || E.Met == EMet::Weapon);
	const bool bPlate = (E.Type == EEvent::Blow || E.Type == EEvent::ArrowHit) && E.Met == EMet::Armour;
	if ((bClash || bPlate) && FVector::DistSquared(ToUnreal(E.X,E.Y,E.Z), Eye) < 1200. * 1200.)
	{
		if (Impacts.Num()<16)
		{
			Fx.Scuff(Battle, {E.X,E.Y,E.Z}, FVec{E.VX,0,E.VZ}.Unit(), 0.f);
			auto& Queued = Impacts.Add_GetRef(E);
			if (E.Index==Battle.Player && bGuarded)
			{
				if (E.Type==EEvent::ArrowHit) Queued.Met=EMet::Shield;
				bGuarded=false;
			}
		}
		return;
	}
	Fx.Event(Battle, E, FVec{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}); if (E.Type != EEvent::ArrowStuck || !Stuck) return;
	const FVector Dir = Way({E.VX, E.VY, E.VZ}).GetSafeNormal(); Stuck->UpdateInstanceTransform(NextStuck, FTransform(FRotationMatrix::MakeFromZ(Dir).ToQuat(), ToUnreal(E.X, E.Y, E.Z) - Dir * 26.f), true, false, true); NextStuck = (NextStuck + 1) % MaxStuck; bStuckMoved = true;
}
// Only a confirmed blow emits particles. Resting against another soldier in
// the press also activates the contact solver, but shouldn't strike sparks.
void FStrandEffects::Touches(FCombatant* Actors, int32 Count)
{
	if (bGuarded)
	{
		// A deflected arrow can produce a block with no companion melee event.
		Impacts.Add(FBattleEvent{EEvent::Blow, GuardSpot.X, GuardSpot.Y, GuardSpot.Z,
			0,0,0,0,false,-1,EMet::Shield,.45f});
		bGuarded = false;
	}
	if (Impacts.IsEmpty()) return;
	auto Roll = [this](float L,float H) { return L+(H-L)*Scatter.Next(); };
	auto& Sparks = Fx.New[size_t(ESheet::Spark)];
	auto& Dust = Fx.New[size_t(ESheet::Smoke)];
	auto& Flecks = Fx.New[size_t(ESheet::Drop)];
	for (const FBattleEvent& Hit : Impacts)
	{
		FVec P{Hit.X,Hit.Y,Hit.Z};
		FVec Out = FVec{-Hit.VX,0,-Hit.VZ}.Unit();
		FVec Tangent{Out.Z,0,-Out.X};
		bool bWood = Hit.Met == EMet::Shield;
		bool bMetal = !bWood;
		const bool bPlate = Hit.Met == EMet::Armour;
		// The simulation reports the upper chest. Follow the displaced
		// equipment surface in the final pose, including first-person pitch.
		if (!bPlate) for (int32 I=0; I<Count; ++I)
		{
			FCombatant& Actor = Actors[I];
			if (Hit.Index < 0 ? !Actor.Player : Actor.Id != Hit.Index) continue;
			FContact::FBody Body{};
			Body.Init(Actor, nullptr, 0.f);
			const auto& Board = Body.Guard;
			if (Board.Board && (bWood || (Actor.Player && Actor.Role == Blade)))
			{
				// The sim identifies the defender. Find a contacting weapon
				// along the incoming line and project its end onto the board.
				FVec OnGuard = P;
				float Best = .30f*.30f;
				for (int32 J=0; J<Count; ++J)
				{
					const FCombatant& Other = Actors[J];
					if (Other.Side==Actor.Side || Other.Impact<.015f || Other.Role==Bow) continue;
					const FVec ToOther = Other.Pos-Actor.Pos;
					if (ToOther.Dot(ToOther)>12.f || (Hit.Index>=0 && ToOther.Dot(Out)<.12f)) continue;
					FContact::FBody Striker{};
					Striker.Init(Actors[J],nullptr,0.f);
					const auto& BladePart = Striker.Rod;
					const FVec Along = BladePart.B-BladePart.A;
					const float Den = Along.Dot(Board.N);
					const float Param = FMath::Abs(Den)>.005f ?
						(Board.A-BladePart.A).Dot(Board.N)/Den :
						(Board.A-BladePart.A).Dot(Along)/FMath::Max(.001f,Along.Dot(Along));
					const FVec Q = BladePart.A + Along*FMath::Clamp(Param,0.f,1.f);
					const FVec Gap = Q-Board.A;
					const float Depth = Gap.Dot(Board.N);
					const float Cost = Depth*Depth + .25f*Gap.Dot(Gap);
					if (Cost<Best) { Best=Cost; OnGuard=Q; }
				}
				const FVec D = OnGuard-Board.A;
				const float X = D.Dot(Board.X)/Board.Width, Y = D.Dot(Board.Y)/Board.Height;
				const float R = FMath::Sqrt(X*X+Y*Y);
				const float K = .965f/FMath::Max(.965f,R);
				Out = Board.N*(Out.Dot(Board.N)<0.f && Hit.Index>=0 ? -1.f : 1.f);
				Tangent = Board.X;
				P = Board.A + Board.X*(X*K*Board.Width) + Board.Y*(Y*K*Board.Height)
					+ Out*(Board.Radius*(1.f-.45f*K*K*R*R));
				bWood = true;
				bMetal = R>.87f || R<.21f; // reinforced edge or boss
			}
			else
			{
				const auto& Rod = Body.Rod;
				const FVec V = Rod.B-Rod.A;
				const float T = FMath::Clamp((P-Rod.A).Dot(V)/FMath::Max(.001f,V.Dot(V)),.04f,.985f);
				P = Rod.A + V*T + Out*Rod.Radius;
				Tangent = V.Unit();
				bMetal = Actor.Role == Blade || (Actor.Role == Spear && T>.915f);
				bWood = !bMetal;
			}
			break;
		}
		const float Energy = FMath::Clamp(Hit.Strength,.3f,1.f);
		const float Shear = Roll(0.f,1.f)<.5f ? -1.f : 1.f;
		if (bWood)
		{
			FCard C;
			C.Look=ELook::Dust; C.Birth=Fx.Now; C.At=P; C.Seed=Scatter.Next();
			C.Size0=.047f; C.Size1=.27f+.22f*Energy; C.Strength=.28f;
			C.Life=.39f; C.Drag=3.8f; C.Vel=Out*.79f + Tangent*(Shear*.55f);
			Dust.push_back(C);
			// Small dark fragments separate underneath the powder cloud.
			C.Look=ELook::Mud; C.Size0=.04f; C.Size1=.21f; C.Strength=.82f;
			C.Lift=-Gravity; C.Life=.32f; C.Drag=1.8f;
			C.Vel=Out*1.34f + Tangent*Shear + FVec{0,.68f,0};
			Flecks.push_back(C);
		}
		if (!bMetal) continue;
		const int32 N = 5+int32(Energy*(bWood ? 5.f : bPlate ? 11.f : 18.f));
		for (int32 I=0; I<N; ++I)
		{
			FCard S;
			S.At=P; S.Seed=Scatter.Next(); S.Birth=Fx.Now + Roll(.006f,.024f);
			S.Vel=(Out*Roll(.42f,2.3f) + Tangent*(Shear*Roll(-.9f,3.6f))
				+ FVec{0,Roll(-1.7f,2.5f),0})*(.5f+.66f*Energy);
			S.Size0=Roll(.006f,.015f); S.Size1=.002f;
			S.Drag=Roll(2.5f,5.f); S.Lift=-Gravity; S.Tint=Roll(.06f,.93f);
			S.Life=Roll(.105f,.295f);
			Sparks.push_back(S);
		}
	}
	Impacts.Reset();
}

// Dense fragments leave the boot quickly. The lighter powder rolls away
// underneath them and catches the crosswind. Keep the original sheet pools.
void FStrandEffects::GroundDetail(const FVec& Camera)
{
	auto& Smoke = Fx.New[size_t(ESheet::Smoke)];
	auto& Drops = Fx.New[size_t(ESheet::Drop)];
	int32 Left = 8;
	for (size_t I=0, N=Smoke.size(); I<N; ++I)
	{
		FCard C = Smoke[I];
		const bool Haze = C.Life>=4.f && C.Size0==2.f && (C.Look==ELook::Dust || C.Look==ELook::Steam);
		if (!Haze && (Left<=0 || C.Look!=ELook::Dust || C.Size0>=.5f || C.Life<.85f)) continue;
		const FVec D = C.At-Camera;
		if (!Haze && D.Dot(D)>12.f*12.f) continue;
		const float Phase = .096f*C.At.X+.031f*C.At.Z;
		const float Gust = FMath::Sin(WindTime*2.8f+Phase)+.36f*FMath::Sin(WindTime*5.7f+Phase*2.3f);
		const FVec Wind{1.6f+.93f*Gust,0,-.75f+.61f*FMath::Sin(WindTime*2.f+Phase)};
		if (Haze)
		{
			Smoke[I].Vel = C.Vel*.62f+Wind*.55f;
			Smoke[I].Lift = .035f*C.Seed;
			continue;
		}
		--Left;
		Smoke[I].Vel = C.Vel+Wind*.24f;
		Smoke[I].Strength *= .85f;

		C.Size0 *= .6f; C.Size1 *= .56f;
		C.Strength=.24f; C.Life=.47f+.24f*C.Seed; C.Drag=3.9f;
		C.Vel=C.Vel*1.4f+FVec{-.3f,.07f,.12f-.24f*C.Seed};
		C.At.Y-=.045f; C.Seed=Scatter.Next();
		Smoke.push_back(C);

		if (D.Dot(D)>36.f) continue;
		C.Look=ELook::Mud; C.Life=.24f; C.Lift=-Gravity; C.Drag=1.5f;
		C.Size0=.045f; C.Size1=.26f; C.Strength=.58f;
		C.Vel=C.Vel*1.8f+FVec{0,.66f,0};
		Drops.push_back(C);
	}
	// Close spray needs finer droplets. The distant silhouettes keep the
	// larger cards so they remain legible across the formations.
	for (FCard& C : Drops)
	{
		if (C.Size1<.40f || C.Size1>1.4f) continue;
		const FVec D = C.At-Camera;
		const float Nearness = FMath::Clamp((12.f-D.Length())*.11f,0.f,1.f);
		if (Nearness<=0.f) continue;
		C.Size0 *= 1.f-.5f*Nearness;
		C.Size1 *= 1.f-.38f*Nearness;
		C.Lift = -Gravity;
	}
}
void FStrandEffects::Leave(const FScorch& Mark)
{
	const int32 K = Mark.bBlood; FMark& M = Marks[K][NextMark[K]]; NextMark[K] = (NextMark[K] + 1) % Marks[K].Num(); const float Stay = K ? 70.f : 150.f, Half = Mark.Size * 50.f; M.Until = Mark.Birth + Stay;
	M.Skin->SetScalarParameterValue(TEXT("Birth"), Mark.Birth); M.Skin->SetScalarParameterValue(TEXT("Stay"), Stay); M.Skin->SetScalarParameterValue(TEXT("Tint"), Mark.Tint); M.Decal->DecalSize = FVector(150.f, Half, Half); M.Decal->SetWorldLocationAndRotation(At(Mark.At), FRotator(-90.f, FMath::RadiansToDegrees(Mark.Turn), 0.f)); M.Decal->SetVisibility(true); M.Decal->MarkRenderStateDirty();
}
void FStrandEffects::Arrows(const FBattle& Battle, const FVector& Look)
{
	const FBattle::FArrows& A = Battle.Arrows; int32 Used = 0, Drawn = 0; constexpr double TrueSize = 6000.0;
	for (int32 I = 0; I < FBattle::MaxArrows; ++I)
	{
		if (!A.On[I]) continue; const FVector Spot = ToUnreal(A.X[I], A.Y[I], A.Z[I]), To = Spot - Eye; const double Far = To.Size(); if (Far > 90000.0 || (Far > 600.0 && FVector::DotProduct(To, Look) < Far * 0.3)) continue;
		// The nocked first-person arrow owns the first few milliseconds of flight.
		// Avoid a second full-size fletching appearing directly in front of the eye.
		if (bBowView && A.Mine[I] && Far < 460.0 && FVector::DotProduct(To, Look) > 0.) continue;
		const FQuat Turn = FRotationMatrix::MakeFromZ(Way({A.VX[I], A.VY[I], A.VZ[I]})).ToQuat();
		// The player's own is drawn bolder and longer the farther it is, two pixels wide at least at 4K, so that he can follow it. What it hits stays the same.
		if (A.Mine[I])
		{
			const float Bold = FMath::Clamp(float(Far) * 0.01f * 0.00045f / ArrowHalf, 1.f, 9.f), Long = 1.f + FMath::Clamp((float(Far) - 800.f) / 5000.f, 0.f, 1.6f);
			if (Far <= TrueSize) Shafts[Used++] = FTransform(Turn, Spot, FVector(FMath::Min(Bold, 4.f), FMath::Min(Bold, 4.f), Long)); else Strokes[Drawn++] = FTransform(Turn, Spot, FVector(Bold, Bold, Long));
			continue;
		}
		if (Far <= TrueSize) { Shafts[Used++] = FTransform(Turn, Spot); continue; }
		// Farther off it becomes a stroke along its path, about one pixel wide at 4K, or a volley would shimmer away between the pixels.
		const float Pixel = float(Far) * 0.01f * 0.0002f / ArrowHalf, Thick = FMath::Max(1.f, FMath::Lerp(1.f, Pixel, FMath::SmoothStep(6000.f, 11000.f, float(Far)))), Long = 1.f + FMath::Clamp((float(Far) - 6000.f) / 16000.f, 0.f, 2.6f);
		Strokes[Drawn++] = FTransform(Turn, Spot, FVector(Thick, Thick, Long));
	}
	const int32 Over = FMath::Max(Drawn, WereStrokes); for (int32 I = Drawn; I < Over; ++I) Strokes[I] = Parked; WereStrokes = Drawn; if (Over) Streaks->BatchUpdateInstancesTransforms(0, MakeArrayView(Strokes.GetData(), Over), true, true, true);
	const int32 Touch = FMath::Max(Used, WereFlying); for (int32 I = Used; I < Touch; ++I) Shafts[I] = Parked; WereFlying = Used; if (Touch) Flying->BatchUpdateInstancesTransforms(0, MakeArrayView(Shafts.GetData(), Touch), true, true, true);
	if (bStuckMoved) { Stuck->MarkRenderInstancesDirty(); bStuckMoved = false; }
}
void FStrandEffects::Frame(const FBattle& Battle, const FDragon& Pale, const FDragon& Rust, const FVector& InEye, const FVector& Look, float Dt)
{
	if (!Owner) return; Eye = InEye; const FDragon* Both[2] = {&Pale, &Rust}; Fx.Thick = FMath::Clamp(CVarHaze.GetValueOnGameThread(), 0.f, 3.f); Fx.Step(Battle, Both, FVec{float(Eye.X) / 100.f, float(Eye.Z) / 100.f, float(Eye.Y) / 100.f}, FVec{float(Look.X), float(Look.Z), float(Look.Y)}, Dt);
	WindTime += Dt;
	DrawTimber();
	GroundDetail({float(Eye.X)*.01f,float(Eye.Z)*.01f,float(Eye.Y)*.01f});
	// see-through things are drawn after the cloud, so each one high up is faded by the cloud that lies in front of it
	const FVec Seen{float(Eye.X) * .01f, float(Eye.Z) * .01f, float(Eye.Y) * .01f}; constexpr float CloudFloor = 200.f;
	for (int32 S = 0; S < Sheets; ++S)
	{
		Skins[S]->SetScalarParameterValue(TEXT("Now"), Fx.Now); std::vector<FCard>& New = Fx.New[S]; bool bTouched = !New.empty();
		const auto Write = [&](int32 Slot, const FCard& C)
		{
			const float Clear = Seen.Y > CloudFloor || C.At.Y > CloudFloor ? FMath::Exp(-CloudBetween(Seen, C.At, Battle.Time)) : 1.f;
			const FVector3f P(Way(C.At)), V(Way(C.Vel)); const float D[Floats] = {P.X, P.Y, P.Z, V.X, V.Y, V.Z, C.Birth, C.Life, C.Seed, C.Size0, C.Size1, C.Floor, C.Lift, C.Drag, C.Strength * Clear, C.Tint, float(C.Look), 0.f};
			Cards[S]->SetCustomData(Slot, MakeArrayView(D, Floats), false);
		};
		// the streams of dragonfire are laid anew every frame, and once more after they have ended, to clear them
		if (S == int32(ESheet::Fire)) for (int32 J = 0; J < 2; ++J)
		{
			const FFx::FJet& Jet = Fx.Jets[J]; if (!Jet.bOn && !bJetDrawn[J]) continue;
			bJetDrawn[J] = Jet.bOn; bTouched = true; for (size_t K = 0; K < FFx::FJet::Size; ++K) Write(int32(J * FFx::FJet::Size + K), Jet.Cards[K]);
		}
		for (const FCard& C : New) Write(Fx.Place(S, C), C);
		if (bTouched) { Cards[S]->MarkRenderInstancesDirty(); New.clear(); }
	}
	for (const FScorch& M : Fx.Marks) Leave(M); Fx.Marks.clear();
	for (TArray<FMark>& Kind : Marks) for (FMark& M : Kind) if (M.Until > 0.f) { if (Fx.Now >= M.Until) { M.Until = 0; M.Decal->SetVisibility(false); } else M.Skin->SetScalarParameterValue(TEXT("Now"), Fx.Now); }
	for (int32 I = 0; I < Lights.Num(); ++I)
	{
		const bool bOn = I < int32(Fx.Glows.size()); if (Lights[I]->IsVisible() != bOn) Lights[I]->SetVisibility(bOn); if (!bOn) continue; const FGlow& G = Fx.Glows[I];
		Lights[I]->SetWorldLocation(At(G.At)); Lights[I]->SetIntensity(LightCandela * G.Power); Lights[I]->SetAttenuationRadius(G.Reach * 100.f); Lights[I]->SetLightColor(LightColour[G.Tint > 0.5f]);
	}
	Arrows(Battle, Look);
}
