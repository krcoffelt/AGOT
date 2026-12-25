// Men without a shield: who they are, and whether both hands stay on the weapon.
// Compile with C++17 and assertions enabled, together with Core/*.cpp. Argument: path to StrandData/.
#include "../Source/Strand/Core/StrandGrasp.h"
#include "../Source/Strand/Core/StrandRecoil.h"
#include "../Source/Strand/Core/StrandCarriage.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <memory>
#include <string>
#include <vector>
using namespace Strand;
using F=FContact;

struct FBank
{
	struct FClip { std::string Name; int First, Last; float Seconds; };
	std::vector<FClip> Clips; std::vector<float> Rows; int Joints=0;
	explicit FBank(const std::string& File)
	{
		std::ifstream In(File,std::ios::binary); assert(In);
		char Magic[4]; std::uint32_t Head[3]; In.read(Magic,4); In.read(reinterpret_cast<char*>(Head),12);
		Joints=int(Head[0]);
		for (unsigned I=0; I<Head[1]; ++I)
		{
			char Name[17]={}; std::uint32_t Span[2]; float Seconds;
			In.read(Name,16); In.read(reinterpret_cast<char*>(Span),8); In.read(reinterpret_cast<char*>(&Seconds),4);
			Clips.push_back({Name,int(Span[0]),int(Span[1]),Seconds});
		}
		Rows.resize(size_t(Head[2])*Joints*12); In.read(reinterpret_cast<char*>(Rows.data()),std::streamsize(Rows.size()*4)); assert(In);
	}
};
static float ArmError(const float* M)
{
	const FVec S=FClimb::Shoulder,E=FClimb::Elbow,W=FClimb::Wrist;
	return std::max((F::Joint(M,5,E)-F::Joint(M,6,E)).Length(),std::max((F::Joint(M,6,W)-F::Joint(M,7,W)).Length(),(F::Joint(M,2,S)-F::Joint(M,5,S)).Length()));
}

static void Hands(const std::string& Folder,int Role)
{
	const FBank Bank(Folder+(Role==Spear ? "levy_spearman_combat.sanim" : "levy_swordsman_combat.sanim"));
	int Held=0, Rested=0, Moves=0; float Worst=0.f, WorstLaid=0.f, Before=0.f, Jump=0.f, Joint=0.f;
	for (const auto& C : Bank.Clips)
	{
		if (C.Name.size()<4 || C.Name.substr(C.Name.size()-3)!="_2h") continue;
		++Moves;
		const bool Easy=C.Name.rfind("Rest",0)==0 || C.Name.rfind("Stroll",0)==0;
		FVec Last{};
		for (int Row=C.First; Row<=C.Last; ++Row)
		{
			float M[17*12]; std::memcpy(M,&Bank.Rows[size_t(Row)*17*12],sizeof M);
			FGrasp G; G.Read(M,Role,0.f);
			if (Easy) { assert(G.Hold==0.f); ++Rested; float Same[17*12]; std::memcpy(Same,M,sizeof M); G.Keep(M,Role); assert(!std::memcmp(Same,M,sizeof M)); continue; }
			assert(G.Hold>.9f); ++Held;
			Worst=std::max(Worst,FGrasp::Off(M,Role));
			// What recoil, bearing and contact do: the chest gives way and the weapon arm is turned on its own.
			const float T=float(Row-C.First)*.13f;
			for (int J : {2,3,4,5,6,7,11,12,13}) FBearing::Turn(M,J,F::Joint(M,1,{0,1.09f,0}),{.10f*std::sin(T),.12f*std::cos(.7f*T),.05f});
			for (int J : {12,13}) FBearing::Turn(M,J,F::Joint(M,12,{-.35929313f,1.2184327f,-.02f}),{.16f*std::cos(T),.14f*std::sin(1.3f*T),0});
			Before=std::max(Before,FGrasp::Off(M,Role));
			G.Keep(M,Role);
			const float Off=FGrasp::Off(M,Role); WorstLaid=std::max(WorstLaid,Off);
			Joint=std::max(Joint,ArmError(M));
			const FVec Elbow=F::Joint(M,6,FClimb::Elbow);
			if (Row>C.First) Jump=std::max(Jump,(Elbow-Last).Length());
			Last=Elbow;
		}
	}
	std::printf("%s: %d moves, both hands on in %d rows, one arm hanging in %d. Off the shaft: clip %.0f mm, pushed about %.0f mm, put back %.0f mm. Elbow moves at most %.0f mm a row\n",
		Role==Spear ? "spear" : "longsword",Moves,Held,Rested,1000*Worst,1000*Before,1000*WorstLaid,1000*Jump);
	assert(Moves>=40 && Held>1000 && Rested>300);
	assert(Worst<.03f && WorstLaid<.035f && Before>.03f && Joint<.002f && Jump<.09f);
}
// From standing easy to the guard: the fist goes to the shaft over a few frames instead of in one.
static void Reach(const std::string& Folder)
{
	const FBank Bank(Folder+"levy_spearman_combat.sanim");
	const auto Row=[&](const char* Name){ for (const auto& C : Bank.Clips) if (C.Name==Name) return &Bank.Rows[size_t(C.First)*17*12]; assert(false); return static_cast<const float*>(nullptr); };
	FGrasp G; G.Read(Row("Rest1_2h"),Spear,1/60.f); assert(G.Hold==0.f);
	float Was=0.f; int Frames=0;
	for (; G.Hold<.95f; ++Frames) { G.Read(Row("Ready_2h"),Spear,1/60.f); assert(G.Hold>Was && G.Hold-Was<.3f); Was=G.Hold; }
	assert(Frames>5 && Frames<20);
	for (Frames=0; G.Hold>.05f; ++Frames) G.Read(Row("Ready_2h"),Spear,1/60.f,true);
	assert(Frames<20);
	std::printf("he lets go within %d frames of falling\n",Frames);
}
static void Who()
{
	auto B=std::make_unique<FBattle>(7);
	int All[2][3]={}, Bare[2][3]={};
	std::vector<int> In(B->Companies.size()), Of(B->Companies.size());
	for (int I=0; I<B->Count; ++I)
	{
		const bool Without=B->Bare(I);
		++All[B->Side[I]][B->Arm[I]]; Bare[B->Side[I]][B->Arm[I]]+=Without;
		++Of[size_t(B->Company[I])]; In[size_t(B->Company[I])]+=Without;
		assert(B->Guards(I)==(B->Arm[I]==Blade && !Without ? EMet::Shield : EMet::Weapon));
	}
	for (int S=0; S<2; ++S)
	{
		assert(Bare[S][Bow]==0);
		const float Swords=float(Bare[S][Blade])/All[S][Blade], Spears=float(Bare[S][Spear])/All[S][Spear];
		std::printf("side %d: %.0f%% of the swordsmen and %.0f%% of the spearmen have no shield\n",S,100*Swords,100*Spears);
		assert(Swords>.10f && Swords<.32f && Spears>.18f && Spears<.42f);
	}
	float Few=1.f, Many=0.f;
	for (size_t U=0; U<In.size(); ++U) if (In[U]) { const float R=float(In[U])/Of[U]; Few=std::min(Few,R); Many=std::max(Many,R); }
	std::printf("from %.0f%% of one company to %.0f%% of another\n",100*Few,100*Many);
	assert(Many>Few+.15f);
	assert(!B->Bare(B->Player) && !B->Bare(-1));
}
// A longsword caught on a longsword: no board to push against, and both men's hands stay on.
static void Cross(const std::string& Folder)
{
	const FBank Bank(Folder+"levy_swordsman_combat.sanim");
	const auto Row=[&](const char* Name,float T){ for (const auto& C : Bank.Clips) if (C.Name==Name) return &Bank.Rows[size_t(C.First+int(T*float(C.Last-C.First)))*17*12]; assert(false); return static_cast<const float*>(nullptr); };
	FContact Contact; float Most=0.f, Met=0.f;
	for (int Frame=0; Frame<60; ++Frame)
	{
		float M[2][64*12]; const float T=Frame/59.f;
		for (int K=0; K<2; ++K)
		{
			std::memcpy(M[K],Row(K ? "Parry1_2h" : "Bind1_2h",T),17*48);
			for (int J=17; J<64; ++J) std::memcpy(M[K]+12*J,M[K]+48,48);
		}
		FCombatant Men[]={{1,Blade,0,{0,0,0},0.f,1.f,M[0]},{2,Blade,1,{0,0,1.45f},3.14159265f,1.f,M[1]}};
		FGrasp Hands[2];
		for (int K=0; K<2; ++K) { Men[K].Bare=true; Hands[K].Read(M[K],Blade,0.f); }
		Contact.Solve(Men,2,1/60.f);
		for (int K=0; K<2; ++K) { Hands[K].Keep(M[K],Blade); Most=std::max(Most,FGrasp::Off(M[K],Blade)); Met=std::max(Met,Men[K].Impact); }
	}
	std::printf("two longswords crossed: impact %.2f, hands off the grip by at most %.0f mm\n",Met,1000*Most);
	assert(Met>0.f && Most<.04f);
}
int main(int Args,char** Arg)
{
	const std::string Folder=Args>1 ? Arg[1] : "Content/StrandData/";
	Hands(Folder,Blade); Hands(Folder,Spear); Reach(Folder); Cross(Folder); Who();
	std::puts("all good");
}
