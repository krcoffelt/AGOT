// The land, the sea and what stands on it, in plain C++17: one answer for the soldiers, the dragons and the drawn field alike.
// Metres; x runs between the armies, z from the downs (-) to the river Mander (+), y is up.
#pragma once
#include <vector>

namespace Strand
{
constexpr float FieldW = 2400.f, FieldD = 1600.f, HalfW = 1200.f, HalfD = 800.f;
constexpr float BridgeZ0 = 288.f, BridgeZ1 = 384.f, BridgeStep = 24.f, BridgeDeck = 5.6f;      // the broken bridge crosses the river along x = 0
constexpr float RiverY = 0.f, TideLow = RiverY, TideHigh = RiverY, TideStart = 60.f, TideFull = 400.f;      // the river's surface. The tide's names stay until the battle's rules stop using them
constexpr float MoundX = -55.f, MoundZ = -230.f;      // the top of Windmill Rise, where the mill stands
constexpr float WallX = -330.f, WallZ0 = -252.f, GateZ = 0.f, PosternZ = -192.f, CastleX = -520.f, CastleZ = -230.f, FordX = 30.f;

float RawHeight(float X, float Z);       // slow: work it out from nothing
float HeightAt(float X, float Z);        // fast: read from a 2 m grid. This is the ground that men stand on
float DrawnHeight(float X, float Z);     // HeightAt with the clods, tufts and ruts that are only drawn, never more than 12 cm away from it

float TideAt(float Time);                // always RiverY
float ShoreZ(float Tide);                // the furthest line towards the river on which men can stand and fight
float WaterTable(float X, float Z);      // becks, ditches and craters below this stand full
float WaterAt(float X, float Z, float Tide);      // the water's surface: the river's, or the standing water's

float GroundWet(float X, float Z, float Tide);      // 0 dry to 1 standing water

struct FGroundMix { float Mud, Turf, Shingle, Stubble, Churn, Burnt; };      // what the ground is made of, each 0 to 1. The rest is bare earth. Shingle: gravel and cobbles. Churn: how trampled it is
FGroundMix GroundMix(float X, float Z);

bool PierExists(int K);
bool PierPush(float& X, float& Z, float Radius);      // true when the point was inside a pier or a solid thing and has been moved out

// solid things on the field that men walk around, other than the bridge's piers. A box turned by Yaw; the drawn field puts a model on each
enum class ESolid : unsigned char { Windmill, TownWall, WallTower, Gate, Postern, Farm, Barn, Hedge, Rick, Tree, Rock, Engine, Wagon, Stakes, Tent, Standard };
float WorksX(float Z);                   // where the bank before the camp runs
struct FSolid { ESolid Kind; float X, Z, HalfX, HalfZ, Yaw, Size; };
const std::vector<FSolid>& Solids();
bool Clear(float& X, float& Z, float Radius);
}
