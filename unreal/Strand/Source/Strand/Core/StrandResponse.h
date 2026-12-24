#pragma once

#include <cmath>

namespace Strand
{
// Exact solution of a critically damped spring over one frame, with a
// constant target. Keep the velocity when a control reverses mid-transition.
struct FResponse
{
	float Position=0, Speed=0;
	void Reset(float At) { Position=At; Speed=0; }
	float Follow(float Target,float Rate,float Dt)
	{
		const float Error=Position-Target, S=Speed+Rate*Error;
		const float Fall=std::exp(-Rate*Dt);
		Position=Target+(Error+Dt*S)*Fall;
		Speed=(Speed-Dt*Rate*S)*Fall;
		return Position;
	}
};
}
