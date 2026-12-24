// Simulates burning gas and smoke on a 3D grid and writes each as a sheet of 64 pictures, for the battle's effects.
//   g++ -std=c++17 -O3 -march=native -fopenmp tools/effects/gas.cpp -o /tmp/gas && /tmp/gas burst out.rgba
// Kinds: burst (a ball of dragonfire rolling and burning out), flame (fire standing on the ground, loops), smoke (a puff that billows and thins),
// column and wisp (thick and thin smoke rising from a fire and leaning with the wind, both loop; the frames are twice as tall as wide).
// Output: 2048 x 2048 RGBA bytes (2048 x 4096 for column and wisp), 8 x 8 frames, first frame top left. tools/effects/make_sheets.py turns it into a texture.
//   burst, flame: R heat given off (square root), G smoke cover, B light on the smoke from above, A 255
//   the rest:     R light from the right, G light from above, B light from the left, A cover
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

using Grid = std::vector<float>;
static int NX, NY, NZ;      // x right, y up, z towards the viewer
static float H;             // cell size, with the box one unit wide
static inline size_t Id(int X, int Y, int Z) { return (size_t(Z) * NY + Y) * NX + X; }
static float Smooth(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3 - 2 * T); }

static float Hash(int X, int Y, int Z, int S) { uint32_t K = uint32_t(X) * 374761393u + uint32_t(Y) * 668265263u + uint32_t(Z) * 2147483647u + uint32_t(S) * 1274126177u; K = (K ^ (K >> 13)) * 1274126177u; K ^= K >> 16; K *= 2246822519u; return float((K ^ (K >> 13)) & 0xffffff) / 16777216.f; }
static float Noise(float X, float Y, float Z, int S)
{
	const int I = int(std::floor(X)), J = int(std::floor(Y)), K = int(std::floor(Z)); float U = X - I, V = Y - J, W = Z - K; U = U * U * (3 - 2 * U); V = V * V * (3 - 2 * V); W = W * W * (3 - 2 * W); float R = 0;
	for (int C = 0; C < 8; ++C) R += Hash(I + (C & 1), J + (C >> 1 & 1), K + (C >> 2), S) * (C & 1 ? U : 1 - U) * (C >> 1 & 1 ? V : 1 - V) * (C >> 2 ? W : 1 - W);
	return R * 2 - 1;
}
static float Fbm(float X, float Y, float Z, int S) { float R = 0, A = 0.55f; for (int O = 0; O < 4; ++O) { R += A * Noise(X, Y, Z, S + O); X *= 2.07f; Y *= 2.07f; Z *= 2.07f; A *= 0.5f; } return R; }

static inline float Sample(const Grid& G, float X, float Y, float Z)
{
	X = std::clamp(X, 0.f, NX - 1.001f); Y = std::clamp(Y, 0.f, NY - 1.001f); Z = std::clamp(Z, 0.f, NZ - 1.001f); const int I = int(X), J = int(Y), K = int(Z); const float U = X - I, V = Y - J, W = Z - K; const float* P = &G[Id(I, J, K)]; const size_t SY = NX, SZ = size_t(NX) * NY;
	auto L = [](float A, float B, float T) { return A + (B - A) * T; };
	return L(L(L(P[0], P[1], U), L(P[SY], P[SY + 1], U), V), L(L(P[SZ], P[SZ + 1], U), L(P[SZ + SY], P[SZ + SY + 1], U), V), W);
}

// Velocity lives on the faces between cells (U on the left face, V on the lower, W on the far), which keeps the pressure solve free of checkerboards.
struct FGas
{
	Grid U, V, W, Heat, Soot, P, Div, T1, T2, T3;
	void Size(int X, int Y, int Z) { NX = X; NY = Y; NZ = Z; H = 1.f / NX; for (Grid* G : {&U, &V, &W, &Heat, &Soot, &P, &Div, &T1, &T2, &T3}) G->assign(size_t(X) * Y * Z, 0.f); }
	// carried along by the flow, with a second look back (MacCormack) that keeps the edges crisp. OX, OY and OZ say where in its cell the value lives.
	void Carry(const Grid& Q, Grid& Out, float OX, float OY, float OZ, float Dt)
	{
		Grid &Fwd = T3, &A = T1, &B = T2, &C = Div; const float K = Dt / H;
#pragma omp parallel for collapse(2)
		for (int Z = 0; Z < NZ; ++Z) for (int Y = 0; Y < NY; ++Y) for (int X = 0; X < NX; ++X)
		{
			const size_t I = Id(X, Y, Z); const float PX = X - OX, PY = Y - OY, PZ = Z - OZ; A[I] = Sample(U, PX + 0.5f, PY, PZ) * K; B[I] = Sample(V, PX, PY + 0.5f, PZ) * K; C[I] = Sample(W, PX, PY, PZ + 0.5f) * K; Fwd[I] = Sample(Q, X - A[I], Y - B[I], Z - C[I]);
		}
#pragma omp parallel for collapse(2)
		for (int Z = 0; Z < NZ; ++Z) for (int Y = 0; Y < NY; ++Y) for (int X = 0; X < NX; ++X)
		{
			const size_t I = Id(X, Y, Z); const float R = Fwd[I] + 0.5f * (Q[I] - Sample(Fwd, X + A[I], Y + B[I], Z + C[I]));
			const int I0 = std::clamp(int(X - A[I]), 0, NX - 2), J0 = std::clamp(int(Y - B[I]), 0, NY - 2), K0 = std::clamp(int(Z - C[I]), 0, NZ - 2); float Lo = 1e9f, Hi = -1e9f; for (int N = 0; N < 8; ++N) { const float S = Q[Id(I0 + (N & 1), J0 + (N >> 1 & 1), K0 + (N >> 2))]; Lo = std::min(Lo, S); Hi = std::max(Hi, S); }
			Out[I] = R < Lo || R > Hi ? Fwd[I] : R;
		}
	}
	// swirls the grid would smooth away are pushed back in
	void Curl(float Strength, float Dt)
	{
		Grid &M = T1, &FX = T2, &FY = T3, &FZ = Div; for (Grid* G : {&M, &FX, &FY, &FZ}) std::fill(G->begin(), G->end(), 0.f); const size_t SY = NX, SZ = size_t(NX) * NY;
		auto CU = [&](size_t I) { return (U[I] + U[I + 1]) * 0.5f; }; auto CV = [&](size_t I) { return (V[I] + V[I + SY]) * 0.5f; }; auto CW = [&](size_t I) { return (W[I] + W[I + SZ]) * 0.5f; };
		auto Whirl = [&](size_t I, float* O) { O[0] = (CW(I + SY) - CW(I - SY) - CV(I + SZ) + CV(I - SZ)) * 0.5f / H; O[1] = (CU(I + SZ) - CU(I - SZ) - CW(I + 1) + CW(I - 1)) * 0.5f / H; O[2] = (CV(I + 1) - CV(I - 1) - CU(I + SY) + CU(I - SY)) * 0.5f / H; };
#pragma omp parallel for collapse(2)
		for (int Z = 1; Z < NZ - 2; ++Z) for (int Y = 1; Y < NY - 2; ++Y) for (int X = 1; X < NX - 2; ++X) { float O[3]; const size_t I = Id(X, Y, Z); Whirl(I, O); M[I] = std::sqrt(O[0] * O[0] + O[1] * O[1] + O[2] * O[2]); }
#pragma omp parallel for collapse(2)
		for (int Z = 2; Z < NZ - 3; ++Z) for (int Y = 2; Y < NY - 3; ++Y) for (int X = 2; X < NX - 3; ++X)
		{
			const size_t I = Id(X, Y, Z); const float G[3] = {M[I + 1] - M[I - 1], M[I + SY] - M[I - SY], M[I + SZ] - M[I - SZ]}; float O[3]; const float K = Strength * H * Dt / (std::sqrt(G[0] * G[0] + G[1] * G[1] + G[2] * G[2]) + 1.f); Whirl(I, O);
			FX[I] = K * (G[1] * O[2] - G[2] * O[1]); FY[I] = K * (G[2] * O[0] - G[0] * O[2]); FZ[I] = K * (G[0] * O[1] - G[1] * O[0]);
		}
		Push(FX, FY, FZ);
	}
	// a push worked out at cell centres, shared between each cell's faces
	void Push(const Grid& FX, const Grid& FY, const Grid& FZ)
	{
		const size_t SY = NX, SZ = size_t(NX) * NY;
#pragma omp parallel for collapse(2)
		for (int Z = 1; Z < NZ; ++Z) for (int Y = 1; Y < NY; ++Y) for (int X = 1; X < NX; ++X) { const size_t I = Id(X, Y, Z); U[I] += (FX[I] + FX[I - 1]) * 0.5f; V[I] += (FY[I] + FY[I - SY]) * 0.5f; W[I] += (FZ[I] + FZ[I - SZ]) * 0.5f; }
	}
	// makes the flow push outward by Swell and nowhere else. The floor is solid when bFloor is set; the other sides are open.
	void Settle(const Grid* Swell, float Amount, bool bFloor, int Rounds)
	{
		const size_t SY = NX, SZ = size_t(NX) * NY; if (bFloor) for (int Z = 0; Z < NZ; ++Z) for (int X = 0; X < NX; ++X) V[Id(X, 0, Z)] = V[Id(X, 1, Z)] = 0;
#pragma omp parallel for collapse(2)
		for (int Z = 1; Z < NZ - 1; ++Z) for (int Y = 1; Y < NY - 1; ++Y) for (int X = 1; X < NX - 1; ++X) { const size_t I = Id(X, Y, Z); Div[I] = (U[I + 1] - U[I] + V[I + SY] - V[I] + W[I + SZ] - W[I]) * H - (Swell ? (*Swell)[I] * Amount * H * H : 0.f); }
		const float Over = NY > NX ? 1.92f : 1.8f;      // a tall box needs a bolder step to settle
		for (int R = 0; R < Rounds * 2; ++R)
		{
#pragma omp parallel for collapse(2)
			for (int Z = 1; Z < NZ - 1; ++Z) for (int Y = 1; Y < NY - 1; ++Y) for (int X = 1 + ((Y + Z + R) & 1); X < NX - 1; X += 2) { const size_t I = Id(X, Y, Z); const float Below = bFloor && Y == 1 ? P[I] : P[I - SY]; P[I] += Over * ((P[I - 1] + P[I + 1] + Below + P[I + SY] + P[I - SZ] + P[I + SZ] - Div[I]) / 6.f - P[I]); }
		}
#pragma omp parallel for collapse(2)
		for (int Z = 1; Z < NZ; ++Z) for (int Y = 1; Y < NY; ++Y) for (int X = 1; X < NX; ++X) { const size_t I = Id(X, Y, Z); U[I] -= (P[I] - P[I - 1]) / H; if (!(bFloor && Y == 1)) V[I] -= (P[I] - P[I - SY]) / H; W[I] -= (P[I] - P[I - SZ]) / H; }
	}
	void Flow(float Dt) { static Grid A, B, C, D, E; for (Grid* G : {&A, &B, &C, &D, &E}) G->resize(U.size()); Carry(U, A, 0.5f, 0, 0, Dt); Carry(V, B, 0, 0.5f, 0, Dt); Carry(W, C, 0, 0, 0.5f, Dt); Carry(Heat, D, 0, 0, 0, Dt); Carry(Soot, E, 0, 0, 0, Dt); U.swap(A); V.swap(B); W.swap(C); Heat.swap(D); Soot.swap(E); }
};

constexpr int Tile = 256, Across = 8, Frames = 64, Sheet = Tile * Across; static int Tall = Tile; static bool bRising = false;
struct FShot { std::vector<float> C[4]; FShot() { for (auto& X : C) X.assign(Tile * Tall, 0.f); } };

// looks straight through the gas. Light on the smoke comes from sums taken along each axis first.
static FShot Look(const FGas& G, bool bFire, float Thick)
{
	const size_t N = G.Soot.size(); Grid Up(N), Right(N), Left(N); const float K = Thick * H * 0.55f;
#pragma omp parallel for
	for (int Z = 0; Z < NZ; ++Z)
	{
		for (int X = 0; X < NX; ++X) { float S = 0; for (int Y = NY - 1; Y >= 0; --Y) { const size_t I = Id(X, Y, Z); S += G.Soot[I]; Up[I] = std::exp(-S * K); } }
		for (int Y = 0; Y < NY; ++Y) { float S = 0; for (int X = NX - 1; X >= 0; --X) { const size_t I = Id(X, Y, Z); S += G.Soot[I]; Right[I] = std::exp(-S * K); } S = 0; for (int X = 0; X < NX; ++X) { const size_t I = Id(X, Y, Z); S += G.Soot[I]; Left[I] = std::exp(-S * K); } }
	}
	FShot O; const float Span = float(NX - 1);
#pragma omp parallel for
	for (int PY = 0; PY < Tall; ++PY) for (int PX = 0; PX < Tile; ++PX)
	{
		const float X = (PX + 0.5f) / Tile * Span, Y = (1.f - (PY + 0.5f) / Tall) * (NY - 1.f); float Clear = 1, E = 0, L[3] = {0, 0, 0}, Hot = 1;
		for (float Z = NZ - 1.f; Z > 0; Z -= 0.75f)
		{
			const float S = std::max(0.f, Sample(G.Soot, X, Y, Z)), T = bFire ? std::max(0.f, Sample(G.Heat, X, Y, Z)) : 0.f; if (S < 1e-4f && T < 1e-3f) continue;
			const float A = 1.f - std::exp(-S * Thick * H * 0.75f); L[0] += Clear * A * Sample(Right, X, Y, Z); L[1] += Clear * A * Sample(Up, X, Y, Z); L[2] += Clear * A * Sample(Left, X, Y, Z);
			// hot gas glows and hides what is behind it a little, which gives the flame its folds
			const float F = Smooth(0.08f, 0.9f, T), Q = 1.f - std::exp(-F * 26.f * H * 0.75f); E += Clear * Hot * Q * (0.25f + F * F * 1.6f); Hot *= 1.f - Q; Clear *= 1.f - A;
		}
		const float RX = std::fabs((PX + 0.5f) / Tile * 2 - 1), RY = (PY + 0.5f) / Tall * 2 - 1, Edge = Smooth(1.f, bRising ? 0.62f : 0.84f, RX) * (bRising ? Smooth(-1.f, -0.35f, RY) * Smooth(1.f, 0.975f, RY) : Smooth(1.f, 0.84f, std::fabs(RY))); const int I = PY * Tile + PX; const float A = 1.f - Clear;
		if (bFire) { O.C[0][I] = E * Edge; O.C[1][I] = A * Edge; O.C[2][I] = A > 1e-3f ? L[1] / A : 1.f; O.C[3][I] = 1.f; }
		else { for (int C = 0; C < 3; ++C) O.C[C][I] = A > 1e-3f ? L[C] / A : 1.f; O.C[3][I] = A * Edge; }
	}
	return O;
}

int main(int Argc, char** Argv)
{
	if (Argc < 3) { std::puts("gas burst|flame|smoke|column|wisp out.rgba"); return 1; } const std::string Kind = Argv[1]; const int N = Argc > 3 ? std::atoi(Argv[3]) : 144; const bool bBurst = Kind == "burst", bFlame = Kind == "flame", bSmoke = Kind == "smoke", bColumn = Kind == "column", bWisp = Kind == "wisp"; bRising = bColumn || bWisp; if (bRising) Tall = Tile * 2; const bool bLoops = bFlame || bRising, bDull = bSmoke || bRising;
	FGas G; G.Size(N, bRising ? N * 2 : N, bFlame ? N / 2 : bRising ? N * 3 / 4 : N); std::vector<FShot> Shots;
	auto Each = [](auto&& Fn) {
#pragma omp parallel for collapse(2)
		for (int Z = 0; Z < NZ; ++Z) for (int Y = 0; Y < NY; ++Y) for (int X = 0; X < NX; ++X) Fn(Id(X, Y, Z), (X + 0.5f) * H - 0.5f, (Y + 0.5f) * H, (Z + 0.5f) * H - NZ * H * 0.5f); };
	const int Lead = bFlame ? 90 : bRising ? 170 : 0, Extra = bFlame ? 16 : bRising ? 26 : 0, Sub = bLoops ? 2 : 3; const float Dt = (bLoops ? 0.020f : bBurst ? 0.0135f : 0.030f) / Sub;
	if (!bLoops) Each([&](size_t I, float X, float Y, float Z)
	{
		Y -= bSmoke ? 0.42f : 0.46f; const float R = std::sqrt(X * X + Y * Y + Z * Z), Lump = Fbm(X * 7, Y * 7, Z * 7, 11), In = Smooth(0.03f, -0.03f, R - (bSmoke ? 0.17f : 0.155f) - Lump * 0.10f); G.Heat[I] = In * (bSmoke ? 0.5f : 1.05f + 0.35f * Lump); G.Soot[I] = In * (bSmoke ? 1.f : 0.15f);
		const float K = bSmoke ? 0.35f : 1.5f; G.U[I] = In * K * Fbm(X * 6 + 5, Y * 6, Z * 6, 31) * 1.6f + X * In * 2.f; G.V[I] = In * K * Fbm(X * 6, Y * 6 + 9, Z * 6, 47) * 1.6f + Y * In * 2.f; G.W[I] = In * K * Fbm(X * 6, Y * 6, Z * 6 + 3, 59) * 1.6f + Z * In * 2.f;
	});
	for (int F = -Lead; F < Frames + Extra; ++F)
	{
		if (F >= 0) Shots.push_back(Look(G, !bDull, bColumn ? 42.f : bWisp ? 24.f : bSmoke ? 34.f : bFlame ? 9.f : 20.f)); const float Age = float(F) / Frames;
		for (int S = 0; S < Sub; ++S)
		{
			const float Now = (F * Sub + S) * Dt;
			if (bFlame) Each([&](size_t I, float X, float Y, float Z)
			{
				const float R = std::sqrt(X * X + Z * Z * 1.6f), Bed = Smooth(0.31f, 0.10f, R + 0.15f * Noise(X * 8, Now * 2.f, Z * 8, 3)) * Smooth(0.085f, 0.02f, Y + 0.05f * Noise(X * 17, Now * 3.f, Z * 17, 5)), Lick = Smooth(-0.35f, 0.5f, Noise(X * 8 + 40, Now * 2.6f, Z * 8, 7)); if (Bed > 0.f) { G.Heat[I] = std::max(G.Heat[I], Bed * (0.30f + 1.25f * Lick)); G.V[I] += Bed * Dt * 3.f; }
			});
			if (bRising) Each([&](size_t I, float X, float Y, float Z)      // the fire below feeds it in gulps
			{
				const float Big = bColumn ? 0.125f : 0.075f, A = X + 0.27f, R = std::sqrt(A * A + Z * Z) + 0.05f * Noise(X * 12, Now * 2.4f - Y * 8, Z * 12, 3), Bed = Smooth(Big, Big * 0.35f, R) * Smooth(0.11f, 0.03f, Y), Gulp = 0.65f + 0.35f * Noise(X * 9, Now * 3.1f, Z * 9 + 8, 7);
				if (Bed > 0.f) { G.Heat[I] = std::max(G.Heat[I], Bed * Gulp); G.Soot[I] = std::max(G.Soot[I], Bed * (0.55f + 0.45f * Gulp)); } G.U[I] += (0.40f * Smooth(0.05f, 1.6f, Y) - G.U[I]) * Dt * 1.6f; const float Rim = std::max({Smooth(0.30f, 0.48f, std::fabs(X)), Smooth(0.20f, 0.35f, std::fabs(Z)), Smooth(1.75f, 1.97f, Y)}), Keep = 1.f - std::min(1.f, 14.f * Dt * Rim + (Rim > 0.97f ? 1.f : 0.f)); G.Soot[I] *= Keep; G.Heat[I] *= Keep;      // nothing may gather against the sides of the box
			});
			const float Lift = bRising ? 13.f : bFlame ? 7.0f : bBurst ? 1.5f : 0.35f, Cool = bRising ? 0.10f : bFlame ? 0.95f : bBurst ? 1.35f + Age * 0.8f : 0.4f, Thin = bColumn ? 0.10f : bWisp ? 0.30f : bFlame ? 1.6f : bBurst ? 0.9f + 2.2f * Age : 0.35f + 0.9f * Age, Drag = bRising ? 0.12f : bSmoke ? 0.7f : bBurst ? 1.1f : 0.3f;
			Each([&](size_t I, float X, float Y, float Z)
			{
				float& T = G.Heat[I]; const float Was = T; G.V[I] += Lift * T * Dt; T = std::max(0.f, T - Cool * Dt * (0.6f + 0.5f * T)); if (!bDull) G.Soot[I] += Smooth(0.02f, 0.2f, Was) * Smooth(0.75f, 0.25f, Was) * Dt * (bFlame ? 0.7f : 2.6f);
				G.Soot[I] *= 1.f - Thin * Dt; const float K = 1.f - Drag * Dt; G.U[I] *= K; G.V[I] *= K; G.W[I] *= K;
				if (Was > 0.02f || G.Soot[I] > 0.02f) { const float A = (bRising ? 2.2f : bFlame ? 2.6f : bBurst ? 5.f : 0.8f) * Dt; G.U[I] += A * Noise(X * 14, Y * 14 - Now * 2, Z * 14 + Now, 71); G.V[I] += A * Noise(X * 14 + 7, Y * 14 - Now * 2, Z * 14 + Now, 73); G.W[I] += A * Noise(X * 14, Y * 14 - Now * 2 + 5, Z * 14 + Now, 79); }
			});
			G.Curl(bRising ? 6.f : bFlame ? 7.f : bBurst ? 9.f : 5.f, Dt); G.Settle(bBurst || bSmoke ? &G.Heat : nullptr, bBurst ? 7.f * (1.f - Age) : 1.6f * (1.f - Age), bLoops, bRising ? 48 : 22); G.Flow(Dt);
		}
		if (F % 8 == 0) { std::fprintf(stderr, "%s %d\n", Kind.c_str(), F); }
	}
	if (bLoops) for (int F = 0; F < Extra; ++F) { const float K = float(F + 1) / (Extra + 1); for (int C = 0; C < 4; ++C) for (size_t I = 0; I < Shots[0].C[0].size(); ++I) Shots[F].C[C][I] = Shots[F].C[C][I] * K + Shots[Frames + F].C[C][I] * (1 - K); }      // the end runs into the start
	float Top = 0; if (!bDull) { std::vector<float> All; for (int F = 0; F < Frames; ++F) for (float V : Shots[F].C[0]) if (V > 0.02f) All.push_back(V); std::nth_element(All.begin(), All.begin() + All.size() * 995 / 1000, All.end()); Top = All[All.size() * 995 / 1000]; std::fprintf(stderr, "brightest %.3f\n", Top); }
	std::vector<uint8_t> Out(size_t(Sheet) * Tall * Across * 4);
	for (int F = 0; F < Frames; ++F) for (int Y = 0; Y < Tall; ++Y) for (int X = 0; X < Tile; ++X) for (int C = 0; C < 4; ++C) { float V = Shots[F].C[C][Y * Tile + X]; if (!bDull && C == 0) V = std::sqrt(V / Top); Out[((size_t(F / Across) * Tall + Y) * Sheet + (F % Across) * Tile + X) * 4 + C] = uint8_t(std::clamp(V, 0.f, 1.f) * 255.f + 0.5f); }
	if (FILE* O = std::fopen(Argv[2], "wb")) { std::fwrite(Out.data(), 1, Out.size(), O); std::fclose(O); return 0; } return 1;
}
