// What stands and lies on the country round the town: trees, the attackers' camp, the ways that feet and wheels have worn.
// The scene and the rules read the same lists, so nothing is drawn that can be walked or flown through.
// Everything here is in the battle's metres. The town map (StrandPlanGround.h) counts from its market square, with north positive.
#pragma once
#include <vector>

namespace Strand::Ground
{
struct FSpot { float X, Z; };
constexpr float MarketX = -20.f, MarketZ = 825.f, Raised = 5.f;      // where the map's middle and its water level lie in the battle
constexpr FSpot FromPlan(float East, float North) { return {East + MarketX, MarketZ - North}; }
constexpr FSpot ToPlan(float X, float Z) { return {X - MarketX, MarketZ - Z}; }

// The way of the ram: from the yard where it was built, west of the camp, round the corner of the wall, past the River Gate and in to the side gate.
// The last nineteen metres run straight at the gate.
const std::vector<FSpot>& RamRoad();
float RamLength();
struct FOnRoad { float X, Z, Yaw, Grade; };      // Yaw as a man's: 0 looks toward the town, +Z. Grade: metres up per metre along
FOnRoad AlongRamRoad(float Metres);

// The field ways that the two storming parties carry their ladders by. Metres from the middle of the nearer
float LadderWay(float X, float Z);
// Metres from the middle of the nearest cart road outside the walls, the ram's among them
float Lane(float X, float Z);
// Whether a step falls on the town's set stones
bool Paved(float X, float Z);
// How far feet, hooves and spades have worn the turf to mud: 0 to 1. Trampled leaves the roads out, for the paint has those already.
float Trampled(float X, float Z);
float Trodden(float X, float Z);

// What stands in the attackers' camp, north of the field
enum class ECamp { Pavilion, TentA, TentB, Wagon, Fire, Stores, Count };
struct FCampItem { ECamp Kind; float X, Z, Yaw, Scale, Radius; };      // Yaw in degrees as Unreal turns it
const std::vector<FCampItem>& Camp();

// The trees outside the walls: farm hedgerows, copses, the woods on the hills and the pollards along the river
enum class EKind { Elm, Oak, OliveA, OliveB, Willow, Count };
constexpr float TreeHigh[] = {14.4f, 11.7f, 4.8f, 5.5f, 9.1f}, TreeWide[] = {7.f, 8.4f, 3.3f, 2.7f, 6.2f};      // of the models, in metres
struct FPlant { EKind Kind; float X, Z, Scale, Yaw, Radius; };
const std::vector<FPlant>& Landmarks();
float Canopy(float X, float Z);      // for flying over: treetops and roofs, smoothed so that it never climbs steeply
bool Clear(float& X, float& Z, float Radius);      // pushes a walker out of a trunk, a tent or a wagon
}
