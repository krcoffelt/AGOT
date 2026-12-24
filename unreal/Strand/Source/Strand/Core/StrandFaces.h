// Which of the twenty-four faces a soldier wears, and the age and build that go with it.
// The order is that of FOLK in tools/heroes/folk.py; the heads are made by tools/faces/build.py.
#pragma once
#include <cstdint>

namespace Strand
{
// 0 to 1: nineteen to past sixty, slight to strong, lean to heavy.
struct FFace { const char* Name; float Age, Muscle, Weight; bool Woman; };
inline constexpr FFace Faces[]={
	{"aldric",.30f,.70f,.50f,false}, {"benfry",.02f,.50f,.35f,false}, {"corm",.55f,.85f,.80f,false}, {"dunstan",.80f,.55f,.30f,false},
	{"edric",.12f,.65f,.40f,false}, {"fenn",.40f,.60f,.25f,false}, {"garth",.65f,.75f,.70f,false}, {"harl",.22f,.80f,.60f,false},
	{"ivo",.35f,.55f,.45f,false}, {"jory",.05f,.45f,.30f,false}, {"kell",.48f,.70f,.35f,false}, {"lomas",.90f,.45f,.55f,false},
	{"mott",.28f,.60f,.75f,false}, {"ned",.60f,.80f,.45f,false}, {"osric",.18f,.70f,.50f,false}, {"pask",.42f,.50f,.30f,false},
	{"quint",.32f,.75f,.55f,false}, {"rolf",.50f,.90f,.65f,false}, {"symond",.70f,.60f,.40f,false}, {"tam",.10f,.60f,.45f,false},
	{"alys",.15f,.60f,.42f,true}, {"bess",.40f,.75f,.60f,true}, {"joan",.55f,.60f,.35f,true}, {"wren",.02f,.50f,.30f,true}};
inline constexpr int FaceCount=24, FirstWoman=20;

// Mix the battle index so that neighbours in a file differ. Of every sixty-four
// soldiers four are women, one of each.
inline int FaceOf(int Soldier)
{
	std::uint32_t K=std::uint32_t(Soldier+1)*0x9e3779b9u;
	K=(K^(K>>16))*0x85ebca6bu;
	K^=K>>13;
	const int Slot=int((K>>8)%64u);
	return Slot<60 ? Slot%FirstWoman : FirstWoman+Slot-60;
}
}
