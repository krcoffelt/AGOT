// Saddle space, in metres. +X to the rider's right, +Y up, +Z forward.
#pragma once
#include "StrandHeroes.h"
#include <algorithm>
#include <array>

namespace Strand
{
// Saddle-space cell maxima from the posed neck. The origin is the low corner
// of cell (0,0). The caller owns the row-major data for the duration of Advance.
struct FReinField
{
	int NX = 0, NZ = 0;
	float MinX = 0, MinZ = 0, Cell = 0;
	const float* Heights = nullptr;
	static constexpr float Clearance = .034f; // leather, stitch and keeper radius

	// Project a complete span, including the part between the two particles.
	// Each row gives a Z slab expanded by the strap radius. In this slab the
	// two endpoints of the clipped line bound every X and Y along the span.
	FVec Escape(FVec A, FVec B, int Side, bool FixA, bool FixB) const
	{
		const float Pad = Clearance + .0002f;
		const float Inv = 1.f / Cell;
		const int First = std::max(0, int(std::floor((std::min(A.Z,B.Z)-Pad-MinZ)*Inv)));
		const int Last = std::min(NZ-1, int(std::floor((std::max(A.Z,B.Z)+Pad-MinZ)*Inv)));
		const float DZ = B.Z - A.Z;
		const float Divisor = std::abs(DZ) < 1.e-6f ? 0.f : 1.f / DZ;
		const float Edge = Side > 0 ? MinX : -(MinX + NX*Cell);
		FVec Delta{};
		for (int J=First; J<=Last; ++J)
		{
			const float NearZ = MinZ + J*Cell;
			const float T0 = (NearZ - Pad - A.Z)*Divisor, T1 = (NearZ+Cell + Pad - A.Z)*Divisor;
			const float Start = Divisor == 0 ? 0.f : std::clamp(std::min(T0,T1),0.f,1.f);
			const float Stop = Divisor == 0 ? 1.f : std::clamp(std::max(T0,T1),0.f,1.f);
			// A pinned end has zero mobility. Its neighbour must supply all
			// of the displacement at the contact point, in inverse proportion.
			const float WA = FixA ? Start : FixB ? 1.f-Start : 1.f;
			const float WB = FixA ? Stop : FixB ? 1.f-Stop : 1.f;
			const FVec P = A + (B-A)*Start + Delta*WA;
			const FVec Q = A + (B-A)*Stop + Delta*WB;
			const float X0 = Side*P.X, X1 = Side*Q.X;
			const int Left = std::max(0, int(std::floor((std::min(X0,X1)-Pad-Edge)*Inv)));
			const int Right = std::min(NX-1, int(std::floor((std::max(X0,X1)+Pad-Edge)*Inv)));
			const float* Row = Heights + J*NX + (Side > 0 ? 0 : NX-1);
			const float Lower = std::min(P.Y,Q.Y) - Pad;
			int K = Left;
			while (K <= Right && Row[Side*K] <= Lower) ++K;
			if (K > Right) continue;

			// Walk the outer silhouette. At each column we can slide out to its
			// far edge and lift over everything farther out. Prefer the flank
			// of a thin tall horn and the top of a broad, shallow shoulder.
			const float IA = 1.f/std::max(WA,1.e-6f), IB = 1.f/std::max(WB,1.e-6f);
			float Lift = 0.f, Best = 1.e12f, MoveX = 0.f, MoveY = 0.f;
			for (int I=NX-1; I>=Left; --I)
			{
				const float Height = Row[Side*I] + Pad;
				if (Height <= std::min(P.Y,Q.Y)) continue;
				const float Out = Edge + (I+1)*Cell + Pad;
				// Never select a direction that would require moving a pin.
				const float ShiftA = WA>0.f ? (Out-X0)*IA : Out>X0 ? 1.e9f : 0.f;
				const float ShiftB = WB>0.f ? (Out-X1)*IB : Out>X1 ? 1.e9f : 0.f;
				const float Push = std::max(0.f,std::max(ShiftA,ShiftB));
				const float Cost = Push*Push + Lift*Lift;
				if (Cost < Best) { Best = Cost; MoveX = Push; MoveY = Lift; }
				const float RaiseA = WA>0.f ? (Height-P.Y)*IA : Height>P.Y ? 1.e9f : 0.f;
				const float RaiseB = WB>0.f ? (Height-Q.Y)*IB : Height>Q.Y ? 1.e9f : 0.f;
				Lift = std::max(Lift,std::max(RaiseA,RaiseB));
			}
			if (Lift*Lift < Best) { MoveX = 0.f; MoveY = Lift; }
			// Roundoff margin prevents repeated contact with the same cell.
			if (MoveX > 0.f) Delta.X += Side*(MoveX+.00005f);
			if (MoveY > 0.f) Delta.Y += MoveY+.00005f;
		}
		return Delta;
	}
};

struct FRein
{
	static constexpr int Links = 26;
	using FChain = std::array<FVec, Links+1>;
	FChain Pos{}, Previous{}, Rest{};
	FVec LastLoad{};
	std::array<float, Links> Length{};
	float Pressure = 0, GripSpeed = 0, Remainder = 0;
	bool Active = false, OnBoard = false;
	FVec Slip{};      // how far the ring has moved from where it was made, as the neck bends under the harness. More rein runs out through the hands to follow it
	float Give = 1, Reach = 1;
	FVec Back{};      // how far behind the saddle the player's own hands hold it. The leather stretches to reach

	static FVec Handle(int Side) { return {.32f*Side,.94f,1.02f}; }
	static FVec Ring(int Side, float Scale) { return FVec{.936f*Side,.315f,2.99f}*Scale; }
	static FVec Curve(FVec Start, FVec End, float T, int Side)
	{
		return Start + (End-Start)*T + FVec{.39f*Side,-.10f,0}*std::sin(T*3.14159265f);
	}

	FVec Held(int Side, bool Mounted) const { return Mounted ? Handle(Side) + FVec{Back.X*Side,Back.Y,Back.Z} : FVec{.32f*Side,.52f,.44f}; }

	void Reset(int Side, float Scale, bool Mounted)
	{
		OnBoard = Mounted;
		Active = true;
		Pressure = GripSpeed = Remainder = 0; Give = 1;
		const FVec Hold = Held(Side,Mounted);
		Reach = std::max(.1f,(Ring(Side,Scale)+Slip-Hold).Length());
		for (int I = 0; I <= Links; ++I)
		{
			const float T = float(I)/Links;
			Rest[I] = Curve(Handle(Side), Ring(Side,Scale), T, Side);
			Pos[I] = Previous[I] = Curve(Hold, Ring(Side,Scale)+Slip, T, Side);
			if (I) Length[I-1] = (Pos[I]-Pos[I-1]).Length();
		}
	}

	void Separate(const FReinField& Field, int Side, bool Reverse, bool Carry = false)
	{
		// Displace adjacent links as well, feathering the load out along the
		// leather. Carry the previous position with a new pose between ticks.
		for (int K=0; K<Links; ++K)
		{
			const int I = Reverse ? Links-1-K : K;
			const FVec Offset = Field.Escape(Pos[I],Pos[I+1],Side,I==0,I==Links-1);
			if (Offset.X == 0.f && Offset.Y == 0.f) continue;
			for (int J=std::max(1,I-3); J<=std::min(Links-1,I+4); ++J)
			{
				const int Distance = std::max(I-J,J-I-1);
				const float Weight[] = {1.f,.79f,.42f,.13f};
				const FVec Move = Offset*Weight[Distance];
				Pos[J] = Pos[J] + Move;
				if (Carry) Previous[J] = Previous[J] + Move;
			}
		}
	}

	void Advance(float Dt, int Side, float Scale, bool Mounted, float Pull, FVec Force,
	             const FReinField* Field = nullptr)
	{
		if (Field && (!Field->Heights || Field->NX <= 0 || Field->NZ <= 0 || Field->Cell <= 0.f)) Field = nullptr;
		if (!Active || OnBoard != Mounted || Dt > .15f)
		{
			Reset(Side, Scale, Mounted);
			LastLoad = Force;
		}
		constexpr float H = 1.f/120.f;
		const FVec Ends = Ring(Side,Scale)+Slip, From = Pos[Links];
		Give = std::clamp((Ends-Held(Side,Mounted)).Length()/Reach,.5f,2.f);
		const float Whole = std::max(H,Remainder+std::clamp(Dt,0.f,.1f));
		float Gone = 0;
		Remainder += std::clamp(Dt,0.f,.1f);
		// A fresh pose can arrive between two physics ticks, including on reset.
		if (Field && Remainder+1e-7f < H) Separate(*Field,Side,false,true);
		if (Dt <= 0.f) return;
		for (; Remainder+1e-7f >= H; Remainder -= H)
		{
			// Interpolate the load at each fixed tick, including leftover frame time.
			const float Alpha = std::clamp(1.f-(Remainder-H)/Dt,0.f,1.f);
			const FVec SubstepForce = LastLoad+(Force-LastLoad)*Alpha;
			// A damped wrist takes up slack before the inside rein tightens.
			GripSpeed += H*(240.f*(std::clamp(Pull,0.f,1.f)-Pressure)-26.f*GripSpeed);
			Pressure = std::clamp(Pressure+GripSpeed*H,0.f,1.f);
			const FVec Hand = Held(Side,Mounted);
			Gone += H;
			Previous[Links] = Pos[Links] = From+(Ends-From)*std::min(1.f,Gone/Whole);
			Pos[0] = Hand + FVec{.048f*Side,.055f,-.098f}*(Pressure*(Mounted ? 1.f : .4f));
			for (int I = 1; I < Links; ++I)
			{
				const FVec P = Pos[I];
				const FVec Guide = Curve(Pos[0],Pos[Links],float(I)/Links,Side);
				const FVec Bend = (Pos[I+1]+Pos[I-1]-P*2.f)*300.f;
				const FVec Load = SubstepForce + (Guide-P)*53.f + Bend;
				Pos[I] = P + (P-Previous[I])*.964f + Load*(H*H);
				Previous[I] = P;
			}
			// Alternate sweep direction to avoid a bias at either attachment.
			for (int Pass = 0; Pass < 32; ++Pass)
			{
				for (int K = 0; K < Links; ++K)
				{
					const int I = Pass%2 ? Links-1-K : K;
					const FVec D = Pos[I+1]-Pos[I];
					const FVec Move = D*(1.f-Length[I]*Give/std::max(.00001f,D.Length()));
					if (I) Pos[I] = Pos[I] + Move*(I==Links-1 ? 1.f : .5f);
					if (I<Links-1) Pos[I+1] = Pos[I+1] - Move*(I==0 ? 1.f : .5f);
				}
				// A tapered envelope along the neck keeps leather outside the crest.
				for (int I = 1; I < Links; ++I)
				{
					const float T = float(I)/Links;
					const float Clearance = (.73f*Scale)*std::min(1.f, T*2.4f);
					const float Middle = Slip.X*T*T;      // the neck under it has swung aside
					Pos[I].X = Middle+Side*std::max(Side*(Pos[I].X-Middle), Clearance);
				}
				if (Field && Pass%8 == 7) Separate(*Field,Side,(Pass & 8) != 0);
			}
			// Reject impulses caused by a discretized surface advancing a cell
			// in a single tick without suppressing travel under normal tension.
			if (Field) for (int I=1; I<Links; ++I)
			{
				const FVec Travel = Pos[I] - Previous[I];
				const float Speed = Travel.Length();
				if (Speed > H*1.5f) Previous[I] = Pos[I] - Travel*(H*1.5f/Speed);
			}
		}
		LastLoad = Force;
		// The ring may have moved since the last tick. The whole rein shares that, or its last link alone would stretch.
		const FVec Left = Ends-Pos[Links];
		if (Left.Length() > 1e-6f) for (int I=1; I<Links; ++I)
		{
			const FVec Move = Left*(float(I)/Links);
			Pos[I] = Pos[I]+Move;
			Previous[I] = Previous[I]+Move;
		}
		Pos[Links] = Previous[Links] = Ends;
	}
};
}
