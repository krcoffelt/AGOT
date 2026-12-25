#include "StrandCaptain.h"
#include <algorithm>

namespace Strand
{
namespace
{
constexpr float Never = 1e9f;
float Apart(const FSighting& A, const FSighting& B) { return std::hypot(A.X - B.X, A.Z - B.Z); }
float Bits(uint32_t& A) { A = (A ^ (A >> 16)) * 0x45d9f3bu; A = (A ^ (A >> 16)) * 0x45d9f3bu; A ^= A >> 16; A += 0x9e3779b9u; return float(A >> 8) / 16777216.f; }
// how long a low dragon's path takes to come over this spot, or Never
float DragonIn(const FDanger& D, const FSighting& Me, float& Aside)
{
	const float V = std::hypot(D.VX, D.VZ), A = Me.X - D.X, B = Me.Z - D.Z, Far = std::hypot(A, B); Aside = 1.f; if (V < 3.f) return Far < 45.f ? 0.f : Never;
	const float Along = (A * D.VX + B * D.VZ) / V, Off = (A * D.VZ - B * D.VX) / V; Aside = Off >= 0.f ? 1.f : -1.f; if (Along < -12.f || std::fabs(Off) > Me.HalfWide + 16.f) return Never; return std::max(0.f, Along) / V;
}
}

FTemper TemperOf(uint32_t Seed, float Drill)
{
	uint32_t A = Seed * 2654435761u + 17u; Bits(A); const float Bold = Bits(A), Wary = Bits(A), Sly = Bits(A), Slow = Bits(A);
	return {Bold, Wary, Sly, 0.4f + (2.2f - 1.4f * std::clamp(Drill, 0.f, 1.f)) * Slow};
}

FWill Decide(int Me, const std::vector<FSighting>& All, const std::vector<FDanger>& Dangers, FMind& M, float Time)
{
	const FSighting& U = All[size_t(Me)]; const int Many = int(All.size()); FWill W; W.X = U.X; W.Z = U.Z; W.Yaw = U.Yaw;
	auto Good = [&](int V) { return V >= 0 && V < Many && !All[size_t(V)].bGone && !All[size_t(V)].bBroken; };
	auto Take = [&](EPlan Plan, float Seconds) { if (M.Plan != Plan) M.Since = Time; M.Plan = Plan; M.Until = Time + Seconds; };
	auto Give = [&](float X, float Z, float Pace, float Open) { W.Plan = M.Plan; W.Foe = M.Foe; W.X = X; W.Z = Z; W.Pace = Pace; W.Open = Open; return W; };
	auto Aside = [&](const FSighting& E) { return std::fabs((E.X - U.X) * std::cos(U.Yaw) - (E.Z - U.Z) * std::sin(U.Yaw)); };      // how far to the left or right of straight ahead
	auto Toward = [&](float X, float Z) { return std::atan2(X - U.X, Z - U.Z); };

	// a dragon comes first: nobody stands under it. Bowmen with cool heads stay to shoot
	if (M.Plan != EPlan::Scatter && Time > M.ScatterAfter) for (const FDanger& D : Dangers)
	{
		float Side = 1; if (!D.bDragon || D.Side == U.Side) continue; const float In = DragonIn(D, U, Side); if (In > 1.2f + 2.2f * M.Temper.Wary || (U.bFighting && In > 1.f)) continue;
		if (U.bBow && M.Temper.Bold > 0.6f) continue; const float V = std::max(1.f, std::hypot(D.VX, D.VZ)); M.X = D.VZ / V * Side; M.Z = -D.VX / V * Side; M.ScatterAfter = Time + 16.f + 10.f * M.Temper.Bold; Take(EPlan::Scatter, 3.2f + 2.f * M.Temper.Wary); break;
	}
	if (M.Plan == EPlan::Scatter) { if (Time < M.Until) { W = Give(U.X + M.X * 30.f, U.Z + M.Z * 30.f, U.bFighting ? 2.f : 4.4f, 2.3f); W.Heart = -0.006f; return W; } Take(EPlan::Rally, 3.f + 2.f * M.Temper.Slow); }

	// what is around him
	int Near = -1, NearFriend = -1, Ours = 0, Theirs = 0; float NearD = Never, FriendD = Never, Press = 0;
	for (int V = 0; V < Many; ++V)
	{
		const FSighting& E = All[size_t(V)]; if (V == Me || E.bGone || E.bBroken) continue; const float D = Apart(U, E);
		if (E.Side == U.Side) { if (D < 60.f) Ours += E.Men; if (D < FriendD && !E.bBow && E.Morale > 0.45f) { FriendD = D; NearFriend = V; } }
		else { if (D < 60.f) Theirs += E.Men; if (D < NearD) { NearD = D; Near = V; } if (D < 40.f && (E.Foe == Me || E.bFighting)) Press += float(E.Men); }
	}
	if (Near < 0) { M.Foe = -1; Take(EPlan::Wait, 1.f); return Give(U.X, U.Z, 0.f, 1.f); }
	const FSighting& N = All[size_t(Near)]; const float Facing = std::cos(Toward(N.X, N.Z) - U.Yaw);

	// horse coming straight at them: spears stand and close up, bowmen get out of the way, and the rest do as their captain dares
	if (!U.bFighting && M.Plan != EPlan::Brace && M.Plan != EPlan::GiveGround) for (const FDanger& D : Dangers)
	{
		if (!D.bHorse || D.Side == U.Side) continue; const float A = U.X - D.X, B = U.Z - D.Z, Far = std::max(1.f, std::hypot(A, B)), V = (A * D.VX + B * D.VZ) / Far; if (Far > 95.f || V < 3.f || V < 0.8f * std::hypot(D.VX, D.VZ)) continue;
		M.X = D.X; M.Z = D.Z; if (U.bBow) Take(EPlan::GiveGround, 4.f); else if (U.bSpear || M.Temper.Wary > 0.35f) { Take(EPlan::Brace, 4.f); M.bHorse = true; } break;
	}
	if (M.bHorse) { if (M.Plan == EPlan::Brace && Time < M.Until && !U.bFighting) { M.Foe = Near; W = Give(U.X, U.Z, 0.f, 0.8f); W.Yaw = Toward(M.X, M.Z); W.Heart = 0.012f; return W; } M.bHorse = false; if (M.Plan == EPlan::Brace) M.Until = 0; }

	// bowmen keep their distance, and choose a target that is not tangled up with their own friends
	if (U.bBow)
	{
		if (NearD < 38.f && !N.bBow && !U.bFighting && Time > M.BackAfter) { M.BackAfter = Time + 14.f; Take(EPlan::GiveGround, 5.f); }
		if (M.Plan == EPlan::GiveGround && Time < M.Until) { M.Foe = Near; const float L = std::max(1.f, NearD); W = Give(U.X - (N.X - U.X) / L * 25.f, U.Z - (N.Z - U.Z) / L * 25.f, 3.4f, 1.3f); W.Yaw = U.Yaw; return W; }
		if (!Good(M.Foe) || Time > M.Until)
		{
			float Best = Never; int Pick = Near;
			for (int V = 0; V < Many; ++V) { const FSighting& E = All[size_t(V)]; if (!Good(V) || E.Side == U.Side) continue; const float D = Apart(U, E), S = D + Aside(E) * 0.5f + (E.bFighting ? 45.f : 0.f) - std::min(40.f, float(E.Men) * 0.12f) + (E.bBow ? -12.f : 0.f); if (S < Best) { Best = S; Pick = V; } }
			M.Foe = Pick; Take(EPlan::Shoot, 5.f + 4.f * M.Temper.Slow);
		}
		M.Plan = U.bFighting ? EPlan::Fight : EPlan::Shoot; const FSighting& E = All[size_t(M.Foe)]; const float D = Apart(U, E); W = Give(E.X, E.Z, D > 138.f ? 2.1f : 0.f, 1.f); W.Yaw = Toward(E.X, E.Z); return W;
	}

	// a company that is being ground down steps back a little, toward friends if it has any, and tries again. Bold captains do not
	const bool bWorn = U.Morale < 0.22f + 0.26f * M.Temper.Wary, bCrushed = Press > U.Men * 1.7f && Ours + U.Men < Theirs * 0.6f;
	if (U.bFighting && Time > M.BackAfter && M.Temper.Bold < 0.75f && (bWorn || bCrushed)) { M.BackAfter = Time + 38.f; Take(EPlan::GiveGround, 5.f + 4.f * M.Temper.Wary); }
	if (M.Plan == EPlan::GiveGround)
	{
		if (Time < M.Until)
		{
			M.Foe = Near; float A = U.X - N.X, B = U.Z - N.Z, L = std::max(1.f, std::hypot(A, B)); A /= L; B /= L; if (NearFriend >= 0 && FriendD > 15.f && FriendD < 110.f) { const FSighting& F = All[size_t(NearFriend)]; const float C = (F.X - U.X) / FriendD, D = (F.Z - U.Z) / FriendD; if (A * C + B * D > -0.2f) { A += C * 0.8f; B += D * 0.8f; L = std::max(0.1f, std::hypot(A, B)); A /= L; B /= L; } }
			W = Give(U.X + A * 14.f, U.Z + B * 14.f, 1.5f, 1.05f); W.Yaw = Toward(N.X, N.Z); return W;
		}
		Take(EPlan::Rally, 4.f + 5.f * M.Temper.Wary);
	}
	if (M.Plan == EPlan::Rally) { if (Time < M.Until && NearD > 14.f) { M.Foe = Near; W = Give(U.X, U.Z, 0.f, 0.85f); W.Yaw = Toward(N.X, N.Z); W.Heart = FriendD < 45.f ? 0.035f : 0.02f; return W; } M.Until = 0; }

	// somebody is cutting his men down: a bold company turns on him, as long as he is near and not too many are after him already
	if (Time > M.HuntAfter && !U.bFighting && M.Temper.Bold > 0.35f) for (const FDanger& D : Dangers)
	{
		if (D.bDragon || D.bHorse || D.Side == U.Side || D.Weight < 0.25f || std::hypot(D.X - U.X, D.Z - U.Z) > 30.f + 45.f * D.Weight * M.Temper.Bold) continue; M.HuntAfter = Time + 30.f; Take(EPlan::Hunt, 9.f); M.Foe = Near; break;
	}
	if (M.Plan == EPlan::Hunt) { const FDanger* Prey = nullptr; for (const FDanger& D : Dangers) if (!D.bDragon && !D.bHorse && D.Side != U.Side) Prey = &D; if (Prey && Time < M.Until && !U.bFighting) { W = Give(Prey->X, Prey->Z, 3.9f, 0.95f); W.Yaw = Toward(Prey->X, Prey->Z); return W; } M.Until = 0; }

	if (U.bFighting)
	{      // locked in. If the nearest enemy is on his flank, the company turns to him
		M.Foe = Near; Take(EPlan::Fight, 1.f); W = Give(U.X, U.Z, 0.f, bWorn ? 0.88f : 1.f); if (Facing < 0.75f) W.Yaw = Toward(N.X, N.Z); return W;
	}
	// a charge is coming: spears always meet it standing, others when they are cautious, and close up shoulder to shoulder
	const float Closing = -((N.VX - U.VX) * (N.X - U.X) + (N.VZ - U.VZ) * (N.Z - U.Z)) / std::max(1.f, NearD);
	if (M.Plan != EPlan::Brace && !N.bBow && NearD < 46.f && Closing > 1.6f && (U.bSpear || M.Temper.Wary > 0.62f || N.Men > U.Men * 1.5f) && Time > M.BackAfter - 30.f) Take(EPlan::Brace, 5.f);
	if (M.Plan == EPlan::Brace) { if (Time < M.Until && NearD < 60.f) { M.Foe = Near; W = Give(U.X, U.Z, 0.f, 0.82f); W.Yaw = Toward(N.X, N.Z); W.Heart = 0.012f; return W; } M.Until = 0; }

	// choose anew only when the last choice has run out or has come to nothing, so that a company does not dither
	if (!Good(M.Foe) || Time > M.Until || (M.Plan != EPlan::Flank && M.Plan != EPlan::Support && M.Plan != EPlan::Advance))
	{
		int Help = -1; float Need = Never;      // a neighbour in trouble
		for (int V = 0; V < Many; ++V) { const FSighting& F = All[size_t(V)]; if (V == Me || !Good(V) || F.Side != U.Side || !F.bFighting || !Good(F.Foe)) continue; const float D = Apart(U, F); if (D > 85.f) continue; const float S = D - (F.Claims > 1 ? 30.f : 0.f) - (F.Morale < 0.45f ? 35.f : 0.f); if ((F.Claims > 1 || F.Morale < 0.45f) && S < Need) { Need = S; Help = V; } }
		int Pick = Near; float Best = Never;
		for (int V = 0; V < Many; ++V)
		{
			const FSighting& E = All[size_t(V)]; if (!Good(V) || E.Side == U.Side) continue; const float D = Apart(U, E);
			const float S = D + Aside(E) * 0.9f + float(E.Claims - (M.Foe == V)) * 14.f + (M.Foe == V ? -12.f : 0.f) + (E.Morale - 0.6f) * 16.f * M.Temper.Sly + (E.bBow && !E.bFighting ? -18.f * M.Temper.Sly : 0.f) + (E.bFighting && !U.bHemmed ? -26.f * M.Temper.Sly : 0.f); if (S < Best) { Best = S; Pick = V; }
		}
		const float Hold = 6.f + 5.f * M.Temper.Slow; M.bTurned = false;
		if (Help >= 0 && M.Temper.Wary + M.Temper.Sly > 0.55f) { M.Friend = Help; M.Foe = All[size_t(Help)].Foe; Take(EPlan::Support, Hold); }
		else { M.Foe = Pick; const FSighting& E = All[size_t(Pick)]; const float D = Apart(U, E); Take(E.bFighting && D < 120.f && M.Temper.Sly > 0.3f ? EPlan::Flank : EPlan::Advance, Hold); }
		if (M.Plan != EPlan::Advance)
		{      // the side with fewer enemies near it, and of two alike the nearer
			const FSighting& E = All[size_t(M.Foe)]; const float RX = std::cos(E.Yaw), RZ = -std::sin(E.Yaw), Off = E.HalfWide + 12.f; float Cost[2]; for (int K = 0; K < 2; ++K) { const float S = K ? 1.f : -1.f, X = E.X + RX * Off * S, Z = E.Z + RZ * Off * S; Cost[K] = std::hypot(X - U.X, Z - U.Z); for (int V = 0; V < Many; ++V) if (V != M.Foe && Good(V) && All[size_t(V)].Side != U.Side && std::hypot(All[size_t(V)].X - X, All[size_t(V)].Z - Z) < 26.f) Cost[K] += 70.f; } M.Way = Cost[1] < Cost[0] ? 1.f : -1.f;
			if (U.bHemmed || std::min(Cost[0], Cost[1]) > 130.f) M.Plan = EPlan::Advance;      // no way round: straight in
		}
	}
	const FSighting& E = All[size_t(M.Foe)]; const float D = Apart(U, E);
	if (M.Plan == EPlan::Advance) { W = Give(E.X, E.Z, D < 55.f + 25.f * M.Temper.Bold ? 3.7f : 1.8f + 0.5f * M.Temper.Bold, 1.f); W.Yaw = Toward(E.X, E.Z); return W; }
	const float RX = std::cos(E.Yaw), RZ = -std::sin(E.Yaw), Off = E.HalfWide + 12.f, X = E.X + RX * Off * M.Way, Z = E.Z + RZ * Off * M.Way, Left = std::hypot(X - U.X, Z - U.Z);      // first beside them, then in
	if (Left < 14.f || ((U.X - E.X) * RX * M.Way + (U.Z - E.Z) * RZ * M.Way > E.HalfWide + 6.f && (U.X - E.X) * std::sin(E.Yaw) + (U.Z - E.Z) * std::cos(E.Yaw) < 10.f)) M.bTurned = true;
	W = Give(M.bTurned ? E.X : X, M.bTurned ? E.Z : Z, 3.6f, 1.f); W.Yaw = Toward(W.X, W.Z); return W;
}
}
