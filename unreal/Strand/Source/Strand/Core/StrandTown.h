// Tumbleton itself: where every house, wall and tower stands, what stops a man or an arrow, and the way through the streets.
// The scene (StrandField.cpp) and the rules use the same list, so nothing is drawn that cannot be walked into and the other way round.
#pragma once
#include <vector>
#include <cmath>

namespace Strand::Town
{
// Select before constructing the field. Each variant owns a separate immutable layout.
void SelectSiege(bool Enabled);
bool IsSiege();
// The survey measures east and north from the market. Battle Z runs south.
constexpr float MarketX=-20, MarketZ=825, WaterY=5;
constexpr float East(float X) { return X-MarketX; }
constexpr float North(float Z) { return MarketZ-Z; }
constexpr float PostX=-259.4f, PostZ=839.f;
constexpr float WalkY=19.f, StairX=27.f, StairEnd=658.f;
float StairHeight(float Z);
bool OnWalk(float X,float Z);
enum EKind { Home0, Home1, Home2, Home3, Home4, Home5, Keep, Gate, Wall, Tower, RedStall, BlueStall, GateDoors, KeepDoors, Cart, Cross, Olive, Kinds };
// What can be broken or shut. The two walls are the weak lengths beside the gate.
enum EPortal { MainGate, WestWall, EastWall, CastleGate, Portals };
struct FPortal { const char* Name; float X, Z, Yaw, Half; float Work; };      // Work: man-seconds of hewing until it falls
extern const FPortal Portal[Portals];

struct FPiece { int Kind; float X, Y, Z, Yaw, Scale; int Portal = -1; int Look = 0; };      // Yaw in degrees as Unreal turns it. Portal: this piece is only there while that portal stands. Look: 0 or 1, for two buildings on the same footprint
const std::vector<FPiece>& Pieces();

constexpr float ReachX = 288.f, NearZ = 596.f, FarZ = 1044.f;      // the part of the field with streets in it
constexpr float FordHalf = 56.f, FordZ0 = 250.f, FordZ1 = 596.f, FordBed = 0.8f;
constexpr float KeepX = 172.f, KeepZ = 777.f, KeepY = 26.f, KeepYaw = 79.f, KeepScale = .79f;

float Shape(float X, float Z, float Natural);      // the ground as people have changed it: the ford, the causeway, the bank behind the wall and the level the castle stands on
float Deck(float X, float Z);                      // the paved top of the gate causeway, or a very low number
inline bool Near(float X, float Z) { return Z > 590.f && Z < 1045.f && std::abs(X)<288.f; }
float WallZ(float X);                              // where the river wall runs
inline bool Within(float X, float Z) { return Near(X,Z) && std::abs(East(X))<240.f && Z>WallZ(X) && Z<2*MarketZ-WallZ(X); }      // behind the walls
bool InBailey(float X, float Z);

// Open is one bit for every portal that lets people through
bool Push(float& X, float& Z, float Radius, unsigned Open);
bool Blocks(float X, float Y, float Z, float DX, float DY, float DZ, unsigned Open, float& Enter);      // a straight line from a point; Enter is how far along it something solid stands
float RoofAt(float X, float Z);                    // for flying over

// Streets. Each place people head for gets a map of the shortest way there. Keep one per battle.
class FWays
{
public:
	enum class EAnswer { Go, Direct, Closed };      // Direct: nothing to go round, or outside the town
	EAnswer Find(float X, float Z, float ToX, float ToZ, unsigned Open, float& DX, float& DZ);
	void Step() { Budget = 2; }                     // at most two new maps a step, so that no frame waits for many
private:
	struct FMap { int Key = -1; unsigned Used = 0; std::vector<float> Far; };
	static constexpr int Cell = 2, NX = int(2 * ReachX) / Cell, NZ = int(FarZ - NearZ) / Cell;
	const FMap* Get(float ToX, float ToZ, unsigned Open);
	const std::vector<unsigned char>& Ground(unsigned Open);
	std::vector<FMap> Maps; std::vector<unsigned char> Free[1 << Portals]; unsigned Clock = 0; int Budget = 2;
};
}
