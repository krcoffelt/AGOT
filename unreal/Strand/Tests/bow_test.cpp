// The player's bow beyond a plain shot: arms that tire, arrows that grow stronger while every shot tells, and arrows that burn.
#include "StrandFx.h"
#include "StrandSaddle.h"
#include "StrandSiege.h"
#include <cstdio>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)

// An open field with one man of the other side in front of the bow, and nobody else near.
struct FRange
{
	static constexpr float At=100.f;      // clear of the bridge
	FBattle B{5,.02f};
	int Man=-1, Behind=-1;
	explicit FRange(int BySide)
	{
		for (int I=0; I<B.Count; ++I) if (B.Side[I]!=BySide) { if (Man<0) Man=I; else if (Behind<0) Behind=I; }
		for (int I=0; I<B.Count; ++I) B.Out[I]=1;
		Stand();
	}
	void Stand()
	{
		Put(Man,360.f); Put(Behind,363.f);
	}
	void Put(int I,float Z)
	{
		B.Out[I]=0; B.Dead[I]=0; B.Health[I]=1; B.Act[I]=EAct::Ready; B.ActT[I]=0; B.X[I]=At; B.Z[I]=Z; B.Y[I]=HeightAt(At,Z); B.VX[I]=B.VZ[I]=0; B.Yaw[I]=3.14159f; B.Arm[I]=Blade;
	}
	// from 12 m off, at this height on him. Returns the arrow.
	int Shoot(float High,float Damage,int Keen=0,bool Flame=false)
	{
		const FVec To{At,B.Y[Man]+High,B.Z[Man]}, From{At,B.Y[Man]+High,B.Z[Man]-12.f};
		const FVec V=FBattle::Lob(From,To,80.f);
		return B.Shoot(From.X,From.Y,From.Z,V.X,V.Y,V.Z,1-int(B.Side[Man]),Damage,true,Keen,Flame);
	}
	void Fly(int Which) { for (int I=0; I<120 && B.Arrows.On[size_t(Which)]; ++I) B.Step(1.f/240); }
};

int main()
{
	// ---- sway
	int Archer=-1; for (int I=0; I<7; ++I) if (Heroes[size_t(I)].Kind==EHeroKind::Bow && Archer<0) Archer=I;
	for (float Scale : {1.f,.5f,0.f})
	{
		float Fast=0;
		for (float Rate : {1/60.f,1/144.f})
		{
			FBattle B(5,.02f); FFighter F(B,Heroes[size_t(Archer)]); FDragon Foe(1-F.Hero.Side); Foe.Pos={0,900,-2000};
			FHeroInput In; In.bAttack=true; In.Sway=Scale;
			const float Yaw=F.LookYaw, Pitch=F.LookPitch; float Early=0, Late=0, Jump=0, Was=Yaw;
			for (float T=0; T<14.f; T+=Rate)
			{
				F.Update(Rate,In,Foe);
				const float Off=std::hypot(F.LookYaw-Yaw,F.LookPitch-Pitch);
				(T<F.Hero.Swing+1.9f ? Early : Late)=std::max(T<F.Hero.Swing+1.9f ? Early : Late,Off);
				Jump=std::max(Jump,std::fabs(F.LookYaw-Was)/Rate); Was=F.LookYaw;
			}
			CHECK(Early==0.f);
			if (Scale==0.f) CHECK(Late==0.f); else CHECK(Late>.009f*Scale && Late<.024f*Scale);
			CHECK(Jump<.06f);
			if (Rate<.01f && Scale>0.f) CHECK(std::fabs(Late-Fast)<.0006f);
			Fast=Late;      // the same at every frame rate
			// Letting go neither turns him nor lets the arrow go anywhere but where he looked.
			const float Held=F.LookYaw; In.bAttack=false; const int Which=B.Arrows.Next; F.Update(Rate,In,Foe);
			CHECK(F.bLoosed && std::fabs(F.LookYaw-Held)<1e-6f && B.Archery.Held==0.f);
			CHECK(std::fabs(std::atan2(B.Arrows.VX[size_t(Which)],B.Arrows.VZ[size_t(Which)])-Held)<.05f || std::fabs(Held)>3.f);
			for (int I=0; I<60; ++I) F.Update(Rate,In,Foe);
			CHECK(std::fabs(F.LookYaw-Held)<1e-6f);
			std::printf("sway %.1f at %3.0f fps: %.4f rad at most, %.3f rad/s\n",Scale,1/Rate,Late,Jump);
		}
	}

	// ---- the streak
	FArchery A;
	A.Hit(false); A.Hit(false); CHECK(A.Level()==0 && A.Might()==1.f);
	A.Hit(false); CHECK(A.Level()==1 && A.Might()==1.25f);
	A.Hit(true); CHECK(A.Points==5); A.Hit(true); CHECK(A.Points==6 && A.Level()==2 && A.Might()==1.5f);
	for (int I=0; I<9; ++I) A.Hit(true);
	CHECK(A.Points==6);
	for (float T=0; T<14.f; T+=.1f) A.Step(.1f);
	CHECK(A.Level()==2);
	for (float T=0; T<2.f; T+=.1f) A.Step(.1f);
	CHECK(A.Points==0);
	A.Hit(true); A.Miss(); CHECK(A.Points==0); A.Hit(false); A.Fallen(); CHECK(A.Points==0);

	const int Mine=0;
	{
		FRange R(Mine); FBattle& B=R.B;
		R.Fly(R.Shoot(1.2f,.3f)); CHECK(B.Archery.Points==1 && B.Dead[size_t(R.Man)]==0.f && B.Health[size_t(R.Man)]<.75f);      // the body
		R.Stand(); R.Fly(R.Shoot(1.72f,.3f)); CHECK(B.Archery.Points==3);      // the head
		R.Stand(); R.Fly(R.Shoot(2.6f,.3f)); for (int I=0; I<900; ++I) B.Step(1.f/240); CHECK(B.Archery.Points==0);      // over his head and into the ground
	}
	{
		// One arrow, one man; at the height of a streak it kills a second, and never a third.
		for (int Keen=0; Keen<3; ++Keen)
		{
			FRange R(Mine); FBattle& B=R.B;
			R.Fly(R.Shoot(1.2f,1.5f,Keen));
			CHECK(B.Dead[size_t(R.Man)]>0.f); CHECK((B.Dead[size_t(R.Behind)]>0.f)==(Keen==2));
			CHECK(B.Archery.Points==1);
		}
		// A shield stops a plain arrow and lets the streak be. A keener one comes through it.
		for (int Keen=0; Keen<2; ++Keen)
		{
			FRange R(Mine); FBattle& B=R.B; int With=-1;
			for (int I=0; I<B.Count && With<0; ++I) if (B.Side[size_t(I)]!=Mine && !B.Bare(I) && B.Arm[size_t(I)]!=Bow) With=I;
			if (With<0) { std::printf("nobody with a shield\n"); return 1; }
			B.Out[size_t(R.Man)]=1; B.Out[size_t(R.Behind)]=1; R.Man=With; R.Put(With,360.f); CHECK(!B.Bare(With));
			B.Act[size_t(With)]=EAct::Parry; B.Archery.Points=2;
			const int Which=R.Shoot(1.1f,1.5f,Keen);
			for (int I=0; I<120 && B.Arrows.On[size_t(Which)]; ++I) { B.Act[size_t(With)]=EAct::Parry; B.ActT[size_t(With)]=.3f; B.Yaw[size_t(With)]=3.14159f; B.Step(1.f/240); }
			CHECK((B.Dead[size_t(With)]>0.f)==(Keen==1)); CHECK(B.Archery.Points==(Keen ? 3 : 2));
		}
	}

	// ---- fire
	FArchery Q; CHECK(!Q.Burning()); Q.Press(); CHECK(!Q.Burning());
	for (int I=0; I<30; ++I) Q.Step(1/60.f);
	CHECK(Q.Burning());
	Q.Press(); CHECK(!Q.Burning() && Q.Brands==6);
	for (int N=0; N<6; ++N) { Q.Press(); for (int I=0; I<30; ++I) Q.Step(1/60.f); CHECK(Q.Loosed()); CHECK(!Q.Lit); }
	CHECK(Q.Brands==0); Q.Press(); CHECK(!Q.Lit); CHECK(!Q.Loosed());
	for (float T=0; T<21.f; T+=.1f) Q.Step(.1f);
	CHECK(Q.Brands==1);
	for (float T=0; T<200.f; T+=.1f) Q.Step(.1f);
	CHECK(Q.Brands==6);
	{
		FRange R(Mine); FBattle& B=R.B; FFx Fx; const FDragon D0(0), D1(1); const FDragon* const Both[2]={&D0,&D1};
		const FVec Eye{R.At,HeightAt(R.At,340)+1.7f,340};
		// into the ground at the feet of the man: it burns there, hurts him while he stays, and goes out
		const int I=B.Shoot(R.At+.9f,B.Y[size_t(R.Man)]+6.f,360.f,0,-60.f,0,Mine,1.f,true,0,true);
		int Beads=0, Kindled=0; bool bBed=false;
		B.Arrows.On[size_t(I)]=1;
		for (int F=0; F<240*9; ++F)
		{
			B.Out[size_t(R.Behind)]=1; if (B.Dead[size_t(R.Man)]==0.f) { B.X[size_t(R.Man)]=R.At+.2f; B.Z[size_t(R.Man)]=360.f; }
			B.Step(1.f/240);
			for (const FBattleEvent& E : B.Events) { Kindled+=E.Type==EEvent::Kindled; Fx.Event(B,E,Eye); }
			B.Events.clear(); Fx.Step(B,Both,Eye,{0,0,1},1.f/240);
			if (B.Arrows.On[size_t(I)]) Beads+=int(Fx.New[size_t(ESheet::Fire)].size());
			for (const FCard& C : Fx.New[size_t(ESheet::Fire)]) bBed|=C.Look==ELook::Flame && std::hypot(C.At.X-R.At-.9f,C.At.Z-360.f)<2.f;
			for (auto& N : Fx.New) N.clear();
			Fx.Marks.clear();
			CHECK(Fx.Glows.size()<=size_t(FFx::MaxGlows));
			if (F==240*2) CHECK(B.Embers.size()==1 && B.Health[size_t(R.Man)]<.8f);
		}
		CHECK(Beads>0 && Kindled==1 && bBed && B.Embers.empty());
		CHECK(B.Dead[size_t(R.Man)]>0.f);      // seven seconds in it are too many
		std::printf("a burning arrow in the ground: %d beads in the air, the man in it fell\n",Beads);
	}
	{
		// It lights a house it strikes, and the river puts it out.
		FFx Fx; Fx.Town.Build({FHouse{{0,HeightAt(0,360),360}}}); FBattle B(5,.02f);
		FBattleEvent E{EEvent::Kindled,0,HeightAt(0,360)+3.f,356.f,0,0,0,Mine,false,-1}; E.Strength=7; Fx.Event(B,E,{0,0,340}); CHECK(Fx.Town.Alight==1);
		float Wet=1e9f, WX=0, WZ=0; for (float Z=100; Z<950; Z+=4) for (float X=-850; X<-300; X+=20) if (HeightAt(X,Z)<Wet) { Wet=HeightAt(X,Z); WX=X; WZ=Z; }
		CHECK(Wet<B.Tide-.3f);
		B.Shoot(WX,B.Tide+8.f,WZ,0,-60.f,0,Mine,1.f,true,0,true); B.Events.clear(); int Kindled=0;
		for (int I=0; I<240; ++I) { B.Step(1.f/240); for (const FBattleEvent& V : B.Events) Kindled+=V.Type==EEvent::Kindled; B.Events.clear(); }
		CHECK(Kindled==0 && B.Embers.empty());
	}
	{
		// Pressed, drawn and loosed by the fighter himself, with the light at the tip.
		FBattle B(5,.02f); FFighter F(B,Heroes[size_t(Archer)]); FDragon Foe(1-F.Hero.Side); Foe.Pos={0,900,-2000}; FHeroInput In;
		In.bFlame=true; F.Update(1/60.f,In,Foe); In.bFlame=false; In.bAttack=true; for (int I=0; I<60; ++I) F.Update(1/60.f,In,Foe);
		CHECK(B.Archery.Burning()); In.bAttack=false; const int W=B.Arrows.Next; F.Update(1/60.f,In,Foe);
		CHECK(B.Arrows.Flame[size_t(W)] && B.Archery.Brands==5 && !B.Archery.Burning());
		// A dragon he looks at counts as hit, and the arrow that sails past it does not end the streak.
		Foe.Pos=F.Pos+Heading(F.LookYaw,F.LookPitch)*60.f; const float Whole=Foe.Health; B.Archery.Points=5;
		In.bAttack=true; for (int I=0; I<80; ++I) F.Update(1/60.f,In,Foe); In.bAttack=false; F.Update(1/60.f,In,Foe);
		CHECK(Foe.Health<Whole && B.Archery.Points==6);
	}
	{
		// The siege: burning arrows eat at the timber works in the fifth phase, a good deal slower than a dragon does.
		FBattle B(948,1.f); FSiege S(B,0);
		S.Stage=5; S.Timber=1.f; S.Ignite({30,18,633},0,.2f); CHECK(S.Timber<1.f && S.Timber>.9f); S.Ignite({30,18,633},0); CHECK(S.Timber<.65f);
	}
	std::printf("bow: all good\n");
	return 0;
}
