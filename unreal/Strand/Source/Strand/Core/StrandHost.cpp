#include "StrandHost.h"
#include <algorithm>
#include <numeric>

namespace Strand
{
float FDice::Next()
{
	A += 0x6d2b79f5u; uint32_t T = (A ^ (A >> 15)) * (1u | A); T = (T + (T ^ (T >> 7)) * (61u | T)) ^ T;
	return float((T ^ (T >> 14)) >> 8) / 16777216.f;
}

std::vector<int> ShareOut(FDice& Dice, int Men, int Bands, int Least, int Most)
{
	if (Bands <= 0) return {};
	Least = std::min(Least, Men / Bands); Most = std::max(Most, (Men + Bands - 1) / Bands);
	std::vector<float> Weight(size_t(Bands), 0.f); float Sum = 0;
	for (float& W : Weight) { const float R = Dice.Next(); W = 0.45f + 1.1f * R + (Dice.Next() < 0.15f ? 0.7f : 0.f); Sum += W; }      // now and then a great lord brings many more
	std::vector<int> Out(size_t(Bands), 0); int Left = Men;
	for (int I = 0; I < Bands; ++I) { Out[size_t(I)] = std::clamp(int(std::lround(Men * Weight[size_t(I)] / Sum)), Least, Most); Left -= Out[size_t(I)]; }
	while (Left != 0)
	{      // what the limits took or gave is handed round a few men at a time
		for (int& N : Out) { const int Give = std::clamp(Left, std::max(-5, Least - N), std::min(5, Most - N)); N += Give; Left -= Give; }
	}
	return Out;
}

std::vector<FPlace> StandIn(const FBand& Band)
{
	const int N = std::max(1, Band.Men); FDice Dice(Band.Seed); const float Loose = 1.f - std::clamp(Band.Drill, 0.f, 1.f);
	const float Gap = (Band.bBow ? 1.75f : 1.32f) + 0.42f * Loose, Shape = 1.5f + Dice.Next() * (1.2f + 1.6f * Loose);      // Shape: how many times wider than deep
	const float Abreast = std::sqrt(float(N) * Shape), Phase = Dice.Next() * 6.28f, Tilt = Dice.Around(0.16f * Loose + 0.03f), Lead = (0.8f + 2.6f * Dice.Next()) * (0.4f + Loose);
	std::vector<FPlace> P; P.reserve(size_t(N)); int Rank = 0;
	while (int(P.size()) < N)
	{      // ranks of unequal length, each begun a little to one side of the last
		const int Row = std::min(N - int(P.size()), std::max(3, int(std::lround(Abreast * (1.f + Dice.Around(0.12f + 0.3f * Loose)))))); const float Off = Dice.Around(0.5f + 2.2f * Loose) * Gap;
		for (int K = 0; K < Row; ++K)
		{
			const float Right = (float(K) - (Row - 1) * 0.5f) * Gap + Off, T = Right / (Abreast * Gap * 0.5f);
			P.push_back({Right, -float(Rank) * Gap * 1.05f - Lead * T * T + Right * Tilt + std::sin(Right * 0.33f + Phase) * (0.25f + 0.9f * Loose)});
		}
		++Rank;
	}
	// friends stand together: every man is drawn toward the nearest of a scatter of knots, which leaves lanes and holes between them
	std::vector<FPlace> Knots; for (int K = 0, Many = std::max(1, N / 7); K < Many; ++K) { const FPlace& Q = P[size_t(Dice.Next() * N) % P.size()]; Knots.push_back({Q.Right + Dice.Around(1.f), Q.Ahead + Dice.Around(1.f)}); }
	const float Pull = 0.12f + 0.36f * Loose, Jitter = 0.28f + 0.55f * Loose;
	for (FPlace& Q : P)
	{
		const FPlace* Near = &Knots[0]; float Best = 1e9f; for (const FPlace& K : Knots) { const float A = K.Right - Q.Right, B = K.Ahead - Q.Ahead, D = A * A + B * B; if (D < Best) { Best = D; Near = &K; } }
		Q.Right += (Near->Right - Q.Right) * Pull + Dice.Around(Jitter); Q.Ahead += (Near->Ahead - Q.Ahead) * Pull + Dice.Around(Jitter);
	}
	// some hang back, and the worst drilled hang back furthest
	const int Late = int(float(N) * (0.02f + 0.07f * Loose * Dice.Next() + 0.02f * Loose)); for (int K = 0; K < Late; ++K) { FPlace& Q = P[P.size() - 1 - size_t(K)]; Q.Ahead -= 2.f + Dice.Next() * (4.f + 9.f * Loose); Q.Right += Dice.Around(5.f); }
	for (int Round = 0; Round < 24; ++Round)
	{      // nobody stands in anybody else. Sorted from front to back, only near neighbours have to be compared
		std::sort(P.begin(), P.end(), [](const FPlace& A, const FPlace& B) { return A.Ahead > B.Ahead; }); bool bMoved = false;
		for (size_t I = 0; I < P.size(); ++I) for (size_t J = I + 1; J < P.size() && P[I].Ahead - P[J].Ahead < ManGap; ++J)
		{
			float A = P[J].Right - P[I].Right, B = P[J].Ahead - P[I].Ahead, D = std::hypot(A, B); if (D >= ManGap) continue; if (D < 1e-3f) { A = 1.f; B = 0.f; D = 1.f; P[J].Right += 0.01f; }
			const float Move = (ManGap + 0.02f - D) * 0.52f / D; P[I].Right -= A * Move; P[I].Ahead -= B * Move; P[J].Right += A * Move; P[J].Ahead += B * Move; bMoved = true;
		}
		if (!bMoved) break;
	}
	float MR = 0, MA = 0; for (const FPlace& Q : P) { MR += Q.Right; MA += Q.Ahead; } for (FPlace& Q : P) { Q.Right -= MR / N; Q.Ahead -= MA / N; }
	std::sort(P.begin(), P.end(), [](const FPlace& A, const FPlace& B) { return A.Ahead > B.Ahead; });
	size_t Banner = 0; float Best = 1e9f; for (size_t I = 0; I < std::min(P.size(), size_t(Abreast * 2.f) + 1); ++I) if (std::fabs(P[I].Right) + float(I) * 0.03f < Best) { Best = std::fabs(P[I].Right) + float(I) * 0.03f; Banner = I; }
	std::rotate(P.begin(), P.begin() + long(Banner), P.begin() + long(Banner) + 1); return P;
}
float HalfWidth(const std::vector<FPlace>& Places)
{
	if (Places.empty()) return 0.f; std::vector<float> R; for (const FPlace& P : Places) R.push_back(std::fabs(P.Right)); const size_t At = R.size() * 95 / 100; std::nth_element(R.begin(), R.begin() + long(At), R.end()); return R[At];
}

void Loosen(std::vector<FStation>& S, FDice& Dice, float Amount)
{
	if (S.empty() || Amount <= 0.f) return; const float CX = std::cos(S[0].Yaw), CZ = -std::sin(S[0].Yaw); auto Along = [&](const FStation& Q) { return Q.X * CX + Q.Z * CZ; };      // the way the line runs
	float Lo = 1e9f, Hi = -1e9f; for (const FStation& Q : S) if (!Q.bFixed) { Lo = std::min(Lo, Along(Q)); Hi = std::max(Hi, Along(Q)); } if (Hi <= Lo) return;
	struct FBattleGroup { float Z, Forward, Gather, Turn; }; std::vector<float> Cuts{Lo - 1.f}; const int Many = 3 + int(Dice.Next() * 1.999f);
	for (int K = 1; K < Many; ++K) Cuts.push_back(Lo + (Hi - Lo) * (float(K) + Dice.Around(0.3f)) / Many); Cuts.push_back(Hi + 1.f);
	std::vector<FBattleGroup> G; for (int K = 0; K < Many; ++K) G.push_back({(Cuts[size_t(K)] + Cuts[size_t(K) + 1]) * 0.5f, Dice.Around(26.f) * Amount, (0.05f + 0.12f * Dice.Next()) * Amount, Dice.Around(0.14f) * Amount});
	for (FStation& Q : S)
	{
		const float R0 = Dice.Around(1.f), R1 = Dice.Around(1.f), R2 = Dice.Around(1.f), R3 = Dice.Next(); if (Q.bFixed) continue;
		int K = 0; const float At = Along(Q); while (K + 1 < Many && At > Cuts[size_t(K) + 1]) ++K; const FBattleGroup& B = G[size_t(K)]; const float FX = std::sin(Q.Yaw), FZ = std::cos(Q.Yaw);
		float Forward = B.Forward + (At - B.Z) * B.Turn + R0 * 11.f * Amount; if (Q.Row == 0 && R3 < 0.12f * Amount) Forward += 16.f; else if (R3 > 1.f - 0.12f * Amount) Forward -= 18.f;      // a few are too eager, and a few are late
		const float Shift = (B.Z - At) * B.Gather + R1 * 9.f * Amount; Q.X += CX * Shift + FX * Forward; Q.Z += CZ * Shift + FZ * Forward; Q.Yaw += (R2 * 0.16f + B.Turn * 0.6f) * Amount;
	}
	for (int Round = 0; Round < 40; ++Round)
	{
		bool bMoved = false;
		for (size_t I = 0; I < S.size(); ++I) for (size_t J = I + 1; J < S.size(); ++J)
		{
			FStation& A = S[I]; FStation& B = S[J]; if (A.bFixed && B.bFixed) continue; const float FX = std::sin(A.Yaw), FZ = std::cos(A.Yaw), DX = B.X - A.X, DZ = B.Z - A.Z, Ahead = DX * FX + DZ * FZ, Right = DX * FZ - DZ * FX;
			const float OverR = (A.HalfWide + B.HalfWide) * 0.94f - std::fabs(Right), OverA = (A.HalfDeep + B.HalfDeep) * 0.94f - std::fabs(Ahead); if (OverR <= 0.05f || OverA <= 0.05f) continue; bMoved = true;
			const bool bSideways = OverR < OverA; const float Push = (bSideways ? OverR : OverA) * (A.bFixed || B.bFixed ? 1.02f : 0.51f) * ((bSideways ? Right : Ahead) < 0.f ? -1.f : 1.f), MX = bSideways ? FZ * Push : FX * Push, MZ = bSideways ? -FX * Push : FZ * Push;
			if (!A.bFixed) { A.X -= MX; A.Z -= MZ; } if (!B.bFixed) { B.X += MX; B.Z += MZ; }
		}
		if (!bMoved) break;
	}
}
}
