// Optional quick start. Run the ordinary battlefield rules before handing over
// control, so arrows, injuries, company morale and enemies' targets are genuine.
#pragma once
#include "StrandHeroes.h"

namespace Strand
{
namespace MeleeStart
{
// Fly a holding pattern above the rear lines, rolling out towards the middle
// of the field. Both mounts arrive on the same pass despite their different airspeeds.
inline void Approach(FBattle& Battle, FDragon& D, float Dt, float Elapsed)
{
	constexpr float Speed = 30.f, TurnTime = 79.f, Rate = 5.f*6.2831853f/TurnTime;
	const float Sign = D.Side ? -1.f : 1.f;
	const float Course = Sign*.51f, Turn = Sign*Rate;
	if (Elapsed == 0.f)
	{
		D.Pos = FVec{Battle.Points[1].X,114.f,Battle.Points[1].Z+20.f} - Heading(Course,0.f)*530.f;
		D.Yaw = Course;
		D.YawRate = Turn;
	}
	const bool Orbit = Elapsed < TurnTime;
	// Lead the turn by the response time of the yaw controller.
	const float Yaw = Orbit ? Course + Turn*(Elapsed+.46f) : Course;
	const float Pitch = Orbit ? 0.f : -.176f;
	const float Throttle = ((Speed + std::sin(Pitch)*15.f)/Heroes[D.Side*4+3].Speed - 17.f)/34.f;
	D.Fly(Battle,Dt,Yaw,Pitch,Throttle,false,true);
	D.Aim = Heading(D.Yaw,D.Pitch);
}

// Find an open place in the friendly ranks, facing an upright opponent.
// Never move a soldier aside or confer protection on the new fighter.
inline void JoinRanks(FBattle& B, FFighter& F)
{
	const int Side = F.Hero.Side;
	const float Dir = Armies[Side].Dir;
	const bool Archer = F.Hero.Kind == EHeroKind::Bow;
	const float Range = Archer ? 5.5f : 1.88f;
	float Best = 1.e9f;
	// The two companies that are fighting nearest to the middle of the field.
	int Near[2]={-1,-1};
	for (int I=0; I<int(B.Companies.size()); ++I)
	{
		const FCompany& U=B.Companies[size_t(I)];
		if (U.Side!=Side || U.State!=EState::Melee || U.Zone || U.Arm==Bow) continue;
		auto Off=[&](int K) { const FCompany& V=B.Companies[size_t(K)]; return std::abs(V.X-B.Points[1].X)+.3f*V.NearFoe; };
		if (Near[0]<0 || Off(I)<Off(Near[0])) { Near[1]=Near[0]; Near[0]=I; }
		else if (Near[1]<0 || Off(I)<Off(Near[1])) Near[1]=I;
	}
	for (int Gap : Near) if (Gap>=0)
	for (int Row=-11; Row<=11; ++Row)
	for (int Col=-44; Col<=44; ++Col)
	{
		const float X = B.Companies[size_t(Gap)].X+.59f*Row, Z = B.Companies[size_t(Gap)].Z-.6f*Col*Dir;
		float PX=X, PZ=Z;
		if (Ground::Clear(PX,PZ,1.f)) continue;
		int Enemy=-1, Friends=0, Foes=0, Fighting=0;
		float Closest=3.f, Distance=14.f;
		B.Near(X,Z,14.f,[&](int I,float D2)
		{
			Closest=std::min(Closest,D2);
			if (D2 < 64.f)
			{
				if (B.Side[I] == Side) ++Friends;
				else ++Foes;
				if (B.Act[I] == EAct::Swing || B.Act[I] == EAct::Parry) ++Fighting;
			}
			if (B.Side[I] == Side || B.Act[I] == EAct::Down || B.Act[I] == EAct::Rise) return;
			if (D2 < Distance*Distance) { Enemy=I; Distance=std::sqrt(D2); }
		});
		if (Enemy < 0 || Closest<.94f*.94f || Distance<1.44f) continue;
		const float DX=(B.X[Enemy]-X)/Distance, DZ=(B.Z[Enemy]-Z)/Distance;
		// Prefer a clear sight line even for a bowyer several files back.
		bool Blocked=false;
		B.Near(X,Z,Distance,[&](int I,float)
		{
			if (I == Enemy || B.Act[I] == EAct::Down) return;
			const float U=B.X[I]-X, V=B.Z[I]-Z;
			if (U*DX+V*DZ>0.f && std::abs(U*DZ-V*DX)<.49f) Blocked=true;
		});
		// A gap beside an exchange gives sight of the opposing face and
		// weapon. Avoid looking through allied shields or straight at a back.
		const float Facing=-(std::sin(B.Yaw[Enemy])*DX+std::cos(B.Yaw[Enemy])*DZ);
		const bool Exchange=B.Act[Enemy]==EAct::Swing || B.Act[Enemy]==EAct::Parry;
		const int Rival=B.Target[Enemy];
		float Pair=0.f;
		if (Rival>=0 && Rival<B.Count && !B.Out[Rival] && B.Dead[Rival]==0.f)
		{
			// Prefer a pair visible side by side over a file seen edge-on.
			const float A=B.X[Rival]-X, D=B.Z[Rival]-Z;
			const float L=std::max(.01f,std::hypot(A,D));
			const float Ahead=(A*DX+D*DZ)/L;
			if (Ahead>.48f && L<4.5f && std::abs(A*DZ-D*DX)>.70f)
				Pair=Exchange ? 3.2f : .95f;
		}
		const float Score = 3.5f*std::abs(Distance-Range) + .55f*(1.f-Dir*DZ)
			+ 1.9f*(1.f-Facing) - (Exchange ? 1.4f : 0.f) - Pair
			+ (Blocked ? 7.f : 0.f) + (Gap!=Near[0] ? .13f : 0.f)
			+ .09f*std::abs(Row) + .03f*std::abs(Col) + .37f*(3.f-Closest)
			- .07f*std::min(14,std::min(Friends,Foes)) - .15f*std::min(Fighting,6);
		if (Score>=Best) continue;
		Best=Score;
		F.Pos={X,HeightAt(X,Z),Z};
		F.LookYaw=F.Yaw=std::atan2(DX,DZ);
		F.LookPitch=std::clamp(std::atan2(B.Y[Enemy]-F.Pos.Y-.19f,Distance),-.23f,.11f);
	}
	B.PlacePlayer(F.Pos.X,F.Pos.Z,Side);
	B.EarX=F.Pos.X;
	B.EarZ=F.Pos.Z;
}
}

inline void EnterMelee(FBattle& Battle, FFighter* Fighter, FDragon& Pale, FDragon& Rust, int HeroIndex)
{
	const int Riding = Fighter ? -1 : Heroes[HeroIndex].Side;
	Battle.RemovePlayer();
	constexpr float Dt=.05f;
	for (int I=0; I<1900 && Battle.Winner<0; ++I)
	{
		Battle.Step(Dt);
		if (Riding==0) MeleeStart::Approach(Battle,Pale,Dt,I*Dt);
		else Pale.Pilot(Battle,Dt,Rust,Riding==1);
		if (Riding==1) MeleeStart::Approach(Battle,Rust,Dt,I*Dt);
		else Rust.Pilot(Battle,Dt,Pale,Riding==0);
		// The renderer did not observe these frames. Do not replay their
		// accumulated sounds, blows, camera jolts or particle bursts at entry.
		Battle.Events.clear();
	}
	if (Fighter) MeleeStart::JoinRanks(Battle,*Fighter);
	else
	{
		const FDragon& D = Riding==0 ? Pale : Rust;
		Battle.EarX=D.Pos.X;
		Battle.EarZ=D.Pos.Z;
	}
}
}

