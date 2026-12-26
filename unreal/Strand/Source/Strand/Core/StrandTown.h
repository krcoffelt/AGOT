// Tumbleton itself: where every house, wall and tower stands, what stops a man or an arrow, and the way through the streets.
// The scene (StrandField.cpp) and the rules use the same list, so nothing is drawn that cannot be walked into and the other way round.
#pragma once
#include "StrandWays.h"
#include <vector>

namespace Strand::Town
{
// Select before constructing the field. Each variant owns a separate immutable layout.
void SelectSiege(bool Enabled);
bool IsSiege();
constexpr float WalkY=19.f, StairX=27.f, StairEnd=658.f;
float StairHeight(float Z);
bool OnWalk(float X,float Z);
enum EKind { Home0, Home1, Home2, Home3, Home4, Home5, Keep, Gate, Wall, Tower, GateDoors, KeepDoors, Kinds };
// What can be broken or shut. The two walls are the weak lengths beside the gate. In the siege they are whole, and the first is the wicket at the gate's side
enum EPortal { MainGate, WestWall, EastWall, CastleGate, SideGate, Portals };
constexpr unsigned WaysIn = 1u << MainGate | 1u << WestWall | 1u << EastWall | 1u << SideGate;      // open any of them and a man can get into the town
struct FPortal { const char* Name; float X, Z, Yaw, Half; float Work; };      // Yaw: the way a man faces who walks in, in degrees, 0 towards +z and 90 towards +x. Work: man-seconds of hewing until it falls
extern const FPortal Portal[Portals];

struct FPiece { int Kind; float X, Y, Z, Yaw, Scale; int Portal = -1; int Look = 0; float Wide = 1, Tall = 1, Pitch = 0; };      // Yaw in degrees as Unreal turns it. Portal: this piece is only there while that portal stands. Look: 0 or 1, for two buildings on the same footprint. Wide and Tall stretch it along its x and upwards; Pitch in degrees, for walls on a slope
const std::vector<FPiece>& Pieces();

constexpr float KeepX = 172.f, KeepZ = 777.f, KeepY = 26.f, KeepYaw = 79.f, KeepScale = .79f;

inline bool Near(float X, float Z) { return Z > 590.f && Z < 1034.f && X > -300.f && X < 270.f; }
float WallZ(float X);                              // where the north wall runs: straight before the gate, then along the oval
bool Within(float X, float Z);                     // behind the walls
bool InBailey(float X, float Z);

// Open is one bit for every portal that lets people through
bool Push(float& X, float& Z, float Radius, unsigned Open);
bool Blocks(float X, float Y, float Z, float DX, float DY, float DZ, unsigned Open, float& Enter);      // a straight line from a point; Enter is how far along it something solid stands
float RoofAt(float X, float Z);                    // for flying over
}
