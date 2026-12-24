// The cloud over the battlefield, thick enough to fight dragons in: how thick it is at any point, and how well one sees through it. Plain C++17.
// The shader in Content/Python/strand_clouds.py works out the same cloud from the same noise, so what the eye sees and what the rules say agree.
// Metres; y is up, as everywhere in Core.
#pragma once
#include "StrandHeroes.h"
#include <cstdint>
#include <vector>

namespace Strand
{
constexpr float CloudBase = 240.f, CloudTop = 470.f, SkyCeiling = 900.f;      // its underside, its highest heads, and the highest a dragon goes
constexpr float CloudThick = 0.042f;      // how much of the light a metre of full cloud takes. Inside, another dragon is lost to sight at about 90 m
constexpr int CloudNoiseSize = 64;

float CloudAt(const FVec& P, float Time);                              // 0 clear air to 1 full cloud
float CloudBetween(const FVec& A, const FVec& B, float Time);          // the cloud that lies between two points. exp(-this) is how clearly one sees the other
float CloudAbove(float EyeY);                                          // 0 under the cloud, 1 above it: for ground fog and sky
const std::vector<uint8_t>& CloudNoise();                              // CloudNoiseSize cubed, two bytes each: broad billows, then fine ones. x runs fastest, then y (up), then z
}
