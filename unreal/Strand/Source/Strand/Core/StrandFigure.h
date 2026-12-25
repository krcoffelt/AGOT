// How tall and how heavily built each soldier is, how he carries himself and how he walks.
// All of it follows from his battle index, and agrees with the age and build of his face.
#pragma once
#include "StrandFaces.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
struct FFigure
{
	float Tall=1.f;      // height against the model's own
	float Build=.375f;   // 0 lean, 1 heavy. At .375 he is as wide as the model
	// How he moves, 0 to 1 except where noted.
	float Stoop=0.f, Swagger=.5f, Sway=.5f, Spring=.5f, Splay=.5f, Stride=1.f, Limp=0.f, Bow=.5f, Pump=.5f;      // Bow is how far he leans into a run, Pump how hard his arms work. Limp is -1 to 1: which leg, and how badly
};

// The same man always gets the same number, and each question about him a different one.
inline float LotOf(int Soldier,std::uint32_t About)
{
	std::uint32_t K=std::uint32_t(Soldier+1)*0x9e3779b9u+About*0x632be5abu;
	K^=K>>16; K*=0x7feb352du; K^=K>>15; K*=0x846ca68bu; K^=K>>16;
	return float(K>>8)/16777216.f;
}
// Three lots together, so that most men are near the middle and few are giants.
inline float BellOf(int Soldier,std::uint32_t About)
{
	return (LotOf(Soldier,About)+LotOf(Soldier,About+101u)+LotOf(Soldier,About+211u))*(2.f/3.f)-1.f;
}
inline FFigure FigureOf(int Soldier)
{
	const FFace& Face=Faces[FaceOf(Soldier)];
	FFigure F;
	F.Tall=std::clamp(.995f+.085f*BellOf(Soldier,1)+.02f*(Face.Muscle-.6f)-.018f*std::max(0.f,Face.Age-.6f)-(Face.Woman ? .048f : 0.f),.905f,1.075f);
	F.Build=std::clamp(.12f+.42f*Face.Weight+.34f*(Face.Muscle-.35f)+.16f*BellOf(Soldier,2)-(Face.Woman ? .08f : 0.f),0.f,1.f);
	F.Stoop=std::clamp(1.1f*(Face.Age-.45f)+.35f*LotOf(Soldier,3),0.f,1.f);
	F.Swagger=std::clamp(.65f*Face.Muscle+.5f*LotOf(Soldier,4)-.2f*Face.Age,0.f,1.f);
	F.Sway=std::clamp(.7f*Face.Weight+.5f*LotOf(Soldier,5)+(Face.Woman ? .12f : 0.f),0.f,1.f);
	F.Spring=std::clamp(1.f-.8f*Face.Age-.35f*Face.Weight+.4f*(LotOf(Soldier,6)-.3f),0.f,1.f);
	F.Splay=std::clamp(.55f*Face.Weight+.6f*LotOf(Soldier,7),0.f,1.f);
	// Long legs take longer steps for the same ground, and nobody's step is quite the length of his neighbour's.
	F.Stride=F.Tall*(.95f+.1f*LotOf(Soldier,8));
	F.Bow=std::clamp(.8f*LotOf(Soldier,11)+.3f*(F.Build-.3f)+.1f,0.f,1.f);
	F.Pump=std::clamp(.25f+.75f*LotOf(Soldier,12)-.25f*Face.Age,0.f,1.f);
	// About one in fourteen favours a leg.
	const float Lame=LotOf(Soldier,9);
	if (Lame>.93f) F.Limp=(LotOf(Soldier,10)<.5f ? -1.f : 1.f)*(.35f+.65f*(Lame-.93f)/.07f);
	return F;
}

// Which of the three ways to run is his: weapon at the guard, crouched behind the shield, or weapon in the air.
inline int RunOf(int Soldier) { const float Lot=LotOf(Soldier,13); return Lot<.40f ? 0 : Lot<.74f ? 1 : 2; }

// What a man does while he stands with nobody to fight. The habits begin and end in the same stance, so each time one is over he
// takes up another: most often he only looks about, some talk to the man beside them, some stretch.
inline int HabitOf(int Soldier,float Clock,float Seconds,float& At)
{
	const float Turn=Clock*(.78f+.44f*LotOf(Soldier,21))/Seconds+LotOf(Soldier,22), Whole=std::floor(Turn);
	At=Turn-Whole;
	const float Lot=LotOf(Soldier,400u+std::uint32_t(std::int32_t(Whole)));
	return Lot<.46f ? 0 : Lot<.73f ? 1 : 2;
}

// One number per soldier goes to the graphics card. It holds his height and build in sixteen steps each, and the rest is still
// a lot of his own for the shade of his clothes. SKIN_POSITION in Content/Python/init_unreal.py takes it apart again.
// 0 (nobody in particular) and 2 (the player) keep their old meaning.
constexpr float Shortest=.905f, Tallest=1.075f;
inline int TallStep(const FFigure& F) { return std::clamp(int((F.Tall-Shortest)/(Tallest-Shortest)*16.f),0,15); }
inline int BuildStep(const FFigure& F) { return std::clamp(int(F.Build*16.f),0,15); }
inline float StampOf(int Soldier,float Seed)
{
	if (Seed==0.f) return 0.f;
	const FFigure F=FigureOf(Soldier);
	return (TallStep(F)*16.f+BuildStep(F)+std::clamp(Seed,.02f,.98f))/256.f;
}
// The height that is drawn, after the rounding.
inline float DrawnTall(int Soldier,float Seed)
{
	return Seed==0.f ? 1.f : Shortest+(Tallest-Shortest)*(TallStep(FigureOf(Soldier))+.5f)/16.f;
}
}
