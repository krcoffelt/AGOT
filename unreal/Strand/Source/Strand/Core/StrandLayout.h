// Where everything on the battlefield lies: the town's streets, the bridge, the camp, trees, grass, stones and what the fighting has left. Plain C++17.
// The game and the picture-making tools both read this one list, so they show the same place.
#pragma once
#include <vector>

namespace Strand
{
// one for each model in Art/Field, in the order of the table in StrandLayout.cpp
enum class EPiece : unsigned char
{
	TownWall, WallTowerA, WallTowerB, Gate, Postern, Keep, Sept, Windmill,
	HouseA, HouseB, HouseC, HouseD, HouseE, HouseF, HouseBurnt, FarmBurntA, FarmBurntB, BarnBurnt, Barn, Stall,
	TentA, TentB, TentC, StandardHightower, OakA, OakB, Willow, HedgeA, HedgeB, Rick, Fence,
	Pier, PierBroken, Span, SpanBroken, RubbleA, RubbleB, RockA, RockB, RockC, RockD, Engine, Wagon, Stakes,
	MeadowA, MeadowB, MeadowC, Pasture, FlowersA, FlowersB, Stubble, Hay, Reeds, Docks,
	PebblesA, PebblesB, PebblesC, CobbleA, CobbleB, CobbleC, CobbleD, CobbleE, CobbleF, ScreeA, ScreeB, ClodsA, ClodsB,
	ArrowsBlack, ArrowsGreen, ShieldBlack, ShieldGreen, ShieldSplit, Spear, Helmet, Sword, StandardBlack, StandardGreen, CloakBlack, CloakGreen, CloakDun,
	Planks, Charred, WheelBroken, Coil, Shot, Crate, Barrel, Count
};
struct FPieceKind { const char* Name; float Far, Sway; bool bShadow; };      // the model's file; metres at which it is gone (0: never); metres within which the wind moves it
const FPieceKind& PieceKind(EPiece Piece);

struct FPlaced
{
	EPiece Piece; float X, Z, Yaw = 0, Size = 1;
	float Up = 0;                        // metres above the ground, or above the river's level when bLevel
	float Tip = 0, Roll = 0;             // radians, about its own x and z after it has been set down
	bool bLean = false, bLevel = false;      // bLean: it lies along the slope
};
const std::vector<FPlaced>& Layout();

// the town's buildings again, as plain shapes for the fire to climb over
struct FBuilding { int Placed; float X, Y, Z, Yaw, HalfX, HalfZ, Eaves, Ridge; int Roof; };      // Placed: its place in Layout. At yaw 0 the ridge runs along z. Roof: 0 thatch, 1 tile or slate over timber, 2 stone
const std::vector<FBuilding>& Buildings();

struct FFireSpot { float X, Z, Up, Flame, Smoke; bool bDark; };      // something already burning when the battle opens. Flame: metres high, 0 when only smoke is left
const std::vector<FFireSpot>& FireSpots();
}
