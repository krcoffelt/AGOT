#include "../Source/Strand/Core/StrandPadReport.h"
#include <cassert>
#include <cstdio>
using namespace Strand::Pad;

int main()
{
	for (int Mode=0;Mode<4;++Mode)
	{
		const int Sizes[]={64,78,10,78};
		const bool Simple=Mode>=2;
		uint8_t Report[78]={};
		Report[0]=Mode==1 ? 0x31 : 1;
		auto* P=Report+(Mode==1 ? 2 : 1);
		P[0]=0; P[1]=0; P[2]=255; P[3]=255;
		auto* B=P+(Simple ? 4 : 7);
		auto* T=P+(Simple ? 7 : 4);
		Sample S;
		B[0]=8;
		assert(Decode(Report,Sizes[Mode],S));
		assert(S.Axis[0]==-1 && S.Axis[1]==1 && S.Axis[2]==1 && S.Axis[3]==-1 && !S.Buttons);
		const Button Map[]={Square,Cross,Circle,Triangle,L1,R1,L2,R2,Create,Options,L3,R3};
		for (int I=0;I<12;++I)
		{
			B[0]=8; B[1]=0;
			if (I<4) B[0]|=1u<<(4+I);
			else B[1]=1u<<(I-4);
			assert(Decode(Report,Sizes[Mode],S) && S.Buttons==(1u<<Map[I]));
		}
		B[1]=0;
		for (int I=0;I<8;++I)
		{
			B[0]=I;
			assert(Decode(Report,Sizes[Mode],S));
			assert(S.Buttons==((1u<<(Up+I/2))|(1u<<(Up+(I+1)/2%4))));
		}
		B[0]=8;
		T[0]=37; T[1]=255;
		assert(Decode(Report,Sizes[Mode],S) && !S.Held(L2) && S.Held(R2));
		T[0]=80; T[1]=0;
		assert(Decode(Report,Sizes[Mode],S) && S.Held(L2) && !S.Held(R2));
		assert(!Decode(Report,9,S));
		B[0]=15;
		assert(!Decode(Report,Sizes[Mode],S));
	}
	std::puts("DualSense USB, compact/padded Bluetooth and enhanced Bluetooth reports passed.");
}
