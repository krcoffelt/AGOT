// The way through the town and across the field. Places people head for get a map of the shortest way there, which every man bound for the
// same place shares. The maps are filled a little at a time, so that no frame waits for one.
#pragma once
#include <array>
#include <cstdint>
#include <vector>

namespace Strand::Town
{
// What a grid cell is: solid, free, or free only while one portal is open.
struct FWayGrid
{
	enum : uint8_t { Solid, Free, Door };      // Door + P: behind portal P
	static constexpr uint8_t Tight = 128, Rough = 64, Marks = Tight | Rough;      // Tight: beside something solid; people keep off it where there is room. Rough: something solid reaches into it
	float Cell = 2, X0 = 0, Z0 = 0; int NX = 0, NZ = 0;
	std::vector<uint8_t> Kind, Shut;      // Shut: 1 when something thin stands between a cell and the next one along x, 2 along z
	bool Holds(float X, float Z) const { return X > X0 && Z > Z0 && X < X0 + Cell * NX && Z < Z0 + Cell * NZ; }
	int At(float X, float Z) const;
	bool Open(int I, unsigned Doors) const { const int K = Kind[size_t(I)] & ~Marks; return K == Free || (K >= Door && Doors >> (K - Door) & 1u); }
	bool Joined(int A, int B) const { if (Shut.empty()) return true; const int Low = A < B ? A : B, D = A < B ? B - A : A - B; return !(Shut[size_t(Low)] & (D == 1 ? 1 : 2)); }      // two cells side by side
	bool Clear(int A, int B, unsigned Doors) const;      // a man can walk straight from one cell to the other
	void Edge();                                         // marks the tight cells
};
const FWayGrid& Streets();      // the town and a strip outside its wall, 2 m cells
const FWayGrid& Field();        // everything outside the wall, 6 m cells. Deep water is solid, the fords are not

// Keep one per battle.
class FWays
{
public:
	enum class EAnswer { Go, Direct, Closed };      // Direct: nothing to go round, or the way isn't known yet
	EAnswer Find(float X, float Z, float ToX, float ToZ, unsigned Open, float& DX, float& DZ);
	void Step(int Cells = 6000);      // once a frame. Cells: how much of the maps to fill, about 0.1 ms for a thousand
	bool Busy() const { return !Pending.empty(); }
private:
	static constexpr int Rings = 16, Most = 160, Reach = 250; static constexpr uint16_t Unknown = 65535;
	struct FMap { bool bField = false, bNear = false, bDone = false; int Goal = -1, Zone = 0; unsigned Doors = 0, Used = 0; std::vector<uint16_t> Far; std::array<std::vector<int>, Rings> Ring; int Now = 0, Left = 0; };
	// Reach: how far a near map is drawn, five for a cell. From farther off men follow a map to the quarter of the town they are bound for,
	// which many companies share and which stays when a goal moves a little. A new map of the whole town for every step of a goal would never be finished.
	int Get(bool bField, bool bNear, float ToX, float ToZ, unsigned Doors);
	bool Fill(FMap& M, int& Cells);
	EAnswer Follow(bool bField, bool bNear, float X, float Z, float ToX, float ToZ, unsigned Doors, float& DX, float& DZ, bool& bKnown);
	std::vector<FMap> Maps; std::vector<int> Pending; unsigned Clock = 0;
};
}
