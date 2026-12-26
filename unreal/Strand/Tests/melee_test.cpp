// Compile with StrandGround.cpp, StrandHeroes.cpp, StrandSim.cpp and StrandTown.cpp, C++17 -O2.
#include "../Source/Strand/Core/StrandMelee.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <memory>

using namespace Strand;

static void Playtest(int Hero, unsigned Seed)
{
	Town::SelectSiege(false);
	const auto Start=std::chrono::steady_clock::now();
	FBattle B(Seed);
	FDragon A(0), C(1);
	std::unique_ptr<FFighter> F;
	if (Heroes[Hero].Kind!=EHeroKind::Rider) F=std::make_unique<FFighter>(B,Heroes[Hero]);
	EnterMelee(B,F.get(),A,C,Hero);
	const double Seconds=std::chrono::duration<double>(std::chrono::steady_clock::now()-Start).count();
	assert(B.Count==21000 && B.Companies.size()==140 && B.Winner<0);
	assert(B.PlayerKills==0 && B.Events.empty() && B.Time>90.f);
	assert(B.Out[B.Player]==!F);
	int Engaged=0, Arrows=0, NearMiddle[2]={}, Swinging=0;
	for (int I=0; I<B.Count; ++I)
	{
		Engaged += B.Target[I]>=0;
		Swinging += B.Act[I]==EAct::Swing;
	}
	for (auto On:B.Arrows.On) Arrows+=On!=0;
	// The lines meet across the north field.
	for (int I=0; I<B.Count; ++I) if (!B.Out[I] && B.Dead[I]==0.f && std::abs(B.X[I]-B.Points[1].X)<34.f && std::abs(B.Z[I]-B.Points[1].Z)<60.f) ++NearMiddle[B.Side[I]];
	std::printf("seed=%u hero=%d %.2fs alive=%d+%d engaged=%d swinging=%d arrows=%d middle=%d+%d ",
		Seed,Hero,Seconds,B.Alive[0],B.Alive[1],Engaged,Swinging,Arrows,NearMiddle[0],NearMiddle[1]);
	std::fflush(stdout);
	assert(Swinging>100 && Arrows>0 && NearMiddle[0]>30 && NearMiddle[1]>30);
	const int Side=Heroes[Hero].Side;
	if (F)
	{
		auto P=F->Pos;
		float Space=99, Enemy=99;
		B.Near(P.X,P.Z,16,[&](int I,float D){
			if (I==B.Player) return;
			Space=std::min(Space,std::sqrt(D));
			if (B.Side[I]!=Side) Enemy=std::min(Enemy,std::sqrt(D));
		});
		std::printf("foot %.1f %.1f yaw %.2f pitch %.2f clear=%.2f enemy=%.2f\n",
			P.X,P.Z,F->Yaw,F->LookPitch,Space,Enemy);
		std::fflush(stdout);
		float QX=P.X, QZ=P.Z;
		assert(std::abs(P.X-B.Points[1].X)<150.f && P.Z>370.f && P.Z<560.f && !Ground::Clear(QX,QZ,.4f));
		assert(Space>.9f && Enemy<10.f);
		assert(B.X[B.Player]==P.X && B.Z[B.Player]==P.Z && P.Y==HeightAt(P.X,P.Z));
		assert(F->Health==Heroes[Hero].Health && F->Falls==0 && F->Stamina==1.f);
	}
	else
	{
		const auto& D=Side?C:A;
		std::printf("flight %.1f %.1f %.1f yaw %.2f pitch %.2f HP %.1f\n",D.Pos.X,D.Pos.Y,D.Pos.Z,D.Yaw,D.Pitch,D.Health);
		std::fflush(stdout);
		assert(D.Pos.Y>HeightAt(D.Pos.X,D.Pos.Z)+10.f && D.Pos.Y<75.f && D.Down==0.f);
		assert(std::hypot(D.Pos.X-B.Points[1].X,D.Pos.Z-B.Points[1].Z-20)<130.f && D.Pitch<0);
		assert(D.Vel.Dot(FVec{B.Points[1].X,0,B.Points[1].Z}-D.Pos)>0.f && D.FireKills==0 && D.Fuel==1.f);
	}
	// Resume live simulation from the handoff, including AI and player input.
	FHeroInput In;
	In.bAttack=true;
	for (int I=0; I<30; ++I)
	{
		B.Step(1.f/60.f);
		if (F) F->Update(1.f/60.f,In,Side?A:C);
		for (FDragon* D : {&A,&C})
			if (!F && D->Side==Side) D->Fly(B,1.f/60.f,D->Yaw,D->Pitch,.5f,true,true);
			else D->Pilot(B,1.f/60.f,D->Side?A:C,!F);
		B.Events.clear();
	}
	assert(B.Time>95.4f && B.Winner<0);
}

int main(int argc, char** argv)
{
	if (argc>1) Playtest(std::atoi(argv[1]),argc>2 ? unsigned(std::atoi(argv[2])) : 7u);
	else for (int I=0;I<8;++I) Playtest(I,917u+31u*I);
}

