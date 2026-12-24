// Shows the battle's effects without Unreal, to judge shapes, timing and colour. It is a rough stand-in: Unreal's own light and film look differ.
//   g++ -std=c++17 -O3 -march=native -ffast-math -fopenmp -Iunreal/Strand/Source/Strand/Core tools/effects/preview.cpp unreal/Strand/Source/Strand/Core/*.cpp -o /tmp/preview
//   /tmp/preview side|rider|turn|ground|duel|town|house|quarter|tessarion|vermithor|silverwing|melee  sheets-folder  out-prefix  first-second  last-second  frames-a-second  [haze, 1 as made]
// The sheets folder holds burst.rgba, flame.rgba, smoke.rgba and drops.rgba, 2048 x 2048 RGBA bytes each.
#include "StrandFx.h"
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
static FRgb Rgb(const FVec& V) { return {V.X, V.Y, V.Z}; }
static const FFireColour& Of(float Tint) { return FireColours[std::clamp(int(Tint + .5f), 0, int(EFire::Count) - 1)]; }
static FRgb Fire(float E, float Tint) { const FFireColour& C = Of(Tint); return Rgb(C.Low) * (E * 1.9f) + Rgb(C.Mid) * (std::max(0.f, E - .25f) * 2.4f) + Rgb(C.High) * (std::max(0.f, E - .7f) * 1.8f); }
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
	const float T0 = float(std::atof(Argv[4])), T1 = float(std::atof(Argv[5])), Every = 1.f / float(std::atof(Argv[6])); const bool bGround = Shot == "ground", bTown = Shot == "town" || Shot == "house" || Shot == "quarter", bPale = Shot == "duel"; FBattle B(7, 0.06f); FDragon D0(0), D1(1); FDragon& D = bPale ? D0 : D1; const int Who = Shot == "duel" || Shot == "tessarion" ? 0 : Shot == "silverwing" || Shot == "town" ? 2 : 1; const FBreather Both[1] = {{&D, DragonFires[Who].Fire, DragonFires[Who].Girth}}; FFx Fx; if (Argc > 7) Fx.Thick = float(std::atof(Argv[7])); std::vector<FCard> Live[4]; std::vector<FScorch> Marks;
	const float CX = 60, CZ = -90, GY = HeightAt(CX, CZ); D.Pos = {CX + 95, GY + 24, CZ + 5}; D.Yaw = -1.5708f; D.Speed = 34; if (Shot == "side") D.Pos.Y = GY + 20; int Out = 0; float Next = T0;
	if (bTown)      // two streets of houses under the breath, and the same houses again behind them
	{
		std::vector<FHouse> Hs; FRandom R{9}; for (int I = 0; I < 6; ++I) for (int K = 0; K < (Shot == "quarter" ? 10 : 4); ++K) { FHouse H; H.HalfX = 4 + 2.5f * R.Next(); H.HalfZ = 2.8f + R.Next(); H.Yaw = (R.Next() - .5f) * .3f; H.Eaves = 2.6f + 1.8f * R.Next(); H.Ridge = H.Eaves + 3.f; H.Built = EBuilt(int(R.Next() * 2.99f)); H.At = {CX - 30 + I * 15.f, 0, CZ - 8 + K * 15.f}; H.At.Y = HeightAt(H.At.X, H.At.Z); Hs.push_back(H); }
		Fx.Town.Build(Hs); if (Shot == "house") Fx.Town.Scorch(Hs[4].At + FVec{0, 3, 0}, 6, 3);      // no dragon: one house alight from the start
	} const float Dt = 1.f / 60;
	const bool bMelee = Shot == "melee"; FVec Stand;      // melee: the real battle, a hundred seconds in, seen by a man twenty metres behind the line
	if (bMelee) { for (int K = 0; K < 2000; ++K) { B.Step(.05f); B.Events.clear(); } float Best = 1e9f; for (const FCompany& U : B.Companies) if (U.State == EState::Melee && std::fabs(U.Z) < Best) { Best = std::fabs(U.Z); Stand = {U.X - 24, HeightAt(U.X - 24, U.Z) + 2.2f, U.Z}; } std::printf("standing at %.0f %.0f\n", Stand.X, Stand.Z); }
	// a loose block of men in the fire's way
	else for (int I = 0; I < B.Count; ++I) { B.X[I] = CX - 45 + float(I % 30) * 1.9f; B.Z[I] = CZ - 22 + float(I / 30) * 2.f; B.Y[I] = HeightAt(B.X[I], B.Z[I]); B.Side[I] = bPale ? 1 : 0; }
	for (float T = 0; T < T1; T += Dt)
	{
		FCam C;
		if (bMelee) { B.Step(Dt); D.Pos = {0, 900, 0}; }
		else if (!bGround) { D.Aim = Shot == "turn" ? Heading(D.Yaw, -.38f - .1f * T) : FVec{-0.93f, -0.36f - 0.10f * T, -0.05f}.Unit(); D.Fly(B, Dt, -1.5708f + (Shot == "turn" ? 1.2f * Ramp(.8f, 2.4f, T) : 0.f), 0.02f, 0.4f, Shot != "house" && T > 0.25f && T < 2.6f, false); }
		else for (int I = 0; I < B.Count; ++I) { B.VX[I] = 3; B.X[I] += 3 * Dt; B.Y[I] = HeightAt(B.X[I], B.Z[I]); B.Phase[I] = std::fmod(B.Phase[I] + 3 * Dt * 2.5f, 6.2831853f); B.Amp[I] = .9f; if (Fx.Now > .1f && int(T * 60) % 7 == I % 7 && I % 31 == int(T * 60) % 31) B.Events.push_back({EEvent::Blow, B.X[I], B.Y[I] + 1.3f, B.Z[I], 1, .2f, .3f, 0, true, I, I % 2 ? EMet::Weapon : EMet::Flesh, .8f}); }
		if (!bMelee) B.Step(0); if (D.bScorching) for (int I = 0; I < B.Count; ++I) if (B.Dead[I] == 0 && std::hypot(B.X[I] - D.Hit.X, B.Z[I] - D.Hit.Z) < 4.6f) B.Dead[I] = .001f; if (!bGround && !bMelee) for (int I = 0; I < B.Count; ++I) if (B.Dead[I] > 0) B.Dead[I] = std::min(1.f, B.Dead[I] + Dt * 1.6f);
		if (bMelee) { C.At = Stand; C.Look = FVec{1, -.03f, .12f}.Unit(); C.K = .62f; } else if (Shot == "rider" || Shot == "turn") { const float View = Shot == "turn" ? D.Yaw : -1.54f; C.Look = Heading(View, -.3f); C.At = D.Pos - C.Look * 33.f + FVec{0, 4, 0}; C.K = 0.62f; } else if (bGround) { C.At = {CX + 8, GY + 1.8f, CZ - 24}; C.Look = FVec{-.75f, -.08f, .6f}.Unit(); C.K = .62f; } else if (Shot == "house") { C.At = {CX - 16, GY + 6, CZ - 34}; C.Look = FVec{0.f, .06f, 1}.Unit(); C.K = .62f; } else if (Shot == "quarter") { C.At = {CX + 170, GY + 14, CZ - 130}; C.Look = FVec{-.75f, .03f, .85f}.Unit(); C.K = .62f; } else { C.At = {CX + 10, GY + 3, CZ - 46}; C.Look = FVec{0.f, 0.14f, 1}.Unit(); C.K = .62f; }
		C.Right = FVec{C.Look.Z, 0, -C.Look.X}.Unit(); C.Up = {C.Look.Y * -C.Look.X, C.Look.X * C.Look.X + C.Look.Z * C.Look.Z, C.Look.Y * -C.Look.Z}; C.Up = C.Up.Unit();
		for (const FBattleEvent& E : B.Events) Fx.Event(B, E, C.At); B.Events.clear(); Fx.Step(B, Both, 1, C.At, C.Look, Dt);
		for (int S = 0; S < 4; ++S) { auto& L = Live[S]; L.erase(std::remove_if(L.begin(), L.end(), [&](const FCard& Q) { return Fx.Now >= Q.Birth + Q.Life; }), L.end()); L.insert(L.end(), Fx.New[S].begin(), Fx.New[S].end()); Fx.New[S].clear(); } Marks.insert(Marks.end(), Fx.Marks.begin(), Fx.Marks.end()); Fx.Marks.clear();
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
				for (const FGlow& G : Fx.Glows) { const FVec To = G.At - P; const float L = To.Dot(To), Fall = std::max(0.f, 1 - L / (G.Reach * G.Reach)); Col = Col + Rgb(Of(G.Tint).Light) * (G.Power * 42 * Fall * Fall / (L + 12) * std::max(.15f, To.Y / std::sqrt(L + .01f)) * (1 - .6f * Char)); } const float Haze = 1 - std::exp(-Q * .0022f); Col = Col * (1 - Haze) + Sky * Haze; Z = Q * R.Dot(C.Look);
			}
			for (size_t I = 0; I < Fx.Town.Houses.size(); ++I)      // plain boxes with a peaked roof stand for the houses
			{
				const FHouse& H = Fx.Town.Houses[I]; const FHouseFire& F = Fx.Town.State[I]; const FVec To = H.At - C.At; const float Mid = To.Dot(R); if (Mid < 0 || To.Dot(To) - Mid * Mid > 130) continue;
				for (float S = Mid - 12; S < Mid + 12; S += .12f) { const FVec P = H.In(C.At + R * S); const float Roof = F.bFallen ? H.Eaves * .8f : H.Eaves + (H.Ridge - H.Eaves) * (1 - std::fabs(P.Z) / H.HalfZ); if (P.Y < 0 || P.Y > Roof || std::fabs(P.X) > H.HalfX || std::fabs(P.Z) > H.HalfZ) continue; const float T2 = S * R.Dot(C.Look); if (T2 < Z) { Z = T2; const bool bRoof = P.Y > H.Eaves - .1f; Col = (bRoof ? FRgb{.17f, .13f, .07f} : FRgb{.22f, .19f, .15f}) * ((bRoof ? 1.f : .7f) * (1 - .85f * F.Soot)); const FVec W = C.At + R * S; for (const FGlow& G : Fx.Glows) { const FVec L = G.At - W; const float Q2 = L.Dot(L), Fall = std::max(0.f, 1 - Q2 / (G.Reach * G.Reach)); Col = Col + Rgb(Of(G.Tint).Light) * (G.Power * 20 * Fall * Fall / (Q2 + 12)); } } break; }
			}
			Film[Y * PW + X] = Col; Depth[Y * PW + X] = Z;
		}
		auto Project = [&](const FVec& P, float& SX, float& SY) { const FVec V = P - C.At; const float Z = V.Dot(C.Look); SX = PW * .5f + V.Dot(C.Right) / Z / C.K * PH * .5f; SY = PH * .5f - V.Dot(C.Up) / Z / C.K * PH * .5f; return Z; };
		for (int I = 0; I < B.Count; ++I) { float SX, SY; const bool bDead = B.Dead[I] > .5f; const float Z = Project({B.X[I], B.Y[I] + (bDead ? .2f : .9f), B.Z[I]}, SX, SY); if (Z < 1) continue; const float K = PH * .5f / C.K / Z, HW = K * (bDead ? .8f : .24f), HH = K * (bDead ? .2f : .9f); for (int Y = std::max(0, int(SY - HH)); Y < std::min<float>(PH, SY + HH); ++Y) for (int X = std::max(0, int(SX - HW)); X < std::min<float>(PW, SX + HW); ++X) if (Depth[Y * PW + X] > Z) { Depth[Y * PW + X] = Z; Film[Y * PW + X] = {.03f, .032f, .035f}; } }
		if (!bGround) for (int I = 0; I < 24; ++I) { float SX, SY; const FVec P = D.Pos + (D.Mouth() - D.Pos) * (-.9f + I * .0826f); const float Z = Project(P, SX, SY), K = PH * .5f / C.K / Z * (I > 20 ? .75f : I < 13 ? 1.5f : .6f); for (int Y = std::max(0, int(SY - K)); Y < std::min<float>(PH, SY + K); ++Y) for (int X = std::max(0, int(SX - K)); X < std::min<float>(PW, SX + K); ++X) if (std::hypot(X - SX, Y - SY) < K && Depth[Y * PW + X] > Z) { Depth[Y * PW + X] = Z; Film[Y * PW + X] = {.06f, .05f, .045f}; } }      // a stand-in for the body, neck and head
		auto Draw = [&](const FCard& Q, int S)
		{
			const float Age = (Fx.Now - Q.Birth) / Q.Life; if (Age < 0 || Age >= 1) return; float SX, SY; FVec P = Q.Where(Fx.Now); const float Size = Q.Size(Fx.Now); if (Q.Look == ELook::Flame) P.Y += Size * .44f; const float Z = Project(P, SX, SY); if (Z < .8f) return; const float K = PH * .5f / C.K / Z, HS = K * Size * .5f; const float Near = Z / std::max(.4f, Size), Soft = Q.Look == ELook::Burst ? Ramp(1.f, 2.8f, Near) : Ramp(.7f, 2.2f, Near);
			if (S == 3) { FVec V = Q.Vel * std::exp(-Q.Drag * (Fx.Now - Q.Birth)); V.Y += Q.Lift * (Fx.Now - Q.Birth); float EX, EY; const float Z2 = Project(P + V * -.03f, EX, EY); if (Z2 < .5f) return; const float A = 1 - Age * Age, Width = std::max(1.2f, HS * 2); const int N = int(std::max(std::fabs(EX - SX), std::fabs(EY - SY))) + 1; for (int I = 0; I <= N; ++I) for (int W = 0; W < int(Width + .5f); ++W) { const int X = int(SX + (EX - SX) * I / N) + W, Y = int(SY + (EY - SY) * I / N); if (X >= 0 && Y >= 0 && X < PW && Y < PH && Depth[Y * PW + X] > Z) Film[Y * PW + X] = Film[Y * PW + X] + Fire(.75f, Q.Tint) * (A * std::min(1.f, HS * 2)); } return; }
			const bool bBurst = Q.Look == ELook::Burst, bFlame = Q.Look == ELook::Flame, bDrop = S == 2; const float Spin = bBurst ? Q.Seed * 6.283f : S == 0 ? (Q.Seed - .5f) * 1.2f : 0, CS = std::cos(Spin), SN = std::sin(Spin), Flip = std::fmod(Q.Seed * 37, 1.f) > .5f ? -1.f : 1.f;
			float F = bFlame ? std::fmod(Q.Seed * 64 + (Fx.Now - Q.Birth) * 38, 64.f) : bDrop ? std::floor(Q.Seed * 3.99f) * 16 + Age * 15 : S == 0 ? 6 + Age * 57 : 2 + Age * (Q.Life < .2f ? 12 : 50); const int F0 = int(F) % 64, F1 = bFlame ? (F0 + 1) % 64 : std::min(F0 + 1, 63); const float Mix = F - std::floor(F);
			const float R = HS * 1.42f; 
#pragma omp parallel for
			for (int Y = std::max(0, int(SY - R)); Y < int(std::min<float>(PH, SY + R)); ++Y) for (int X = std::max(0, int(SX - R)); X < int(std::min<float>(PW, SX + R)); ++X)
			{
				const float A = (X + .5f - SX) / HS, D2 = (Y + .5f - SY) / HS, U = (A * CS + D2 * SN) * Flip * .5f + .5f, V = (-A * SN + D2 * CS) * .5f + .5f; if (U <= 0 || V <= 0 || U >= 1 || V >= 1) continue; const float Fade = std::clamp((Depth[Y * PW + X] - Z) / std::max(.15f, Size * .22f) + (bFlame ? .6f : .15f), 0.f, 1.f) * Soft; if (Fade <= 0) continue; float T0[4], T1[4]; const int Sh = bBurst ? 0 : bFlame ? 1 : bDrop ? 3 : 2; Tap(Sh, F0, U, V, T0); Tap(Sh, F1, U, V, T1); for (int I = 0; I < 4; ++I) T0[I] += (T1[I] - T0[I]) * Mix; FRgb& O = Film[Y * PW + X];
				if (S == 1) { const float In = bFlame ? std::min(1.f, Age * 6) * std::min(1.f, (1 - Age) * 4) : std::min(1.f, (1 - Age) * 5), E = T0[0] * T0[0] * Q.Strength * In, Cover = std::clamp(T0[1] * (bFlame ? .25f : .7f) * In + E * .8f, 0.f, 1.f) * Fade; O = O * (1 - Cover) + FRgb{.05f, .045f, .04f} * (T0[2] * T0[1] * .6f * In * Fade) + Fire(std::min(1.3f, E * 1.25f), Q.Tint) * (.85f * Fade); }
				else if (bDrop) { const float Cover = T0[3] * Q.Strength * Fade, L = .55f + (T0[1] - .5f) * .9f; const FRgb Col = Q.Look == ELook::Blood ? FRgb{.16f, .008f, .005f} : Q.Look == ELook::Mud ? FRgb{.05f, .038f, .026f} : FRgb{.30f, .31f, .31f}; O = O * (1 - Cover) + Col * (L * 1.4f * Cover); }
				else { const float In = std::min(1.f, Age * 7) * (1 - Age) * (1 - Age * .3f), Cover = T0[3] * Q.Strength * In * Fade; FRgb Col = Q.Look == ELook::Smoke ? FRgb{.045f, .043f, .042f} : Q.Look == ELook::Dust ? FRgb{.30f, .235f, .165f} : FRgb{.42f, .43f, .45f}; FRgb Lit = Col * (.45f + .5f * T0[1]) + FRgb{Col.R * 1.2f, Col.G * .95f, Col.B * .7f} * T0[0]; for (const FGlow& G : Fx.Glows) { const FVec To = G.At - P; const float L = To.Dot(To); Lit = Lit + FRgb{Col.R * Of(G.Tint).Light.X, Col.G * Of(G.Tint).Light.Y, Col.B * Of(G.Tint).Light.Z} * (G.Power * 60 * std::max(0.f, 1 - L / G.Reach / G.Reach) / (L + 20) * (1.3f - T0[1])); } O = O * (1 - Cover) + Lit * Cover; }
			}
		};
		int Cards = 0; float Area = 0; for (int S = 0; S < 4; ++S) for (const FCard& Q : Live[S]) { Draw(Q, S); ++Cards; if (S < 3) { float SX, SY; const float Z = Project(Q.Where(Fx.Now), SX, SY); if (Z > .7f * Q.Size(Fx.Now)) { const float H = Q.Size(Fx.Now) / Z / C.K * PH * .25f, W = std::min<float>(PW, SX + H) - std::max(0.f, SX - H), T2 = std::min<float>(PH, SY + H) - std::max(0.f, SY - H); if (W > 0 && T2 > 0) Area += W * T2 / (PW * PH); } } }
		std::printf("%5.2f s: %d cards (%zu %zu %zu %zu), about %.1f screens of overdraw, %zu lights\n", T, Cards, Live[0].size(), Live[1].size(), Live[2].size(), Live[3].size(), Area, Fx.Glows.size());
		char Name[256]; std::snprintf(Name, sizeof Name, "%s%03d.ppm", Argv[3], Out++); FILE* F = std::fopen(Name, "wb"); std::fprintf(F, "P6 %d %d 255\n", PW, PH); std::vector<uint8_t> Px(PW * PH * 3); for (int I = 0; I < PW * PH; ++I) for (int K = 0; K < 3; ++K) { const float V = (&Film[I].R)[K] * 1.25f; Px[I * 3 + K] = uint8_t(std::pow(std::clamp(V * (2.51f * V + .03f) / (V * (2.43f * V + .59f) + .14f), 0.f, 1.f), 1 / 2.2f) * 255); } std::fwrite(Px.data(), 1, Px.size(), F); std::fclose(F);
	}
}
