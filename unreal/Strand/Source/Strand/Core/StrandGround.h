// The land, the sea and what stands on it, in plain C++17: one answer for the soldiers, the dragons and the drawn field alike.
// Metres; x runs between the armies, z from the dunes (-) to the sea (+), y is up.
#pragma once
#include <vector>

namespace Strand
{
constexpr float FieldW = 2400.f, FieldD = 1600.f, HalfW = 1200.f, HalfD = 800.f;
constexpr float BridgeZ0 = -456.f, BridgeZ1 = 624.f, BridgeStep = 24.f, BridgeDeck = 11.f;
constexpr float TideLow = -1.5f, TideHigh = TideLow, TideStart = 60.f, TideFull = 400.f;
constexpr float MoundX = -55.f, MoundZ = -230.f;      // the middle of Bell Mound, where the tower stands

constexpr float WallX = -330.f, WallZ0 = -252.f, GateZ = 0.f, PosternZ = -192.f, CastleX = -520.f, CastleZ = -230.f, FordX = 30.f;

float RawHeight(float X, float Z);       // slow: work it out from nothing
float HeightAt(float X, float Z);        // fast: read from a 2 m grid. This is the ground that men stand on
float DrawnHeight(float X, float Z);     // HeightAt with the clods, ripples and ruts that are only drawn, never more than 12 cm away from it

float TideAt(float Time);          // the river stands at one level, so TideHigh is TideLow
float ShoreZ(float Tide);                // the furthest seaward line on which men can stand and fight
float WaterTable(float X, float Z);      // creeks, craters and marsh pools below this stand full even when the tide is out
float WaterAt(float X, float Z, float Tide);      // the water's surface: the tide or the standing water, whichever is higher

float GroundWet(float X, float Z, float Tide);      // 0 dry to 1 standing water

struct FGroundMix { float Mud, Turf, Shingle, Rock, Churn; };      // what the ground is made of, each 0 to 1. The rest is sand. Churn: how trampled it is
FGroundMix GroundMix(float X, float Z);

bool PierExists(int K);
bool PierPush(float& X, float& Z, float Radius);      // true when the point was inside a pier or a solid thing and has been moved out

// solid things on the field that men walk around, other than the bridge's piers. A box turned by Yaw; the drawn field puts a model on each
enum class ESolid : unsigned char { Tower, Wall, WreckLong, WreckRibs, Rock, Engine, Wagon, Stakes };
struct FSolid { ESolid Kind; float X, Z, HalfX, HalfZ, Yaw, Size; };
const std::vector<FSolid>& Solids();
bool Clear(float& X, float& Z, float Radius);
}
