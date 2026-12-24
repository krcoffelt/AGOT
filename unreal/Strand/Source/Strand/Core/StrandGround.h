#pragma once
#include <cmath>
#include <vector>

namespace Strand::Ground
{
enum class EKind { Pine, Lean, Snag, Tor, Slab, Shingle, Marram, Gorse, Sward, Heather, Fern, Bramble, Count };
// Road through the collapsed span, midway between piers. Mirrored by the ground material.
inline float CartTrack(float X)
{
	return -12.f + .104f * X + 13.f * std::sin(.020f * X) + 2.6f * std::sin(.049f * X);
}

// The four central tiles cover both armies. Their outer edge meets the coarser hills.
constexpr int TileSize = 400, CellSize = 2;
inline bool InnerField(float X, float Z) { return std::abs(X) < TileSize && std::abs(Z) < TileSize; }
float Foothills(float X, float Z);
float RiverBank(float X, float Z, float Bed);
struct FPlant
{
	EKind Kind;
	float X, Z, Scale, Yaw, Radius;
};

// The scene and the movement grid use exactly the same trunk and outcrop positions.
const std::vector<FPlant>& Landmarks();
float Canopy(float X, float Z);
bool Clear(float& X, float& Z, float Radius);
}
