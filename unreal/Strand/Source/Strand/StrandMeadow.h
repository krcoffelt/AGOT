#pragma once

#include "StrandAssets.h"
#include "Engine/StaticMesh.h"

namespace StrandField::Meadow
{
// Small geometry near the boots. Use the same cluster centres at every LOD,
// trading blade count for width as the stalks drop below pixel size.
enum class EStand { Fescue, WildOats, Daisies, Count };

struct FPatch
{
	TArray<FStrandVertex>& V;
	TArray<uint32>& I;
	const FVector3f Up{0.f, 1.f, 0.f};

	static FVector3f Direction(float A) { return {FMath::Cos(A), 0.f, FMath::Sin(A)}; }
	void Pair(FVector3f P, FVector3f Across, FVector3f N, float Shade, float Wind, float Type)
	{
		for (int S : {-1, 1})
		{
			FStrandVertex Q{};
			Q.P = P + Across * S;
			Q.N = N;
			Q.UV = FVector2f(S < 0 ? 0.f : 1.f, Type);
			Q.Shade = Shade;
			Q.Joint.Y = Wind;
			V.Add(Q);
		}
	}
	void Stitch()
	{
		const uint32 A = uint32(V.Num()) - 4;
		I.Append({A, A+2, A+1, A+1, A+2, A+3});
	}

	void Blade(FVector3f Base, float Angle, float Height, float Bend, float Width, int Steps)
	{
		const FVector3f Lean = Direction(Angle);
		const FVector3f Right(-Lean.Z, 0, Lean.X);
		for (int J=0; J<=Steps; ++J)
		{
			const float T = float(J)/Steps;
			const FVector3f P = Base + Up*((Height+.061f)*T - .24f*Bend*T*T*T) + Lean*(Bend*T*T);
			const float W = Width*(1.f-.96f*T*T);
			const FVector3f N = (Up + Lean*(.48f-.5f*T)).GetSafeNormal();
			Pair(P, (Right + Lean*(.47f*T))*W, N, .25f+.75f*T, .49f*T*T, 1.f-T);
			if (J) Stitch();
		}
	}

	void Flower(FVector3f P, float A, float Size, int Level)
	{
		const FVector3f Tilt = Direction(A)*.36f;
		const FVector3f N = (Up-Tilt).GetSafeNormal();
		const int Rays = Level ? 5 : 11;
		for (int J=0; J<Rays; ++J)
		{
			const FVector3f D = Direction(A + J*UE_TWO_PI/Rays);
			const FVector3f W = FVector3f::CrossProduct(N,D)*(Size*(Level ? .33f : .165f));
			Pair(P, W*.66f, N, .42f, .55f, -2.f);
			Pair(P + (D + Up*(FVector3f::DotProduct(Tilt,D)+.12f))*Size, W, N, 1.f, .55f, -2.f);
			Stitch();
		}
		const FVector3f Middle = P + N*(Size*.17f);
		const FVector3f R = Direction(A+UE_HALF_PI)*(Size*.32f);
		const FVector3f F = FVector3f::CrossProduct(N,R);
		Pair(Middle-F, R, N, 1.f, .55f, -3.f);
		Pair(Middle+F, R, N, 1.f, .55f, -3.f);
		Stitch();
	}

	void Stalk(FVector3f Base, float Angle, float Height, bool Bloom, int Level)
	{
		const FVector3f Lean = Direction(Angle);
		const FVector3f Right(-Lean.Z, 0, Lean.X);
		const FVector3f P = Base + Up*Height + Lean*(Height*.21f);
		const float Width = Level ? .005f : .0028f;
		for (int S=0; S<(Level ? 1 : 2); ++S)
		{
			const FVector3f W = (S ? Right : Lean)*Width;
			Pair(Base, W, Up, .38f, 0.f, 1.f);
			Pair(P, W, Up, .94f, .55f, 0.f);
			Stitch();
		}
		if (Bloom) { Flower(P, Angle, Height*.085f, Level); return; }
		// The seed panicle and the stalk share the same bend at their junction.
		const FVector3f Rachis = (Lean*.43f + Up)*.092f;
		Pair(P, Right*(Level == 2 ? .014f : .003f), Up, .52f, .55f, -1.f);
		Pair(P+Rachis, Right*(Level == 2 ? .009f : .001f), Up, .91f, .55f, -1.f);
		Stitch();
		if (Level == 2) return;
		const int Grains = Level ? 3 : 9;
		for (int J=0; J<Grains; ++J)
		{
			const float T = float(J)/Grains;
			const FVector3f D = Direction(Angle + J*2.4f);
			const FVector3f R = P + Rachis*T;
			Pair(R, Right*Width, Up, .52f, .55f, -1.f);
			Pair(R + (D*.52f + Up + Lean*.43f)*(Level ? .049f : .028f),
				(Right + D)*Width, Up, .99f, .55f, -1.f);
			Stitch();
		}
	}

	void Grow(EStand Stand, int Level)
	{
		FRandomStream R(6931 + 71*int(Stand));
		for (int Tuft=0; Tuft<17; ++Tuft)
		{
			const float A = R.FRand()*UE_TWO_PI;
			const float Radius = R.FRandRange(.04f,.92f);
			const FVector3f Root = Direction(A)*Radius - Up*.061f;
			const float H = R.FRandRange(.13f,.31f)*(1.18f-.38f*Radius);
			for (int J=0; J<13; ++J)
			{
				const float Angle = A + J*2.4f;
				const float Spread = R.FRandRange(.01f,.13f);
				const float Height = H*R.FRandRange(.72f,1.25f);
				if (J >= (Level == 0 ? 13 : Level == 1 ? 6 : 2)) continue;
				Blade(Root+Direction(Angle)*Spread, Angle, Height, Spread*1.54f,
					Level == 0 ? .0056f : Level == 1 ? .011f : .023f, 3-Level);
			}
			if (Stand != EStand::Fescue && Tuft < 9 && (Level < 2 || (Stand == EStand::WildOats && Tuft%2 == 0)))
				Stalk(Root, A, H+(Stand == EStand::Daisies ? .144f : .31f), Stand == EStand::Daisies, Level);
		}
	}
};

inline UStaticMesh* Build(UObject* Owner, UMaterialInterface* Surface, EStand Stand)
{
	TArray<TArray<FStrandVertex>> V;
	TArray<TArray<uint32>> I;
	for (int L=0; L<3; ++L)
	{
		FPatch Patch{V.AddDefaulted_GetRef(), I.AddDefaulted_GetRef()};
		Patch.Grow(Stand,L);
	}
	return StrandAssets::BuildMesh(Owner,V,I,Surface);
}
}
