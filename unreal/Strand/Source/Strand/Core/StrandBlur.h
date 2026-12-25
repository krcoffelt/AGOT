// How much the picture blurs with movement, as plain C++17 with no engine types: a little always, more in a sprint, a lunge, a dodge, a blow taken
// or a fast flight. A quick turn of the head smears the whole picture, so the faster the view turns, the less blur it is allowed.
#pragma once
#include <algorithm>
#include <cmath>

namespace Strand
{
struct FBlurSense
{
	float X = 0, Y = 0, Z = 0;          // where the person or dragon is, metres
	float Yaw = 0, Pitch = 0;           // where the player looks, radians
	float Walk = 4.f, Run = 8.f;        // at Walk metres a second the blur begins to rise, at Run it is at its fullest
	float Hurt = 0;                     // any measure that jumps up when a blow is taken and falls again afterwards
	bool bStriking = false;             // in the middle of his own blow
	bool bFlying = false;
};
class FBlur
{
public:
	static constexpr float Calm = 0.12f, Least = 0.07f, Sprint = 0.42f, Flight = 0.5f, Struck = 0.34f, Most = 0.6f;
	void Reset() { *this = {}; }      // after a cut, a new battle or a new body
	// call once a frame. Gives Unreal's MotionBlurAmount: the share of a thirtieth of a second for which the shutter stands open.
	float Step(const FBlurSense& S, float Dt)
	{
		if (Dt <= 0.f) return Amount; if (!bKnown) { Was = S; bKnown = true; return Amount; }
		const float DX = S.X - Was.X, DY = S.Y - Was.Y, DZ = S.Z - Was.Z, Speed = std::sqrt(DX * DX + DY * DY + DZ * DZ) / Dt; const bool bJump = Speed > (S.bFlying ? 160.f : 25.f);      // he was put somewhere else, he did not run there
		const float T = bJump ? 0.f : std::clamp((Speed - S.Walk) / std::max(0.1f, S.Run - S.Walk), 0.f, 1.f); Haste += (T * T * (3.f - 2.f * T) - Haste) * (1.f - std::exp(-Dt * (T > Haste ? 6.f : 3.5f)));
		if (S.Hurt > Was.Hurt + 0.02f) Shock = 1.f; Shock *= std::exp(-Dt * 4.5f);
		const float Turn = std::remainder(S.Yaw - Was.Yaw, 6.2831853f) * std::cos(S.Pitch), Nod = S.Pitch - Was.Pitch; const float Rate = bJump ? 0.f : std::sqrt(Turn * Turn + Nod * Nod) / Dt; Turning = std::max(Rate, Turning + (Rate - Turning) * (1.f - std::exp(-Dt * 9.f)));      // rises at once, falls slowly
		Was = S;
		const float Want = std::min(S.bFlying ? 0.7f : Most, Calm + ((S.bFlying ? Flight : Sprint) - Calm) * Haste + Struck * Shock + (S.bStriking ? 0.05f + 0.08f * Haste : 0.f));
		Amount = std::clamp(Want, Least, std::max(Least, (S.bFlying ? 0.55f : 0.48f) / std::max(0.8f, Turning)));      // on foot a turn never smears more than about an eightieth of the picture's width; a dragon turns slowly, and the ground may streak past it
		return Amount;
	}
	float Amount = Calm, Haste = 0, Shock = 0;
private:
	FBlurSense Was; float Turning = 0; bool bKnown = false;
};
}
