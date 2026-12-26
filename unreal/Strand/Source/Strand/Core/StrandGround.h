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

// The way from the road over the ford and up to the gate, beside the ruined bridge
inline float GateRoad(float X, float Z)
{
	const float T = std::fmin(1.f, std::fmax(0.f, (Z - 470.f) / 100.f));
	return std::fabs(X - (27.f + 9.f * std::sin(.017f * Z) + 4.f * std::sin(.041f * Z)) * (1.f - T * T * (3.f - 2.f * T)));
}
// The ways that the storming parties take: to the two ladders, and to the postern in the east wall. Metres from the middle of the nearest
inline float LadderWay(float X, float Z)
{
	const float T = std::fmin(1.f, std::fmax(0.f, (Z - 470.f) / 130.f)), Bend = (6.f * std::sin(.023f * Z + 1.f) + 2.f * std::sin(.057f * Z)) * (1.f - T * T * (3.f - 2.f * T));
	return std::fmin(std::fabs(X + 38.f + Bend), std::fabs(X - 38.f + .8f * Bend));
}
inline float PosternWay(float X, float Z) { return std::fabs(X - 179.f - 1.2f * std::sin(.03f * Z)); }
// Cart lanes across the muster ground and along the ram route. Keep in sync
// with FWear.Lane so placement, plant cover and wheel ruts share their bends.
inline float Lane(float X, float Z)
{
	const float Cross = std::fabs(Z - 414.f - 1.8f*std::sin(.062f*X) - .7f*std::sin(.19f*X))
	                  + std::fmax(std::fabs(X)-178.f,0.f);
	const float East = std::fabs(X - 179.f - 2.6f*std::sin(.034f*Z)) + std::fmax(0.f,std::fmax(410.f-Z,Z-733.f));
	return std::fmin(std::fmin(Cross,East),GateRoad(X,Z)+std::fmax(0.f,Z-620.f));
}
inline float ChannelX(float Z)
{
	const float T=std::fmin(1.f,std::fmax(0.f,(Z-340.f)/95.f));
	return -304.f + T*T*(3.f-2.f*T)*(8.f + 34.f*std::sin(.021f*Z+.3f) + 12.f*std::sin(.037f*Z));
}
// The headwater turns southwest below the farms. Join with a quarter
// circle so that neither bank forms a right angle at the bend.
inline float DownstreamZ(float X)
{
	const float W=std::fmin(0.f,X+364.f);
	return 280.f+(.235f*W+19.f*std::sin(.018f*W)+9.f*std::sin(.045f*W))*std::fmin(1.f,-W/104.f);
}
inline float ChannelDistance(float X,float Z)
{
	if (Z>=340.f) return std::fabs(X-ChannelX(Z));
	if (X<-364.f) return std::fabs(Z-DownstreamZ(X));
	return std::fabs(std::hypot(X+364.f,Z-340.f)-60.f);
}
inline float ChannelWidth(float Z) { return 13.f + 2.f*std::sin(.047f*Z) + 3.f*std::sin(.019f*Z); }
// How far feet, hooves and wheels have worn the meadow to mud: 0 to 1. Word for word in TRODDEN of strand_field.py, so that the grass thins where the paint does.
inline float Trodden(float X, float Z)
{
	auto Ease = [](float A, float B, float V) { const float T = std::fmin(1.f, std::fmax(0.f, (V - A) / (B - A))); return T * T * (3.f - 2.f * T); };
	const float Fray = 1.5f * std::sin(.31f * X + .23f * Z) + .8f * std::sin(.83f * Z - .57f * X);
	const float Road = (1.f - Ease(2.4f, 7.5f, GateRoad(X, Z) + Fray)) * Ease(-16.f, -6.f, Z) * (1.f - Ease(618.f, 630.f, Z));
	const float Ways = std::fmax((1.f - Ease(1.1f, 4.2f, LadderWay(X, Z) + .7f * Fray)) * (1.f - Ease(626.f, 634.f, Z)), (1.f - Ease(1.8f, 4.6f, PosternWay(X, Z) + .7f * Fray)) * (1.f - Ease(730.f, 742.f, Z))) * Ease(300.f, 350.f, Z);
	const float Brink = .85f * (1.f - Ease(1.f, 4.2f, std::fabs(Z - 563.f + 2.f * std::sin(.05f * X)) + .7f * Fray)) * (1.f - Ease(70.f, 104.f, std::fabs(X)));
	const float Cut = (1.f - Ease(6.f, 11.f, std::fabs(Z - 574.f) + .5f * Fray)) * (1.f - Ease(62.f, 70.f, std::fabs(X)));      // the ditch and its spoil
	const float Tuft = std::sin(.061f * X + 1.3f * std::sin(.047f * Z)) * std::sin(.067f * Z + 1.1f * std::sin(.053f * X + 2.f)) + .3f * std::sin(.19f * X + .13f * Z);
	const float Gate = (1.f - .85f * Ease(.02f, .5f, Tuft)) * (1.f - Ease(34.f, 98.f, std::hypot(X, (Z - 600.f) * .9f) + 9.f * std::sin(.09f * X + .05f * Z) + 5.f * std::sin(.21f * Z - .13f * X)));
	const float Spur = (1.f-Ease(1.55f,4.9f,Lane(X,Z)+Fray*.48f))*Ease(332.f,362.f,Z);
	const float Patch = std::sin(.043f * X + 1.7f * std::sin(.031f * Z)) * std::sin(.05f * Z + 1.3f * std::sin(.037f * X)) + .25f * std::sin(.29f * X - .17f * Z) + .12f * std::sin(.71f * X + .63f * Z);
	const float Field = .6f * Ease(.12f, .62f, Patch) * (1.f - Ease(220.f, 340.f, std::fabs(X))) * Ease(-470.f, -330.f, Z) * (1.f - Ease(560.f, 600.f, Z));
	return std::fmax(std::fmax(std::fmax(Road, Gate), std::fmax(Field, Spur)), std::fmax(Ways, std::fmax(Brink, Cut)));
}

// Low ground along the old bridge that the river still fills: 0 to 1, and where water stands on it. Also in TRODDEN.
inline float Flooded(float X, float Z)
{
	auto Ease = [](float A, float B, float V) { const float T = std::fmin(1.f, std::fmax(0.f, (V - A) / (B - A))); return T * T * (3.f - 2.f * T); };
	const float Off = std::fabs(X + 10.f * std::sin(.019f * Z)) + 12.f * std::sin(.047f * Z + .6f) * std::sin(.039f * X) + 5.f * std::sin(.13f * X + .1f * Z);
	return (1.f - Ease(18.f, 64.f, Off)) * Ease(-330.f, -140.f, Z) * (1.f - Ease(560.f, 590.f, Z));
}
inline float Standing(float X, float Z) { return Flooded(X, Z) * std::sin(.11f * X + 1.2f * std::sin(.07f * Z)) * std::sin(.083f * Z + 1.1f * std::sin(.09f * X)); }
// How far a place is from the middle of the nearest street of the town. Also in TRODDEN.
inline float Street(float X, float Z)
{
	const float AX = std::fabs(X);
	const float Lane = std::fmin(std::fmin(std::fabs(Z - 657.f), AX - 19.f), std::fmin(std::fmin(std::fabs(Z - 688.f), std::fabs(Z - 720.f)), std::fmin(std::fabs(Z - 752.f), std::fabs(AX - 77.f))));
	const float T = std::fmin(1.f, std::fmax(0.f, ((X - 16.f) * 74.f + (Z - 704.f) * 24.f) / 6052.f));
	return std::fmin(Lane, std::hypot(X - 16.f - 74.f * T, Z - 704.f - 24.f * T) - 3.f);
}

// What stands in the attackers' camp, under the trees behind their lines
enum class ECamp { Pavilion, TentA, TentB, Wagon, Fire, Stores, Count };
struct FCampItem { ECamp Kind; float X, Z, Yaw, Scale, Radius; };      // Yaw in degrees as Unreal turns it
const std::vector<FCampItem>& Camp();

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
// The renderer deposits the survey props here once when the level opens.
void BeginSurvey();
void SurveyProp(float X,float Z,float Radius,float Top,bool Fire=false);
const std::vector<FPlant>& Landmarks();
float Canopy(float X, float Z);
bool Clear(float& X, float& Z, float Radius);
}
