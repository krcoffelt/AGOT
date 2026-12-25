// Conservative vertical silhouette in the tack's coordinate frame.
#pragma once
#include "StrandReins.h"

namespace Strand
{
struct FCrest
{
	static constexpr int NX=96, NZ=212;
	static constexpr float X0=-1.5f, Z0=-2.6125f, Cell=1.f/32.f;
	std::array<float,NX*NZ> Heights;
	void Clear() { Heights.fill(-100.f); }
	FReinField Field() const { return {NX,NZ,X0,Z0,Cell,Heights.data()}; }

	void Add(FVec A, FVec B, FVec C)
	{
		if (std::max({A.Y,B.Y,C.Y}) < -.65f ||
			std::min({A.X,B.X,C.X}) >= -X0 || std::max({A.X,B.X,C.X}) < X0) return;
		if (A.Z>B.Z) std::swap(A,B);
		if (B.Z>C.Z) std::swap(B,C);
		if (A.Z>B.Z) std::swap(A,B);
		const int First=std::max(0,int(std::floor((A.Z-Z0)/Cell)));
		const int Last=std::min(NZ-1,int(std::floor((C.Z-Z0)/Cell)));
		// Bound only the strip of triangle inside this row. A long, sloping
		// spine must not act as a wall as tall as its tip for its full length.
		for (int J=First; J<=Last; ++J)
		{
			const float Lo=Z0+J*Cell, Hi=Lo+Cell;
			float Left=100.f, Right=-100.f, Top=-100.f;
			auto Include = [&](const FVec& P)
			{
				Left=std::min(Left,P.X);
				Right=std::max(Right,P.X);
				Top=std::max(Top,P.Y);
			};
			auto Edge = [&](const FVec& P, const FVec& Q)
			{
				if (P.Z>Hi || Q.Z<Lo) return;
				if (Q.Z-P.Z<1.e-6f) { Include(P); Include(Q); return; }
				const FVec D=(Q-P)*(1.f/(Q.Z-P.Z));
				Include(P.Z<Lo ? P+D*(Lo-P.Z) : P);
				Include(Q.Z>Hi ? Q+D*(Hi-Q.Z) : Q);
			};
			Edge(A,B); Edge(B,C); Edge(A,C);
			const int Start=std::max(0,int(std::floor((Left-X0)/Cell)));
			const int End=std::min(NX-1,int(std::floor((Right-X0)/Cell)));
			for (int I=Start; I<=End; ++I)
			{
				float& H=Heights[J*NX+I];
				H=std::max(H,Top);
			}
		}
	}
};
}
