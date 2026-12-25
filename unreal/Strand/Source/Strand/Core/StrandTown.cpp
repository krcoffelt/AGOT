#include "StrandTown.h"
#include "StrandSim.h"
#include "StrandGround.h"
#include <cmath>
#include <cstring>
#include <queue>

namespace Strand::Town
{
namespace
{
thread_local bool Campaign=false;
constexpr float TerraceY=21.5f;
float CastleScale() { return Campaign ? .80f : KeepScale; }
constexpr float Radians = 3.14159265f / 180.f, GateZ = 633.f, GateY = 11.f, GateScale = 1.14f;
float Ease(float T) { T = std::clamp(T, 0.f, 1.f); return T * T * (3.f - 2.f * T); }

// Unreal's FRandomStream, so that the town keeps the houses it was laid out with.
struct FStream
{
	explicit FStream(int32_t S) : Seed(uint32_t(S)) {}
	float Next() { Seed = Seed * 196314165u + 907633515u; const uint32_t B = 0x3F800000u | (Seed >> 9); float F; std::memcpy(&F, &B, 4); return F - 1.f; }
	float Range(float A, float B) { return A + (B - A) * Next(); }
	int Pick(int N) { return std::min(int(Next() * N), N - 1); }
	uint32_t Seed;
};

// A turned box or, with R above zero, a round tower. Top is a height above the sea.
struct FSolid { float X, Z, C, S, HX, HZ, R, Top; int Portal; };
void Local(const FSolid& B, float X, float Z, float& U, float& V) { const float A = X - B.X, D = Z - B.Z; U = A * B.C + D * B.S; V = D * B.C - A * B.S; }

struct FTown
{
	static constexpr int Cell = 6, NX = 2 * 174 / Cell, NZ = 216 / Cell;
	std::vector<FPiece> Pieces;
	std::vector<FSolid> Solids;
	std::vector<std::vector<int>> Cells = std::vector<std::vector<int>>(NX * NZ);
	static int Col(float X) { return std::clamp(int((X + 174.f) / Cell), 0, NX - 1); }
	static int Row(float Z) { return std::clamp(int((Z - 590.f) / Cell), 0, NZ - 1); }

	// Part of a piece, in the piece's own metres (the mesh's x and z)
	void Box(const FPiece& P, float LX, float LZ, float HX, float HZ, float High, float Round = 0, int Door = -1)
	{
		const float C = std::cos(P.Yaw * Radians), S = std::sin(P.Yaw * Radians), K = P.Scale;
		Solids.push_back({P.X + K * (LX * C - LZ * S), P.Z + K * (LX * S + LZ * C), C, S, HX * K, HZ * K, Round * K, P.Y + High * K, Door});
	}
	FPiece& Put(int Kind, float X, float Z, float Yaw, float Scale, float Y, int Door = -1) { Pieces.push_back({Kind, X, Y, Z, Yaw, Scale, Door}); return Pieces.back(); }
	FTown()
	{
		FStream R(1347);
		const FPiece Castle = Put(Keep, KeepX, KeepZ, KeepYaw, CastleScale(), Campaign ? TerraceY : KeepY);
		// Curtain walls with the way in on the side of the market, a tower on each corner and the hall in the middle.
		for (int S : {-1, 1})
		{
			Box(Castle, S * 26.f, 0, 1.4f, 20.f, 11.4f);
			Box(Castle, S * 14.5f, 20.f, 11.6f, 1.4f, 11.4f);
			for (int T : {-1, 1}) Box(Castle, S * 26.f, T * 20.f, 0, 0, 18.f, 5.2f);
			Box(Castle, S * 12.f, -12.f, Campaign ? 4.62f : 0.f, Campaign ? 4.62f : 0.f,
                Campaign ? (S>0 ? 29.9f : 24.f) : 31.f, Campaign ? 0.f : 5.f);
            Box(Castle, S * 12.f, 10.f, Campaign ? 4.f : 0.f, Campaign ? 4.f : 0.f,
                Campaign ? 23.5f : 27.f, Campaign ? 0.f : 4.1f);
		}
		Box(Castle, 0, -20.f, 26.f, 1.4f, 11.4f);
		Box(Castle, 0, 0, 12.5f, 14.f, 25.f);
		Box(Put(KeepDoors, KeepX, KeepZ, KeepYaw, CastleScale(), Campaign ? TerraceY : KeepY, CastleGate), 0, 20.f, 2.95f, .4f, 7.f, 0, CastleGate);

		const FPiece House = Put(Gate, 0, GateZ, 180, GateScale, GateY);
		for (int S : {-1, 1})
		{
			Box(House, S * 8.f, 0, 0, 0, 13.f, 4.85f);
			Box(House, S * 5.7f, 0, 2.5f, 3.45f, 11.f);
			Box(House, S * 3.6f, 6.5f, .3f, 2.6f, .8f);
			Box(House, S * 3.8f, -10.5f, .15f, 7.5f, -1.5f);      // the drop beside the ramp into the market
		}
		Box(Put(GateDoors, 0, GateZ, 180, GateScale, GateY, MainGate), 0, 0, 3.2f, .35f, 7.f, 0, MainGate);
		if (Campaign)
        {
            // The two spare wall portal bits are the foot wicket and the
            // postern. Unlike the field version neither requires a wall breach.
            auto Curtain=[&](float X,float Z,float Angle,float K=1.f)
            {
                Box(Put(Wall,X,Z,Angle,K,11.f),0,0,6.1f,1.37f,8.f);
            };
            for(int S : {-1,1})
            {
                for(int I=0; I<12; ++I) {
                    const float X=S*(28.f+12*I);
                    Curtain(X,633,0);
                    if (S>0 && I>=9 && I<=10) Box(Pieces.back(),0,-2.22f,5.85f,.98f,8.7f);
                }
                if(S>0) Curtain(16,633,0);
                for(int I=0;I<13;++I)
                {
                    if(S>0 && I==8) continue;
                    Curtain(S*166.f,639.f+12*I,90);
                }
                for(int I=0;I<14;++I) Curtain(S*(6.f+12*I),789,0);
                for(int I=0;I<3;++I)
                {
                    const float X=S*(79.f+41*I);
                    Box(Put(Tower,X,633,0,1.1f,11),0,0,0,0,12,4.2f);
                }
                for(int I=0;I<6;++I)
                {
                    float Z=670.f+I*6.8f;
                    if(I!=3) Box(Put(RedStall+I%2,S*11.f,Z,S*90.f,1.f,HeightAt(S*11.f,Z)),0,0,2,1.35f,3);
                }
                Box(Put(Cart,S*6.5f,664,26*S,1,11),0,0,1.2f,2,1.7f);
            }
            // Short masonry returns on both sides of the auxiliary doors.
            Curtain(-13,633,0,.57f); Curtain(-21,633,0,.24f);
            Curtain(166,730.9f,90,.36f); Curtain(166,739.1f,90,.36f);
            Box(Put(GateDoors,-18,633,180,.54f,11,WestWall),0,0,3.22f,.4f,7.f,0,WestWall);
            Box(Put(GateDoors,166,735,90,.68f,11,EastWall),0,0,3.22f,.4f,7.f,0,EastWall);
        }
        auto Length = [&](float X, float Z, float Yaw, int Door) { Box(Put(Wall, X, Z, Yaw, 1.f, RawHeight(X, Z), Door), 0, 0, 6.1f, 1.37f, 8.f, 0, Door); };
		auto Drum = [&](float X, float Z, float K) { Box(Put(Tower, X, Z, 0, K, RawHeight(X, Z)), 0, 0, 0, 0, 11.f, 4.1f); };
		if (!Campaign) for (int S : {-1, 1})
		{
			for (int I = 0; I < 13; ++I)
			{
				const float X = S * (16.f + 12 * I), Z = WallZ(X);
				Length(X, Z, S * 3.25f, I == 4 ? (S < 0 ? int(WestWall) : int(EastWall)) : -1);
				if (I == 5 || I == 12) Drum(X, Z, 1.14f);
			}
			for (int I = 0; I < 14; ++I)
			{
				Length(S * 161.f, 647.f + 12 * I, S * 90.f, -1);      // the battlements look outwards on both sides
				if (I == 5 || I == 10) Drum(S * 161.f, 647.f + 12 * I, 1.1f);
			}
			for (int I = 0; I < 8; ++I) Box(Put(RedStall + I % 2, S * 9.f, 664.f + 6.6f * I, S * 90.f, .94f, HeightAt(S * 9.f, 664.f + 6.6f * I)), 0, 0, 2.f, 1.2f, 2.f);
		}
		// the market cross on its steps, and carts left where they stopped
		Box(Put(Cross, Campaign?6.5f:0.f, 700.f, 12.f, 1.f, HeightAt(0, 700.f)), 0, 0, 0, 0, 4.6f, 1.75f);
		constexpr float Carts[][3] = {{-16.5f, 671.f, 74.f}, {17.f, 683.f, -98.f}, {-17.2f, 702.f, 101.f}, {15.8f, 718.f, 62.f}, {-15.f, 733.f, -70.f}, {-4.6f, 746.f, 15.f}};
		for (const auto& C : Carts) Box(Put(Cart, C[0], C[1], C[2], 1.f, HeightAt(C[0], C[1])), 0, 0, .85f, 1.15f, 1.35f);
		// Houses stand in facing pairs of rows: a street before their doors, a lane behind. home0 to home5 of tools/battlefield/siege_town.py, half as wide and as deep.
		constexpr float HalfX[] = {3.2f, 4.f, 3.f, 4.4f, 3.4f, 3.7f}, HalfZ[] = {4.7f, 4.2f, 4.5f, 4.3f, 4.9f, 3.9f}, High[] = {8.f, 6.f, 10.f, 9.f, 8.f, 7.f};
		int Nth = 0;
		// On the siege terrace, parcels face the cross streets. Leave courtyards
		// beside the refuge, stairs, sortie gate, ram approach and convoy exits.
		if (Campaign)
		{
			constexpr float Trees[][2]={{-13,648},{15,651},{-19,661},{21,665},{-17,682},{16,696},{-14,710},{12,726},
				{-45,672},{-49,703},{-37,716},{-71,697},{-72,747},{-95,735},{-133,735},{43,703},{68,696}};
			for (const auto& T : Trees)
			{
				const float Scale=.95f+.18f*std::sin(T[0]*2.67f);
				Box(Put(Olive,T[0],T[1],T[0]*39.f,Scale,HeightAt(T[0],T[1])),0,0,0,0,2.2f,.29f);
			}
			// Small plots along the northern lane and the foot of the castle.
			// Leave the square, inn yard and the turn at (152,659) open.
			struct FLot { int Kind; float X,Z,Turn; int Face; };
			constexpr FLot Lots[]={
				{Home0,-24,669,88,0}, {Home5,-11,731,96,0},
				{Home1,-10,745,84,0}, {Home0,-12,758,95,1}, {Home1,-11,774,90,0},
				{Home5,15,747,-94,0}, {Home2,16,761,-91,0}, {Home1,15,775,-84,0},
				{Home1,24,708,-92,0}, {Home5,37,709,184,1},
				{Home5,45,696,172,0}, {Home1,57,696,184,0},
				{Home1,92,696,186,0}, {Home3,104,696,176,0}, {Home0,116,696,171,1},
				{Home1,127,696,179,0}
			};
			for (const auto& Lot:Lots)
			{
				auto& Building=Put(Lot.Kind,Lot.X,Lot.Z,Lot.Turn,.91f,HeightAt(Lot.X,Lot.Z));
				Building.Look=Lot.Face;
				Box(Building,0,0,HalfX[Lot.Kind],HalfZ[Lot.Kind],High[Lot.Kind]);
			}
			for (int RowIndex=0; RowIndex<9; ++RowIndex)
			{
				const float Depth[] = {647,665,680,696,711,726,744,760,776};
				for (int ColIndex=-13; ColIndex<=13; ++ColIndex)
				{
					const float X=ColIndex*11.45f+1.4f*std::sin(.48f*ColIndex+.7f*RowIndex)+R.Range(-.55f,.55f);
					// The eastbound evacuation turns twice, along Z=659 and then X=152.
					const float P=Depth[RowIndex]+R.Range(-1.25f,1.25f)+(RowIndex==1 && X>0 ? 2.6f:0.f);
					const float A=std::abs(X);
					if (A<20.f || std::abs(A-77.f)<6.5f || (A<39 && P<661)) continue;
					if ((X>102.f && P<657) || (X>13.f && X<50.f && P<693.f)) continue;
					if (X<0 && X>-52 && P>673 && P<711) continue;
					if (X<0 && X>-68 && X<-49 && P>666 && P<685) continue;
					if (X>0 && P>681.f && X<155.f && P>705.f-std::min(24.f,.62f*X))
					{
						// Put low dwellings on the flatter shelves, outside the keep
						// curtain and clear of the road that climbs from the market.
						if (A<32 || (X>37 && X<132 && P>711) || Ground::Street(X,P)<5.3f) continue;
						const float H=HeightAt(X,P);
						if (std::abs(HeightAt(X,P+4)-H)>1.85f || std::abs(HeightAt(X,P-4)-H)>1.85f) continue;
					}
					if (X>0 && P>713 && P<754) continue;
					if ((RowIndex==3 || RowIndex==4) && A<30.f) continue;
					bool Garden=false;
					for (const auto& T : Trees) if (std::abs(X-T[0])<5.5f && std::abs(P-T[1])<6.f) Garden=true;
					if (Garden || R.Next()<.055f) continue;
					const bool Cones=P>706 && R.Next()<.55f;
					const int Kind=Cones ? (R.Next()>.5f ? Home1:Home5) : R.Pick(6);
					const float Turn=(RowIndex%2 ? 180.f:0.f)+R.Range(-6,6);
					const float Scale=R.Range(.94f,1.045f);
					const int Look=Cones ? 0 : R.Pick(2);
					if (X>143.f && P>655 && P<742) continue;
					auto& Building=Put(Kind,X,P,Turn,Scale,HeightAt(X,P));
					Building.Look=Look;
					Box(Building,0,0,HalfX[Kind],HalfZ[Kind],High[Kind]);
				}
			}
		}
		else for (int Line = 0; Line < 9; ++Line)
		{
			const float Z = 648.f + Line * 16.f + (Line % 2 ? 1.2f : -1.2f);
			for (int Col = -13; Col <= 13; ++Col)
			{
				const float X = Col * 11.f + 3.6f * std::sin(Z * .057f + Col * .46f), P = Z + 2.4f * std::sin(X * .052f + Line * .39f);
				if (std::abs(X) < (Line < 5 ? 22 : 11) || std::abs(Col) == 7 || (X > 30 && P > 684 && X < 132) || R.Next() < .13f) continue;
				const int Kind = R.Pick(6); const float Turn = (Line % 2 ? 180.f : 0.f) + R.Range(-7, 7), Scale = R.Range(.92f, 1.08f);
				if (Line == 0) continue;      // the lane behind the wall, where the defenders stand
				FPiece& Home = Put(Kind, X, P, Turn, Scale, HeightAt(X, P)); Home.Look = Nth++ % 2;
				Box(Home, 0, 0, HalfX[Kind], HalfZ[Kind], High[Kind]);
			}
		}
		for (int I = 0; I < int(Solids.size()); ++I)
		{
			const FSolid& B = Solids[I]; const float Wide = (B.R > 0 ? B.R : std::hypot(B.HX, B.HZ)) + 1.2f;
			for (int J = Row(B.Z - Wide); J <= Row(B.Z + Wide); ++J) for (int K = Col(B.X - Wide); K <= Col(B.X + Wide); ++K) Cells[J * NX + K].push_back(I);
		}
	}
};
const FTown& All() { if(Campaign) { static const FTown TownSiege; return TownSiege; } static const FTown T; return T; }
}

void SelectSiege(bool Enabled) { Campaign=Enabled; }
bool IsSiege() { return Campaign; }
float StairHeight(float Z) { return 11.f+8.f*std::clamp((StairEnd-Z)/17.f,0.f,1.f); }
bool OnWalk(float X,float Z) { return std::abs(X)<=71.f && Z>=((std::abs(X)<14 || (X<-16 && X>-21)) ? 637.f : 632.6f) && Z<=641.f; }
const FPortal Portal[Portals]{
	{"the town gate", 0.f, GateZ, 0.f, 3.4f, 7000.f},
	{"the west wall", -64.f, 635.72f, 0.f, 5.6f, 9520.f},
	{"the east wall", 64.f, 635.72f, 0.f, 5.6f, 9520.f},
	{"the castle gate", 88.18f, 730.24f, 0.f, 3.f, 5880.f},
};
const std::vector<FPiece>& Pieces() { return All().Pieces; }
float WallZ(float X) { return Campaign ? GateZ : GateZ + std::max(0.f, std::abs(X) - 16.f) * (.68f / 12.f); }

float Shape(float X, float Z, float H)
{
	if (Campaign && Z<=248 && X<-212)
	{
		const float Edge=Ground::ChannelDistance(X,Z)-Ground::ChannelWidth(Z);
		const float Cut=TideLow-2.35f+3.7f*Ease((Edge+9.f)/14.f)+.19f*std::sin(.18f*Z+.31f*X);
		return H+(Cut-H)*(1.f-Ease((Edge-3.f)/47.f));
	}
	if(Campaign && Z>248)
    {
        // A dry terrace on the inside of the river bend. The broken
        // bridge ends well below the fortified approach.
        const float Width=Ease((279.f-std::abs(X))/64.f);
        const float Plain=Ease((Z-248.f)/90.f)*Width;
        float Floor=.95f+.13f*std::sin(.07f*X)*std::sin(.035f*Z);
        Floor+=(11.f-Floor)*Ease((Z-548.f)/76.f);
        const float Spur=std::hypot(std::max(0.f,std::abs(X-KeepX)-31),std::max(0.f,std::abs(Z-KeepZ)-26));
        Floor+=(TerraceY-Floor)*Ease((40-Spur)/39)*Ease((789-Z)/7);
        // Wind the headwater around the western farms. Keep the garrison,
        // postern, siege columns and their shared collision terrace dry.
        const float Side = Ease((std::abs(X)-192.f)/132.f);
        const float Roll = 5.6f*std::sin(.013f*X+.007f*Z) + 3.4f*std::sin(.027f*Z-.009f*X)
                         + 1.1f*std::sin(.043f*X+.025f*Z);
        const float Meadows = Floor + Side*(10.f+Roll) + .54f*std::sin(.053f*X+.017f*Z);
        float Valley = H + (Meadows-H)*Ease((Z-248.f)/115.f);
        const float Distance = Ground::ChannelDistance(X,Z);
        const float Edge = Distance-Ground::ChannelWidth(Z);
        const float Channel = TideLow - 2.35f + 3.7f*Ease((Edge+9.f)/14.f)
                            + .19f*std::sin(.18f*Z+.31f*X);
        const float Bank = Ease((Edge-3.f)/47.f);
        Valley += (Channel-Valley)*(1.f-Bank);
        const float Lane = Ground::Lane(X,Z);
        Floor -= .098f*(1.f-Ease((Lane-1.65f)/2.35f))*Ease((Z-348.f)/38.f)*Ease((623.f-Z)/36.f);
        const float Bend = Ease((Distance-20.f)/32.f);
        // The fire ditch: a wedge 1.7 m deep whose bottom and lips lie on lines of the height grid, with the spoil thrown up on the town's side.
        // The two field ways that the ladders come by still cross it on banked earth: down in the ditch the bearers would lose hold of the rails.
        const float Ends=std::clamp((66.f-std::abs(X))*.25f,0.f,1.f)*std::clamp((std::abs(std::abs(X)-38.f)-2.f)*.25f,0.f,1.f);
        return Valley+(Floor-Valley)*Plain*Bend+Ends*(.55f*std::max(0.f,1.f-std::abs(Z-580.f)*.25f)-1.7f*std::max(0.f,1.f-std::abs(Z-572.f)*.25f));
    }
	if (Z < FordZ0 - 60.f) return H;
	const float Wide = std::abs(X), Side = Ease((FordHalf + 26.f + 32.f * Ease((Z - 545.f) / 35.f) - Wide) / 22.f);
	// Shingle carried down by the river makes one broad crossing in front of the gate. It never floods over a man's knee.
	// Under the walls it spreads into a beach that reaches the bank everywhere, or the press at the east wall drowns in the gap.
	if (Side > 0.f && Z < 660.f) { const float Along = Ease((Z - FordZ0 + 60.f) / 60.f); H += std::max(0.f, FordBed + .16f * std::sin(X * .21f + Z * .07f) * std::sin(Z * .13f) - H) * Side * Along; }
	if (Z < 580.f) return H;
	const float D = Z - WallZ(X);
	if (D > 1.1f && D < 14.f && Wide > 16.f && Wide < 158.f)      // the bank that lets archers shoot over the wall, left out behind the two weak lengths
	{
		const float Weak = Ease((std::abs(Wide - 64.f) - 7.f) / 5.f), Ends = Ease((Wide - 16.f) / 5.f), Fall = std::clamp((14.f - D) / 6.5f, 0.f, 1.f);
		H += 6.1f * Weak * Ends * Fall;
	}
	if (Z < 660.f)      // the causeway up to the gate
	{
		const float Climb = Z < 622.f ? FordBed + (GateY - FordBed) * std::clamp((Z - 583.f) / 39.f, 0.f, 1.f) : Z < 638.f ? GateY : GateY - .183f * (Z - 638.f);
		const float Half = 5.f + 10.f * std::clamp((622.f - Z) / 34.f, 0.f, 1.f);
		H = std::max(H, Climb - .06f - .75f * std::max(0.f, Wide - Half));
	}
	const float A = X - KeepX, B = Z - KeepZ, C = std::cos(KeepYaw * Radians), S = std::sin(KeepYaw * Radians), U = std::abs(A * C + B * S) - 33.f, V = std::abs(B * C - A * S) - 28.f;
	const float Out = std::hypot(std::max(0.f, U), std::max(0.f, V));
	return Out < 16.f ? KeepY - .04f + (H - KeepY + .04f) * Ease(Out / 16.f) : H;
}
float Deck(float X, float Z)
{
	if (Campaign) return -1000.f;
    if (X < -4.15f || X > 4.15f || Z < 622.8f || Z > 654.6f) return -1000.f;
	return Z < 637.6f ? GateY : GateY - .1833f * (Z - 637.6f);
}
bool InBailey(float X, float Z)
{
	const float A = X - KeepX, B = Z - KeepZ, C = std::cos(KeepYaw * Radians), S = std::sin(KeepYaw * Radians);
	return std::abs(A * C + B * S) < 24.6f * CastleScale() && std::abs(B * C - A * S) < 18.6f * CastleScale();
}

bool Push(float& X, float& Z, float Radius, unsigned Open)
{
	if (!Near(X, Z)) return false;
	const FTown& T = All(); bool bMoved = false;
	for (int I : T.Cells[FTown::Row(Z) * FTown::NX + FTown::Col(X)])
	{
		const FSolid& B = T.Solids[I]; if (B.Portal >= 0 && Open >> B.Portal & 1u) continue;
		if (B.R > 0)
		{
			const float A = X - B.X, D = Z - B.Z, R = B.R + Radius, L2 = A * A + D * D; if (L2 >= R * R) continue;
			const float L = std::sqrt(std::max(L2, 1e-6f)); X = B.X + A / L * (R + 1e-3f); Z = B.Z + D / L * (R + 1e-3f); bMoved = true; continue;
		}
		float U, V; Local(B, X, Z, U, V); const float OU = B.HX + Radius - std::abs(U), OV = B.HZ + Radius - std::abs(V); if (OU <= 0 || OV <= 0) continue;
		if (OU < OV) U += U < 0 ? -OU - 1e-3f : OU + 1e-3f; else V += V < 0 ? -OV - 1e-3f : OV + 1e-3f;
		X = B.X + U * B.C - V * B.S; Z = B.Z + U * B.S + V * B.C; bMoved = true;
	}
	return bMoved;
}
bool Blocks(float X, float Y, float Z, float DX, float DY, float DZ, unsigned Open, float& Enter)
{
	const float X1 = X + DX, Z1 = Z + DZ; if (std::max(Z, Z1) < 590.f || std::max(X, X1) < -170.f || std::min(X, X1) > 170.f) return false;
	const FTown& T = All(); Enter = 2.f;
    if(Campaign && std::abs(DY)>.0001f)
    {
        const float K=(WalkY-Y)/DY;
        if(K>=0 && K<=1 && OnWalk(X+K*DX,Z+K*DZ)) Enter=K;
    }
	for (int J = FTown::Row(std::min(Z, Z1)); J <= FTown::Row(std::max(Z, Z1)); ++J) for (int K = FTown::Col(std::min(X, X1)); K <= FTown::Col(std::max(X, X1)); ++K) for (int I : T.Cells[J * FTown::NX + K])
	{
		const FSolid& B = T.Solids[I]; if (B.Portal >= 0 && Open >> B.Portal & 1u) continue;
		float A = 0.f, E = 1.f;
		if (B.R > 0)
		{
			const float U = X - B.X, V = Z - B.Z, Q = DX * DX + DZ * DZ, M = U * DX + V * DZ, C = U * U + V * V - B.R * B.R; if (Q < 1e-8f) { if (C > 0) continue; }
			else { const float Disc = M * M - Q * C; if (Disc < 0) continue; const float Root = std::sqrt(Disc); A = std::max(0.f, (-M - Root) / Q); E = std::min(1.f, (-M + Root) / Q); }
		}
		else
		{
			float U, V; Local(B, X, Z, U, V); const float DU = DX * B.C + DZ * B.S, DV = DZ * B.C - DX * B.S;
			auto Clip = [&](float P, float D, float H) { if (std::abs(D) < 1e-7f) { if (std::abs(P) > H) A = 2.f; return; } const float S0 = (-H - P) / D, S1 = (H - P) / D; A = std::max(A, std::min(S0, S1)); E = std::min(E, std::max(S0, S1)); };
			Clip(U, DU, B.HX); Clip(V, DV, B.HZ);
		}
		if (A > E) continue;
		if (std::min(Y + DY * A, Y + DY * E) > B.Top) continue;
		if (Y + DY * A > B.Top) A = (B.Top - Y) / DY;      // comes down onto the top
		Enter = std::min(Enter, A);
	}
	return Enter <= 1.f;
}
float RoofAt(float X, float Z)
{
	if (!Near(X, Z)) return -1000.f;
	const FTown& T = All(); float Top = -1000.f;
	for (int I : T.Cells[FTown::Row(Z) * FTown::NX + FTown::Col(X)])
	{
		const FSolid& B = T.Solids[I]; float U, V; Local(B, X, Z, U, V);
		if (B.R > 0 ? U * U + V * V < B.R * B.R : std::abs(U) < B.HX && std::abs(V) < B.HZ) Top = std::max(Top, B.Top + (B.R > 0 ? 8.f : 3.f));
	}
	return Top;
}

// ---------------------------------------------------------------- the streets
const std::vector<unsigned char>& FWays::Ground(unsigned Open)
{
	std::vector<unsigned char>& F = Free[Open]; if (!F.empty()) return F;
	F.assign(size_t(NX) * NZ, 1);
	for (int J = 0; J < NZ; ++J) for (int I = 0; I < NX; ++I)
	{
		float X = (I + .5f) * Cell - ReachX, Z = NearZ + (J + .5f) * Cell; const float X0 = X, Z0 = Z;
		if (HeightAt(X, Z) < -.2f) F[J * NX + I] = 0;
		else if (Push(X, Z, .5f, Open) && std::hypot(X - X0, Z - Z0) > .55f) F[J * NX + I] = 0;
		else if (X = X0, Z = Z0, Push(X, Z, .05f, Open)) F[J * NX + I] = 0;      // just inside a face, or where two lengths of wall push different ways
		else if (std::abs(X0) > 167.f && Z0 > 640.f) F[J * NX + I] = 0;
	}
	return F;
}
const FWays::FMap* FWays::Get(float ToX, float ToZ, unsigned Open)
{
	constexpr int Coarse = 8; ++Clock;
	const int KX = std::clamp(int((ToX + ReachX) / Coarse), 0, int(2 * ReachX) / Coarse - 1), KZ = std::clamp(int((ToZ - NearZ) / Coarse), 0, int(FarZ - NearZ) / Coarse - 1), Key = (KZ * 64 + KX) * 16 + int(Open);
	for (FMap& M : Maps) if (M.Key == Key) { M.Used = Clock; return &M; }
	if (Budget <= 0) return nullptr;
	--Budget;
	if (Maps.size() < 64) Maps.emplace_back();
	FMap& M = Maps.back().Key < 0 ? Maps.back() : *std::min_element(Maps.begin(), Maps.end(), [](const FMap& A, const FMap& B) { return A.Used < B.Used; });
	M.Key = Key; M.Used = Clock; M.Far.assign(size_t(NX) * NZ, 1e9f);
	const auto& F = Ground(Open);
	int From = -1; float Least = 1e9f; const float AtX = (KX + .5f) * Coarse - ReachX, AtZ = NearZ + (KZ + .5f) * Coarse;      // the nearest free ground to the place asked for
	for (int J = std::max(0, (KZ - 1) * Coarse / Cell); J < std::min(NZ, (KZ + 2) * Coarse / Cell); ++J) for (int I = std::max(0, (KX - 1) * Coarse / Cell); I < std::min(NX, (KX + 2) * Coarse / Cell); ++I)
		if (F[J * NX + I]) { const float D = std::hypot((I + .5f) * Cell - ReachX - AtX, NearZ + (J + .5f) * Cell - AtZ); if (D < Least) { Least = D; From = J * NX + I; } }
	if (From < 0) return &M;
	std::priority_queue<std::pair<float, int>, std::vector<std::pair<float, int>>, std::greater<>> Next; M.Far[From] = 0; Next.push({0.f, From});
	while (!Next.empty())
	{
		const auto [D, At] = Next.top(); Next.pop(); if (D > M.Far[At]) continue;
		const int I = At % NX, J = At / NX;
		for (int B = -1; B <= 1; ++B) for (int A = -1; A <= 1; ++A)
		{
			if ((!A && !B) || I + A < 0 || I + A >= NX || J + B < 0 || J + B >= NZ) continue;
			const int To = At + B * NX + A; if (!F[To] || (A && B && (!F[At + A] || !F[At + B * NX]))) continue;
			const float Go = D + Cell * (A && B ? 1.414f : 1.f); if (Go < M.Far[To]) { M.Far[To] = Go; Next.push({Go, To}); }
		}
	}
	return &M;
}
FWays::EAnswer FWays::Find(float X, float Z, float ToX, float ToZ, unsigned Open, float& DX, float& DZ)
{
	auto In = [](float A, float B) { return B > NearZ && B < FarZ && std::abs(A) < ReachX; };
	if (!In(X, Z) || (ToZ < NearZ && Z < 596.f)) return EAnswer::Direct;
	if (std::hypot(ToX - X, ToZ - Z) < 9.f) { float Enter; if (!Blocks(X, HeightAt(X, Z) + 1.f, Z, ToX - X, 0.f, ToZ - Z, Open, Enter)) return EAnswer::Direct; }
	if (ToZ < NearZ + 6.f) { const float Half = Campaign ? ReachX - 20.f : FordHalf; ToX = std::clamp(ToX, -Half, Half); ToZ = NearZ + 6.f; }
	const FMap* M = Get(ToX, ToZ, Open); if (!M) return EAnswer::Direct;
	const int I = std::clamp(int((X + ReachX) / Cell), 0, NX - 1), J = std::clamp(int((Z - NearZ) / Cell), 0, NZ - 1);
	float Best = M->Far[J * NX + I]; int BI = I, BJ = J; const bool bLost = Best > 1e8f;      // pressed into a wall: any open neighbour will do
	const int Look = bLost ? 2 : 1;
	for (int B = -Look; B <= Look; ++B) for (int A = -Look; A <= Look; ++A)
	{
		if (I + A < 0 || I + A >= NX || J + B < 0 || J + B >= NZ) continue;
		const float D = M->Far[(J + B) * NX + I + A] + (bLost ? 0.f : (A && B ? .414f * Cell : 0.f) * .99f); if (D < Best) { if (!bLost && A && B && (M->Far[J * NX + I + A] > 1e8f || M->Far[(J + B) * NX + I] > 1e8f)) continue; Best = D; BI = I + A; BJ = J + B; }
	}
	if (Best > 1e8f) return EAnswer::Closed;
	if (BI == I && BJ == J) return EAnswer::Direct;
	DX = (BI + .5f) * Cell - ReachX - X; DZ = NearZ + (BJ + .5f) * Cell - Z; const float L = std::max(.01f, std::hypot(DX, DZ)); DX /= L; DZ /= L;
	return EAnswer::Go;
}
}
