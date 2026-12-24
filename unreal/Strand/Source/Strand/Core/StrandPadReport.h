#pragma once
#include <cstdint>
#include <cstddef>

namespace Strand::Pad
{
// Button indices match the key table in StrandPad.cpp.
enum Button { Cross, Circle, Square, Triangle, L1, R1, L2, R2, Create, Options, L3, R3, Up, Right, Down, Left, Count };
struct Sample
{
	float Axis[6]{};
	uint32_t Buttons=0;
	bool Held(Button Key) const { return (Buttons & (1u<<Key))!=0; }
};

// Sony DualSense (0ce6) and Edge (0df2), input only. USB delivers a
// 64-byte report. A Bluetooth connection can switch from the compact
// layout (sometimes padded to 78 bytes) to the full 0x31 report mid-game.
// Format reference: SDL src/joystick/hidapi/SDL_hidapi_ps5.c
inline bool Decode(const uint8_t* Bytes, size_t Size, Sample& Out)
{
	if (!Bytes || Size==0) return false;
	const bool Compact=Bytes[0]==1 && (Size==10 || Size==78);
	const bool Extended=Bytes[0]==0x31 && Size==78;
	if (!Compact && !Extended && !(Bytes[0]==1 && Size==64)) return false;
	const uint8_t* P=Bytes+(Extended ? 2 : 1);
	const uint8_t* B=P+(Compact ? 4 : 7);
	const uint8_t* T=P+(Compact ? 7 : 4);
	const int Hat=B[0]&15;
	if (Hat>8) return false;
	auto Stick=[](int V){return (V-128)/(V<128 ? 128.f : 127.f);};
	Sample Next{{Stick(P[0]),-Stick(P[1]),Stick(P[2]),-Stick(P[3]),T[0]/255.f,T[1]/255.f}};
	auto Set=[&](Button K,bool On) { if (On) Next.Buttons|=1u<<K; };
	Set(Cross,B[0]&32); Set(Circle,B[0]&64); Set(Square,B[0]&16); Set(Triangle,B[0]&128);
	Set(L1,B[1]&1); Set(R1,B[1]&2);
	Set(L2,T[0]>=38 || (B[1]&4)); Set(R2,T[1]>=38 || (B[1]&8));
	Set(Create,B[1]&16); Set(Options,B[1]&32); Set(L3,B[1]&64); Set(R3,B[1]&128);
	Set(Up,Hat==0 || Hat==1 || Hat==7); Set(Right,Hat>=1 && Hat<=3);
	Set(Down,Hat>=3 && Hat<=5); Set(Left,Hat>=5 && Hat<=7);
	Out=Next;
	return true;
}
}
