// Compile with C++17, assertions enabled. Optional arguments: path to StrandData/ and --bench.
#include "../Source/Strand/Core/StrandContact.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>
using namespace Strand;
using F=FContact;
using FPart=FContact::FPart;
using FPose=std::array<float,64*12>;

static FPose Identity()
{
	FPose P{};
	for (int I=0; I<64; ++I) P[I*12]=P[I*12+5]=P[I*12+10]=1.f;
	return P;
}

static void Basic()
{
	auto A=Identity(), B=A;
	FCombatant Pair[]={{1,Blade,0,{},0.f,1.f,A.data()},{2,Blade,1,{},0.f,1.f,B.data(),true}};
	FPart Left{}, Right{};
	Left.Actor=Pair; Right.Actor=Pair+1;
	Left.Start={-.5f,0,0}; Left.End={.5f,0,0}; Left.Radius=.03f;
	Right.Start={0,-.5f,.025f}; Right.End={0,.5f,.025f}; Right.Radius=.03f;
	Left.Update(); Right.Update();
	F::Rods(Left,Right);
	assert(Right.A.Z-Left.A.Z>.06f);
	// A fast crossing must still deflect even when the current
	// sample has already cleared the steel on the opposite side.
	F::FHistory PrevL{},PrevR{};
	PrevL.Base=Left.Start; PrevL.Tip=Left.End;
	PrevR.Base=Right.Start; PrevR.Tip=Right.End;
	Left.D=Right.D={};
	Right.D.Shift={0,0,-.1f};
	Left.Update(); Right.Update();
	F::Rods(Left,Right,&PrevL,&PrevR);
	assert(Right.A.Z>Left.A.Z);
	Right.Board=true; Right.Start=Right.End={};
	Right.Across={1,0,0}; Right.Face={0,0,1}; Right.Height=Right.Width=.37f; Right.Radius=.06f;
	Right.D={}; Left.D={};
	Right.Update(); Left.Update();
	// Both endpoints lie outside the shield. The span should catch on it.
	for (int I=0; I<5; ++I) F::RodBoard(Left,Right);
	assert(std::abs(Right.A.Z-(Left.A.Z+Left.B.Z)*.5f)>.08f);
	Left=Right; Left.Actor=Pair;
	Right.Start=Right.End={0,0,.061f};
	Right.D=Left.D={};
	Right.Update(); Left.Update();
	F::Boards(Left,Right);
	assert(Right.A.Z-Left.A.Z>.12f);

	// The shaft passes behind a helmet with both ends clear.
	F::FBody Soldier{};
	Soldier.Init(Pair[0],nullptr,0.f);
	FPart Shaft{};
	Shaft.Actor=Pair+1;
	Shaft.Pivot=Shaft.Start={-.8f,1.665f,-.03f};
	Shaft.End={1.1f,1.665f,-.03f};
	Shaft.Radius=.031f;
	Shaft.Update();
	for (int I=0; I<6; ++I) F::Avoid(Shaft,Soldier);
	const FVec D=(Shaft.B-Shaft.A).Unit(), Q=Soldier.Skull-Shaft.A;
	assert((Q-D*D.Dot(Q)).Length()>.17f);

	// A fighter can cross another's guard even when their blades are clear.
	FPart Shield{};
	Shield.Actor=Pair+1;
	Shield.Board=true;
	Shield.Width=Shield.Height=.37f;
	Shield.Radius=.069f;
	Shield.Across={1,0,0};
	Shield.Face={0,0,1};
	Shield.Pivot=Shield.Start=Shield.End=Soldier.Chest+FVec{0,0,.24f};
	Shield.Update();
	for (int I=0; I<6; ++I) F::ClearGuard(Shield,Soldier);
	assert((Shield.A-Soldier.Chest).Length()>.288f);

	// A blade goes from in front to completely behind in one frame.
	// Both poses independently clear the board. Their sweep does not.
	FPart Steel{};
	Steel.Actor=Pair;
	Steel.Radius=.03f;
	Steel.Start=Shield.A+FVec{-.12f,0,-.105f};
	Steel.End=Shield.A+FVec{.12f,0,-.105f};
	Steel.Pivot=Shield.A+FVec{-.73f,0,-.105f};
	Steel.Update();
	F::FHistory OldSteel{},OldShield{};
	OldSteel.Base=Steel.Start+FVec{0,0,.24f};
	OldSteel.Tip=Steel.End+FVec{0,0,.24f};
	OldShield.GuardAt=Shield.A;
	OldShield.GuardX=Shield.X;
	OldShield.GuardY=Shield.Y;
	OldShield.GuardNormal=Shield.N;
	for (int Step=0; Step<2; ++Step) F::RodBoard(Steel,Shield,&OldSteel,&OldShield);
	for (int Step=0; Step<8; ++Step) F::RodBoard(Steel,Shield);
	assert((Steel.A-Shield.A).Dot(Shield.N)>.095f);
	assert((Steel.B-Shield.A).Dot(Shield.N)>.095f);

	// A half-blended guard displaces the hand and glove from their
	// forearm. They must rejoin the cuff even as the shield rotates.
	const FVec Wrist{.49083725f,1.0131373f,.015f};
	B[7*12+3]=B[32*12+3]=.06f;
	F::FBody Player{};
	Player.Init(Pair[1],nullptr,0.f);
	Player.Guard.D.Turn={.1f,.3f,.08f};
	Player.Commit();
	for (int J:{7,32})
		assert((F::Joint(B.data(),6,Wrist)-F::Joint(B.data(),J,Wrist)).Length()<.00001f);
}

struct FClip { char Name[16]; unsigned A,B; float Duration; };
struct FBank
{
	unsigned Bones;
	std::vector<FClip> Clips;
	std::vector<float> Values;
	explicit FBank(const std::string& File)
	{
		std::ifstream S(File,std::ios::binary);
		unsigned H[4];
		S.read(reinterpret_cast<char*>(H),16);
		assert(S && H[1]<=92);
		Bones=H[1]; Clips.resize(H[2]); Values.resize(H[3]*Bones*12);
		S.read(reinterpret_cast<char*>(Clips.data()),Clips.size()*sizeof(FClip));
		S.read(reinterpret_cast<char*>(Values.data()),Values.size()*4);
		assert(S);
	}
	FPose Pose(std::string Clip,float T) const
	{
		auto P=Identity();
		for (const auto& C:Clips) if (Clip==C.Name)
		{
			int Row=int(.5f+C.A+(C.B-C.A)*T);
			std::copy_n(Values.data()+Row*Bones*12,std::min(64u,Bones)*12,P.data());
			return P;
		}
		assert(false); return P;
	}
};

// Independent shield test. Sample the entire cutting edge against the
// concave back and curved face of the board, not the solver's thick disk.
static bool Cuts(const FPart& Rod,const FPart& Board)
{
	for (int I=0; I<=160; ++I)
	{
		const auto P=Rod.A+(Rod.B-Rod.A)*(float(I)/160)-Board.A;
		const float X=P.Dot(Board.X), Y=P.Dot(Board.Y);
		if (X*X/(Board.Width*Board.Width)+Y*Y/(Board.Height*Board.Height)>1.f) continue;
		const float H=Y+(Board.Actor->Side ? 0.f : -.105f);
		const float Face=.075f*(1-X*X/.1369f-.4f*H*H/.2025f)-.035f;
		const float D=P.Dot(Board.N)-Face;
		if (D<.014f && D>-.035f) return true;
	}
	return false;
}

static void Exchange(std::string Folder,int Role)
{
	const FBank Attacker(Folder+"wardens_"+(Role==Blade ? "swordsman" : "spearman")+"_combat.sanim");
	const FBank Defender(Folder+"levy_swordsman_combat.sanim");
	int Before=0,After=0,Frames=0;
	for (const char* Swing:{"Attack1","Attack2","Attack3","Attack5","Attack6","Attack7","Attack9","Attack10",
		"Bind1","Bind2","Bind3","Bind5","Bind6","Bind7","Bind9","Bind10"})
	for (const char* Answer:{"Parry1","Parry2","Parry3","Parry4"})
	{
	// Nobody meets a chop from overhead by covering his legs, or with his blade. ParryFor in StrandSim.cpp picks the answer.
	if (std::string(Swing+(Swing[0]=='A' ? 6 : 4))=="9" && std::string(Answer)!="Parry2") continue;
	for (float Range:{1.38f,1.55f,1.73f})
	for (float Offset:{-.2f,0.f,.2f})
	{
		F Solver;
		for (int I=0; I<=45; ++I)
		{
			const float T=I/45.f;
			auto A=Attacker.Pose(Swing,T), B=Defender.Pose(Answer,T);
			FCombatant Pair[]={{1,Role,0,{},0,1,A.data()},
				{2,Blade,1,{Offset,0,Range+float(Role)},3.14159265f,1,B.data()}};
			auto Touch=[&](){
				F::FBody X{},Y{};
				X.Init(Pair[0],nullptr,0.f); Y.Init(Pair[1],nullptr,0.f);
				return Cuts(X.Rod,Y.Guard);
			};
			Before+=Touch();
			Solver.Solve(Pair,2,1.f/60.f);
			if (Touch())
			{
				++After;
				std::printf("clip=%s against=%s range=%.2f offset=%.2f frame=%d\n",Swing,Answer,Range,Offset,I);
			}
			for (auto& M:{A,B}) for (float V:M) assert(std::isfinite(V));
			++Frames;
		}
	}
	}
	std::printf("role=%d frames=%d cuts before=%d after=%d\n",Role,Frames,Before,After);
	std::fflush(stdout);
	assert(Before>0 && After==0);
}

static void PlayerContact(std::string Folder,int Role)
{
	const FBank Hero(Folder+"levy_"+(Role==Blade?"swordsman":"spearman")+"_close.sanim");
	const FBank Enemy(Folder+"wardens_swordsman_combat.sanim");
	int Count=0,Before=0,After=0;
	for (float Pitch:{-.24f,0.f,.24f})
	for (float Range:{1.40f,1.60f,1.80f})
	for (float Offset:{-.25f,0.f,.25f})
	{
		F Solver;
		for (int I=0; I<=45; ++I)
		{
			const float T=I/45.f;
			auto A=Hero.Pose("Attack",T), B=Enemy.Pose("Parry1",T);
			FCombatant Pair[]={{0,Role,1,{},0,1.05f,A.data(),true,Pitch},
				{1,Blade,0,{Offset,0,Range+float(Role)},3.14159265f,1,B.data()}};
			const F::FBasis Eye(Pair[0]);
			Pair[0].Pos=FVec{0,1.65f,0}-Eye.Dir({0,1.61f+float(Role==Blade)*.07f,-.22f});
			auto Touch=[&](){
				F::FBody X{},Y{};
				X.Init(Pair[0],nullptr,0.f); Y.Init(Pair[1],nullptr,0.f);
				return Cuts(X.Rod,Y.Guard);
			};
			auto Grip=[&](int Finger,int Hand){
				return (F::Joint(A.data(),Finger,{.54f,.97f,.025f})-
					F::Joint(A.data(),Hand,{.49f,1.013f,.015f})).Length();
			};
			const float L=Grip(33,7), R=Grip(48,13);
			Before+=Touch();
			Solver.Solve(Pair,2,1.f/60.f);
			After+=Touch();
			assert(std::abs(Grip(33,7)-L)<.00001f && std::abs(Grip(48,13)-R)<.00001f);
			++Count;
		}
	}
	std::printf("first person role=%d frames=%d cuts before=%d after=%d\n",Role,Count,Before,After);
	std::fflush(stdout);
	assert(Before>0 && After==0);
}

// Track the actual armature after the contact transforms are committed.
// Probe each upper arm at multiple stations including the pauldron.
static bool ArmHit(const FPart& Rod,const FCombatant& Target)
{
	const F::FBasis Space(Target);
	const FVec Shaft=Rod.B-Rod.A;
	const float Inv=1.f/F::Square(Shaft);
	for (int Joint : {5,11})
	{
		const float Sign=Joint==5 ? 1.f : -1.f;
		const FVec Root=Space.World(F::Joint(Target.Mat,Joint,{.195f*Sign,1.445f,-.005f}));
		const FVec End=Space.World(F::Joint(Target.Mat,Joint,{.359293f*Sign,1.218433f,-.02f}));
		for (int Station=0; Station<=6; ++Station)
		{
			const FVec Q=Root+(End-Root)*(Station/6.f)-Rod.A;
			const FVec Delta=Q-Shaft*std::clamp(Q.Dot(Shaft)*Inv,0.f,1.f);
			const float R=(Station<4 ? .105f : .079f)*Target.Scale;
			if (F::Square(Delta)<R*R) return true;
		}
	}
	return false;
}

static void Files(const std::string& Folder)
{
	const FBank Red(Folder+"wardens_spearman_combat.sanim");
	const FBank Green(Folder+"levy_spearman_combat.sanim");
	F Solver, Reordered;
	FCombatant Line[12];
	FPose Mat[12];
	int Arms[2]={}, Guards[2]={};
	const char* Clips[]={"Attack1","Attack2","Attack3","Parry1"};
	for (int Frame=0; Frame<90; ++Frame)
	{
		for (int K=0; K<12; ++K)
		{
			const int Row=K/3, Side=Row>=2;
			Mat[K]=(Side ? Green : Red).Pose(Clips[K%4],((K*17+Frame)%45)/44.f);
			Line[K]={K,Spear,Side,{.85f*(K%3)+Side*.13f,0,.92f*Row+Side*.96f},
				Side ? 3.14159265f : 0.f,1.f,Mat[K].data()};
		}
		for (int Pass=0; Pass<=1; ++Pass)
		{
			if (Pass)
			{
				// Swapping camera priority must never pop an existing bind.
				FPose Copy[12];
				FCombatant Scrambled[12];
				for (int I=0; I<12; ++I)
				{
					Copy[I]=Mat[I];
					auto& Actor=Scrambled[(I+Frame)%12];
					Actor=Line[I];
					Actor.Mat=Copy[I].data();
				}
				Reordered.Solve(Scrambled,12,1.f/60.f);
				Solver.Solve(Line,12,1.f/60.f);
				for (int I=0; I<12; ++I) assert(Mat[I]==Copy[I]);
				for (const auto& Pose : Mat) for (int J : {5,11})
				{
					const float S=J==5 ? 1.f : -1.f;
					const FVec A{.195f*S,1.445f,-.005f},B{.35929313f*S,1.2184327f,-.02f},C{.49083725f*S,1.0131373f,.015f};
					auto At=[&](int K,FVec V){ return F::Joint(Pose.data(),K,V); };
					assert((At(J,B)-At(J+1,B)).Length()<.00002f);
					assert((At(J+1,C)-At(J+2,C)).Length()<.00002f);
					assert(std::abs((At(J,A)-At(J,B)).Length()-(A-B).Length())<.00002f);
					assert(std::abs((At(J+1,B)-At(J+1,C)).Length()-(B-C).Length())<.00002f);
				}
			}
			F::FBody Body[12]{};
			for (int I=0; I<12; ++I) Body[I].Init(Line[I],nullptr,0.f);
			for (int I=0; I<12; ++I)
			for (int J=0; J<12; ++J) if (I!=J)
			{
				Arms[Pass]+=ArmHit(Body[I].Rod,Line[J]);
				Guards[Pass]+=Cuts(Body[I].Rod,Body[J].Guard);
			}
		}
	}
	std::printf("dense 11880 pairs, upper arms %d -> %d, guards %d -> %d\n",Arms[0],Arms[1],Guards[0],Guards[1]);
	std::fflush(stdout);
	assert(Arms[0]>0 && Arms[1]==0);
	assert(Guards[0]>0 && Guards[1]==0);
}

static void GripTest(const std::string& Folder,int Role,int Side)
{
	const FBank Bank(Folder+(Side ? "levy_" : "wardens_")+(Role==Blade ? "swordsman" : "spearman")+"_combat.sanim");
	assert(Bank.Bones<=64);
	const FVec E{-.35929313f,1.2184327f,-.02f}, W{-.49083725f,1.0131373f,.015f};
	const FVec Radial=F::Cross(W-E,{0,0,1}).Unit();
	int Samples=0,Before=0,After=0;
	for (const auto& Clip:Bank.Clips)
	for (unsigned Row=Clip.A; Row<=Clip.B; ++Row)
	{
		auto Pose=Identity();
		std::copy_n(Bank.Values.data()+Row*Bank.Bones*12,Bank.Bones*12,Pose.data());
		FCombatant A{2,Role,Side,{-1,2,3},1.31f,1.05f,Pose.data()};
		auto At=[&](int J,FVec V){ return F::Joint(Pose.data(),J,V); };
		auto Bent=[&](){
			const FVec Palm=At(13,W+(W-E))-At(13,W);
			return Palm.Unit().Dot((At(13,W)-At(12,E)).Unit())<.08715574f; // 85 degrees
		};
		F::FBody Body{},Solved{};
		Body.Init(A,nullptr,0);
		Before+=Bent();
		Body.Commit();
		After+=Bent();
		Solved.Init(A,nullptr,0);
		assert((Body.Rod.A-Solved.Rod.A).Length()<.00002f);
		assert((Body.Rod.B-Solved.Rod.B).Length()<.00002f);
		assert((At(12,W)-At(13,W)).Length()<.00002f);
		assert((At(11,E)-At(12,E)).Length()<.00002f);
		const FVec Palm=(At(13,W+(W-E))-At(13,W)).Unit();
		const FVec Sleeve=(At(13,W)-At(12,E)).Unit();
		const FVec Turn=F::Cross(Palm,Sleeve)*(2.f/(1.f+Palm.Dot(Sleeve)));
		assert(F::Rotate(At(13,W+Radial)-At(13,W),Turn).Dot(At(12,E+Radial)-At(12,E))>.999f);
		++Samples;
	}
	std::printf("side=%d role=%d wrist bends over 85 deg, %d frames: %d -> %d\n",Side,Role,Samples,Before,After);
	assert(After*2<Before);
}

static void Benchmark(const std::string& Folder,int Role)
{
	const FBank Bank(Folder+(Role==Blade ? "levy_swordsman_combat.sanim" : "levy_spearman_combat.sanim"));
	F Solver;
	FPose Mat[36];
	FCombatant Crowd[36];
	constexpr int Frames=240;
	double Sum=0;
	const auto Start=std::chrono::steady_clock::now();
	for (int Frame=0; Frame<Frames; ++Frame)
	{
		for (int I=0; I<36; ++I)
		{
			const int Row=I/6, Side=Row>=3;
			Mat[I]=Bank.Pose(I%3==0 ? "Parry1" : "Attack2",((Frame+I*7)%46)/45.f);
			Crowd[I]={I,Role,Side,{float(I%6)+.1f*Side,0,float(Row)*1.1f+.45f*Side},
				Side ? 3.14159265f : 0.f,1.f,Mat[I].data()};
		}
		Solver.Solve(Crowd,36,1.f/60.f);
		for (const auto& M:Mat) Sum+=M[13*12+7];
	}
	const auto Time=std::chrono::steady_clock::now()-Start;
	std::printf("role=%d 36 fighters, pose sampling + contacts %.3f ms/frame, wrist checksum %.9f\n",
		Role,std::chrono::duration<double,std::milli>(Time).count()/Frames,Sum);
}

int main(int ArgC,char** ArgV)
{
	Basic();
	if (ArgC>1) Files(ArgV[1]);
	if (ArgC>1) for (int Role:{Blade,Spear}) {Exchange(ArgV[1],Role);PlayerContact(ArgV[1],Role);}
	if (ArgC>1) for (int Role:{Blade,Spear}) for (int Side:{0,1}) GripTest(ArgV[1],Role,Side);
	if (ArgC>2 && std::string(ArgV[2])=="--bench") for (int Role:{Blade,Spear}) Benchmark(ArgV[1],Role);
}
