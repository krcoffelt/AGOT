#include "StrandGround.h"
#include "StrandSim.h"
#include <cmath>

namespace Strand::Ground
{
namespace
{
constexpr int Cell = 10, Columns = int(FieldW) / Cell, Rows = int(FieldD) / Cell;
int Column(float X) { return std::clamp(int((X + HalfW) / Cell), 0, Columns - 1); }
int Row(float Z) { return std::clamp(int((Z - FieldZ0) / Cell), 0, Rows - 1); }

struct FGroves
{
	std::vector<FPlant> Items;
	// Flight samples a continuous roof. Each cell's four corners must all
	// clear every padded crown in that cell, even on a diagonal pass.
	std::array<float,(Columns+1)*(Rows+1)> Tops{};
	std::vector<std::vector<int>> Cells = std::vector<std::vector<int>>(Columns * Rows);
	void Place(EKind Kind, float X, float Z, float Scale, float Yaw)
	{
		if (std::abs(X) > HalfW - 12 || std::abs(Z) > HalfD - 12 || std::abs(X) < 18) return;
		const bool Rock = Kind == EKind::Tor || Kind == EKind::Slab;
		if (HeightAt(X, Z) < (Rock ? -0.8f : 3.6f)) return;
		const float R = (Rock ? 1.27f : 0.42f) * Scale;
		// Leave passage between collision circles even for the player (radius 0.4).
		const float Search = R + 6.f;
		for (int J = Row(Z - Search); J <= Row(Z + Search); ++J)
			for (int I = Column(X - Search); I <= Column(X + Search); ++I)
				for (int K : Cells[J * Columns + I])
				{
					const auto& P = Items[K];
					const float DX = X - P.X, DZ = Z - P.Z, Gap = R + P.Radius + 1.4f;
					if (DX * DX + DZ * DZ < Gap * Gap) return;
				}
		const float Pad = R + 0.5f;
		for (int J = Row(Z - Pad); J <= Row(Z + Pad); ++J)
			for (int I = Column(X - Pad); I <= Column(X + Pad); ++I)
				Cells[J * Columns + I].push_back(int(Items.size()));
		Items.push_back({Kind, X, Z, Scale, Yaw, R});
		// The flight probes are at most 13.9 m apart. Expand the crown by
		// half a probe spacing, including a margin for leaning trunks.
		const float Height = Kind==EKind::Pine ? 10.3f : Kind==EKind::Lean ? 7.6f : Kind==EKind::Snag ? 6.7f : 2.f;
		const float Top = HeightAt(X,Z) + Scale*Height;
		const float Spread = 7.f + Scale*(Kind==EKind::Lean ? 3.f : 1.8f);
		for (int J=Row(Z-Spread); J<=Row(Z+Spread)+1; ++J)
			for (int I=Column(X-Spread); I<=Column(X+Spread)+1; ++I)
			{
				float& Corner=Tops[J*(Columns+1)+I];
				Corner=std::max(Corner,Top);
			}
	}
	FGroves()
	{
		// A small group on the back shoulder of Bell Mound, clear of the capture circle.
		Place(EKind::Lean, -77, -256, 1.28f, -72);
		Place(EKind::Pine, -84, -260, 0.86f, -54);
		Place(EKind::Snag, -81, -249, 0.78f, 22);
		Place(EKind::Tor, -75, -251, 1.06f, 13);
		Place(EKind::Slab, -72, -250, 0.63f, 32);

		FRandom Rand(147);
		auto Range = [&Rand](float A, float B) { return A + (B - A) * Rand.Next(); };
		for (int Group = 0; Group < 665; ++Group)
		{
			const bool Inland = Group % 2 == 0;
			const float CX = Inland ? Range(-1150, 1150) : Range(345, 1160) * (Group % 4 == 1 ? 1.f : -1.f);
			const float CZ = Inland ? Range(-775, -418) : Range(-410, 350);
			const float Spread = Range(23, 82), Angle = Range(-115, -35);
			const int Count = int(Range(18, 63));
			for (int K = 0; K < Count; ++K)
			{
				const float A = Range(0, 6.283f), D = Range(0, Spread);
				const float X = CX + std::cos(A) * D, Z = CZ + std::sin(A) * D * 0.55f;
				if (std::abs(X) < 325 && Z > -392) continue;
				const float Pick = Rand.Next();
				if (Pick < 0.095f || HeightAt(X, Z) < 3.6f)
				{
					if (Pick > 0.29f) continue;
					const float Scale = Range(0.45f, 2.6f);
					Place(K % 2 ? EKind::Tor : EKind::Slab, X, Z, Scale, Angle + Range(-14, 14));
				}
				else
				{
					const float Scale = Range(.58f, 1.65f) * (1.24f - .46f*D/Spread);
					Place(Pick < 0.135f ? EKind::Snag : Pick < 0.47f ? EKind::Lean : EKind::Pine,
						X, Z, Scale, Angle + Range(-37, 37));
				}
			}
		}
		for (const Town::FPiece& P : Town::Pieces())
		{
			if (P.Kind == Town::GateDoors || P.Kind == Town::KeepDoors) continue;
			const float Wide = (P.Kind == Town::Keep ? 34.f : P.Kind == Town::Gate ? 15.f : 7.f) + 7.f;
			for (int J = Row(P.Z - Wide); J <= Row(P.Z + Wide) + 1; ++J) for (int I = Column(P.X - Wide); I <= Column(P.X + Wide) + 1; ++I)
			{
				float Top = P.Y + (P.Kind == Town::Keep ? (std::hypot(I * Cell - HalfW - P.X, J * Cell + FieldZ0 - P.Z) < 27.f ? 46.f : 21.f) : P.Kind == Town::Gate ? 27.f : P.Kind == Town::Tower ? 24.f : P.Kind == Town::Wall ? 8.5f : P.Kind == Town::Home2 || P.Kind == Town::Home3 ? 15.f : P.Kind >= Town::Cart ? 5.f : 14.f);
				float& Corner = Tops[J * (Columns + 1) + I]; Corner = std::max(Corner, Top);
			}
		}
		// Spread high points outwards without lowering a single occupied
		// corner. Two separable sweeps bound the grade on both grid axes.
		auto Envelope=[](float* P,int Count,int Step)
		{
			constexpr float Fall=.4f*Cell;
			for (int I=1; I<=Count; ++I)
				P[I*Step]=std::max(P[I*Step],P[(I-1)*Step]-Fall);
			for (int I=Count-1; I>=0; --I)
				P[I*Step]=std::max(P[I*Step],P[(I+1)*Step]-Fall);
		};
		for (int J=0;J<=Rows;++J) Envelope(Tops.data()+J*(Columns+1),Columns,1);
		for (int I=0;I<=Columns;++I) Envelope(Tops.data()+I,Rows,Columns+1);
	}
};
const FGroves& Groves() { if(Town::IsSiege()) { static const FGroves Siege; return Siege; } static const FGroves G; return G; }
}

const std::vector<FPlant>& Landmarks() { return Groves().Items; }
float Canopy(float X, float Z)
{
	const int I=Column(X),J=Row(Z);
	const float A=std::clamp((X+HalfW)/Cell-I,0.f,1.f),B=std::clamp((Z-FieldZ0)/Cell-J,0.f,1.f);
	const float* P=Groves().Tops.data()+J*(Columns+1)+I;
	const float Near=P[0]+A*(P[1]-P[0]);
	const float Far=P[Columns+1]+A*(P[Columns+2]-P[Columns+1]);
	return Near+B*(Far-Near);
}

// The river bends around the town. Its far bank starts beyond the foot camera's
// limit. The old bridge ends at the gate, with the keep on a spur to its east.
float RiverBank(float X, float Z, float Bed)
{
	if (Z <= 560.f) return Bed;
	const float Edge = 587.f + 12.f*std::sin(X*.021f) + 10.f*std::sin(X*.009f);
	const float D = Z - Edge;
	const float Spur = std::hypot((X-83.f)*.95f, Z-751.f);
	const float T = std::clamp((143.f-Spur)/101.f, 0.f, 1.f);
	const float H = 1.3f + .082f*D + 29.f*T*T*(3.f-2.f*T) + 1.8f*std::sin(.023f*X+.04f*Z);
	const float Blend = std::clamp((D+4.f)/28.f,0.f,1.f);
	return Bed + Blend*Blend*(3.f-2.f*Blend)*(H-Bed);
}

namespace
{
float Ease(float T) { T = std::clamp(T, 0.f, 1.f); return T*T*(3.f - 2.f*T); }

// A tilted, grassed-over spur. Both ends have zero slope where they join the plain.
float Spur(float X, float Z, float CX, float CZ, float Width, float Depth, float Tilt)
{
	const float U = (X - CX) / Width, V = (Z - CZ - Tilt * (X - CX)) / Depth;
	const float T = std::max(0.f, 1.f - U * U - V * V);
	return T * T;
}

// From the tree line down to the old river terraces. Work in metres so the cut
// of the road, slopes, and distances to the ford stay independent of mesh density.
float Pasture(float X, float Z)
{
	const float Bank = Ease((215.f - Z) / 145.f);
	const float Flats = Ease((Z - 74.f) / 90.f) * Ease((337.f - Z) / 84.f) * Ease((std::abs(X) - 66.f) / 57.f);
	const float Blend = Ease((675.f - std::abs(X)) / 285.f) * Ease((600.f + Z) / 185.f);
	if ((Bank + Flats) * Blend == 0.f) return 0.f;

	// Avoid unnaturally straight contours. The two army approaches each run
	// along a shoulder interrupted by a shallow dip before the broken arches.
	const float U = X + 9.f*std::sin(.024f*Z - .007f*X) + 4.f*std::sin(.038f*X + .019f*Z);
	const float V = Z + 7.f*std::sin(.021f*X + .014f*Z) + 3.f*std::sin(.049f*Z - .024f*X);
	const float West = 8.5f*Spur(U,V,-253,-178,238,132,.34f)
	                 + 4.6f*Spur(U,V,-175,  32,171, 89,-.44f)
	                 + 2.9f*Spur(U,V, -95, -68, 83, 77,.11f);
	const float East = 9.7f*Spur(U,V, 217,-246,205,146,-.23f)
	                 + 5.4f*Spur(U,V, 138, -51,149,101,.47f)
	                 + 3.8f*Spur(U,V, 279,  83,166, 96,-.27f);
	const float North = 6.7f*Spur(U,V,-47,-390,337,142,.08f)
	                  + 3.5f*Spur(U,V, 82,-152, 72,109,.56f);
	const float Terrace = 1.7f * Ease((90.f - V - 21.f*std::sin(.029f*U)) / 46.f);
	const float Creek = std::abs(X - 190.f - 46.f*std::sin(Z*.011f + 2.1f) - 9.f*std::sin(Z*.031f));
	const float Levee = .56f*(1.f - Ease(std::abs(Creek - 21.f) / 16.f)) * Ease((Z+180.f)/140.f);

	const float Track = (1.f - Ease((std::abs(Z - CartTrack(X)) - 2.1f) / 3.9f)) * Ease((430.f - std::abs(X))/50.f);
	const float Swales = .58f*std::sin(.073f*U + .048f*V) * std::sin(.021f*U - .069f*V)
	                   + .24f*std::sin(.12f*U - .153f*V + 1.3f*std::sin(.091f*X));
	const float Turf = .064f*std::sin(.46f*X + .24f*V) * std::sin(.26f*U - .37f*Z)
	                 + .034f*std::sin(.76f*V - .36f*U + std::sin(.63f*X));
	const float Relief = West + East + North + Terrace + Levee + Swales + Turf - (.16f + .73f*Turf)*Track;

	// Long gravel bars scallop the rising waterline on either side of the ford.
	// The lower runnels between them stay open as the river rises.
	const float Bars = 2.8f*Spur(U,V,-249,173,117,54,-.22f)
	                 + 1.7f*Spur(U,V,-154,253, 82,46, .18f)
	                 + 2.3f*Spur(U,V, 196,173, 98,60, .36f)
	                 + 1.5f*Spur(U,V, 258,268,118,34,-.14f);
	return Blend * (Bank * Ease((std::abs(X) - 8.f) / 48.f) * Relief
	              + Flats * (Bars + .28f*Swales + Turf));
}
}

float Foothills(float X, float Z)
{
	const float Side = Ease((std::abs(X) - 315.f)/400.f);
	const float Back = Ease((-Z - 375.f)/240.f) * Ease((std::abs(X) - 15.f)/160.f);
	const float Rise = std::max(Side, Back) * Ease((300.f - Z)/290.f);
	const float Field = Pasture(X, Z);
	if (Rise <= 0.f) return Field;
	const float Fold = std::sin(X*.010f + Z*.006f + 1.4f*std::sin(Z*.009f));
	const float Ridge = std::sin(Z*.017f - X*.006f + .62f*std::sin(X*.024f));
	const float Dune = std::sin(Z*.064f + X*.026f + std::sin(X*.077f - Z*.031f));
	return Field + Rise * (29.f + 14.f*Fold + 9.f*Ridge + 1.55f*Dune);
}

// The siege deploys on the north terrace. Use one placement list for render,
// collision and fire emitters. Leave the reserve at (30..56,396..411),
// the mounted column and all three wagon lanes clear.
static std::vector<FCampItem> ForwardCamp()
{
	std::vector<FCampItem> Items;
	FRandom R(50231);
	auto Put = [&](ECamp Kind, float X, float Z, float Yaw, float Scale, float Radius)
	{
		if (Lane(X,Z) < Radius+2.5f || std::fabs(X) < 10.f ||
		    (X > 26.f && X < 61.f && Z < 415.f)) return;
		for (const auto& P : Items)
			if (std::hypot(X-P.X,Z-P.Z) < Radius+P.Radius+1.3f) return;
		Items.push_back({Kind,X,Z,Yaw,Scale,Radius});
	};
	Put(ECamp::Pavilion, 15.f, 423.f, 164.f, 1.22f, 4.1f);
	Put(ECamp::Pavilion,-39.f, 404.f, -12.f, 1.06f, 3.7f);
	Put(ECamp::Pavilion, 82.f, 404.f,  15.f, 1.05f, 3.7f);
	for (int Side : {-1,1}) for (int Row=0; Row<4; ++Row)
	{
		const float Depth[] = {401.f, 407.f, 422.f, 432.f};
		for (int K=0; K<16; ++K)
		{
			const float X = Side*(13.f+9.3f*K+5.5f*R.Next());
			const float Z = Depth[Row]+3.7f*(R.Next()-.5f)+1.6f*std::sin(.12f*X);
			const float Yaw = (Row<2 ? 0.f : 180.f)+76.f*(R.Next()-.5f);
			const float Size = .94f+.25f*R.Next();
			const float Roll = R.Next();
			if (Roll < .11f) Put(ECamp::Wagon,X,Z,Yaw+64.f,Size,2.f);
			else if (Roll < .23f) Put(ECamp::Stores,X,Z,Yaw,Size,1.5f);
			else if (Roll < .32f) Put(ECamp::Fire,X,Z,Yaw,Size,.76f);
			else if (Roll < .55f) Put(ECamp::TentB,X,Z,Yaw,Size,1.78f*Size);
			else Put(ECamp::TentA,X,Z,Yaw,Size,2.35f*Size);
		}
	}
	return Items;
}

const std::vector<FCampItem>& Camp()
{
	if (Town::IsSiege()) { static const auto Forward = ForwardCamp(); return Forward; }
	static const std::vector<FCampItem> Items = []
	{
		std::vector<FCampItem> List; uint32_t Seed = 90210u;
		auto Range = [&](float A, float B) { Seed = Seed * 1664525u + 1013904223u; return A + (B - A) * float(Seed >> 8) / 16777216.f; };
		auto Free = [&](float X, float Z, float R)
		{
			for (const auto& P : Groves().Items) if (std::hypot(P.X - X, P.Z - Z) < P.Radius + R + .9f) return false;      // room for a man between a tent and a tree
			for (const auto& C : List) if (std::hypot(C.X - X, C.Z - Z) < C.Radius + R + 1.1f) return false;
			return std::fabs(HeightAt(X + R, Z) - HeightAt(X - R, Z)) + std::fabs(HeightAt(X, Z + R) - HeightAt(X, Z - R)) < R * 1.1f;
		};
		auto Put = [&](ECamp Kind, float X, float Z, float Yaw, float R) { if (X * X < 400.f || std::fabs(X) > 345.f || Z > -388.f || Z < -452.f || !Free(X, Z, R)) return; List.push_back({Kind, X, Z, Yaw, Range(.92f, 1.08f), R}); };
		// a fire in the middle of each mess, its tents facing it in a ring
		for (int Side : {-1, 1}) for (int K = 0; K < 9; ++K)
		{
			const float X = Side * (46.f + 34.f * K + Range(-5.f, 5.f)), Z = -404.f - (K % 2) * 26.f + Range(-4.f, 4.f);
			Put(ECamp::Fire, X, Z, Range(0.f, 360.f), .9f);
			const int Tents = 4 + int(Range(0.f, 3.f)); const float First = Range(0.f, 6.28f);
			for (int J = 0; J < Tents; ++J)
			{
				const float A = First + J * 6.2832f / (Tents + 1), D = Range(7.f, 9.5f);
				Put(J == 0 && K % 3 == 1 ? ECamp::Pavilion : J % 2 ? ECamp::TentA : ECamp::TentB, X + D * std::cos(A), Z + D * std::sin(A), A * 57.2958f - 90.f + Range(-12.f, 12.f), J == 0 && K % 3 == 1 ? 2.9f : 2.1f);
			}
			for (int J = 0; J < 2; ++J) { const float A = Range(0.f, 6.28f), D = Range(12.f, 17.f); Put(J ? ECamp::Wagon : ECamp::Stores, X + D * std::cos(A), Z + D * std::sin(A), Range(0.f, 360.f), J ? 1.9f : 1.5f); }
		}
		return List;
	}();
	return Items;
}

bool Clear(float& X, float& Z, float Radius)
{
	const bool ByCamp = Town::IsSiege() ? (Z>394.f && Z<441.f && std::abs(X)<166.f) : (Z < -384.f && Z > -456.f && std::abs(X) < 349.f);
	if (ByCamp) for (const FCampItem& C : Camp())
	{
		const float DX = X - C.X, DZ = Z - C.Z, R = C.Radius + Radius, D = std::hypot(DX, DZ);
		if (D >= R || D < 1e-4f) continue;
		X = C.X + DX / D * (R + 2e-4f); Z = C.Z + DZ / D * (R + 2e-4f); return true;
	}
	// Most of the 21,000 calls are in the open sand.
	if (std::abs(X) < 320 && Z > -385 && (X < -90 || X > -65 || Z < -268 || Z > -243)) return false;
	const auto& G = Groves();
	for (int K : G.Cells[Row(Z) * Columns + Column(X)])
	{
		const auto& P = G.Items[K];
		const float DX = X - P.X, DZ = Z - P.Z, R = P.Radius + Radius, D2 = DX * DX + DZ * DZ;
		if (D2 >= R * R) continue;
		const float Scale = (R + 0.0002f) / std::sqrt(std::max(D2, 1.e-10f));
		X = P.X + (D2 < 1.e-10f ? R + 0.0002f : DX * Scale);
		Z = P.Z + (D2 < 1.e-10f ? 0.f : DZ * Scale);
		return true;
	}
	return false;
}
}
