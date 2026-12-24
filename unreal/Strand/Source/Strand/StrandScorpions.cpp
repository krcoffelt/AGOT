#include "StrandScorpions.h"
#include "Core/StrandCloud.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace Strand;

namespace
{
constexpr float BoltLong = 3.9f, Groove = 0.215f, Tooth = 0.5f;      // metres, how far the bolt lies over the pivot, and radians of the wheel between two clacks of the pawl
const TCHAR* Clips[] = {TEXT("Idle"), TEXT("WindL"), TEXT("WindR"), TEXT("Aim"), TEXT("Carry"), TEXT("Load"), TEXT("Fall")};      // in the order of ECrew

FVector At(const FVec& V) { return ToUnreal(V.X, V.Y, V.Z); }
FVector Way(const FVec& V) { return FVector(V.X, V.Z, V.Y); }
// for a mesh that points along +Y with +Z up
FQuat Along(const FVec& Ahead, const FVec& Up) { return FRotationMatrix::MakeFromYZ(Way(Ahead), Way(Up)).ToQuat(); }
FQuat Along(const FVec& Ahead) { return Along(Ahead, FMath::Abs(Ahead.Y) > 0.98f ? FVec{Ahead.X > 0.f ? -1.f : 1.f, 0, 0.1f} : FVec{0, 1, 0}); }
float Ease(float T) { return FMath::SmoothStep(0.f, 1.f, T); }
}

void FStrandScorpions::Open(AStrandBattle& Game)
{
	const TCHAR* Names[Pieces] = {TEXT("scorpion_base"), TEXT("scorpion_yoke"), TEXT("scorpion_stock")};
	const TCHAR* Coats[2] = {TEXT("Wardens"), TEXT("Levy")};
	auto Load = [&](const FString& Name, UMaterialInstanceDynamic* Skin)
	{
		UStaticMesh* M = StrandAssets::LoadMesh(&Game, {Name + TEXT("_lod0.smesh"), Name + TEXT("_lod1.smesh"), Name + TEXT("_lod2.smesh")}, Skin);
		if (M) Game.Keep.Add(M);
		return M;
	};
	if (!StrandAssets::LoadRig(&Game, TEXT("scorpion.sanim"), Works) || !StrandAssets::LoadRig(&Game, TEXT("scorpion_crew.sanim"), Drill)) { UE_LOG(LogTemp, Warning, TEXT("The scorpions' files are missing: run tools/battle/scorpion.py and scorpion_crew.py.")); return; }
	Game.Keep.Add(Works.Bones); Game.Keep.Add(Drill.Bones);
	UMaterialInstanceDynamic* Clean = Game.Skinned(TEXT("Scorpion"), Works, false); UMaterialInstanceDynamic* Black = Game.Skinned(TEXT("Scorpion"), Works, false);
	if (UTexture2D* T = StrandAssets::Texture(TEXT("T_ScorpionBurnt_BaseColor"))) Black->SetTextureParameterValue(TEXT("BaseColor"), T);
	const int32 Count = int32(FScorpions::Mounts().size());
	UStaticMesh* Meshes[Pieces]; UStaticMesh* Shaft = Load(TEXT("scorpion_bolt"), Clean); UStaticMesh* Men[2];
	bReady = Shaft != nullptr;
	for (int32 P = 0; P < Pieces; ++P) { Meshes[P] = Load(Names[P], Clean); bReady &= Meshes[P] != nullptr; }
	UMaterialInstanceDynamic* Cloth[2];
	for (int32 S = 0; S < 2; ++S) { Cloth[S] = Game.Skinned(Coats[S], Drill, false); Men[S] = Load(S ? TEXT("scorpion_crew_levy") : TEXT("scorpion_crew_wardens"), Cloth[S]); bReady &= Men[S] != nullptr; }
	if (!bReady) { UE_LOG(LogTemp, Warning, TEXT("A scorpion's mesh is missing: the castle has none.")); return; }
	// The string, limbs and arms leave the shape they were modelled in, so everything gets some room in its bounds.
	for (int32 P = 0; P < Pieces; ++P) { Game.MakePool(Whole[P], Meshes[P], Clean, Count, true)->SetBoundsScale(1.4f); Game.MakePool(Burnt[P], Meshes[P], Black, Count, true)->SetBoundsScale(1.4f); }
	Game.MakePool(Bolts, Shaft, Clean, Count * 2 + FScorpions::MaxBolts + FScorpions::MaxStuck, true);
	for (int32 S = 0; S < 2; ++S) Game.MakePool(Crew[S], Men[S], Cloth[S], Count * 4, true)->SetBoundsScale(1.8f);
}

void FStrandScorpions::Muster(AStrandBattle& Game)
{
	if (!bReady) return;
	Rules = MakeUnique<FScorpions>(1, uint32(FMath::Rand()) + 1u); Game.Sim->Engines = Rules.Get(); bWarned = false;
	Rules->Hidden = [Battle = Game.Sim.Get()](const FVec& From, const FVec& To) { return CloudBetween(From, To, Battle->Time) > 2.f; };
	WasDrawn.Init(1.f, int32(Rules->All.size())); NextSmoke.Init(0.f, WasDrawn.Num());
}

void FStrandScorpions::Step(AStrandBattle& Game, float Dt, bool bField)
{
	if (!Rules || Dt <= 0.f) return;
	if (!bField) { Rules->Rest(Dt); return; }
	Rules->Step(*Game.Sim, *Game.Dragons[0], *Game.Dragons[1], Dt);
	for (const FShotEvent& E : Rules->Events) Happened(Game, E);

	FFx& Fx = Game.Effects.Cardmaker(); const FVec Ear{float(Game.Eye.X) / 100.f, float(Game.Eye.Z) / 100.f, float(Game.Eye.Y) / 100.f};
	const FVec Going = Game.Fighter || Game.Hero().Kind != EHeroKind::Rider ? FVec{} : Game.Dragons[Game.Hero().Side]->Vel;
	for (int32 I = 0; I < WasDrawn.Num(); ++I)
	{
		const FScorpion& S = Rules->All[I]; const float Turned = (FScorpions::Slack - FScorpions::Taut) / FScorpions::Gear / Tooth;
		if (S.State == EEngine::Wind && FMath::FloorToInt(S.Drawn * Turned) > FMath::FloorToInt(WasDrawn[I] * Turned)) Game.Sound.Ask(ESound::Pawl, S.Pivot() - Heading(S.Yaw, 0.f) * 2.f, 0.7f + 0.4f * S.Drawn);
		WasDrawn[I] = S.Drawn;
		if (S.State == EEngine::Wrecked && (NextSmoke[I] -= Dt) <= 0.f) { NextSmoke[I] = FMath::FRandRange(0.35f, 0.9f) * (S.Clock > 30.f ? 2.5f : 1.f); Fx.Smoulder(S.Pivot(), S.Clock > 30.f ? 0.6f : 1.f); }
	}
	for (FBolt& B : Rules->Bolts)
	{
		if (!B.bOn) continue;
		if (B.Age > 0.f) Fx.Wake(B.Pos - B.Vel * Dt, B.Pos);
		// The sound of one going by takes a third of a second to swell, so it starts that long before the bolt is nearest.
		const FVec To = B.Pos - Ear, Speed = B.Vel - Going; const float T = -To.Dot(Speed) / FMath::Max(1.f, Speed.Dot(Speed)); if (B.bPassed || T > 0.35f + Dt) continue;
		B.bPassed = true; const FVec Nearest = To + Speed * T; if (T > 0.1f && Nearest.Length() < 45.f) Game.Sound.Ask(ESound::BoltBy, Ear + Nearest * 0.4f, 1.f);
	}
}

void FStrandScorpions::Happened(AStrandBattle& Game, const FShotEvent& E)
{
	const bool bRider = !Game.Fighter && Game.Hero().Kind == EHeroKind::Rider, bTarget = bRider && Game.Hero().Side != Rules->Holder;
	const float Far = float(FVector::Dist(At(E.At), Game.Eye)) / 100.f, Close = FMath::Clamp(1.2f - Far / 60.f, 0.f, 1.f);
	Game.Effects.Cardmaker().Shot(*Game.Sim, E);
	switch (E.Type)
	{
	case EShot::Aim:
		Game.Sound.Ask(ESound::ScorpionAim, E.At);
		if (bTarget && !bWarned) { bWarned = true; Game.Say(TEXT("Scorpions on the towers! When the mark turns red, break away"), 4.5f); }
		break;
	// A warning is no use if it comes after the bolt, so for the one it is meant for it does not take its time to cross the distance.
	case EShot::Lock: Game.Sound.Ask(ESound::ScorpionLock, E.At, 1.f, bTarget ? -Far / 343.f : 0.f); break;
	case EShot::Loose: Game.Sound.Ask(ESound::ScorpionLoose, E.At); Game.Shake = FMath::Max(Game.Shake, 0.3f * Close); break;
	case EShot::Hit:      // the dragon's own cry and flinch come from FClaws
		Game.Sound.Ask(ESound::BoltStrike, E.At, E.bWing ? 0.7f : 1.f);
		if (bTarget) { Game.Shake = FMath::Max(Game.Shake, E.bWing ? 0.6f : 0.9f); Game.DragonHurt = 0.6f; Game.Say(E.bWing ? TEXT("A bolt has torn your dragon's wing") : TEXT("A bolt has struck your dragon"), 2.2f); }
		else if (bRider) { Game.Say(FString::Printf(TEXT("Our scorpions have struck %s"), ANSI_TO_TCHAR(DragonNames[1 - Rules->Holder]))); }
		break;
	case EShot::Miss: Game.Sound.Ask(ESound::BoltEarth, E.At); Game.Shake = FMath::Max(Game.Shake, 0.25f * Close); break;
	case EShot::Wreck:
	{
		Game.Sound.Ask(ESound::ScorpionRuin, E.At); Game.Shake = FMath::Max(Game.Shake, 0.4f * Close);
		const int32 Left = Rules->Standing();
		if (bTarget) { Game.MarkKind = 1; Game.MarkLeft = 0.4f; Game.Say(Left ? FString::Printf(TEXT("A scorpion burns. %d still stand"), Left) : FString(TEXT("The last scorpion burns. The sky over the castle is yours")), 3.f); }
		else if (bRider) Game.Say(Left ? FString::Printf(TEXT("We have lost a scorpion. %d still stand"), Left) : FString(TEXT("The castle has no scorpions left")), 3.f);
		break;
	}
	default: break;
	}
}

void FStrandScorpions::Bolt(const FVector& Eye, const FVec& Nock, const FVec& Ahead, bool bFlies)
{
	// One in the air is drawn thicker the farther off it is, or it would be gone between two pixels.
	const float Thick = bFlies ? FMath::Clamp(float(FVector::Dist(At(Nock), Eye)) / 100.f / 65.f, 1.f, 3.4f) : 1.f; const float D[6] = {};
	Bolts.Add(At(Nock), D, Along(Ahead), FVector(Thick, 1.f, Thick));
}

void FStrandScorpions::Draw(AStrandBattle& Game)
{
	if (!Rules) return;
	const FStrandClip &Pull = Works.Clip(TEXT("Draw")), &Broke = Works.Clip(TEXT("Broke")), &Walk = Drill.Clip(TEXT("Walk"));
	for (int32 I = 0; I < int32(Rules->All.size()); ++I)
	{
		const FScorpion& S = Rules->All[I]; const bool bWreck = S.State == EEngine::Wrecked; FStrandPool* Pools = bWreck ? Burnt : Whole;
		float Tip = S.Pitch;
		if (S.State == EEngine::Loosed) Tip += 0.03f * FMath::Exp(-7.f * S.Clock) * FMath::Sin(38.f * S.Clock);      // the frame shudders
		if (bWreck) { const float T = FMath::Clamp((S.Clock - 0.35f) / 0.55f, 0.f, 1.f); Tip = FMath::Lerp(S.Pitch, -0.17f, T * T) + 0.03f * FMath::Exp(-6.f * FMath::Max(0.f, S.Clock - 0.9f)) * FMath::Sin(26.f * FMath::Max(0.f, S.Clock - 0.9f)); }
		const FVec Aim = Heading(S.Yaw, Tip), Up = Heading(S.Yaw, Tip + UE_HALF_PI);
		const float Row = bWreck ? Broke.Row(S.Clock / Broke.Seconds) : Pull.Row(S.Drawn), Still[6] = {}, Bent[6] = {Row, Row, 0, 0, 0, 0};
		Pools[Base].Add(At(S.Deck), Still, Along(Heading(S.Home, 0.f))); Pools[Yoke].Add(At(S.Deck), Still, Along(Heading(S.Yaw, 0.f))); Pools[Stock].Add(At(S.Pivot()), Bent, Along(Aim, Up));
		if (S.bLoaded && !bWreck) Bolt(Game.Eye, S.Pivot() + Aim * (FMath::Lerp(FScorpions::Slack, FScorpions::Taut, S.Drawn) + 0.03f) + Up * Groove, Aim, false);
		if (S.bCarried) Bolt(Game.Eye, S.Nock, S.Along, false);
		for (int32 M = 0; M < int32(S.Men.size()); ++M)
		{
			const FCrewman& C = S.Men[M];
			const float D[6] = {Drill.Clip(Clips[int32(C.Clip)]).Row(C.K), Walk.Row(C.Stride), Ease(C.Step), C.Yaw, FMath::Frac(0.137f + 0.289f * (I * 4 + M)), 0.f};
			Crew[Rules->Holder].Add(At(C.At), D);
		}
	}
	for (const FBolt& B : Rules->Bolts) if (B.bOn) { const FVec Ahead = B.Vel.Unit(); Bolt(Game.Eye, B.Pos - Ahead * (BoltLong - 0.3f), Ahead, true); }
	for (const FStuckBolt& B : Rules->Stuck)
	{
		if (!B.bUsed) continue;
		if (B.On < 0) { Bolt(Game.Eye, B.At - B.Way * (BoltLong - 0.9f), B.Way, false); continue; }
		const FDragon& D = *Game.Dragons[B.On]; const FDragonFrame Frame(D); const FVec Ahead = Frame.From(B.Way); Bolt(Game.Eye, D.Pos + Frame.From(B.At) - Ahead * (BoltLong - 0.7f), Ahead, false);
	}
	for (int32 P = 0; P < Pieces; ++P) { Whole[P].Flush(); Burnt[P].Flush(); }
	Bolts.Flush(); for (FStrandPool& C : Crew) C.Flush();
}
