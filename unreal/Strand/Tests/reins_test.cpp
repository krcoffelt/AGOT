#include "StrandCrest.h"
#include <cassert>
#include <cstdio>

using namespace Strand;

// Independent slab test against every nearby expanded cell. In particular
// an obstruction can be narrower than the space between two particles.
static bool ClearSpan(const FReinField& F, FVec A, FVec B)
{
	const float R = FReinField::Clearance;
	auto Inside = [](float P, float D, float Low, float High, float& U, float& V)
	{
		if (std::abs(D) < 1.e-7f) return Low <= P && P <= High;
		float S = (Low-P)/D, T = (High-P)/D;
		U = std::max(U,std::min(S,T));
		V = std::min(V,std::max(S,T));
		return U <= V;
	};
	for (int J=0; J<F.NZ; ++J)
	{
		const float Z = F.MinZ + J*F.Cell;
		float Start = 0.f, Stop = 1.f;
		if (!Inside(A.Z,B.Z-A.Z,Z-R,Z+F.Cell+R,Start,Stop)) continue;
		for (int I=0; I<F.NX; ++I)
		{
			const float Y = F.Heights[J*F.NX+I]+R;
			if (Y < std::min(A.Y,B.Y)) continue;
			const float X = F.MinX + I*F.Cell;
			float U = Start, V = Stop;
			if (Inside(A.X,B.X-A.X,X-R,X+F.Cell+R,U,V) && Inside(A.Y,B.Y-A.Y,-100.f,Y,U,V)) return false;
		}
	}
	return true;
}

static void Raster()
{
	FCrest Crest;
	Crest.Clear();
	// A triangular tooth slopes up across many cells. A strap above the
	// base should pass, while a low crossing near the tip must be rejected.
	const FVec A{.62f,.05f,1.f}, B{.68f,.05f,1.f}, C{.65f,.53f,2.f};
	Crest.Add(C,A,B);
	auto Field=Crest.Field();
	assert(ClearSpan(Field,{.54f,.32f,1.15f},{.75f,.32f,1.15f}));
	assert(!ClearSpan(Field,{.54f,.32f,1.90f},{.75f,.32f,1.90f}));
	Crest.Clear();
	assert(ClearSpan(Field,{.54f,.32f,1.90f},{.75f,.32f,1.90f}));
	// Project a narrow vertical fin even when it has zero depth.
	Crest.Add({-.51f,.11f,2.f},{-.51f,.41f,2.f},{-.48f,.16f,2.f});
	assert(!ClearSpan(Field,{-.5f,.3f,1.89f},{-.5f,.3f,2.1f}));
}

static void Needle()
{
	float H = 1.f;
	FReinField Field{1,1,.78f,1.495f,.01f,&H};
	const FVec A{.784f,.2f,1.44f}, B{.784f,.2f,1.56f};
	assert(ClearSpan(Field,A,A) && ClearSpan(Field,B,B) && !ClearSpan(Field,A,B));
	const FVec Out = Field.Escape(A,B,1,false,false);
	assert(Out.X > 0 && Out.Y == 0 && ClearSpan(Field,A+Out,B+Out));
	H = .18f;
	const FVec Lift = Field.Escape(A,B,1,false,false);
	assert(Lift.X == 0 && Lift.Y > 0 && ClearSpan(Field,A+Lift,B+Lift));
	// The first and last span have only one mobile endpoint.
	const FVec End = Field.Escape(A,B,1,true,false);
	const FVec Begin = Field.Escape(B,A,1,false,true);
	assert(ClearSpan(Field,A,B+End) && ClearSpan(Field,B+Begin,A));
}

static void MovingCrest(int Hz, int Side, float Scale, bool Mounted)
{
	FRein R;
	std::array<float,96*122> Heights;
	Heights.fill(-100.f);
	FReinField Field{96,122,-1.5f,.2f,.03125f,Heights.data()};
	float MaxStep=0.f, MaxStretch=0.f;
	int Contacts = 0;
	for (int N=0; N<Hz*3; ++N)
	{
		const float T=float(N)/Hz;
		const FRein::FChain Before = R.Pos;
		for (int J=52; J<=87; ++J)
		{
			const float Z = Field.MinZ + J*Field.Cell;
			const float Ridge = std::abs(Z - (2.44f+.075f*std::sin(T*4.f))*Scale);
			const float Width = Scale*(.97f + .085f*std::sin(T*3.f) - .85f*Ridge);
			const float Top = Scale*(.55f + .08f*std::cos(T*4.f) - 1.3f*Ridge);
			for (int I=0; I<Field.NX; ++I)
			{
				const float X = std::abs(Field.MinX+(I+.5f)*Field.Cell);
				Heights[J*Field.NX+I] = X < Width ? Top : -.5f;
			}
		}
		R.Advance(N ? 1.f/Hz : 0.f,Side,Scale,Mounted,.4f+.4f*std::sin(T*3.f),
		          {6.f*std::sin(T*4.f),-9.81f,-2.f},&Field);
		for (int I=0; I<FRein::Links; ++I)
		{
			if (!ClearSpan(Field,R.Rest[I],R.Rest[I+1])) ++Contacts;
			assert(ClearSpan(Field,R.Pos[I],R.Pos[I+1]));
			const float E = (R.Pos[I+1]-R.Pos[I]).Length()/R.Length[I];
			assert(std::isfinite(E));
			MaxStretch = std::max(MaxStretch,E-1.f);
			if (N>Hz/2) MaxStep = std::max(MaxStep,(R.Pos[I]-Before[I]).Length());
		}
		assert((R.Pos.back()-FRein::Ring(Side,Scale)).Length() < .00001f);
	}
	std::printf("crest %d Hz side %d %.2f mounted %d, max step %.4f stretch %.4f\n",
	            Hz,Side,Scale,int(Mounted),MaxStep,MaxStretch);
	// The synthetic crest extends farther outboard than either production
	// rig. Even on reset it must not launch a particle as it crosses a cell.
	assert(Contacts>0 && MaxStretch<.30f && MaxStep<.07f);
}

static FVec Exercise(int Hz, int Side, float Scale, bool Mounted)
{
	FRein R;
	float Peak = 0.f;
	for (int Frame=0; Frame<Hz*4; ++Frame)
	{
		const float T = float(Frame+1)/Hz;
		const float Pull = T > 1.f && T <= 3.f ? 1.f : 0.f;
		R.Advance(1.f/Hz,Side,Scale,Mounted,Pull,{7.f*std::sin(T*4),-9.81f+6.f*std::sin(T*6),-2.5f});
		assert((R.Pos.back()-FRein::Ring(Side,Scale)).Length() < .00001f);
		assert(R.Pressure >= 0 && R.Pressure <= 1.f);
		for (int I=0; I<FRein::Links; ++I)
		{
			const float Ratio = (R.Pos[I+1]-R.Pos[I]).Length()/R.Length[I];
			assert(std::isfinite(Ratio) && Side*R.Pos[I].X > 0);
			Peak = std::max(Peak,std::abs(1.f-Ratio));
		}
		if (Frame==Hz*2) assert(R.Pressure>.99f);
	}
	std::printf("%d fps, %d, %.2f, mounted=%d, peak segment error %.4f\n",Hz,Side,Scale,int(Mounted),Peak);
	assert(Peak<.06f);
	const FVec Result = R.Pos[13];
	assert((Result-R.Rest[13]).Length()>.015f);
	R.Advance(.2f,Side,Scale,!Mounted,.1f,{0,-9.8f,0});
	assert(R.OnBoard != Mounted && R.Pressure < .2f);
	return Result;
}

// The harness goes with the neck when it bends, as in a bite or on the ground. The rein must follow it without a jerk or a tear.
static void Bending(int Hz, int Side, float Scale, bool Mounted)
{
	FRein R;
	float Stretch = 0.f, Jump = 0.f;
	for (int N=0; N<Hz*6; ++N)
	{
		const float T = float(N)/Hz;
		const FRein::FChain Before = R.Pos;
		R.Slip = {.5f*std::sin(T*2.3f),-.9f+.9f*std::cos(T*2.f),-.6f+.6f*std::cos(T*3.f)};
		R.Advance(1.f/Hz,Side,Scale,Mounted,.3f,{3.f*std::sin(T*4.f),-9.81f,-2.f});
		assert((R.Pos.back()-FRein::Ring(Side,Scale)-R.Slip).Length() < .00001f);
		for (int I=0; I<FRein::Links; ++I)
		{
			Stretch = std::max(Stretch,std::abs((R.Pos[I+1]-R.Pos[I]).Length()/(R.Length[I]*R.Give)-1.f));
			if (N>Hz/2) Jump = std::max(Jump,(R.Pos[I]-Before[I]).Length()*Hz);
		}
	}
	std::printf("bending %d Hz side %d %.2f mounted %d, stretch %.3f, at most %.1f m/s\n",Hz,Side,Scale,int(Mounted),Stretch,Jump);
	assert(Stretch<.2f && Jump<6.f);
}

int main()
{
	Raster();
	Needle();
	for (float Scale : {1.f, 1.39f/1.18f}) for (int Side : {-1,1}) for (bool Mounted : {true,false})
	{
		for (int Hz : {30,120,144}) MovingCrest(Hz,Side,Scale,Mounted);
		for (int Hz : {30,60,144}) Bending(Hz,Side,Scale,Mounted);
		const auto A=Exercise(120,Side,Scale,Mounted);
		for (int Hz : {24,30,60,90,144})
			assert((A-Exercise(Hz,Side,Scale,Mounted)).Length()<.012f);
	}
}
