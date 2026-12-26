// Compile with StrandGround.cpp, StrandHeroes.cpp, StrandSim.cpp and StrandTown.cpp, C++17 -O2.
// Arguments: path to StrandData/ and, optionally, a file for the poses so that they can be drawn.
#include "StrandTumble.h"
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

using namespace Strand;
using F=FContact;
#define CHECK(C) do { if (!(C)) { std::printf("FAILED %d: %s\n",__LINE__,#C); std::exit(1); } } while (0)

struct FClip { char Name[16]; unsigned A,B; float Duration; };
struct FBank
{
	unsigned Bones=0;
	std::vector<FClip> Clips;
	std::vector<float> Values;
	explicit FBank(const std::string& File)
	{
		std::ifstream S(File,std::ios::binary);
		unsigned H[4];
		S.read(reinterpret_cast<char*>(H),16);
		CHECK(S && H[1]<=92);
		Bones=H[1]; Clips.resize(H[2]); Values.resize(H[3]*Bones*12);
		S.read(reinterpret_cast<char*>(Clips.data()),Clips.size()*sizeof(FClip));
		S.read(reinterpret_cast<char*>(Values.data()),Values.size()*4);
		CHECK(S);
	}
	void Pose(const char* Clip,float T,float* Out) const
	{
		for (const auto& C:Clips) if (!std::strncmp(Clip,C.Name,16))
		{
			const float R=C.A+(C.B-C.A)*std::clamp(T,0.f,1.f);
			const unsigned Row=unsigned(R), Next=std::min(Row+1,C.B);
			for (unsigned I=0; I<Bones*12; ++I)
				Out[I]=Values[Row*Bones*12+I]*(1.f-R+Row)+Values[Next*Bones*12+I]*(R-Row);
			return;
		}
		std::printf("no clip %s\n",Clip); std::exit(1);
	}
};

struct FFall { const char *Aim; FVec Push; float High; FVec Carried; bool Dead; };
struct FReport { float Settled=-1, Lowest=9, Stretch=0, Fastest=0, Heads=0, Far=0; FVec Hips{}; float Final[19*12]{}; };

// He stands, winds up and is struck; then the fall runs for four seconds.
static FReport Drop(const FBank& Bank,int Role,int Side,const FFall& Fall,FVec At,float Yaw,float Hz,std::FILE* Film=nullptr)
{
	float M[19*12]{};
	FTumble Body;
	FReport R;
	const float Dt=1.f/Hz;
	FCombatant A{1,Role,Side,At,Yaw,1.f,M};
	for (float T=0; T<.3f; T+=Dt)
	{
		Bank.Pose("Attack1",T,M);
		Body.Watch(A,Dt);
	}
	Body.Start(Fall.Carried,Fall.Push,Fall.High);
	FVec Before=Body.World(FTumble::Skull,{0,1.66f,.015f});
	const int Frames=int(4.f*Hz);
	for (int N=0; N<Frames; ++N)
	{
		const float T=(N+1)*Dt;
		Bank.Pose(Fall.Aim,Fall.Dead ? T*1.1f : T*1.45f,M);
		Body.Step(A,Dt,Fall.Dead);
		for (int I=0; I<19*12; ++I) CHECK(std::isfinite(M[I]) && std::abs(M[I])<20.f);
		if (Film && N%std::max(1,int(Hz/20.f))==0) std::fwrite(M,4,Bank.Bones*12,Film);
		// joints stay together, seen in the matrices that are drawn
		auto Gap=[&](int P,int C,FVec V) { return (F::Joint(M,P,V)-F::Joint(M,C,V)).Length(); };
		const float Open=std::max({Gap(8,9,{.115f,.52f,.015f}),Gap(9,10,{.12f,.095f,-.02f}),Gap(5,6,{.35929313f,1.2184327f,-.02f}),
			Gap(6,7,{.49083725f,1.0131373f,.015f}),Gap(14,15,{-.115f,.52f,.015f}),Gap(0,14,{-.1f,.95f,0})});
		if (T>.6f) R.Stretch=std::max(R.Stretch,Open);
		const FVec Head=Body.World(FTumble::Skull,{0,1.66f,.015f});
		R.Fastest=std::max(R.Fastest,(Head-Before).Length()*Hz);
		Before=Head;
		if (Body.Asleep && R.Settled<0) R.Settled=T;
		if (T>.7f) for (int I=0; I<FTumble::Touches; ++I)
		{
			const auto& P=FTumble::Touch(I);
			const FVec V=Body.World(P.Part,P.At);
			R.Lowest=std::min(R.Lowest,V.Y-P.Radius-HeightAt(V.X,V.Z));
		}
	}
	R.Hips=Body.World(FTumble::Pelvis,{0,1.f,0});
	R.Heads=Before.Y-HeightAt(Before.X,Before.Z);
	R.Far=std::hypot(R.Hips.X-At.X,R.Hips.Z-At.Z);
	std::copy_n(M,Bank.Bones*12,R.Final);
	return R;
}

int main(int Count,char** Args)
{
	const std::string Folder=Count>1 ? Args[1] : "Content/StrandData/";
	std::FILE* Film=Count>2 ? std::fopen(Args[2],"wb") : nullptr;
	const FBank Sword(Folder+"wardens_swordsman_combat.sanim"), Pike(Folder+"levy_spearman_combat.sanim"), Archer(Folder+"levy_archer_combat.sanim");

	const FFall Falls[]={
		{"DeathB",{0,0,-95},1.35f,{0,0,-1.f},true},      // cut down from the front
		{"DeathF",{0,0,80},1.3f,{0,0,1.2f},true},        // struck in the back
		{"DeathL",{95,0,0},1.4f,{.8f,0,0},true},
		{"DeathR",{-95,0,0},1.4f,{-.8f,0,0},true},
		{"DeathF",{0,0,-70},.45f,{0,0,0},true},          // his legs are cut from under him
		{"DeathB",{0,150,-420},1.1f,{0,0,-5.f},true},    // a dragon's tail or a charge
		{"DownB",{0,0,-120},1.3f,{0,0,-1.8f},false},
		{"DownF",{0,0,110},1.2f,{0,0,1.6f},false}};
	FVec Slope{};
	float Steep=0.f;
	for (float X=-300; X<300; X+=7) for (float Z=220; Z<1100; Z+=9)
	{
		const float G=std::hypot(HeightAt(X+.5f,Z)-HeightAt(X-.5f,Z),HeightAt(X,Z+.5f)-HeightAt(X,Z-.5f));
		// a hillside, and not the broken edge of a bank
		float Bend=0.f;
		for (float A=0.f; A<3.f; A+=.7f) Bend=std::max(Bend,std::abs(HeightAt(X+1.6f*std::cos(A),Z+1.6f*std::sin(A))+HeightAt(X-1.6f*std::cos(A),Z-1.6f*std::sin(A))-2.f*HeightAt(X,Z)));
		if (Bend<.12f && G<.45f && G>Steep) { Steep=G; Slope={X,HeightAt(X,Z),Z}; }
	}
	const FVec Flat{60.f,HeightAt(60.f,400.f),400.f};
	int N=0;
	for (const FFall& Fall : Falls) for (int Place=0; Place<2; ++Place)
	{
		const FVec At=Place ? Slope : Flat;
		const FBank& Bank=N%3==1 ? Pike : N%3==2 ? Archer : Sword;
		const int Role=N%3==1 ? Spear : N%3==2 ? Bow : Blade;
		const float Yaw=Place*1.1f;
		FFall Here=Fall;
		// pushes above are written for a man who faces +Z
		auto Turned=[&](FVec V) { return FVec{V.X*std::cos(Yaw)+V.Z*std::sin(Yaw),V.Y,-V.X*std::sin(Yaw)+V.Z*std::cos(Yaw)}; };
		Here.Push=Turned(Fall.Push); Here.Carried=Turned(Fall.Carried);
		const FReport R=Drop(Bank,Role,Role==Blade ? 0 : 1,Here,At,Yaw,60.f);
		const FVec Way=FVec{Here.Push.X,0,Here.Push.Z}.Unit(), Went{R.Hips.X-At.X,0,R.Hips.Z-At.Z};
		std::printf("%-7s push %4.0f at %.2f m, %s: settled %.2f s, moved %.2f m (%.2f along the blow), head %.2f m up, open %.3f, below ground %.3f, head speed %.1f\n",
			Fall.Aim,Fall.Push.Length(),Fall.High,Place ? "slope" : "flat ",R.Settled,R.Far,Went.Dot(Way),R.Heads,R.Stretch,std::min(0.f,R.Lowest),R.Fastest);
		CHECK(R.Stretch<.035f);
		CHECK(R.Lowest>-.06f);
		CHECK(R.Heads<.55f);
		CHECK(R.Fastest<13.f);
		if (Fall.Dead) CHECK(R.Settled>0.f && R.Settled<4.f);
		if (Film && !Place) Drop(Sword,Blade,0,Fall,Flat,0.f,60.f,Film);
		++N;
	}

	// The same fall at other frame rates ends in much the same place.
	const FReport At60=Drop(Sword,Blade,0,Falls[0],Flat,0.f,60.f);
	for (float Hz : {30.f,120.f,144.f})
	{
		const FReport R=Drop(Sword,Blade,0,Falls[0],Flat,0.f,Hz);
		std::printf("%3.0f Hz: hips %.3f m from where they lie at 60 Hz\n",Hz,(R.Hips-At60.Hips).Length());
		CHECK((R.Hips-At60.Hips).Length()<.3f);
	}
	// Two men struck a little differently do not lie the same way.
	FFall Other=Falls[0];
	Other.Push={25,0,-90}; Other.High=1.15f;
	const FReport B=Drop(Sword,Blade,0,Other,Flat,0.f,60.f);
	float Apart=0.f;
	for (int J : {4,7,10,13,16}) Apart=std::max(Apart,(F::Joint(B.Final,J,{0,1,0})-F::Joint(At60.Final,J,{0,1,0})).Length());
	std::printf("limbs lie up to %.2f m apart after two slightly different blows\n",Apart);
	CHECK(Apart>.06f);

	// Thirty-six at once, the most that can be drawn up close.
	std::vector<FTumble> Heap(36);
	std::vector<std::vector<float>> Poses(36,std::vector<float>(19*12));
	std::vector<FTumble::FLump> Lumps(36*FTumble::LumpsEach);
	for (int I=0; I<36; ++I)
	{
		FCombatant A{I,Blade,0,{Flat.X+(I%6)*.8f,0,Flat.Z+(I/6)*.8f},I*.7f,1.f,Poses[I].data()};
		A.Pos.Y=HeightAt(A.Pos.X,A.Pos.Z);
		for (int K=0; K<3; ++K) { Sword.Pose("Ready",K*.02f,A.Mat); Heap[I].Watch(A,1.f/60.f); }
		Heap[I].Start({},{60,0,20},1.3f);
	}
	const auto T0=std::chrono::steady_clock::now();
	for (int Frame=0; Frame<60; ++Frame) for (int I=0; I<36; ++I)
	{
		FCombatant A{I,Blade,0,{Flat.X+(I%6)*.8f,0,Flat.Z+(I/6)*.8f},I*.7f,1.f,Poses[I].data()};
		A.Pos.Y=HeightAt(A.Pos.X,A.Pos.Z);
		Sword.Pose("DeathL",Frame/55.f,A.Mat);
		int Near=0;
		for (int K=0; K<36 && Near<24; ++K) if (K!=I && (Heap[K].Body[0].P-Heap[I].Body[0].P).Length()<1.3f) Near+=Heap[K].Lumps(Lumps.data()+Near);
		Heap[I].Step(A,1.f/60.f,true,Lumps.data(),Near);
	}
	const double Ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-T0).count()/60.;
	float Highest=0.f;
	for (const auto& H : Heap) for (int I=0; I<FTumble::Parts; ++I) { const FVec P=H.Body[I].P; CHECK(std::isfinite(P.X)); Highest=std::max(Highest,P.Y-HeightAt(P.X,P.Z)); }
	std::printf("36 falling together: %.2f ms a frame on one core, highest limb %.2f m\n",Ms,Highest);
	CHECK(Highest<1.4f);
	if (Film) std::fclose(Film);
	{
		// Seen on his feet, then out of sight, then met again lying dead: he must not get up to fall once more.
		float M[19*12];
		Archer.Pose("Idle",0.f,M);
		FCombatant Man{1,Bow,1,Flat,0.f,1.f,M};
		FTumble Body;
		for (int I=0; I<30; ++I) Body.Watch(Man,1/60.f);
		Body.Unseen();
		Body.Start({},{0,0,-80},1.3f);
		CHECK(!Body.Active);
		// But one who fell while somebody watched stays where he came to rest.
		for (int I=0; I<30; ++I) Body.Watch(Man,1/60.f);
		Body.Start({},{0,0,-80},1.3f);
		for (int I=0; I<400; ++I) { Archer.Pose("DeathB",1.f,M); Body.Step(Man,1/60.f,true); }
		const FVec Lay=Body.Body[FTumble::Chest].P;
		Body.Unseen();
		for (int I=0; I<30; ++I) { Archer.Pose("DeathB",1.f,M); Body.Step(Man,1/60.f,true); }
		CHECK(Body.Active && (Body.Body[FTumble::Chest].P-Lay).Length()<.001f && Lay.Y-HeightAt(Lay.X,Lay.Z)<.4f);
	}
	std::printf("Bodies fall, land and lie still.\n");
}
