#include "StrandGround.h"
#include "StrandSim.h"
#include "StrandPlanGround.h"
#include "StrandPlanStreets.h"
#include "StrandPlanFarms.h"
#include <algorithm>
#include <array>
#include <cmath>

namespace Strand::Ground
{
namespace
{
float Ease(float A, float B, float V) { const float T = std::clamp((V - A) / (B - A), 0.f, 1.f); return T * T * (3.f - 2.f * T); }

// ---------------------------------------------------------------- the ways
struct FRamRoad
{
	std::vector<FSpot> Points; std::vector<float> At;
	FRamRoad()
	{
		for (const auto& P : Plan::RamRoad) Points.push_back(FromPlan(P.X, P.Z));
		At.push_back(0.f);
		for (size_t I = 1; I < Points.size(); ++I) At.push_back(At.back() + std::hypot(Points[I].X - Points[I - 1].X, Points[I].Z - Points[I - 1].Z));
	}
	FSpot Place(float Metres) const
	{
		Metres = std::clamp(Metres, 0.f, At.back());
		const size_t I = std::clamp<size_t>(size_t(std::upper_bound(At.begin(), At.end(), Metres) - At.begin()), 1, At.size() - 1);
		const float T = (Metres - At[I - 1]) / (At[I] - At[I - 1]);
		return {Points[I - 1].X + (Points[I].X - Points[I - 1].X) * T, Points[I - 1].Z + (Points[I].Z - Points[I - 1].Z) * T};
	}
};
const FRamRoad& Ram() { static const FRamRoad R; return R; }

// ---------------------------------------------------------------- the camp
constexpr float CampX = 110.f, CampZ = 230.f, CampWide = 138.f, CampDeep = 60.f;
constexpr FSpot RamYard{-180.f, 484.f};
float CampEdge(float X, float Z) { return std::hypot((X - CampX) / CampWide, (Z - CampZ) / CampDeep); }

// Every mess has its fire in the middle, with the tents facing it in a ring.
std::vector<FCampItem> Pitch()
{
	std::vector<FCampItem> List; FRandom Dice(50231);
	auto Range = [&](float A, float B) { return A + (B - A) * Dice.Next(); };
	auto Put = [&](ECamp Kind, float X, float Z, float Yaw, float Radius)
	{
		if (Lane(X, Z) < Radius + 2.6f || CampEdge(X, Z) > 1.06f) return false;
		for (const FCampItem& C : List) if (std::hypot(C.X - X, C.Z - Z) < C.Radius + Radius + 1.3f) return false;      // room for a man between two tents
		if (std::fabs(HeightAt(X + Radius, Z) - HeightAt(X - Radius, Z)) + std::fabs(HeightAt(X, Z + Radius) - HeightAt(X, Z - Radius)) > Radius * 1.1f) return false;
		List.push_back({Kind, X, Z, Yaw, Range(.94f, 1.1f), Radius}); return true;
	};
	int Mess = 0;
	for (int Row = 0; Row < 4; ++Row) for (int K = 0; K < 10; ++K)
	{
		const float X = CampX + (K - 4.5f) * 29.f + (Row % 2 ? 7.f : -7.f) + Range(-4.f, 4.f), Z = CampZ + (Row - 1.5f) * 29.f + Range(-3.f, 3.f);
		if (!Put(ECamp::Fire, X, Z, Range(0.f, 360.f), .9f)) continue;
		const bool Lord = Mess++ % 5 == 1;
		const int Tents = 5 + int(Range(0.f, 2.99f)); const float First = Range(0.f, 6.28f);
		for (int J = 0; J < Tents; ++J)
		{
			const bool Great = Lord && J == 0;
			const float A = First + J * 6.2832f / (Tents + 1), D = Great ? 10.f : Range(7.4f, 9.6f);
			Put(Great ? ECamp::Pavilion : J % 2 ? ECamp::TentA : ECamp::TentB, X + D * std::cos(A), Z + D * std::sin(A), A * 57.2958f - 90.f + Range(-12.f, 12.f), Great ? 3.8f : 2.3f);
		}
		for (int J = 0; J < 3; ++J) for (int Try = 0; Try < 6; ++Try)
		{
			const float A = Range(0.f, 6.28f), D = Range(4.f, 16.f);
			if (Put(J ? ECamp::Stores : ECamp::Wagon, X + D * std::cos(A), Z + D * std::sin(A), Range(0.f, 360.f), J ? 1.5f : 2.2f)) break;
		}
	}
	return List;
}

// ---------------------------------------------------------------- the trees, and what the air and the ground must keep clear of
constexpr float MinX = -1220.f, MinZ = 5.f;
constexpr int Cell = 10, Columns = 244, Rows = 164;
int Column(float X) { return std::clamp(int((X - MinX) / Cell), 0, Columns - 1); }
int Row(float Z) { return std::clamp(int((Z - MinZ) / Cell), 0, Rows - 1); }

struct FCountry
{
	struct FTrunk { float X, Z, Radius; };
	std::vector<FPlant> Trees;
	std::vector<FCampItem> Tents;
	std::vector<FTrunk> Trunks;      // the trees, then the camp
	std::vector<float> Tops = std::vector<float>((Columns + 1) * (Rows + 1), 0.f);      // Each cell's four corners clear every crown in it, even on a diagonal pass
	std::vector<std::vector<int>> Cells = std::vector<std::vector<int>>(Columns * Rows);

	void Raise(float X, float Z, float Spread, float Top)
	{
		for (int J = Row(Z - Spread); J <= Row(Z + Spread) + 1; ++J) for (int I = Column(X - Spread); I <= Column(X + Spread) + 1; ++I)
		{
			float& Corner = Tops[J * (Columns + 1) + I]; Corner = std::max(Corner, Top);
		}
	}
	void Block(float X, float Z, float Radius)
	{
		for (int J = Row(Z - Radius - .6f); J <= Row(Z + Radius + .6f); ++J) for (int I = Column(X - Radius - .6f); I <= Column(X + Radius + .6f); ++I) Cells[J * Columns + I].push_back(int(Trunks.size()));
		Trunks.push_back({X, Z, Radius});
	}
	bool Room(float X, float Z, float Radius) const
	{
		const float Reach = Radius + 5.f;
		for (int J = Row(Z - Reach); J <= Row(Z + Reach); ++J) for (int I = Column(X - Reach); I <= Column(X + Reach); ++I) for (int K : Cells[J * Columns + I])
			if (std::hypot(Trunks[K].X - X, Trunks[K].Z - Z) < Trunks[K].Radius + Radius) return false;
		return true;
	}
	// In the map's own metres
	void Tree(EKind Kind, float East, float North, float Yaw, float Scale)
	{
		const FSpot P = FromPlan(East, North);
		if (std::fabs(P.X) > HalfW - 6.f || North < -794.f || North > 794.f || CampEdge(P.X, P.Z) < 1.2f || std::hypot(P.X - RamYard.X, P.Z - RamYard.Z) < 24.f) return;
		const float Trunk = (Kind == EKind::OliveA || Kind == EKind::OliveB ? .26f : .5f) * Scale;
		if (!Room(P.X, P.Z, Trunk + 1.4f)) return;      // a man in armour gets through everywhere
		Trees.push_back({Kind, P.X, P.Z, Scale, std::fmod(Yaw, 360.f), Trunk});
		Block(P.X, P.Z, Trunk);
		// The probes in flight are at most 13.9 m apart, so every crown is widened by half of that.
		Raise(P.X, P.Z, 7.f + Scale * TreeWide[int(Kind)], HeightAt(P.X, P.Z) + Scale * TreeHigh[int(Kind)]);
	}
	void Farmland()
	{
		FRandom Dice(1537);
		int Id = 0;
		for (const Plan::FCroft& Croft : Plan::Farms)
		{
			const Plan::FRoad& B = Croft.Boundary;
			for (size_t I = 0; I < B.size(); ++I)
				if ((int(I) + Id) % 5 != 1 && (int(I) + Id) % 3 != 0 && Plan::Road(B[I].X, B[I].Z) > 10.f && Plan::Height(B[I].X, B[I].Z) > 2.f)
					Tree((int(I) + Id) % 5 ? EKind::Oak : EKind::Elm, B[I].X, B[I].Z, Id * 66.f, .74f + .25f * Dice.Next());
			++Id;
		}
		for (const Plan::FPoint P : Plan::Steads) Tree(EKind::Oak, P.X + 11.f, P.Z + 9.f, 15.f, .96f);
		// Copses follow the folds of the valley. The landing field in the south, the camp and the lines through both fords stay open.
		struct FGrove { float X, Z, W, D; int Many; };
		constexpr FGrove Woods[] = {{-370,-329,86,52,41}, {-510,-392,93,53,58}, {-312,-540,84,93,64}, {342,-351,65,95,66}, {534,-168,108,201,180},
			{479,156,61,191,126}, {-492,232,111,96,60}, {-684,70,84,120,59}, {-48,741,206,63,117}};
		for (const FGrove& G : Woods) for (int I = 0; I < G.Many; ++I)
		{
			const float A = I * 2.39996f, R = std::sqrt((I + .45f) / G.Many) * (.9f + .16f * std::sin(A * 3.f)), X = G.X + G.W * R * std::cos(A), Z = G.Z + G.D * R * std::sin(A), Size = .72f + .53f * Dice.Next();
			if (Plan::Road(X, Z) < 10.f || Plan::Crops(X, Z).In > .12f || Plan::Height(X, Z) < 2.f || Plan::WallGap(X, Z) > -65.f) continue;
			Tree(I % 6 == 0 ? EKind::Elm : I % 3 ? EKind::Oak : EKind::OliveB, X, Z, I * 139.f, Size);
		}
	}
	void Hills()
	{
		FRandom Dice(2911);
		auto Range = [&](float A, float B) { return A + (B - A) * Dice.Next(); };
		for (int J = 0; J < 29500; ++J)
		{
			const float X = Range(-1190.f, 1190.f), Z = Range(-794.f, 794.f), Size = Range(.61f, 1.4f);
			if ((X < 480.f && Z < 455.f) || std::sin(.03f * X + .019f * Z) + std::cos(.023f * Z - .008f * X) + .6f * std::cos(.067f * X + .041f * Z) < .06f) continue;
			if (Plan::Height(X, Z) < 16.f || Plan::Road(X, Z) < 10.f || Plan::Crops(X, Z).In > .1f) continue;
			Tree(J % 6 == 0 ? EKind::OliveA : J % 3 ? EKind::Elm : EKind::Oak, X, Z, J * 37.f, Size);
		}
		// A thin, uneven line of pollards follows the banks, beyond bowshot of the bridge and the mill.
		for (int J = 0; J < 1380; ++J)
		{
			const float Z = Range(-248.f, 794.f), X = Plan::RiverX(Z) + (J % 2 ? 1.f : -1.f) * (Plan::RiverWidth(Z) + Range(5.f, 22.f)), Size = Range(.6f, 1.07f);
			if (Plan::Height(X, Z) < 1.f || Plan::Road(X, Z) < 12.f || (Z < 207.f && Z > 104.f && X > -339.f) || std::sin(.044f * Z + .031f * X) < -.14f) continue;
			Tree(J % 5 == 1 ? EKind::Willow : J % 2 ? EKind::Elm : EKind::Oak, X, Z, J * 27.f, Size);
		}
	}
	void Roofs()
	{
		for (const Town::FPiece& P : Town::Pieces())
		{
			if (P.Kind == Town::GateDoors || P.Kind == Town::KeepDoors) continue;
			const float Wide = (P.Kind == Town::Keep ? 34.f : P.Kind == Town::Gate ? 15.f : 7.f) + 7.f;
			for (int J = Row(P.Z - Wide); J <= Row(P.Z + Wide) + 1; ++J) for (int I = Column(P.X - Wide); I <= Column(P.X + Wide) + 1; ++I)
			{
				const float Top = P.Y + (P.Kind == Town::Keep ? (std::hypot(MinX + I * Cell - P.X, MinZ + J * Cell - P.Z) < 27.f ? 46.f : 21.f) : P.Kind == Town::Gate ? 27.f : P.Kind == Town::Tower ? 24.f : P.Kind == Town::Wall ? 8.5f * P.Tall : P.Kind == Town::Home2 || P.Kind == Town::Home3 ? 15.f : P.Kind >= Town::Cart ? 5.f : 14.f);
				float& Corner = Tops[J * (Columns + 1) + I]; Corner = std::max(Corner, Top);
			}
		}
	}
	FCountry()
	{
		Farmland(); Hills();
		Tents = Pitch();
		for (const FCampItem& C : Tents) { Block(C.X, C.Z, C.Radius); if (C.Kind <= ECamp::TentB) Raise(C.X, C.Z, 7.f + C.Radius, HeightAt(C.X, C.Z) + 5.5f); }
		Roofs();
		// Spread the high points outward without lowering a single corner in use. Two sweeps bound the grade along both axes.
		auto Envelope = [](float* P, int Count, int Step)
		{
			constexpr float Fall = .4f * Cell;
			for (int I = 1; I <= Count; ++I) P[I * Step] = std::max(P[I * Step], P[(I - 1) * Step] - Fall);
			for (int I = Count - 1; I >= 0; --I) P[I * Step] = std::max(P[I * Step], P[(I + 1) * Step] - Fall);
		};
		for (int J = 0; J <= Rows; ++J) Envelope(Tops.data() + J * (Columns + 1), Columns, 1);
		for (int I = 0; I <= Columns; ++I) Envelope(Tops.data() + I, Rows, Columns + 1);
	}
};
const FCountry& Country() { if (Town::IsSiege()) { static const FCountry Siege; return Siege; } static const FCountry Open; return Open; }
}

const std::vector<FSpot>& RamRoad() { return Ram().Points; }
float RamLength() { return Ram().At.back(); }
FOnRoad AlongRamRoad(float Metres)
{
	// Looks from half its own length behind to half in front, so that it turns through a bend instead of at a corner.
	const FSpot P = Ram().Place(Metres), A = Ram().Place(Metres - 3.5f), B = Ram().Place(Metres + 3.5f);
	const float DX = B.X - A.X, DZ = B.Z - A.Z;
	return {P.X, P.Z, std::atan2(DX, DZ), (HeightAt(B.X, B.Z) - HeightAt(A.X, A.Z)) / std::max(.1f, std::hypot(DX, DZ))};
}

float LadderWay(float X, float Z)
{
	const float Bend = (6.f * std::sin(.023f * Z + 1.f) + 2.f * std::sin(.057f * Z)) * (1.f - Ease(470.f, 560.f, Z));      // dead straight over the ditch and up to the wall
	return std::min(std::fabs(X + 38.f + Bend), std::fabs(X - 38.f + .8f * Bend));
}
float Lane(float X, float Z) { const FSpot P = ToPlan(X, Z); return Plan::Road(P.X, P.Z); }
bool Paved(float X, float Z)
{
	const FSpot P = ToPlan(X, Z);
	if (Plan::WallGap(P.X, P.Z) < 0.f) return false;
	const Plan::FLanes Ways = Plan::Lanes(P.X, P.Z);
	return Ways.High < 1.9f || Ways.Square < -2.2f;
}

float Trampled(float X, float Z)
{
	const float Fray = 1.5f * std::sin(.31f * X + .23f * Z) + .8f * std::sin(.83f * Z - .57f * X);
	const FSpot P = ToPlan(X, Z);
	if (Plan::WallGap(P.X, P.Z) > 0.f) return 0.f;
	float Worn = 0.f;
	// before the north gate, and before the side gate where the ram comes in
	const float Tuft = std::sin(.061f * X + 1.3f * std::sin(.047f * Z)) * std::sin(.067f * Z + 1.1f * std::sin(.053f * X + 2.f)) + .3f * std::sin(.19f * X + .13f * Z);
	Worn = std::max(Worn, (1.f - .85f * Ease(.02f, .5f, Tuft)) * (1.f - Ease(34.f, 98.f, std::hypot(X, (Z - 600.f) * .9f) + 9.f * std::sin(.09f * X + .05f * Z) + 5.f * std::sin(.21f * Z - .13f * X))));
	const FSpot Side = Ram().Points.back(), Yard = RamYard;
	Worn = std::max(Worn, .9f * (1.f - Ease(7.f, 21.f, std::hypot(X - Side.X + 6.f, Z - Side.Z) + Fray)));
	Worn = std::max(Worn, .95f * (1.f - Ease(8.f, 24.f, std::hypot(X - Yard.X, Z - Yard.Z) + 1.6f * Fray)));
	// the ways of the ladders
	Worn = std::max(Worn, (1.f - Ease(1.1f, 4.2f, LadderWay(X, Z) + .7f * Fray)) * Ease(330.f, 380.f, Z) * (1.f - Ease(626.f, 634.f, Z)));
	if (Town::IsSiege())      // the fire ditch with its spoil, and the brink where the storm piles up before it
	{
		Worn = std::max(Worn, .85f * (1.f - Ease(1.f, 4.2f, std::fabs(Z - 563.f + 2.f * std::sin(.05f * X)) + .7f * Fray)) * (1.f - Ease(70.f, 104.f, std::fabs(X))));
		Worn = std::max(Worn, (1.f - Ease(6.f, 11.f, std::fabs(Z - 574.f) + .5f * Fray)) * (1.f - Ease(62.f, 70.f, std::fabs(X))));
	}
	// the field where they fight, in patches; and the camp, worn bare between the tents
	const float Patch = std::sin(.043f * X + 1.7f * std::sin(.031f * Z)) * std::sin(.05f * Z + 1.3f * std::sin(.037f * X)) + .25f * std::sin(.29f * X - .17f * Z) + .12f * std::sin(.71f * X + .63f * Z);
	Worn = std::max(Worn, .6f * Ease(.12f, .62f, Patch) * (1.f - Ease(190.f, 290.f, std::fabs(X))) * Ease(270.f, 330.f, Z) * (1.f - Ease(560.f, 600.f, Z)));
	return std::max(Worn, (.62f + .3f * Ease(-.3f, .5f, Patch)) * (1.f - Ease(.88f, 1.14f, CampEdge(X, Z) + .03f * Fray)));
}
float Trodden(float X, float Z) { return std::max(Trampled(X, Z), 1.f - Ease(2.4f, 4.4f, Lane(X, Z))); }

const std::vector<FCampItem>& Camp() { return Country().Tents; }
const std::vector<FPlant>& Landmarks() { return Country().Trees; }
float Canopy(float X, float Z)
{
	const int I = Column(X), J = Row(Z);
	const float A = std::clamp((X - MinX) / Cell - I, 0.f, 1.f), B = std::clamp((Z - MinZ) / Cell - J, 0.f, 1.f);
	const float* P = Country().Tops.data() + J * (Columns + 1) + I;
	const float Near = P[0] + A * (P[1] - P[0]), Far = P[Columns + 1] + A * (P[Columns + 2] - P[Columns + 1]);
	return Near + B * (Far - Near);
}
bool Clear(float& X, float& Z, float Radius)
{
	const FCountry& C = Country();
	for (int K : C.Cells[Row(Z) * Columns + Column(X)])
	{
		const FCountry::FTrunk& P = C.Trunks[K];
		const float DX = X - P.X, DZ = Z - P.Z, R = P.Radius + Radius, D2 = DX * DX + DZ * DZ;
		if (D2 >= R * R) continue;
		const float D = std::sqrt(std::max(D2, 1.e-10f)), Out = R + .0002f;
		X = P.X + (D2 < 1.e-10f ? Out : DX / D * Out); Z = P.Z + (D2 < 1.e-10f ? 0.f : DZ / D * Out);
		return true;
	}
	return false;
}
}
