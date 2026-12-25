// Shows the battle's effects without Unreal, to judge shapes, timing and colour. It is a rough stand-in: Unreal's own light and film look differ.
//   g++ -std=c++17 -O3 -march=native -ffast-math -fopenmp -Iunreal/Strand/Source/Strand/Core tools/effects/preview.cpp unreal/Strand/Source/Strand/Core/*.cpp -o /tmp/preview
//   /tmp/preview side|rider|ground|duel|town|roofs|flank|seat|low|turn|field|camp|ditch|above|burnt|swell|arrow  sheets-folder  out-prefix  first-second  last-second  frames-a-second
// The sheets folder holds burst.rgba, flame.rgba, smoke.rgba and drops.rgba, 2048 x 2048 RGBA bytes each.
#include "StrandFx.h"
#include "StrandGround.h"
#include "StrandSiege.h"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using namespace Strand;
constexpr int PW = 960, PH = 540, SS = 2048;
struct FRgb { float R = 0, G = 0, B = 0; FRgb operator*(float K) const { return {R * K, G * K, B * K}; } FRgb operator+(const FRgb& O) const { return {R + O.R, G + O.G, B + O.B}; } };
static std::vector<uint8_t> Sheets[4]; static std::vector<FRgb> Film(PW * PH); static std::vector<float> Depth(PW * PH);
static float Ramp(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3 - 2 * T); }
static FRgb Fire(float E, float Tint) { const FRgb Rust = FRgb{1.f, .16f, .02f} * (E * 2.2f) + FRgb{1, .55f, .1f} * (std::max(0.f, E - .25f) * 4.2f) + FRgb{1, .9f, .6f} * (std::max(0.f, E - .7f) * 6), Pale = FRgb{.08f, .30f, 1.f} * (E * 2.2f) + FRgb{.4f, .85f, 1.f} * (std::max(0.f, E - .25f) * 3.6f) + FRgb{1, 1, 1} * (std::max(0.f, E - .7f) * 6); return Rust * Tint + Pale * (1 - Tint); }
static void Tap(int S, int Frame, float U, float V, float* O)
{
	const float X = std::clamp(U * 256.f - .5f, 0.f, 254.99f), Y = std::clamp(V * 256.f - .5f, 0.f, 254.99f); const int I = int(X), J = int(Y); const float A = X - I, B = Y - J; const uint8_t* P = &Sheets[S][size_t(((Frame / 8) * 256 + J) * SS + (Frame % 8) * 256 + I) * 4];
	for (int C = 0; C < 4; ++C) O[C] = ((P[C] * (1 - A) + P[C + 4] * A) * (1 - B) + (P[C + SS * 4] * (1 - A) + P[C + SS * 4 + 4] * A) * B) / 255.f;
}
struct FCam { FVec At, Look, Right, Up; float K; };
int main(int Argc, char** Argv)
{
	if (Argc < 7) return 1; const std::string Shot = Argv[1]; const char* Names[4] = {"burst", "flame", "smoke", "drops"};
	for (int I = 0; I < 4; ++I) { Sheets[I].resize(size_t(SS) * SS * 4); FILE* F = std::fopen((std::string(Argv[2]) + "/" + Names[I] + ".rgba").c_str(), "rb"); if (!F || std::fread(Sheets[I].data(), 1, Sheets[I].size(), F) != Sheets[I].size()) return 2; std::fclose(F); }
	const float T0 = float(std::atof(Argv[4])), T1 = float(std::atof(Argv[5])), Every = 1.f / float(std::atof(Argv[6])); const bool bGround = Shot == "ground", bFlight = Shot == "flank" || Shot == "seat" || Shot == "low" || Shot == "turn" || Shot == "burnt" || Shot == "swell", bField = Shot == "field" || Shot == "camp" || Shot == "ditch" || Shot == "above", bTown = Shot == "town" || Shot == "roofs", bPale = Shot == "duel", bArrow = Shot == "arrow"; FBattle B(7, 0.06f); FDragon D0(0), D1(1); FDragon& D = bPale ? D0 : D1; const FDragon* Both[2] = {&D0, &D1}; FFx Fx; std::vector<FCard> Live[5]; std::vector<FScorch> Marks;
	const float CX = 60, CZ = -90, GY = HeightAt(CX, CZ); D.Pos = {CX + 95, GY + 24, CZ + 5}; D.Yaw = -1.5708f; D.Speed = 34; if (Shot == "side") D.Pos.Y = GY + 20; int Out = 0; float Next = T0; const float Dt = 1.f / 60;
	if (bTown)      // the houses where StrandField.cpp stands them, drawn with Unreal's own random numbers: from the near bank, or from a dragon's back
	{
		uint32_t Seed = 1347; const auto Next01 = [&] { Seed = Seed * 196314165u + 907633515u; const uint32_t Bits = 0x3F800000u | (Seed >> 9); float V; std::memcpy(&V, &Bits, 4); return V - 1.f; }; std::vector<FHouse> Hs;
		for (int Row = 0; Row < 9; ++Row) for (int Col = -13; Col <= 13; ++Col)
		{
			const float Z = 648.f + Row * 16.f, X = Col * 11.f + 3.6f * std::sin(Z * .057f + Col * .46f), P = Z + 2.4f * std::sin(X * .052f + Row * .39f); if (std::fabs(X) < (Row < 5 ? 22 : 11) || std::abs(Col) == 7 || (X > 30 && P > 684 && X < 132) || Next01() < .13f) continue;
			const int Kind = int(Next01() * 6); const float Turn = ((Row % 2 ? 180.f : 0.f) - 11.f + 22.f * Next01()) * .0174533f, Scale = .83f + .31f * Next01(); const float Eaves[] = {6.4f, 3.5f, 6.4f, 9.4f, 6.4f, 3.5f}, Ridge[] = {10.9f, 8.6f, 10.f, 14.4f, 9.9f, 8.3f};
			Hs.push_back({{X, HeightAt(X, P), P}, 5.6f * Scale, 3.8f * Scale, std::atan2(-std::cos(Turn), -std::sin(Turn)), Eaves[Kind] * Scale, Ridge[Kind] * Scale});
		}
		std::printf("%zu houses\n", Hs.size()); Fx.Town.Build(Hs); Fx.Town.Reach({0, 11, 640}, FTownFire::Later);
	}
	// a loose block of men in the fire's way
	FSiege Story(B, 0, &D0, &D1); if (Shot == "ditch" || Shot == "above") { B.Story = &Story; for (FFireLane& L : Story.Trench) L.Heat = 1; Story.District[0] = Story.District[2] = .8f; } else B.Story = nullptr;      // the siege's ditch and two lanes alight; the siege itself stands still
	if (!bField) for (int I = 0; I < B.Count; ++I) { B.X[I] = CX - 45 + float(I % 30) * 1.9f; B.Z[I] = CZ - 22 + float(I / 30) * 2.f; B.Y[I] = HeightAt(B.X[I], B.Z[I]); B.Side[I] = bPale ? 1 : 0; }
	for (float T = 0; T < T1; T += Dt)
	{
		FCam C;
		if (bArrow)      // through the archer's eyes: one burning arrow on the string, one shot every second at a spot 24 m off
		{
			for (int I = 0; I < B.Count; ++I) B.Out[I] = 1; const FVec E{CX, HeightAt(CX, CZ) + 1.65f, CZ}, Tip = E + FVec{.06f, -.13f, 1.4f}; Fx.Torch(Tip, 1, Dt);
			if (int(T) != int(T - Dt)) { const FVec V = FBattle::Lob(Tip, {CX + 2.5f * float(int(T) % 3) - 2.5f, HeightAt(CX, CZ + 24), CZ + 24}, 80); B.Shoot(Tip.X, Tip.Y, Tip.Z, V.X, V.Y, V.Z, 0, 1, true, 0, true); }
		}
		else if (bTown || bField) {} else if (bFlight)      // a dragon at full speed that breathes ahead and a little down, seen from its side or from the saddle; low: down at the field
		{
			if (T == 0) { D.Pos = {60, HeightAt(60, -90) + (Shot == "low" || Shot == "turn" || Shot == "burnt" || Shot == "swell" ? 34.f : 110.f), -90}; D.Speed = Shot == "turn" ? 52.f : 38.f; } D.Aim = Heading(D.Yaw, Shot == "low" || Shot == "turn" || Shot == "burnt" || Shot == "swell" ? -.45f : -.12f); D.Fly(B, Dt, Shot == "turn" ? D.Yaw + 1.f : -1.5708f, 0.f, Shot == "turn" ? 1.f : .7f, T > 1.f && (Shot != "burnt" || T < 3.f) && (Shot != "swell" || T < 2.4f), false);
		}
		else if (!bGround) { D.Aim = FVec{-0.93f, -0.36f - 0.10f * T, -0.05f}.Unit(); D.Fly(B, Dt, -1.5708f, 0.02f, 0.4f, T > 0.25f && T < 2.6f, false); }
		else for (int I = 0; I < B.Count; ++I) { B.VX[I] = 3; B.X[I] += 3 * Dt; B.Y[I] = HeightAt(B.X[I], B.Z[I]); B.Phase[I] = std::fmod(B.Phase[I] + 3 * Dt * 2.5f, 6.2831853f); B.Amp[I] = .9f; if (Fx.Now > .1f && int(T * 60) % 7 == I % 7 && I % 31 == int(T * 60) % 31) B.Events.push_back({EEvent::Blow, B.X[I], B.Y[I] + 1.3f, B.Z[I], 1, .2f, .3f, 0, true, I, I % 2 ? EMet::Weapon : EMet::Flesh, .8f}); }
		B.Step((bField || bArrow) && !B.Story ? Dt : 0); if (D.bScorching) for (int I = 0; I < B.Count; ++I) if (B.Dead[I] == 0 && std::hypot(B.X[I] - D.Hit.X, B.Z[I] - D.Hit.Z) < 4.6f) B.Dead[I] = .001f; if (!bGround) for (int I = 0; I < B.Count; ++I) if (B.Dead[I] > 0) B.Dead[I] = std::min(1.f, B.Dead[I] + Dt * 1.6f);
		if (bArrow) { C.At = {CX, HeightAt(CX, CZ) + 1.65f, CZ}; C.Look = FVec{0, -.06f, 1}.Unit(); C.K = .6f; } else if (Shot == "ditch") { C.At = {10, HeightAt(10, 548) + 9, 548}; C.Look = FVec{-.75f, -.17f, .8f}.Unit(); C.K = .62f; } else if (Shot == "above") { C.At = {-120, HeightAt(-120, 480) + 85, 480}; C.Look = FVec{.62f, -.42f, .75f}.Unit(); C.K = .65f; } else if (Shot == "burnt") { C.At = {0, HeightAt(0, -140) + 6, -140}; C.Look = FVec{-.6f, -.02f, 1}.Unit(); C.K = .62f; } else if (bField) { C.At = {-420, HeightAt(-420, -260) + 75, -260}; C.Look = FVec{.8f, -.15f, .55f}.Unit(); if (Shot == "camp") for (const Ground::FCampItem& Q : Ground::Camp()) if (Q.Kind == Ground::ECamp::Fire) { C.At = {Q.X - 45, HeightAt(Q.X - 45, Q.Z + 45) + 22, Q.Z + 45}; C.Look = FVec{.7f, -.22f, -.55f}.Unit(); break; } C.K = .6f; } else if (bFlight) { const FVec F = Heading(D.Yaw, 0), R{F.Z, 0, -F.X}; C.At = Shot == "seat" ? D.Pos + FVec{0, 3.2f, 0} : Shot == "turn" ? D.Pos - F * 30.f + R * 26.f + FVec{0, 22, 0} : D.Pos + R * 62.f + F * 24.f + FVec{0, 6, 0}; C.Look = Shot == "seat" ? Heading(D.Yaw, -.12f) : Shot == "turn" ? Heading(D.Yaw - .25f, -.42f) : (D.Pos + F * 24.f - C.At + FVec{0, -4, 0}).Unit(); C.K = Shot == "seat" ? .85f : .62f; } else if (Shot == "town") { C.At = {-90, HeightAt(-90, 470) + 14, 470}; C.Look = FVec{.32f, .02f, 1}.Unit(); C.K = .62f; } else if (Shot == "roofs") { C.At = {-150, 95, 560}; C.Look = FVec{.75f, -.32f, .8f}.Unit(); C.K = .75f; } else if (Shot == "rider") { C.At = D.Pos + FVec{32, 9, 2}; C.Look = FVec{-0.96f, -0.30f, -.03f}.Unit(); C.K = 0.62f; } else if (bGround) { C.At = {CX + 8, GY + 1.8f, CZ - 24}; C.Look = FVec{-.75f, -.08f, .6f}.Unit(); C.K = .62f; } else { C.At = {CX + 10, GY + 3, CZ - 46}; C.Look = FVec{0.f, 0.14f, 1}.Unit(); C.K = .62f; }
		C.Right = FVec{C.Look.Z, 0, -C.Look.X}.Unit(); C.Up = {C.Look.Y * -C.Look.X, C.Look.X * C.Look.X + C.Look.Z * C.Look.Z, C.Look.Y * -C.Look.Z}; C.Up = C.Up.Unit();
		for (const FBattleEvent& E : B.Events) Fx.Event(B, E, C.At); B.Events.clear(); Fx.Step(B, Both, C.At, C.Look, Dt);
		for (int S = 0; S < 5; ++S) { auto& L = Live[S]; L.erase(std::remove_if(L.begin(), L.end(), [&](const FCard& Q) { return Fx.Now >= Q.Birth + Q.Life; }), L.end()); L.insert(L.end(), Fx.New[S].begin(), Fx.New[S].end()); Fx.New[S].clear(); } Marks.insert(Marks.end(), Fx.Marks.begin(), Fx.Marks.end()); Fx.Marks.clear();
		if (T < Next) continue; Next += Every;
#pragma omp parallel for schedule(dynamic, 8)
		for (int Y = 0; Y < PH; ++Y) for (int X = 0; X < PW; ++X)
		{
			const FVec R = (C.Look + C.Right * ((X + .5f - PW * .5f) / (PH * .5f) * C.K) + C.Up * ((PH * .5f - Y - .5f) / (PH * .5f) * C.K)).Unit(); float Q = 0.5f, Was = 0; bool bHit = false; for (; Q < 900; Was = Q, Q += .3f + Q * .02f) { const FVec P = C.At + R * Q; if (P.Y < std::max(HeightAt(P.X, P.Z), B.Tide)) { bHit = true; break; } if (P.Y > 60 && R.Y > 0) break; }
			const FRgb Sky = FRgb{.20f, .22f, .26f} * (1 - Ramp(0, .5f, R.Y) * .5f) + FRgb{.22f, .15f, .09f} * Ramp(.25f, 0, std::fabs(R.Y)); FRgb Col = Sky; float Z = 1e6f;
			if (bHit)
			{
				for (int I = 0; I < 6; ++I) { const float M = (Was + Q) / 2; const FVec P = C.At + R * M; if (P.Y < std::max(HeightAt(P.X, P.Z), B.Tide)) Q = M; else Was = M; }
				const FVec P = C.At + R * Q; const float W = Ramp(B.Tide + 2.6f, B.Tide + .25f, HeightAt(P.X, P.Z)), N = .8f + .2f * std::sin(P.X * 3 + std::sin(P.Z * 2) * 2) * std::sin(P.Z * 4); Col = FRgb{.12f, .10f, .075f} * ((1 - .55f * W) * N); float Char = 0; for (const FScorch& M : Marks) if (!M.bBlood) Char = std::max(Char, 1 - Ramp(.25f, .55f, std::hypot(P.X - M.At.X, P.Z - M.At.Z) / M.Size)); Col = Col * (1 - .85f * Char);
				for (const FGlow& G : Fx.Glows) { const FVec To = G.At - P; const float L = To.Dot(To), Fall = std::max(0.f, 1 - L / (G.Reach * G.Reach)); Col = Col + (G.Tint > .5f ? FRgb{1, .42f, .12f} : FRgb{.3f, .6f, 1}) * (G.Power * 42 * Fall * Fall / (L + 12) * std::max(.15f, To.Y / std::sqrt(L + .01f)) * (1 - .6f * Char)); } const float Haze = 1 - std::exp(-Q * .0022f); Col = Col * (1 - Haze) + Sky * Haze; Z = Q * R.Dot(C.Look);
			}
			for (const FHouse& H : Fx.Town.Houses)      // plain boxes with a peaked roof stand for the houses
			{
				const FVec To = H.At - C.At; const float Mid = To.Dot(R); if (Mid < 0 || To.Dot(To) - Mid * Mid > 260) continue; const float S = std::sin(H.Yaw), K = std::cos(H.Yaw);
				for (float M = std::max(.5f, Mid - 17); M < Mid + 17; M += .25f) { const FVec V = C.At + R * M - H.At; const float A = V.X * K - V.Z * S, W = V.X * S + V.Z * K; if (std::fabs(A) > H.HalfX || std::fabs(W) > H.HalfZ || V.Y > H.Ridge - (H.Ridge - H.Eaves) * std::fabs(W) / H.HalfZ || V.Y < -3) continue; if (M * R.Dot(C.Look) < Z) { Z = M * R.Dot(C.Look); const float Hz = 1 - std::exp(-M * .0022f); Col = (V.Y > H.Eaves ? FRgb{.10f, .06f, .045f} : FRgb{.20f, .18f, .15f}) * (.75f + .25f * std::sin(V.Y * 5)) * (1 - Hz) + Sky * Hz; } break; }
			}
			Film[Y * PW + X] = Col; Depth[Y * PW + X] = Z;
		}
		auto Project = [&](const FVec& P, float& SX, float& SY) { const FVec V = P - C.At; const float Z = V.Dot(C.Look); SX = PW * .5f + V.Dot(C.Right) / Z / C.K * PH * .5f; SY = PH * .5f - V.Dot(C.Up) / Z / C.K * PH * .5f; return Z; };
		for (int I = 0; I < B.Count; ++I) { if (B.Out[I]) continue; float SX, SY; const bool bDead = B.Dead[I] > .5f; const float Z = Project({B.X[I], B.Y[I] + (bDead ? .2f : .9f), B.Z[I]}, SX, SY); if (Z < 1) continue; const float K = PH * .5f / C.K / Z, HW = K * (bDead ? .8f : .24f), HH = K * (bDead ? .2f : .9f); for (int Y = std::max(0, int(SY - HH)); Y < std::min<float>(PH, SY + HH); ++Y) for (int X = std::max(0, int(SX - HW)); X < std::min<float>(PW, SX + HW); ++X) if (Depth[Y * PW + X] > Z) { Depth[Y * PW + X] = Z; Film[Y * PW + X] = {.03f, .032f, .035f}; } }
		if (bFlight) for (int I = 0; I < 24; ++I) { float SX, SY; const FVec P = D.Pos + (D.Mouth() - D.Pos) * (-.9f + I * .0826f); const float Z = Project(P, SX, SY); if (Z < 2) continue; const float K = PH * .5f / C.K / Z * (I > 20 ? .75f : I < 13 ? 1.5f : .6f); for (int Y = std::max(0, int(SY - K)); Y < std::min<float>(PH, SY + K); ++Y) for (int X = std::max(0, int(SX - K)); X < std::min<float>(PW, SX + K); ++X) if (std::hypot(X - SX, Y - SY) < K && Depth[Y * PW + X] > Z) { Depth[Y * PW + X] = Z; Film[Y * PW + X] = {.06f, .05f, .045f}; } }      // a stand-in for the body, neck and head
		auto Draw = [&](const FCard& Q, int S)
		{
			const float Age = (Fx.Now - Q.Birth) / Q.Life; if (Age < 0 || Age >= 1) return; float SX, SY; FVec P = Q.Where(Fx.Now); const float Size = Q.Size(Fx.Now); if (Q.Look == ELook::Flame) P.Y += Size * .44f; const float Z = Project(P, SX, SY); if (Z < .8f) return; const float K = PH * .5f / C.K / Z, HS = K * Size * .5f; const float Soft = Ramp(.7f, 2.2f, Z / std::max(.4f, Size));
			if (S == 3) { FVec V = Q.Vel * std::exp(-Q.Drag * (Fx.Now - Q.Birth)); V.Y += Q.Lift * (Fx.Now - Q.Birth); float EX, EY; const float Z2 = Project(P + V * -.02f, EX, EY); if (Z2 < .5f) return; const float A = 1 - Age * Age, Width = std::max(.8f, HS * 2); const int N = int(std::max(std::fabs(EX - SX), std::fabs(EY - SY))) + 1; for (int I = 0; I <= N; ++I) for (int W = 0; W < int(Width + .5f); ++W) { const int X = int(SX + (EX - SX) * I / N) + W, Y = int(SY + (EY - SY) * I / N); if (X >= 0 && Y >= 0 && X < PW && Y < PH && Depth[Y * PW + X] > Z) Film[Y * PW + X] = Film[Y * PW + X] + Fire(.75f, Q.Tint) * (A * std::min(1.f, HS * 2)); } return; }
			const bool bBurst = Q.Look == ELook::Burst, bFlame = Q.Look == ELook::Flame, bDrop = S == 2; const float Spin = bBurst ? Q.Seed * 6.283f : S == 0 ? (Q.Seed - .5f) * 1.2f : 0, CS = std::cos(Spin), SN = std::sin(Spin), Flip = std::fmod(Q.Seed * 37, 1.f) > .5f ? -1.f : 1.f;
			float F = bFlame ? std::fmod(Q.Seed * 64 + (Fx.Now - Q.Birth) * 38, 64.f) : bDrop ? std::floor(Q.Seed * 3.99f) * 16 + Age * 15 : S == 0 ? 6 + Age * 57 : 2 + Age * (Q.Life < .2f ? 12 : 50); const int F0 = int(F) % 64, F1 = bFlame ? (F0 + 1) % 64 : std::min(F0 + 1, 63); const float Mix = F - std::floor(F);
			const float R = HS * 1.42f; 
#pragma omp parallel for
			for (int Y = std::max(0, int(SY - R)); Y < int(std::min<float>(PH, SY + R)); ++Y) for (int X = std::max(0, int(SX - R)); X < int(std::min<float>(PW, SX + R)); ++X)
			{
				const float A = (X + .5f - SX) / HS, D2 = (Y + .5f - SY) / HS, U = (A * CS + D2 * SN) * Flip * .5f + .5f, V = (-A * SN + D2 * CS) * .5f + .5f; if (U <= 0 || V <= 0 || U >= 1 || V >= 1) continue; const float Fade = std::clamp((Depth[Y * PW + X] - Z) / std::max(.15f, Size * .22f) + (bFlame ? .6f : .15f), 0.f, 1.f) * Soft; if (Fade <= 0) continue; float T0[4], T1[4]; const int Sh = bBurst ? 0 : bFlame ? 1 : bDrop ? 3 : 2; const float V2 = bFlame ? .55f + .45f * V : V; Tap(Sh, F0, U, V2, T0); Tap(Sh, F1, U, V2, T1); for (int I = 0; I < 4; ++I) T0[I] += (T1[I] - T0[I]) * Mix; FRgb& O = Film[Y * PW + X];
				if (S == 1) { const float In = bFlame ? std::min(1.f, Age * 6) * std::min(1.f, (1 - Age) * 4) : std::min(1.f, (1 - Age) * 5), E = T0[0] * T0[0] * Q.Strength * In, Cover = std::clamp(T0[1] * (bFlame ? .25f : .7f) * In + E * .35f, 0.f, 1.f) * Fade; O = O * (1 - Cover) + FRgb{.05f, .045f, .04f} * (T0[2] * T0[1] * .6f * In * Fade) + Fire(std::min(1.3f, E * 1.25f), Q.Tint) * (.85f * Fade); }
				else if (bDrop) { const float Cover = T0[3] * Q.Strength * Fade, L = .55f + (T0[1] - .5f) * .9f; const FRgb Col = Q.Look == ELook::Blood ? FRgb{.16f, .008f, .005f} : Q.Look == ELook::Mud ? FRgb{.05f, .038f, .026f} : FRgb{.30f, .31f, .31f}; O = O * (1 - Cover) + Col * (L * 1.4f * Cover); }
				else { const float In = std::min(1.f, Age * 7) * (1 - Age) * (1 - Age * .3f), Torn = .5f * Age * Age, Cover = std::clamp((T0[3] - Torn) / (1 - Torn), 0.f, 1.f) * Q.Strength * In * Fade; FRgb Col = Q.Look == ELook::Smoke ? FRgb{.045f, .043f, .042f} * (1 + 1.4f * Age) : Q.Look == ELook::Dust ? FRgb{.30f, .235f, .165f} : FRgb{.42f, .43f, .45f}; FRgb Lit = Col * (.45f + .5f * T0[1]) + FRgb{Col.R * 1.2f, Col.G * .95f, Col.B * .7f} * T0[0]; for (const FGlow& G : Fx.Glows) { const FVec To = G.At - P; const float L = To.Dot(To); Lit = Lit + FRgb{Col.R * (G.Tint > .5f ? 1.f : .3f), Col.G * .5f, Col.B * (G.Tint > .5f ? .15f : 1.f)} * (G.Power * 60 * std::max(0.f, 1 - L / G.Reach / G.Reach) / (L + 20) * (1.3f - T0[1])); } O = O * (1 - Cover) + Lit * Cover; }
			}
		};
		for (const FFx::FJet& J : Fx.Jets) if (J.bOn) for (const FCard& Q : J.Cards) Draw(Q, 1);
		int Cards = 0; float Area = 0; for (int S = 0; S < 5; ++S) for (const FCard& Q : Live[S]) { Draw(Q, S ? S - 1 : 0); ++Cards; if (S < 4) { float SX, SY; const float Z = Project(Q.Where(Fx.Now), SX, SY); if (Z > .7f * Q.Size(Fx.Now)) { const float P = std::min(2.f, Q.Size(Fx.Now) / Z / C.K); Area += P * P / 7.1f; } } }
		std::printf("%5.2f s: %d cards (%zu %zu %zu %zu %zu), about %.1f screens of overdraw, %zu lights\n", T, Cards, Live[0].size(), Live[1].size(), Live[2].size(), Live[3].size(), Live[4].size(), Area, Fx.Glows.size());
		char Name[256]; std::snprintf(Name, sizeof Name, "%s%03d.ppm", Argv[3], Out++); FILE* F = std::fopen(Name, "wb"); std::fprintf(F, "P6 %d %d 255\n", PW, PH); std::vector<uint8_t> Px(PW * PH * 3); for (int I = 0; I < PW * PH; ++I) for (int K = 0; K < 3; ++K) { const float V = (&Film[I].R)[K] * 1.25f; Px[I * 3 + K] = uint8_t(std::pow(std::clamp(V * (2.51f * V + .03f) / (V * (2.43f * V + .59f) + .14f), 0.f, 1.f), 1 / 2.2f) * 255); } std::fwrite(Px.data(), 1, Px.size(), F); std::fclose(F);
	}
}
