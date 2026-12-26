#include "StrandWays.h"
#include "StrandSim.h"
#include "StrandTown.h"
#include <algorithm>
#include <cmath>

namespace Strand::Town
{
namespace
{
constexpr float MidX = -20.f, MidZ = 825.f, WideX = 240.f, WideZ = 192.5f;      // the oval of the town wall
float Oval(float X, float Z) { return std::hypot((X - MidX) / WideX, (Z - MidZ) / WideZ); }
bool Deep(float X, float Z) { return HeightAt(X, Z) < TideLow - WadeMost; }

bool Stops(float X0, float Z0, unsigned Open)
{
	float X = X0, Z = Z0; if (Push(X, Z, .5f, Open) && std::hypot(X - X0, Z - Z0) > .55f) return true;
	X = X0; Z = Z0; return Push(X, Z, .05f, Open);      // just inside a face, or where two lengths of wall push different ways
}
FWayGrid MakeStreets()
{
	FWayGrid G; G.Cell = 2.f; G.X0 = -292.f; G.Z0 = 596.f; G.NX = 272; G.NZ = 226; G.Kind.assign(size_t(G.NX) * G.NZ, FWayGrid::Solid); constexpr unsigned All = (1u << Portals) - 1u;
	for (int J = 0; J < G.NZ; ++J) for (int I = 0; I < G.NX; ++I)
	{
		const float X = G.X0 + (I + .5f) * G.Cell, Z = G.Z0 + (J + .5f) * G.Cell; uint8_t& K = G.Kind[size_t(J) * G.NX + I];
		if (Deep(X, Z)) continue;
		if (!Stops(X, Z, 0u)) { K = FWayGrid::Free; continue; }
		if (Stops(X, Z, All)) continue;
		for (int P = 0; P < Portals; ++P) if (Stops(X, Z, All & ~(1u << P))) K = uint8_t(FWayGrid::Door + P);
	}
	// Fences and thin walls can pass between the middles of two cells.
	auto Hits = [&](float X, float Z, unsigned Open) { return Push(X, Z, .35f, Open); };
	G.Shut.assign(G.Kind.size(), 0);
	for (int J = 0; J + 1 < G.NZ; ++J) for (int I = 0; I + 1 < G.NX; ++I)
	{
		const int At = J * G.NX + I; if (G.Kind[size_t(At)] == FWayGrid::Solid) continue; const float X = G.X0 + (I + .5f) * G.Cell, Z = G.Z0 + (J + .5f) * G.Cell;
		for (int Way = 0; Way < 2; ++Way)
		{
			const float A = Way ? 0.f : 1.f, B = Way ? 1.f : 0.f; uint8_t& Next = G.Kind[size_t(At + (Way ? G.NX : 1))]; if (Next == FWayGrid::Solid) continue; unsigned Bars = 0;
			for (float S = .6f; S < 1.5f; S += .4f)
			{
				if (Hits(X + A * S, Z + B * S, All)) { G.Shut[size_t(At)] |= uint8_t(1 << Way); break; }
				if (Hits(X + A * S, Z + B * S, 0u)) for (unsigned P = 0; P < unsigned(Portals); ++P) if (Hits(X + A * S, Z + B * S, All & ~(1u << P))) Bars = FWayGrid::Door + P;
			}
			if (Bars && Next == FWayGrid::Free && G.Kind[size_t(At)] == FWayGrid::Free) Next = uint8_t(Bars);
		}
		for (int S = 0; S < 8; ++S) if (Hits(X + (S < 3 ? -.8f : S < 5 ? 0.f : .8f), Z + (S == 0 || S == 3 || S == 5 ? -.8f : S == 1 || S == 6 ? 0.f : .8f), All)) { G.Kind[size_t(At)] |= FWayGrid::Rough; break; }
	}
	G.Edge(); return G;
}
FWayGrid MakeField()
{
	FWayGrid G; G.Cell = 6.f; G.X0 = -1200.f; G.Z0 = 25.f; G.NX = 400; G.NZ = 267; G.Kind.assign(size_t(G.NX) * G.NZ, FWayGrid::Solid);
	for (int J = 0; J < G.NZ; ++J) for (int I = 0; I < G.NX; ++I)
	{
		const float X = G.X0 + (I + .5f) * G.Cell, Z = G.Z0 + (J + .5f) * G.Cell; if (Oval(X, Z) < 1.1f || Deep(X, Z)) continue;
		if (Deep(X - 2.f, Z) || Deep(X + 2.f, Z) || Deep(X, Z - 2.f) || Deep(X, Z + 2.f)) continue;
		G.Kind[size_t(J) * G.NX + I] = FWayGrid::Free;
	}
	G.Edge(); return G;
}
// The open way through the wall that makes the shortest journey, and the ground just outside it.
bool Exit(float X, float Z, float ToX, float ToZ, unsigned Open, float& OutX, float& OutZ)
{
	float Least = 1e9f; for (int P = 0; P < Portals; ++P)
	{
		if (P == CastleGate || !(Open >> P & 1u)) continue; const FPortal& G = Portal[P]; const float A = G.X - MidX, B = G.Z - MidZ, L = std::max(1.f, std::hypot(A, B)), D = std::hypot(G.X - X, G.Z - Z) + std::hypot(G.X - ToX, G.Z - ToZ);
		if (D < Least) { Least = D; OutX = G.X + A / L * 22.f; OutZ = G.Z + B / L * 22.f; }
	}
	return Least < 1e8f;
}
}

int FWayGrid::At(float X, float Z) const { return std::clamp(int((Z - Z0) / Cell), 0, NZ - 1) * NX + std::clamp(int((X - X0) / Cell), 0, NX - 1); }
bool FWayGrid::Clear(int A, int B, unsigned Doors) const
{
	const int AX = A % NX, AZ = A / NX, DX = B % NX - AX, DZ = B / NX - AZ, N = 2 * std::max(std::abs(DX), std::abs(DZ));
	for (int S = 1; S < N; ++S)
	{
		const float U = AX + float(DX) * S / N, V = AZ + float(DZ) * S / N; const int U0 = int(std::floor(U + .001f)), U1 = int(std::ceil(U - .001f)), V0 = int(std::floor(V + .001f)), V1 = int(std::ceil(V - .001f));
		for (const int C : {V0 * NX + U0, V0 * NX + U1, V1 * NX + U0, V1 * NX + U1}) if (!Open(C, Doors) || (Kind[size_t(C)] & Rough && C != A)) return false;
		if ((U0 != U1 && (!Joined(V0 * NX + U0, V0 * NX + U1) || !Joined(V1 * NX + U0, V1 * NX + U1))) || (V0 != V1 && (!Joined(V0 * NX + U0, V1 * NX + U0) || !Joined(V0 * NX + U1, V1 * NX + U1)))) return false;
	}
	return true;
}
void FWayGrid::Edge()
{
	for (int J = 0; J < NZ; ++J) for (int I = 0; I < NX; ++I)
	{
		if (!(Kind[size_t(J) * NX + I] & ~Marks)) continue; bool bBeside = false;
		for (int B = std::max(0, J - 1); B <= std::min(NZ - 1, J + 1); ++B) for (int A = std::max(0, I - 1); A <= std::min(NX - 1, I + 1); ++A) bBeside |= Kind[size_t(B) * NX + A] == Solid;
		if (bBeside) Kind[size_t(J) * NX + I] |= Tight;
	}
}
// Each battle's town is a layout of its own.
const FWayGrid& Streets() { if (IsSiege()) { static const FWayGrid Siege = MakeStreets(); return Siege; } static const FWayGrid G = MakeStreets(); return G; }
const FWayGrid& Field() { if (IsSiege()) { static const FWayGrid Siege = MakeField(); return Siege; } static const FWayGrid G = MakeField(); return G; }

int FWays::Get(bool bField, bool bNear, float ToX, float ToZ, unsigned Doors)
{
	const FWayGrid& G = bField ? Field() : Streets(); if (bField) Doors = 0; ++Clock;
	const int Coarse = bField ? 5 : bNear ? 4 : 12, Zone = bField ? 0 : InBailey(ToX, ToZ) ? 2 : Within(ToX, ToZ) ? 1 : 0, I = std::clamp(int((ToX - G.X0) / G.Cell), 0, G.NX - 1) / Coarse * Coarse + Coarse / 2, J = std::clamp(int((ToZ - G.Z0) / G.Cell), 0, G.NZ - 1) / Coarse * Coarse + Coarse / 2, Goal = J * G.NX + I;
	for (int N = 0; N < int(Maps.size()); ++N) if (FMap& M = Maps[size_t(N)]; M.Goal == Goal && M.bField == bField && M.bNear == bNear && M.Zone == Zone && M.Doors == Doors) { M.Used = Clock; return N; }
	int Slot = -1;
	if (int(Maps.size()) < Most) { Slot = int(Maps.size()); Maps.emplace_back(); }
	else { unsigned Oldest = ~0u; for (int N = 0; N < Most; ++N) if (Maps[size_t(N)].bDone && Maps[size_t(N)].Used < Oldest) { Oldest = Maps[size_t(N)].Used; Slot = N; } }
	if (Slot < 0) return -1;
	FMap& M = Maps[size_t(Slot)]; M.bField = bField; M.bNear = bNear; M.Zone = Zone; M.Goal = Goal; M.Doors = Doors; M.Used = Clock; M.bDone = false; M.Now = M.Left = 0; M.Far.assign(G.Kind.size(), Unknown); for (auto& R : M.Ring) R.clear();
	// the nearest open ground to the place asked for, on the same side of the walls
	int From = -1, Least = 1 << 30; for (int Wide = bField || bNear ? 6 : 14, B = -Wide; B <= Wide; ++B) for (int A = -Wide; A <= Wide; ++A)
	{
		if (I + A < 0 || I + A >= G.NX || J + B < 0 || J + B >= G.NZ || !G.Open((J + B) * G.NX + I + A, Doors)) continue;
		if (!bField && !bNear) { const float AX = G.X0 + (I + A + .5f) * G.Cell, AZ = G.Z0 + (J + B + .5f) * G.Cell; if ((InBailey(AX, AZ) ? 2 : Within(AX, AZ) ? 1 : 0) != Zone) continue; }
		if (const int D = A * A + B * B; D < Least) { Least = D; From = (J + B) * G.NX + I + A; }
	}
	if (From < 0) { M.bDone = true; return Slot; }
	M.Far[size_t(From)] = 0; M.Ring[0].push_back(From); M.Left = 1; if (bNear) Pending.insert(Pending.begin(), Slot); else Pending.push_back(Slot); return Slot;      // a near map is small, and wanted at once
}
// Rings of equal distance spread from the goal: five for a step, seven for a slanting one, and a little more beside a wall.
bool FWays::Fill(FMap& M, int& Cells)
{
	const FWayGrid& G = M.bField ? Field() : Streets();
	while (M.Left > 0)
	{
		std::vector<int>& R = M.Ring[size_t(M.Now % Rings)]; if (R.empty()) { ++M.Now; continue; }
		if (Cells <= 0) return false;
		if (M.bNear && M.Now > Reach) { for (auto& Q : M.Ring) Q.clear(); M.Left = 0; break; }
		const int At = R.back(); R.pop_back(); --M.Left; if (M.Far[size_t(At)] != M.Now) continue;
		--Cells; const int I = At % G.NX, J = At / G.NX; bool Side[4]; constexpr int SX[4] = {-1, 1, 0, 0}, SZ[4] = {0, 0, -1, 1};
		auto Spread = [&](int To, int Go) { if (G.Kind[size_t(To)] & FWayGrid::Marks) Go += 3; if (const int D = M.Now + Go; D < int(M.Far[size_t(To)]) && D < int(Unknown)) { M.Far[size_t(To)] = uint16_t(D); M.Ring[size_t(D % Rings)].push_back(To); ++M.Left; } };
		for (int S = 0; S < 4; ++S) { const int A = I + SX[S], B = J + SZ[S]; Side[S] = A >= 0 && B >= 0 && A < G.NX && B < G.NZ && G.Open(B * G.NX + A, M.Doors) && G.Joined(At, B * G.NX + A); if (Side[S]) Spread(B * G.NX + A, 5); }
		for (int A = 0; A < 2; ++A) for (int B = 2; B < 4; ++B) if (Side[A] && Side[B]) if (const int To = At + SX[A] + SZ[B] * G.NX; G.Open(To, M.Doors) && G.Joined(To, At + SX[A]) && G.Joined(To, At + SZ[B] * G.NX)) Spread(To, 7);
	}
	return M.bDone = true;
}
void FWays::Step(int Cells)
{
	while (Cells > 0 && !Pending.empty()) { if (!Fill(Maps[size_t(Pending.front())], Cells)) return; Pending.erase(Pending.begin()); }
}
FWays::EAnswer FWays::Follow(bool bField, bool bNear, float X, float Z, float ToX, float ToZ, unsigned Doors, float& DX, float& DZ, bool& bKnown)
{
	const FWayGrid& G = bField ? Field() : Streets(); bKnown = false; int N = Get(bField, bNear, ToX, ToZ, Doors); if (N < 0) return EAnswer::Direct;
	const int From = G.At(X, Z); auto Known = [&](int M, int C) { const FMap& Q = Maps[size_t(M)]; return Q.Far[size_t(C)] != Unknown && (Q.bDone || int(Q.Far[size_t(C)]) < Q.Now); };
	if (!Maps[size_t(N)].bDone && !Known(N, From))
	{      // while the new map is being drawn, the last one to the same place will do, even if a gate has moved since
		int Old = -1; for (int M = 0; M < int(Maps.size()); ++M) if (M != N && Maps[size_t(M)].bDone && Maps[size_t(M)].bField == bField && Maps[size_t(M)].bNear == bNear && Maps[size_t(M)].Zone == Maps[size_t(N)].Zone && Maps[size_t(M)].Goal == Maps[size_t(N)].Goal && (Old < 0 || Maps[size_t(M)].Used > Maps[size_t(Old)].Used)) Old = M;
		if (Old < 0) return EAnswer::Direct; N = Old;
	}
	const FMap& M = Maps[size_t(N)]; int At = From;
	if (!Known(N, At))
	{      // pressed into a wall: any open neighbour will do
		int Best = Unknown; const int I = From % G.NX, J = From / G.NX; for (int B = std::max(0, J - 2); B <= std::min(G.NZ - 1, J + 2); ++B) for (int A = std::max(0, I - 2); A <= std::min(G.NX - 1, I + 2); ++A) if (const int C = B * G.NX + A; Known(N, C) && int(M.Far[size_t(C)]) + 4 * (std::abs(A - I) + std::abs(B - J)) < Best) { Best = M.Far[size_t(C)] + 4 * (std::abs(A - I) + std::abs(B - J)); At = C; }
		if (At == From) return M.bDone ? EAnswer::Closed : EAnswer::Direct;
	}
	else
	{
		// Down the map for a few cells, then straight at the farthest of them that can be seen, so that nobody walks in steps of 45 degrees.
		int Aim = From; for (int S = 0; S < 7; ++S)
		{
			int Next = At, Least = M.Far[size_t(At)]; const int I = At % G.NX, J = At / G.NX;
			for (int B = std::max(0, J - 1); B <= std::min(G.NZ - 1, J + 1); ++B) for (int A = std::max(0, I - 1); A <= std::min(G.NX - 1, I + 1); ++A)
			{
				const int C = B * G.NX + A; if (int(M.Far[size_t(C)]) >= Least || (A != I && B != J ? !G.Open(J * G.NX + A, M.Doors) || !G.Open(B * G.NX + I, M.Doors) || !G.Joined(At, J * G.NX + A) || !G.Joined(At, B * G.NX + I) || !G.Joined(C, J * G.NX + A) || !G.Joined(C, B * G.NX + I) : !G.Joined(At, C))) continue; Least = M.Far[size_t(C)]; Next = C;
			}
			if (Next == At) break;
			At = Next; if (S == 0 || G.Clear(From, At, M.Doors)) Aim = At; else break;
		}
		At = Aim; if (At == From) { bKnown = true; return EAnswer::Direct; }
	}
	bKnown = true;
	DX = G.X0 + (At % G.NX + .5f) * G.Cell - X; DZ = G.Z0 + (At / G.NX + .5f) * G.Cell - Z; const float L = std::max(.01f, std::hypot(DX, DZ)); DX /= L; DZ /= L; return EAnswer::Go;
}
FWays::EAnswer FWays::Find(float X, float Z, float ToX, float ToZ, unsigned Open, float& DX, float& DZ)
{
	const FWayGrid& Town = Streets(); const bool bIn = Oval(X, Z) < 1.02f && Within(X, Z), bTo = Oval(ToX, ToZ) < 1.02f && Within(ToX, ToZ);
	if (std::hypot(ToX - X, ToZ - Z) < 9.f) { float Enter; if (!Blocks(X, HeightAt(X, Z) + 1.f, Z, ToX - X, 0.f, ToZ - Z, Open, Enter) && !Deep((X + ToX) * .5f, (Z + ToZ) * .5f)) return EAnswer::Direct; }
	if (bTo ? Town.Holds(X, Z) : bIn)
	{
		if (!bTo && !Exit(X, Z, ToX, ToZ, Open, ToX, ToZ)) return EAnswer::Closed;
		bool bKnown; if (std::hypot(ToX - X, ToZ - Z) < 60.f) if (const EAnswer A = Follow(false, true, X, Z, ToX, ToZ, Open, DX, DZ, bKnown); bKnown) return A;
		return Follow(false, false, X, Z, ToX, ToZ, Open, DX, DZ, bKnown);
	}
	if (bTo) Exit(X, Z, ToX, ToZ, Open, ToX, ToZ);      // up to the gate first
	// Over open country straight ahead, unless the town or deep water lies between.
	const FWayGrid& G = Field(); const float A = ToX - X, B = ToZ - Z, L = std::hypot(A, B); const int N = int(L / 5.f); bool bFree = true;
	for (int S = 1; S < N && bFree; ++S) bFree = G.Open(G.At(X + A * S / N, Z + B * S / N), 0u) || S < 3 || N - S < 3;
	bool bKnown; return bFree ? EAnswer::Direct : Follow(true, false, X, Z, ToX, ToZ, 0u, DX, DZ, bKnown);
}
}
