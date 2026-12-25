// Extra skin transforms shared by soldier_portraits.py and the beard rig.
// Bind space is metres with Y up. Every local offset follows the posed skull.
#pragma once
#include "StrandHeroes.h"
#include <algorithm>

namespace Strand
{
struct FExpression
{
	float Jaw=0.f, Effort=0.f, Pain=0.f, Focus=0.f, Breath=0.f;
	float LookX=0.f, LookY=0.f, Flinch=0.f;
	bool Fresh=true;

	static float Ease(float A, float B, float X)
	{
		const float T=std::clamp((X-A)/(B-A),0.f,1.f);
		return T*T*(3.f-2.f*T);
	}

	void Step(float* Mat, float Dt, const FBattle& B, int I, float Impact, float Time)
	{
		const float Seed=B.Seed[I], T=B.ActT[I];
		const EAct Action=B.Act[I];
		const bool Attacking=Action==EAct::Swing, Parrying=Action==EAct::Parry;
		const float Hit=Attacking ? Ease(.08f,.44f,T)*Ease(.94f,.62f,T) : 0.f;
		const float Catch=Parrying ? Ease(.04f,.40f,T)*Ease(.92f,.55f,T) : 0.f;
		const float Stagger=Action==EAct::Stagger || Action==EAct::Down ? Ease(.85f,.09f,T) : 0.f;
		const float Gone=Ease(0.f,.46f,B.Dead[I]);
		const float Pulse=Time*(3.6f+Seed)+Seed*64.f;
		const float Exhale=.5f+.5f*std::sin(Pulse);
		const float Winded=std::clamp(1.f-B.Breath[I],0.f,1.f);
		auto Follow=[&](float& Value,float Target,float Attack,float Release)
		{
			const float Rate=Target>Value ? Attack : Release;
			Value+=(Target-Value)*(Fresh ? 1.f : 1.f-std::exp(-Rate*Dt));
		};
		// The face anticipates a swing. A caught blow tightens the jaw and
		// an unguarded blow produces a faster wince with a longer recovery.
		const float Shock=std::clamp(Impact,0.f,1.f)*(Parrying ? .48f : .92f);
		Flinch=std::max(Shock,Flinch*std::exp(-14.f*Dt));
		Follow(Pain,std::max(Stagger,Flinch)*(1.f-Gone),55.f,5.5f);
		Follow(Effort,std::max(Hit,.72f*Catch)*(1.f-Gone),21.f,9.f);
		Follow(Focus,std::max({B.Ready[I]*.44f,Effort,Pain,Action==EAct::Loose?.8f:0.f})*(1.f-Gone),20.f,7.f);
		Follow(Breath,(.08f+.5f*Winded+.17f*B.Amp[I])*Exhale*(1.f-Gone),12.f,10.f);
		Follow(Jaw,std::clamp(.83f*Hit*(.72f+.28f*Seed)+.77f*Pain+.34f*Breath,0.f,1.f)
			*(1.f-Gone)+.16f*Gone,18.f,9.f);

		// Aim in the current head frame. Small rapid gaze shifts settle
		// before an attack. Never track a stale target after death.
		const float* Head=Mat+4*12;
		float AimX=0.f, AimY=0.f;
		const int Foe=B.Target[I];
		if (Foe>=0 && Foe<=B.Count && !B.Out[Foe] && B.Dead[Foe]<=0.f && Gone<1.f)
		{
			const float DX=B.X[Foe]-B.X[I], DZ=B.Z[Foe]-B.Z[I];
			const float S=std::sin(B.Yaw[I]), C=std::cos(B.Yaw[I]);
			const FVec D=FVec{DX*C-DZ*S,B.Y[Foe]-B.Y[I]-.15f,DX*S+DZ*C}.Unit();
			AimX=D.X*Head[0]+D.Y*Head[4]+D.Z*Head[8];
			AimY=D.X*Head[1]+D.Y*Head[5]+D.Z*Head[9];
		}
		AimX+=.045f*(1.f-Effort)*std::sin(2.31f*std::floor(Time*3.f+Seed*27.f));
		Follow(LookX,std::clamp(AimX,-.24f,.24f),32.f,32.f);
		Follow(LookY,std::clamp(AimY,-.12f,.12f),32.f,32.f);

		// Translate in head space, or hinge the mandible about the condyles.
		auto Set=[&](int Joint,float X,float Y,float Z,float Pitch=0.f)
		{
			float* M=Mat+Joint*12;
			const float C=std::cos(Pitch), S=std::sin(Pitch);
			const float DY=Y*.001f+1.643f*(1.f-C)-.009f*S;
			const float DZ=Z*.001f-.009f*(1.f-C)-1.643f*S;
			for (int R=0; R<12; R+=4)
			{
				M[R]=Head[R];
				M[R+1]=Head[R+1]*C+Head[R+2]*S;
				M[R+2]=Head[R+2]*C-Head[R+1]*S;
				M[R+3]=Head[R+3]+Head[R]*X*.001f+Head[R+1]*DY+Head[R+2]*DZ;
			}
		};
		const float Pitch=.139f*Jaw;
		Set(19,0,0,0,Pitch);
		Set(20,0,.65f*Focus+1.9f*Pain+.64f*Jaw,.6f*Effort);
		Set(21,0,-.63f*Pain,.48f*Effort,Pitch);
		const float Cycle=std::fmod(Time+Seed*19.f,2.7f+Seed*2.6f);
		for (int K=0; K<2; ++K)
		{
			const float Sign=K ? 1.f : -1.f;
			const float Fast=Cycle-.008f*K;
			const float Blink=Ease(0.f,.061f,Fast)*Ease(.196f,.10f,Fast);
			const float SidePain=Pain*(.87f+Sign*.13f*std::sin(Seed*37.f));
			const float Closure=std::max({Gone,Blink,Ease(.10f,.78f,Flinch),
				std::min(.89f,.16f*Focus+.14f*Effort+.73f*SidePain)});
			Set(22+K,Sign*(1.6f*Effort+2.5f*SidePain),-4.6f*Jaw-1.12f*SidePain,.3f*Focus);
			Set(24+K,-Sign*(2.3f*Focus+.64f*Pain),-3.94f*Focus+2.4f*SidePain,1.9f*Focus);
			Set(26+K,-Sign*.92f*SidePain,1.91f*Effort+3.35f*SidePain,1.68f*SidePain+.8f*Breath);
			Set(28+K,0,-5.27f*Closure,1.48f*Closure);
			Set(30+K,0,2.08f*Closure,1.22f*Closure);
			Set(32+K,LookX*9.f,LookY*7.f,-2.2f*Closure-.58f*Sign*LookX*9.f);
			Set(34+K,Sign*(Breath+1.12f*Effort),1.4f*SidePain+.62f*Breath,.87f*Effort);
			Set(36+K,-Sign*.4f*Focus,.86f*Closure+1.14f*SidePain,.4f*Closure);
			Set(38+K,Sign*.47f*Focus,.78f*Focus-2.8f*SidePain,.7f*Focus);
		}
		Fresh=false;
	}
};
}
