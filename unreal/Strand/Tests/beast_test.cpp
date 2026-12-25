// Runs the dragons' bodies, landing, walking and biting without Unreal. From the repository root:
//   g++ -std=c++17 -O2 -Iunreal/Strand/Source/Strand/Core unreal/Strand/Tests/beast_test.cpp unreal/Strand/Source/Strand/Core/*.cpp -o /tmp/beast && /tmp/beast [folder with the .sbone and .sanim files]
// Every dragon is tried as it is, and once more with its front legs and standing clip taken away, so that it has to walk on its wings.
#include "StrandClaws.h"
#include "StrandCloud.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <memory>
#include <sstream>
using namespace Strand;

static int Failed = 0;
static void Check(bool bGood, const char* What) { if (!bGood) { ++Failed; std::printf("  WRONG: %s\n", What); } }
static bool Read(const std::string& Base, bool bWingsOnly, FBeastRig& Rig)
{
	std::ifstream Bones(Base + ".sbone"), Poses(Base + ".sanim", std::ios::binary); if (!Bones || !Poses) return false; std::string Text, Line;
	while (std::getline(Bones, Line))
	{
		if (bWingsOnly) { std::istringstream In(Line); std::string Name, Parent, X, Y, Z, Kind; int Number = 9; In >> Name >> Parent >> X >> Y >> Z >> Kind >> Number; if (Number < 2 && (Kind == "hip" || Kind == "knee" || Kind == "foot")) Line = Name + " " + Parent + " " + X + " " + Y + " " + Z + " none 0"; }
		Text += Line + "\n";
	}
	const std::vector<char> Raw((std::istreambuf_iterator<char>(Poses)), {}); int Head[3]; std::memcpy(Head, &Raw[4], 12); std::vector<FBeastClip> Clips;
	for (int I = 0; I < Head[1]; ++I) { const char* P = &Raw[16 + 28 * size_t(I)]; FBeastClip C; for (int K = 0; K < 16 && P[K]; ++K) C.Name += P[K]; std::memcpy(&C.First, P + 16, 4); std::memcpy(&C.Last, P + 20, 4); std::memcpy(&C.Seconds, P + 24, 4); if (!bWingsOnly || C.Name != "Idle") Clips.push_back(C); }
	std::vector<float> Rows(size_t(Head[0]) * size_t(Head[2]) * 12); std::memcpy(Rows.data(), &Raw[16 + 28 * size_t(Head[1])], Rows.size() * 4); return Rig.Load(Text, Clips, Rows.data(), Head[2], Head[0]);
}
static bool Sound(const FBeastBody& B)      // every matrix still turns without stretching, and nothing has flown apart
{
	const std::vector<float>& M = B.Rows(); for (size_t I = 0; I + 11 < M.size(); I += 12) for (int R = 0; R < 3; ++R) { const float* P = &M[I + size_t(R) * 4]; const float L = P[0] * P[0] + P[1] * P[1] + P[2] * P[2]; if (!(std::fabs(L - 1.f) < 0.01f) || !(std::fabs(P[3]) < 300.f)) return false; } return true;
}

struct FStage
{
	std::unique_ptr<FBattle> Battle = std::make_unique<FBattle>(7u, 0.25f); FDragon A{0}, B{1}; FDragon* Dragons[2] = {&A, &B}; FClaws Claws[2]; std::vector<FClaws*> All{&Claws[0], &Claws[1]}; FBeastWorld World; int Counts[2][9] = {}, Kills = 0; bool bSound = true, bAbove = true; double Cost = 0; int Steps = 0;
	explicit FStage(FBeastRig* Rigs)
	{
		for (int S = 0; S < 2; ++S) Claws[S].Bind(Dragons[S], &Rigs[S], Rigs[S].Long); World.Ground = HeightAt; World.Water = [this](float, float) { return Battle->Tide; }; World.Block = PierPush;
		World.Strike = [this](float X, float Z, float F, float R, float H, float D, float P, bool bMine, int S) { return Battle->Maul(X, Z, F, R, H, D, S, P, bMine); };
		World.Press = [this](float X, float Z, float R, int S) { int N = 0; Battle->Near(X, Z, R, [&](int K, float) { N += Battle->Side[size_t(K)] != S; }); return N; };
	}
	void Step(float Dt, const FClawInput* const In[2])      // null: it decides for itself
	{
		const auto T0 = std::chrono::steady_clock::now();
		for (int S = 0; S < 2; ++S)
		{
			FDragon &D = *Dragons[S], &Foe = *Dragons[1 - S]; auto Men = [&](FVec& P) { float Best = 300.f; for (const FCompany& U : Battle->Companies) if (U.Side != S && U.State < EState::Rout && U.Alive > 15) { const float L = std::hypot(U.X - D.Pos.X, U.Z - D.Pos.Z); if (L < Best) { Best = L; P = {U.X, HeightAt(U.X, U.Z), U.Z}; } } return Best < 300.f; };
			const FClawInput Now = In[S] ? *In[S] : Claws[S].Think(Dt, World, All, Men, D.Fighting());
			Claws[S].Step(Dt, Now, World, All, [&](const FClawInput& How) { if (How.bOwn) D.Fly(*Battle, Dt, How.WantYaw, How.WantPitch, How.Throttle, How.bFire, false); else D.Pilot(*Battle, Dt, Foe, false); }, [&](bool bFire) { D.Breathe(*Battle, Dt, bFire, false); D.Scald(Foe, Dt); });
		}
		for (int S = 0; S < 2; ++S)
		{
			Claws[S].Show(Dt, World); for (const FClawNote& N : Claws[S].Notes) { ++Counts[S][int(N.What)]; Kills += N.Kills; } bSound = bSound && Sound(Claws[S].Body); const FVec P = Dragons[S]->Pos; bAbove = bAbove && P.Y > HeightAt(P.X, P.Z) + 2.f && P.Y < SkyCeiling + 1.f;
		}
		Cost += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); ++Steps;
	}
	int Count(int S, EClawEvent What) const { return Counts[S][int(What)]; }
};

static void Ground(FBeastRig* Rigs, float Hz)
{
	FStage T(Rigs); FClawInput In, Away; In.bOwn = Away.bOwn = true; const FClawInput* Both[2] = {&In, &Away}; T.B.Pos = {-700, 150, 0}; T.A.Pos = {150, HeightAt(150, -250) + 65.f, -250}; T.A.Yaw = 0; const float Dt = 1.f / Hz;
	float WallZ = 1e9f; T.World.Block = [&](float& X, float& Z, float R) { (void)X; if (Z + R < WallZ) return false; Z = WallZ - R; return true; };      // a long wall across its way
	float Worst = 0, Slide = 0, Speed = 0; FVec Last[4]; bool bWas[4] = {}; float Landed = -1, Rose = 0; const float Long = Rigs[0].Long;
	for (int F = 0; F < int(26 * Hz); ++F)
	{
		const float S = F * Dt; auto At = [&](float When) { return S >= When && S < When + Dt * 0.999f; }; In.WantYaw = 0; In.bLand = At(1.f) || At(20.f); In.Forward = S > 9 && S < 18 ? 1.f : 0.f; In.bRun = S > 12 && S < 18; In.bBite = At(18.5f); if (At(9.f)) WallZ = T.A.Pos.Z + Long * 3.f;
		T.Step(Dt, Both); const FClaws& C = T.Claws[0]; if (C.Stance == EStance::Ground && Landed < 0) Landed = S; if (S > 9 && S < 18) Speed = std::max(Speed, T.A.Speed); if (S > 20) Rose = std::max(Rose, T.A.Pos.Y - HeightAt(T.A.Pos.X, T.A.Pos.Z));
		if (S > 9 && S < 20) Check(T.A.Pos.Z < WallZ, "walked through a wall");
		if (C.Stance == EStance::Ground && C.GroundAmount >= 1.f && C.Fold >= 1.f && S < 18.4f) for (int L = 0; L < int(Rigs[0].Legs.size()); ++L)
		{
			const bool bDown = C.Body.Planted(L); const FVec Sole = C.Body.Sole(L), Foot = C.Body.Joint(Rigs[0].Legs[size_t(L)].Foot); if (bDown && bWas[L]) Slide = std::max(Slide, std::hypot(Sole.X - Last[L].X, Sole.Z - Last[L].Z)); if (bDown) Worst = std::max(Worst, std::hypot(Sole.X - Foot.X, Sole.Z - Foot.Z)); Last[L] = Sole; bWas[L] = bDown;
		}
		else for (bool& W : bWas) W = false;
	}
	std::printf("  %3.0f Hz: down after %.1f s, ran at %.1f m/s, foot at most %.2f m from its print, %d men killed, up again to %.0f m\n", Hz, Landed, Speed, Worst, T.Kills, Rose);
	Check(Landed > 1.f && Landed < 9.f, "did not land"); Check(Speed > Long * 0.3f, "did not run"); Check(Slide < 1e-4f, "a planted foot moved"); Check(Worst < Long * 0.09f, "a foot left its print"); Check(T.Count(0, EClawEvent::Leap) == 1 && Rose > 15.f && T.Claws[0].Flies(), "did not take off"); Check(T.Count(0, EClawEvent::Snap) + T.Count(0, EClawEvent::Bite) == 1, "did not bite"); Check(T.bSound, "the body broke"); Check(T.bAbove, "went into the ground");
}
static void Air(FBeastRig* Rigs, float Hz)
{
	FStage T(Rigs); FClawInput In[2]; In[0].bOwn = In[1].bOwn = true; const FClawInput* Both[2] = {&In[0], &In[1]}; T.A.Pos = {150, 150, -150}; T.A.Yaw = 0; T.B.Pos = {155, 154, 80}; T.B.Yaw = 3.1416f; const float Dt = 1.f / Hz; const float Health = T.B.Health; float Grip = 0, Gap = 1e9f; bool bLocked = false;
	for (int F = 0; F < int(12 * Hz); ++F)
	{
		for (int S = 0; S < 2; ++S) { const FVec To = T.Dragons[1 - S]->Pos - T.Dragons[S]->Pos; In[S].WantYaw = S || T.Count(0, EClawEvent::LetGo) ? T.Dragons[S]->Yaw : std::atan2(To.X, To.Z); In[S].WantPitch = S ? 0.f : std::atan2(To.Y, std::hypot(To.X, To.Z)); }
		In[0].bBite = !T.Count(0, EClawEvent::Bite) && (T.A.Pos - T.B.Pos).Length() < 60.f; T.Step(Dt, Both); const FClaws& C = T.Claws[0]; if (C.Stance == EStance::Holding) { bLocked = true; if (C.Prey && C.Clock > 0.4f) Grip = std::max(Grip, (C.Body.Mouth() - C.Prey->Body.Joint(C.Gripped())).Length()); } else if (bLocked) Gap = (T.A.Pos - T.B.Pos).Length();
	}
	std::printf("  %3.0f Hz: jaws within %.1f m of their hold, took %.0f health, %.0f m apart in the end\n", Hz, Grip, Health - T.B.Health, Gap); Check(bLocked && T.Count(0, EClawEvent::Bite) == 1 && T.Count(0, EClawEvent::LetGo) == 1, "the bite did not hold and let go"); Check(Grip < Rigs[0].Long * 0.16f, "the jaws were not on the prey"); Check(Health - T.B.Health > 15.f && Health - T.B.Health < 75.f, "odd damage"); Check(Gap > 25.f, "they stayed together"); Check(T.bSound && T.bAbove, "the body broke or hit the ground");
}
static void Minds(FBeastRig* Rigs)
{
	FStage T(Rigs); const FClawInput* None[2] = {nullptr, nullptr}; const float Dt = 1.f / 30.f; float High = 0; int Bites = 0, Falls = 0; float Down[2] = {}; T.Battle->Time = 60.f;
	for (int F = 0; F < 30 * 420; ++F) { T.Battle->Step(Dt); T.Battle->Events.clear(); T.Step(Dt, None); for (int S = 0; S < 2; ++S) { High = std::max(High, T.Dragons[S]->Pos.Y); Falls += T.Dragons[S]->Down > 0.f && Down[S] <= 0.f; Down[S] = T.Dragons[S]->Down; } }
	Bites = T.Count(0, EClawEvent::Bite) + T.Count(1, EClawEvent::Bite); const int Landings = T.Count(0, EClawEvent::Touchdown) + T.Count(1, EClawEvent::Touchdown), Leaps = T.Count(0, EClawEvent::Leap) + T.Count(1, EClawEvent::Leap);
	std::printf("  seven minutes left to themselves: %d landings, %d take-offs, %d bites, %d dragons beaten off, highest %.0f m, %d men killed by jaws and feet, %.3f ms a step for both\n", Landings, Leaps, Bites, Falls, High, T.Kills, T.Cost / T.Steps);
	Check(Landings > 0 && Leaps >= Landings - 2, "they never land"); Check(Bites > 0, "they never bite"); Check(T.bSound, "the body broke"); Check(T.bAbove, "went into the ground");
}
static void Bolt(FBeastRig* Rigs)
{
	FStage T(Rigs); FClawInput In; In.bOwn = true; const FClawInput* Both[2] = {&In, &In}; for (int F = 0; F < 60; ++F) T.Step(1 / 60.f, Both); const float Was = T.A.Health; T.A.Pierce(20.f, T.A.Pos + FVec{12 * std::cos(T.A.Yaw), 0, -12 * std::sin(T.A.Yaw)}, {std::cos(T.A.Yaw), 0.3f, -std::sin(T.A.Yaw)}, true); float Roll = 0; for (int F = 0; F < 60; ++F) { T.Step(1 / 60.f, Both); Roll = std::max(Roll, std::fabs(T.A.Roll)); }
	std::printf("  a bolt in the wing: %.0f health, rolled %.2f\n", Was - T.A.Health, Roll); Check(T.A.Health < Was - 19.f && T.Count(0, EClawEvent::Pierced) == 1 && Roll > 0.15f, "a bolt did nothing"); Check(T.bSound, "the body broke");
}
int main(int Count, char** Words)
{
	const std::string Folder = std::string(Count > 1 ? Words[1] : "unreal/Strand/Content/StrandData") + "/";
	for (const bool bWingsOnly : {false, true})
	{
		FBeastRig Rigs[2]; if (!Read(Folder + "dragon_pale", bWingsOnly, Rigs[0]) || !Read(Folder + "dragon_rust", bWingsOnly, Rigs[1])) { std::printf("cannot read the dragons in %s\n", Folder.c_str()); return 1; }
		std::printf("%d and %d joints, %s\n", int(Rigs[0].Joints.size()), int(Rigs[1].Joints.size()), Rigs[0].bWingWalk ? "walking on their wings" : "on four legs"); for (const float Hz : {30.f, 60.f, 144.f}) { Ground(Rigs, Hz); Air(Rigs, Hz); } Bolt(Rigs); Minds(Rigs); if (Rigs[0].bWingWalk && !bWingsOnly) break;
	}
	std::printf(Failed ? "%d checks failed\n" : "all good\n", Failed); return Failed ? 1 : 0;
}
