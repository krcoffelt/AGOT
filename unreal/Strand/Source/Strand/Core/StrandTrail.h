#pragma once
#include <cmath>
#include <cstring>

namespace Strand
{
	// Where a man's joints were one frame ago, written so that they can be drawn from the place and heading he has now. The renderer
	// compares the two to know how fast each part of him crosses the screen; without it he leaves a smear behind.
	// Moved: where he stood a frame ago less where he stands now. Turned: his heading then less his heading now.
	// Tall: how much his figure is scaled when it is drawn. Matrices are rows of a 3x4, x left, y up, z ahead.
	inline void TrailPose(const float* Then, float* Out, int Joints, float MovedX, float MovedY, float MovedZ, float Yaw, float Turned, float Tall)
	{
		const float S = std::sin(Turned), C = std::cos(Turned), SY = std::sin(Yaw), CY = std::cos(Yaw);
		const float X = (MovedX * CY - MovedZ * SY) / Tall, Y = MovedY / Tall, Z = (MovedX * SY + MovedZ * CY) / Tall;
		for (int J = 0; J < Joints; ++J, Then += 12, Out += 12)
		{
			float Now[12];
			for (int K = 0; K < 4; ++K)
			{
				Now[K] = Then[K] * C + Then[8 + K] * S;
				Now[4 + K] = Then[4 + K];
				Now[8 + K] = -Then[K] * S + Then[8 + K] * C;
			}
			Now[3] += X; Now[7] += Y; Now[11] += Z;
			std::memcpy(Out, Now, sizeof Now);
		}
	}
}
