// Runs the dragons' bodies, landing, walking, biting and clawing without Unreal. From the repository root:
//   g++ -std=c++20 -O2 -Iunreal/Strand/Source/Strand/Core unreal/Strand/Tests/beast_test.cpp unreal/Strand/Source/Strand/Core/*.cpp -o /tmp/beast && /tmp/beast [folder with the .sbone and .sanim files] [siege]
// "siege" tries the parts that differ in the nine-phase siege, "claws" only the claws.
// Every dragon is tried as it is, and once more with its front legs and standing clip taken away, so that it has to walk on its wings.
#include "StrandClaws.h"
#include "StrandCloud.h"
#include "StrandSiege.h"
#include "StrandTown.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <memory>
#include <sstream>
using namespace Strand;

static int Failed = 0;
static void Check(bool bGood, const char* What) { if (!bGood) { ++Failed; std::printf("  WRONG: %s\n", What); } }
static bool Read(const std::string& Base, bool bWingsOnly, FBeastRig& Rig)
{
	std::ifstream Bones(Base + ".sbone"), Poses(Base + ".sanim", std::ios::binary); if (!Bones || !Poses) return false; std::string Text, Line;
	while (std::getline(Bones, Line))
	{
		if (bWingsOnly) { std::istringstream In(Line); std::string Name, Parent, X, Y, Z, Kind; int Number = 9; In >> Name >> Parent >> X >> Y >> Z >> Kind >> Number; if (Number < 2 && (Kind == "hip" || Kind == "knee" || Kind == "foot")) Line = Name + " " + Parent + " " + X + " " + Y + " " + Z + " none 0"; }
		Text += Line + "\n";
	}
	const std::vector<char> Raw((std::istreambuf_iterator<char>(Poses)), {}); int Head[3]; std::memcpy(Head, &Raw[4], 12); std::vector<FBeastClip> Clips;
	for (int I = 0; I < Head[1]; ++I) { const char* P = &Raw[16 + 28 * size_t(I)]; FBeastClip C; for (int K = 0; K < 16 && P[K]; ++K) C.Name += P[K]; std::memcpy(&C.First, P + 16, 4); std::memcpy(&C.Last, P + 20, 4); std::memcpy(&C.Seconds, P + 24, 4); if (!bWingsOnly || C.Name != "Idle") Clips.push_back(C); }
	std::vector<float> Rows(size_t(Head[0]) * size_t(Head[2]) * 12); std::memcpy(Rows.data(), &Raw[16 + 28 * size_t(Head[1])], Rows.size() * 4); return Rig.Load(Text, Clips, Rows.data(), Head[2], Head[0]);
}
static bool Sound(const FBeastBody& B)      // every matrix still turns without stretching, and nothing has flown apart
{
	const std::vector<float>& M = B.Rows(); for (size_t I = 0; I + 11 < M.size(); I += 12) for (int R = 0; R < 3; ++R) { const float* P = &M[I + size_t(R) * 4]; const float L = P[0] * P[0] + P[1] * P[1] + P[2] * P[2]; if (!(std::fabs(L - 1.f) < 0.01f) || !(std::fabs(P[3]) < 300.f)) return false; } return true;
}

struct FStage
{
	std::unique_ptr<FBattle> Battle; FDragon A{0}, B{1}; FDragon* Dragons[2] = {&A, &B}; FClaws Claws[2]; std::vector<FClaws*> All{&Claws[0], &Claws[1]}; FBeastWorld World; int Counts[2][int(EClawEvent::Count)] = {}, Kills = 0; bool bSound = true, bAbove = true, bClear = true, bOutside = true, bRoom = true; double Cost = 0; int Steps = 0; float Lie[2][2] = {{1e9f, 0}, {1e9f, 0}};
	explicit FStage(FBeastRig* Rigs, float Scale = 0.25f, unsigned Seed = 7u) : Battle(std::make_unique<FBattle>(Seed, Scale))
	{
		for (int S = 0; S < 2; ++S) Claws[S].Bind(Dragons[S], &Rigs[S], Rigs[S].Long); World = FieldOf(*Battle);
	}
	void Step(float Dt, const FClawInput* const In[2])      // null: it decides for itself
	{
		const auto T0 = std::chrono::steady_clock::now();
		for (int S = 0; S < 2; ++S)
		{
			FDragon &D = *Dragons[S], &Foe = *Dragons[1 - S]; auto Men = [&](FVec& P) { float Best = 300.f; for (const FCompany& U : Battle->Companies) if (U.Side != S && U.State < EState::Rout && U.Alive > 15) { const float L = std::hypot(U.X - D.Pos.X, U.Z - D.Pos.Z); if (L < Best) { Best = L; P = {U.X, HeightAt(U.X, U.Z), U.Z}; } } return Best < 300.f; };
			const FClawInput Now = In[S] ? *In[S] : Claws[S].Think(Dt, World, All, Men, D.Fighting());
			Claws[S].Step(Dt, Now, World, All, [&](const FClawInput& How) { if (How.bOwn) D.Fly(*Battle, Dt, How.WantYaw, How.WantPitch, How.Throttle, How.bFire, false); else D.Pilot(*Battle, Dt, Foe, false); }, [&](bool bFire) { D.Breathe(*Battle, Dt, bFire, false); D.Scald(Foe, Dt); });
		}
		for (int S = 0; S < 2; ++S)
		{
			Claws[S].Show(Dt, World); for (const FClawNote& N : Claws[S].Notes) { ++Counts[S][int(N.What)]; Kills += N.Kills; } bSound = bSound && Sound(Claws[S].Body); const FVec P = Dragons[S]->Pos; bAbove = bAbove && P.Y > HeightAt(P.X, P.Z) + 2.f && P.Y < SkyCeiling + 1.f;
			const float Roof = Town::RoofAt(P.X, P.Z); bOutside = bOutside && P.Y > Roof - 3.f;      // RoofAt adds that much, for flying
			if (Claws[S].Fold <= 0.f) for (const auto& W : Claws[S].Body.Rig->Wings) for (const std::vector<int>* Of : {&W.Fingers, &W.Tips}) for (const int J : *Of) bClear = bClear && Claws[S].Body.ToModel(Claws[S].Body.Joint(J)).X * W.Side > 0.f;
		}
		for (int S = 0; S < 2; ++S) { const float L = Slid(S); Lie[S][0] = std::min(Lie[S][0], L); Lie[S][1] = std::max(Lie[S][1], L); }
		// The mesh stands out past its joints: skin, horns and spikes, by at most a thirtieth of the length.
		for (const FClaws& C : Claws) { const FBeastRoom Most; const float L = C.Body.Rig->Long, Skin = L / 30.f; const FVec Low = Most.Low * L, High = Most.High * L; for (const std::vector<int>* Of : {&C.Body.Rig->Tail, &C.Body.Rig->Neck, &C.Body.Rig->Wings[0].Fingers, &C.Body.Rig->Wings[0].Tips, &C.Body.Rig->Wings[1].Fingers, &C.Body.Rig->Wings[1].Tips}) for (const int J : *Of) { const FVec P = C.Body.ToModel(C.Body.Joint(J)); bRoom = bRoom && P.X > Low.X + Skin && P.X < High.X - Skin && P.Y > Low.Y + Skin && P.Y < High.Y - Skin && P.Z > Low.Z + Skin && P.Z < High.Z - Skin; } }
		Cost += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - T0).count(); ++Steps;
	}
	// How far the harness is from the joint of the neck it lies on. A rig without a rider has none.
	float Slid(int S) const
	{
		const FBeastBody& Q = Claws[S].Body; float M[12]; if (!Q.Collar(M)) return 0.f; const FBeastRig& R = *Q.Rig; const float* N = &Q.Rows()[size_t(R.Collar) * 12];
		const FVec Lies{0, 0, 0.092f * R.Long}; auto By = [](const float* K, const FVec& P) { return FVec{K[0] * P.X + K[1] * P.Y + K[2] * P.Z + K[3], K[4] * P.X + K[5] * P.Y + K[6] * P.Z + K[7], K[8] * P.X + K[9] * P.Y + K[10] * P.Z + K[11]}; };
		const FVec Now = By(M, Lies) - By(N, R.Joints[size_t(R.Collar)].Rest); return Now.Length();
	}
	int Count(int S, EClawEvent What) const { return Counts[S][int(What)]; }
};

// Check the visible web, including the part beyond the last finger joint.
// The wing material also draws other pieces (including the tail fin).
static void FoldedWing(const FBeastRig& Rig,const std::string& Path)
{
	if (!Rig.bWingWalk) return;
	struct FVertex { float P[3],Normal[3],UV[2],Joint[4],Weight[4],Shade; };
	static_assert(sizeof(FVertex)==68);
	std::ifstream File(Path,std::ios::binary);
	uint32_t Header[3]={};
	File.read(reinterpret_cast<char*>(Header),sizeof(Header));
	if (!File || std::memcmp(Header,"SMSH",4) || Header[1]>1000000)
	{
		Check(false,"missing wing mesh");
		return;
	}
	std::vector<FVertex> Mesh(Header[1]);
	File.read(reinterpret_cast<char*>(Mesh.data()),Mesh.size()*sizeof(FVertex));
	if (!File) { Check(false,"incomplete wing mesh"); return; }
	std::vector<bool> InWing(Rig.Joints.size());
	for (const auto& Wing : Rig.Wings)
	{
		InWing[Wing.Arm]=InWing[Wing.Fore]=InWing[Wing.Hand]=true;
		for (int I:Wing.Fingers) InWing[I]=true;
		for (int I:Wing.Tips) InWing[I]=true;
	}
	FBeastBody Body;
	Body.Reset(&Rig,Rig.Long);
	FBeastWish W;
	W.GroundAt=[](float,float){return 0.f;};
	W.Pos.Y=Rig.Stand;
	W.Ground=1.f;
	float Lowest=100.f, Standing=100.f, Margin=100.f;
	for (int Frame=0;Frame<=180;++Frame)
	{
		W.Fold=std::min(1.f,Frame/60.f);
		W.Vel.Z=Frame>75 ? .18f*Rig.Long : 0.f;
		W.Pos.Z+=W.Vel.Z/60.f;
		Body.Step(1.f/60.f,W);
		if (Frame%6) continue;
		float Low=100.f;
		for (const FVertex& V:Mesh)
		{
			if (!InWing.at(size_t(V.Joint[0]))) continue;
			float Y=0.f;
			for (int K=0;K<4;++K) if (V.Weight[K]>0.f)
			{
				const float* M=Body.Rows().data()+12*size_t(V.Joint[K]);
				Y+=V.Weight[K]*(M[4]*V.P[0]+M[5]*V.P[1]+M[6]*V.P[2]+M[7]);
			}
			Low=std::min(Low,Y);
		}
		Lowest=std::min(Lowest,Low);
		if (Frame==72) Standing=Low;
		if (Frame>=60) for (const auto& Wing:Rig.Wings)
			for (int I:Wing.Tips)
				Margin=std::min(Margin,Body.ToModel(Body.Joint(I)).X*Wing.Side);
	}
	std::printf("  Wing clearance %.3f m, standing %.3f m, closest tip to centre %.2f m\n",Lowest,Standing,Margin);
	Check(Standing>=-.003f*Rig.Long && Standing<.005f*Rig.Long,"wrist claw not on the ground");
	Check(Lowest>-.004f*Rig.Long,"wing swept through flat ground");
	Check(Margin>.075f*Rig.Long,"folded wing crossed the ribs");
}

// Measure the tip relative to the hips so a fast-moving dragon cannot hide
// a reversal. Include a varying frame time, a stride, a turn and a hard stop.
static void TailMotion(const FBeastRig& Rig,int Hz)
{
	FBeastBody Body;
	Body.Reset(&Rig,Rig.Long);
	FBeastWish W;
	W.GroundAt=[](float X,float Z){ return .23f*std::sin(.21f*Z)+.09f*std::cos(.34f*X); };
	W.Ground=W.Fold=1.f;
	FVec Was{},Velocity{};
	float Peak=0.f,Accel=0.f,Stretch=0.f,Low=100.f,Rest=0.f,Travel=0.f,LastDt=0.f;
	float Lift=0.f,Left=0.f,Right=0.f;
	float Time=0.f;
	for (int I=0;Time<10.f;++I)
	{
		const float Dt=Hz ? 1.f/Hz : 1.f/(I%3==0 ? 30.f : I%3==1 ? 144.f : 60.f);
		Time+=Dt;
		W.YawRate=Time>4.f && Time<6.f ? .6f : 0.f;
		W.Yaw+=W.YawRate*Dt;
		W.Look=Heading(W.Yaw,0.f);
		W.Vel=W.Look*(Time<2.f || Time>7.f ? 0.f : Time<4.f ? 6.f : 10.f);
		W.Pos=W.Pos+W.Vel*Dt;
		W.Pos.Y=Rig.Stand+W.GroundAt(W.Pos.X,W.Pos.Z);
		Body.Step(Dt,W);
		const FVec Tip=Body.Joint(Rig.Tail.back())-Body.Joint(Rig.Tail.front());
		const FVec V=(Tip-Was)*(1.f/Dt);
		if (Time>.5f)
		{
			Peak=std::max(Peak,V.Length());
			Accel=std::max(Accel,(V-Velocity).Length()*2.f/(Dt+LastDt));
			if (Time>9.f) Rest=std::max(Rest,V.Length());
			if (Time>2.f && Time<4.f) Travel+=V.Length()*Dt;
			if (Time>2.f && Time<7.f)
			{
				// A rigid tail can pass a speed check just by following the
				// pelvis. Check lift and lateral curvature along the tail.
				const FVec End=Body.Joint(Rig.Tail.back());
				const FVec Mid=Body.Joint(Rig.Tail[Rig.Tail.size()/2]);
				const float Curve=Body.Frame.X.Dot((End-Mid).Unit()-(Mid-Body.Joint(Rig.Tail.front())).Unit());
				Left=std::max(Left,Curve);
				Right=std::min(Right,Curve);
				Lift=std::max(Lift,End.Y-W.GroundAt(End.X,End.Z));
			}
		}
		for (size_t K=1;K<Rig.Tail.size();++K)
		{
			const int A=Rig.Tail[K-1],B=Rig.Tail[K];
			const float Link=(Rig.Joints[B].Rest-Rig.Joints[A].Rest).Length();
			const FVec P=Body.Joint(B);
			Stretch=std::max(Stretch,std::abs((P-Body.Joint(A)).Length()-Link));
			Low=std::min(Low,P.Y-W.GroundAt(P.X,P.Z));
		}
		Was=Tip; Velocity=V; LastDt=Dt;
	}
	std::printf("  Tail %d Hz (0 variable) peak %.2f m/s, acceleration %.1f m/s2, settled %.2f m/s, ground %.2f m\n",Hz,Peak,Accel,Rest,Low);
	Check(Peak<Rig.Long && Accel<Rig.Long*6.f,"sudden tail reversal");
	Check(Rest<.14f*Rig.Long && Travel>.05f*Rig.Long,"tail failed to move or settle");
	Check(Lift-Low>.018f*Rig.Long && Left>.13f && Right<-.13f,"tail pinned flat or moving as a single piece");
	Check(Stretch<.001f && Low>=0.f,"tail stretched or passed through terrain");
}

static void Tread(FBeastRig* Rigs, float Hz)
{
	FStage T(Rigs); FClawInput In, Away; In.bOwn = Away.bOwn = true; const FClawInput* Both[2] = {&In, &Away}; T.B.Pos = {-700, 150, 0}; T.A.Pos = {150, HeightAt(150, 340) + 65.f, 340}; T.A.Yaw = 0; const float Dt = 1.f / Hz;
	float WallZ = 1e9f; T.World.Block = [&](float& X, float& Z, float R) { (void)X; if (Z + R < WallZ) return false; Z = WallZ - R; return true; };      // a long wall across its way
	float Worst = 0, Slide = 0, Speed = 0; FVec Last[4]; bool bWas[4] = {}; float Landed = -1, Rose = 0; const float Long = Rigs[0].Long;
	for (int F = 0; F < int(26 * Hz); ++F)
	{
		const float S = F * Dt; auto At = [&](float When) { return S >= When && S < When + Dt * 0.999f; }; In.WantYaw = 0; In.bLand = At(1.f) || At(20.f); In.Forward = S > 9 && S < 18 ? 1.f : 0.f; In.bRun = S > 12 && S < 18; In.bBite = At(18.5f); if (At(9.f)) WallZ = T.A.Pos.Z + Long * 3.f;
		T.Step(Dt, Both); const FClaws& C = T.Claws[0]; if (C.Stance == EStance::Ground && Landed < 0) Landed = S; if (S > 9 && S < 18) Speed = std::max(Speed, T.A.Speed); if (S > 20) Rose = std::max(Rose, T.A.Pos.Y - HeightAt(T.A.Pos.X, T.A.Pos.Z));
		if (S > 9 && S < 20) Check(T.A.Pos.Z < WallZ, "walked through a wall");
		if (C.Stance == EStance::Ground && C.GroundAmount >= 1.f && C.Fold >= 1.f && S < 18.4f) for (int L = 0; L < int(Rigs[0].Legs.size()); ++L)
		{
			const bool bDown = C.Body.Planted(L); const FVec Sole = C.Body.Sole(L), Foot = C.Body.Joint(Rigs[0].Legs[size_t(L)].Foot); if (bDown && bWas[L]) Slide = std::max(Slide, std::hypot(Sole.X - Last[L].X, Sole.Z - Last[L].Z)); if (bDown) Worst = std::max(Worst, std::hypot(Sole.X - Foot.X, Sole.Z - Foot.Z)); Last[L] = Sole; bWas[L] = bDown;
		}
		else for (bool& W : bWas) W = false;
	}
	std::printf("  %3.0f Hz: down after %.1f s, ran at %.1f m/s, foot at most %.2f m from its print, %d men killed, up again to %.0f m\n", Hz, Landed, Speed, Worst, T.Kills, Rose);
	Check(Landed > 1.f && Landed < 9.f, "did not land"); Check(Speed > Long * 0.3f, "did not run"); Check(Slide < 1e-4f, "a planted foot moved"); Check(Worst < Long * 0.09f, "a foot left its print"); Check(T.Count(0, EClawEvent::Leap) == 1 && Rose > 15.f && T.Claws[0].Flies(), "did not take off"); Check(T.Count(0, EClawEvent::Snap) + T.Count(0, EClawEvent::Bite) == 1, "did not bite"); Check(T.bRoom, "a wing or the tail left the space it is drawn in"); Check(T.bSound, "the body broke"); Check(T.bAbove, "went into the ground");
}
static void Air(FBeastRig* Rigs, float Hz)
{
	FStage T(Rigs); FClawInput In[2]; In[0].bOwn = In[1].bOwn = true; const FClawInput* Both[2] = {&In[0], &In[1]}; T.A.Pos = {150, 150, 240}; T.A.Yaw = 0; T.B.Pos = {155, 154, 470}; T.B.Yaw = 3.1416f; const float Dt = 1.f / Hz; const float Health = T.B.Health; float Grip = 0, Gap = 1e9f; bool bLocked = false;
	for (int F = 0; F < int(12 * Hz); ++F)
	{
		for (int S = 0; S < 2; ++S) { const FVec To = T.Dragons[1 - S]->Pos - T.Dragons[S]->Pos; In[S].WantYaw = S || T.Count(0, EClawEvent::LetGo) ? T.Dragons[S]->Yaw : std::atan2(To.X, To.Z); In[S].WantPitch = S ? 0.f : std::atan2(To.Y, std::hypot(To.X, To.Z)); }
		In[0].bBite = !T.Count(0, EClawEvent::Bite) && (T.A.Pos - T.B.Pos).Length() < 60.f; T.Step(Dt, Both); const FClaws& C = T.Claws[0]; if (C.Stance == EStance::Holding) { bLocked = true; if (C.Prey && C.Clock > 0.4f) Grip = std::max(Grip, (C.Body.Mouth() - C.Prey->Body.Joint(C.Gripped())).Length()); } else if (bLocked) Gap = (T.A.Pos - T.B.Pos).Length();
	}
	std::printf("  %3.0f Hz: jaws within %.1f m of their hold, took %.0f health, %.0f m apart in the end\n", Hz, Grip, Health - T.B.Health, Gap); Check(bLocked && T.Count(0, EClawEvent::Bite) == 1 && T.Count(0, EClawEvent::LetGo) == 1, "the bite did not hold and let go"); Check(Grip < Rigs[0].Long * 0.16f, "the jaws were not on the prey"); Check(Health - T.B.Health > 15.f && Health - T.B.Health < 75.f, "odd damage"); Check(Gap > 25.f, "they stayed together"); Check(T.bRoom, "a wing or the tail left the space it is drawn in"); Check(T.bSound && T.bAbove, "the body broke or hit the ground");
}
static void Minds(FBeastRig* Rigs)
{
	int Clawed = 0, Seized = 0, Touched = 0; for (const unsigned Seed : {7u, 2u, 5u})      // one battle is chance: no two go alike
	{
	FStage T(Rigs, 0.25f, Seed); const FClawInput* None[2] = {nullptr, nullptr}; const float Dt = 1.f / 30.f; float High = 0; int Bites = 0, Falls = 0; float Down[2] = {}; T.Battle->Time = 60.f;
	for (int F = 0; F < 30 * 420; ++F) { T.Battle->Step(Dt); T.Battle->Events.clear(); T.Step(Dt, None); for (int S = 0; S < 2; ++S) { High = std::max(High, T.Dragons[S]->Pos.Y); Falls += T.Dragons[S]->Down > 0.f && Down[S] <= 0.f; Down[S] = T.Dragons[S]->Down; } }
	Bites = T.Count(0, EClawEvent::Bite) + T.Count(1, EClawEvent::Bite); const int Landings = T.Count(0, EClawEvent::Touchdown) + T.Count(1, EClawEvent::Touchdown), Leaps = T.Count(0, EClawEvent::Leap) + T.Count(1, EClawEvent::Leap);
	std::printf("  seven minutes left to themselves: %d landings, %d take-offs, %d bites, %d claws home, %d men carried off, %d dragons beaten off, highest %.0f m, %d men killed by jaws and feet, %.3f ms a step for both\n", Landings, Leaps, Bites, T.Count(0, EClawEvent::Rake) + T.Count(1, EClawEvent::Rake), T.Count(0, EClawEvent::Seize) + T.Count(1, EClawEvent::Seize), Falls, High, T.Kills, T.Cost / T.Steps);
	Touched += Landings; Check(Leaps >= Landings - 2, "they stay on the ground"); Check(Bites > 0, "they never bite"); Clawed += T.Count(0, EClawEvent::Rake) + T.Count(1, EClawEvent::Rake); Seized += T.Count(0, EClawEvent::Seize) + T.Count(1, EClawEvent::Seize); for (const auto& L : T.Lie) Check(L[1] - L[0] < 0.02f && L[1] < 4.f, "the harness left the neck"); Check(T.bRoom, "a wing or the tail left the space it is drawn in"); Check(T.bSound, "the body broke"); Check(T.bAbove, "went into the ground"); Check(T.bClear, "a wing crossed the back"); Check(T.bOutside, "went into a house");
	}
	Check(Touched >= 3, "they hardly ever land"); Check(Clawed >= 3, "they hardly use their claws"); Check(Seized >= 2, "they hardly ever carry a man off");
}
// Comes down in the town wherever there is room, walks into whatever is there, and must always get out again.
static void Streets(FBeastRig* Rigs, int S)
{
	int Landed = 0, Tried = 0; float Slowest = 0; for (int K = 0; K < 24; ++K)
	{
		FStage T(Rigs); FClawInput In[2]; In[0].bOwn = In[1].bOwn = true; const FClawInput* Both[2] = {&In[0], &In[1]}; FDragon& D = *T.Dragons[S]; T.Dragons[1 - S]->Pos = {-700, 200, 180}; const float X = -120.f + 48.f * float(K % 6), Z = 610.f + 40.f * float(K / 6); D.Pos = {X, HeightAt(X, Z) + 55.f, Z}; D.Yaw = float(K); D.Speed = 25.f; ++Tried; float Up = -1; const float Dt = 1 / 60.f; bool bWas = false;
		for (int F = 0; F < 60 * 34; ++F)
		{
			const float C = F * Dt; FClawInput& Q = In[S]; const bool bDown = T.Claws[S].Stance == EStance::Ground; Q.WantYaw = bDown ? float(K) + 1.3f * std::floor(C / 3.f) : D.Yaw + 0.8f; Q.WantPitch = -0.3f; Q.Forward = 1.f; Q.bRun = true; Q.bLand = F == 30 || (F == 60 * 24 && bDown); if (F == 60 * 24 && bDown) { bWas = true; ++Landed; } T.Step(Dt, Both);
			if (bWas && Up < 0.f && T.Claws[S].Flies()) Up = C - 24.f;
		}
		if (bWas) { Check(Up > 0.f, "could not get out of the town"); Slowest = std::max(Slowest, Up); } if (!T.bOutside) std::printf("    from %.0f %.0f\n", X, Z); Check(T.bOutside, "went into a house"); Check(T.bAbove && T.bSound, "the body broke in the town");
	}
	std::printf("  dragon %d over the town: came down %d times of %d, and was in the air again within %.1f s\n", S, Landed, Tried, Slowest); Check(Landed > 0, "never found room in the town");
}
// Bites at one man, on the ground and in passing: he is taken if the jaws reach him, and nobody dies where they are not.
static void Men(FBeastRig* Rigs, bool bAir)
{
	int Hits = 0, Wrong = 0; float Widest = 0; const int Tries = 8; for (int K = 0; K < Tries; ++K)
	{
		FStage T(Rigs); FBattle& B = *T.Battle; FClawInput In, Away; In.bOwn = In.bPlayer = Away.bOwn = true; const FClawInput* Both[2] = {&In, &Away}; T.B.Pos = {-700, 200, 0}; const float L = Rigs[0].Long, Side = 0.12f * float(K - 4), Dt = 1 / 60.f; FVec At, Him; int Man = -1;
		for (int I = 0; I < B.Count; ++I) { B.X[size_t(I)] = -500.f; B.Z[size_t(I)] = 700.f; } for (int I = 0; I < B.Count && Man < 0; ++I) if (B.Side[size_t(I)] == 1) Man = I;
		const FVec Here{150, 0, 340}; const float Far = bAir ? 90.f : L * (0.40f + 0.02f * K); At = {Here.X + std::sin(Side) * Far, 0, Here.Z + std::cos(Side) * Far}; At.Y = HeightAt(At.X, At.Z); T.A.Pos = Here; T.A.Pos.Y = HeightAt(Here.X, Here.Z) + (bAir ? 30.f : Rigs[0].Stand); T.A.Yaw = bAir ? Side : 0.f; T.A.Speed = 28.f; T.A.Vel = {0, 0, 28.f};
		if (!bAir) { T.Claws[0].Stance = EStance::Ground; T.Claws[0].Clock = 2.f; } B.X[size_t(Man)] = At.X; B.Z[size_t(Man)] = At.Z; B.Y[size_t(Man)] = At.Y; bool bAsked = false, bDone = false;
		T.World.Man = [&](const FVec& Spot, float R, int, FVec& Out) { if (B.Dead[size_t(Man)] > 0.f || std::hypot(Spot.X - At.X, Spot.Z - At.Z) > R) return false; Out = At + FVec{0, 1.1f, 0}; return true; };
		T.World.Strike = [&](float X, float Z, float, float R, float, float D, float, bool, int) { if (D < 2.f) return 0; bDone = true; const FVec M = T.Claws[0].Body.Mouth(); const float Off = std::hypot(X - At.X, Z - At.Z); if (Off > R || std::fabs(M.Y - At.Y) > 4.f) return 0; Widest = std::max(Widest, Off); B.Dead[size_t(Man)] = 0.01f; return 1; };
		for (int F = 0; F < 60 * 7; ++F)
		{
			const FVec To = At - T.A.Pos; In.WantYaw = std::atan2(To.X, To.Z); In.WantPitch = bAir && !bAsked ? -0.1f : 0.f; In.bAt = true; In.At = At; In.bBite = !bAsked && (bAir ? std::hypot(To.X, To.Z) < 68.f : F > 60); bAsked |= In.bBite; T.Step(Dt, Both);
		}
		Hits += B.Dead[size_t(Man)] > 0.f; Wrong += !bDone; Check(T.bAbove && T.bSound, "went into the ground after a man"); Check(!bAir || T.Claws[0].Flies(), "did not fly on after a man");
	}
	std::printf("  bites %s: %d of %d men taken, the jaws at most %.1f m off\n", bAir ? "from the air" : "on the ground", Hits, Tries, Widest); Check(Hits >= Tries - 1, "bites miss the man they are aimed at");
}
// Flies low over one man, takes him in its claws, carries him up and lets him go over a crowd. K also tries the men who stand off to one side.
static void Snatch(FBeastRig* Rigs, int S, float Hz)
{
	int Took = 0, Fell = 0, Under = 0, Lost = 0; float Loose = 0, Highest = 0, Leap = 0; const int Tries = 8; for (int K = 0; K < Tries; ++K)
	{
		FStage T(Rigs, 0.04f); FBattle& B = *T.Battle; FClawInput In, Away; In.bOwn = In.bPlayer = Away.bOwn = true; const FClawInput* Both[2]; Both[S] = &In; Both[1 - S] = &Away; FDragon& D = *T.Dragons[S]; FClaws& C = T.Claws[S]; T.Dragons[1 - S]->Pos = {-700, 200, 0}; const float Side = 0.10f * float(K - 4), Dt = 1 / Hz;
		std::vector<int> Foes; for (int I = 0; I < B.Count; ++I) { B.X[size_t(I)] = -500.f; B.Z[size_t(I)] = 700.f; if (B.Side[size_t(I)] != S) Foes.push_back(I); }
		const FVec Here{150, 0, 260}; FVec At{Here.X + std::sin(Side) * 95.f, 0, Here.Z + std::cos(Side) * 95.f}; At.Y = HeightAt(At.X, At.Z); const int Man = Foes[0]; auto Stand = [&](int I, float X, float Z) { B.X[size_t(I)] = X; B.Z[size_t(I)] = Z; B.Y[size_t(I)] = HeightAt(X, Z); }; Stand(Man, At.X, At.Z);
		D.Pos = Here; D.Pos.Y = HeightAt(Here.X, Here.Z) + 32.f; D.Yaw = Side; D.Speed = 28.f; D.Vel = {0, 0, 28.f}; bool bAsked = false, bLet = false; int Held = -1; float When = 0; FVec Was; const int Before = B.Alive[1 - S];
		for (int F = 0; F < int(16 * Hz); ++F)
		{
			const FVec To = At - D.Pos; In.WantYaw = bAsked ? D.Yaw : std::atan2(To.X, To.Z); In.WantPitch = C.Carrying() ? 0.25f : -0.1f; In.bAt = true; In.At = At; In.bClaw = !bAsked && std::hypot(To.X, To.Z) < 70.f; bAsked |= In.bClaw;
			if (Held >= 0 && !bLet && F * Dt > When + 4.f) { In.bClaw = bLet = true; Highest = std::max(Highest, B.Y[size_t(Held)] - HeightAt(B.X[size_t(Held)], B.Z[size_t(Held)])); const FVec P{B.X[size_t(Held)], 0, B.Z[size_t(Held)]}; const float High = B.Y[size_t(Held)] - HeightAt(P.X, P.Z), Flight = 0.95f * (D.Vel.Y + std::sqrt(D.Vel.Y * D.Vel.Y + 2.f * Gravity * High)) / Gravity; for (int N = 1; N < std::min(int(Foes.size()), 401); ++N) Stand(Foes[size_t(N)], P.X + D.Vel.X * Flight + 1.2f * float(N % 20 - 10), P.Z + D.Vel.Z * Flight + 1.2f * float(N / 20 - 10)); }
			T.Step(Dt, Both); B.Step(Dt); B.Events.clear(); if (Held < 0) for (int L = 0; L < 4; ++L) if (C.Carried(L) >= 0) { Held = C.Carried(L); When = F * Dt; Was = {B.X[size_t(Held)], B.Y[size_t(Held)], B.Z[size_t(Held)]}; }
			if (Held >= 0 && !bLet) for (int L = 0; L < 4; ++L) if (C.Carried(L) == Held)
			{
				const FVec P{B.X[size_t(Held)], B.Y[size_t(Held)], B.Z[size_t(Held)]}; Leap = std::max(Leap, (P - Was - D.Vel * Dt).Length()); Was = P; if (F * Dt > When + 0.4f) Loose = std::max(Loose, (P - C.Body.Talon(L)).Length()); if (!B.Aloft(Held)) ++Lost;
				float M[17 * 12]; if (!B.PoseClimber(Held, M, 1.f)) ++Lost; else for (int J = 0; J < 17 * 3; ++J) { const float* R = M + 4 * J; if (std::fabs(R[0] * R[0] + R[1] * R[1] + R[2] * R[2] - 1.f) > 0.01f || std::fabs(R[3]) > 3.f) ++Lost; }
			}
		}
		if (Held >= 0) { ++Took; Fell += bLet && !B.Aloft(Held) && B.Dead[size_t(Held)] > 0.f && B.Y[size_t(Held)] < HeightAt(B.X[size_t(Held)], B.Z[size_t(Held)]) + 0.5f; Under += std::max(0, Before - B.Alive[1 - S] - 1); } Check(T.bAbove && T.bSound && T.bRoom, "the body broke or hit the ground after a man");
	}
	std::printf("  dragon %d, %3.0f Hz, claws at men: %d of %d taken, held within %.2f m of the talons, up to %.0f m; %d of them fell dead and struck down %d below; largest jerk %.2f m\n", S, Hz, Took, Tries, Loose, Highest, Fell, Under, Leap); Check(Took >= Tries - 1, "the claws miss the man they are aimed at"); Check(!Lost && Loose < 0.1f, "a man is not in the claws that hold him"); Check(Highest > 15.f, "did not carry him up"); Check(Fell == Took, "a man let go high up did not fall to his death"); Check(Under > 0, "he fell on nobody"); Check(Leap < 1.6f, "he jumps into the claws");
}
// Rakes another dragon in passing, and swipes at men and at a dragon on the ground.
static void Rake(FBeastRig* Rigs, int S, bool bLed, float Hz)
{
	int Hits = 0, Early = 0, Most = 0, Across = 0; float Took = 0, Off = 0; const int Tries = 9; const float Dt = 1 / Hz; for (int K = 0; K < Tries * 3; ++K)
	{
		FStage T(Rigs, 0.04f); FClawInput In, Foe; In.bOwn = In.bPlayer = Foe.bOwn = true; const FClawInput* Both[2]; Both[S] = &In; Both[1 - S] = &Foe; FDragon &D = *T.Dragons[S], &E = *T.Dragons[1 - S]; const bool bEarly = K / Tries == 1, bAcross = K / Tries == 2; D.Pos = {150, 150, -150}; D.Yaw = 0; E.Pos = {150 + 4.f * float(K % Tries - 4), 150 + 3.f * float(K % 3 - 1), 60}; E.Yaw = Foe.WantYaw = bAcross ? 2.8f : 3.1416f; T.Claws[1 - S].bLed = bLed; bool bAsked = false; const float Was = E.Health; int Seen = 0;
		for (int F = 0; F < int(6 * Hz); ++F)
		{
			const FVec To = E.Pos - D.Pos; In.WantYaw = bAsked ? D.Yaw : std::atan2(To.X, To.Z); In.WantPitch = std::atan2(To.Y, std::hypot(To.X, To.Z)); In.bClaw = !bAsked && To.Length() < (bEarly ? 190.f : 60.f); bAsked |= In.bClaw; T.Step(Dt, Both);
			if (const int N = T.Count(S, EClawEvent::Rake); N > Seen) { Seen = N; float Best = 1e9f; for (int L = 0; L < 4 && L < int(Rigs[S].Legs.size()); ++L) if (!Rigs[S].Legs[size_t(L)].bFore) for (size_t J = 0; J < Rigs[1 - S].Joints.size(); ++J) Best = std::min(Best, (T.Claws[S].Body.Talon(L) - T.Claws[1 - S].Body.Joint(int(J))).Length()); Off = std::max(Off, Best); }
		}
		Most = std::max(Most, Seen); if (bEarly) Early += Seen > 0; else if (bAcross) Across += Seen > 0; else { Hits += Seen > 0; Took += Was - E.Health; } Check(T.bSound && T.bAbove && T.bRoom, "the body broke in passing"); Check(T.Claws[1 - S].Flies(), "a rake held the other dragon");
	}
	std::printf("  dragon %d, %3.0f Hz, claws at a %sdragon in flight: %d of %d hit, %.0f health each, talons within %.1f m of it; %d far too early; %d of %d that cross at an angle\n", S, Hz, bLed ? "led " : "", Hits, Tries, Took / std::max(1, Hits), Off, Early, Across, Tries); Check(Hits >= Tries - 1, "well timed claws miss"); Check(Early == 0, "claws reach too far"); Check(Most <= 2, "one foot hit twice"); Check(Off < 9.f, "clawed what the feet were not on");
}
static void Swipe(FBeastRig* Rigs, int S, float Hz)
{
	int Hits = 0, Foes = 0, Slain = 0; float Far = 0, Slip = 0; const int Tries = 8; const float Dt = 1 / Hz, L = Rigs[S].Long; for (int K = 0; K < Tries * 2; ++K)
	{
		FStage T(Rigs, 0.04f); FBattle& B = *T.Battle; FClawInput In, Foe; In.bOwn = In.bPlayer = Foe.bOwn = true; const FClawInput* Both[2]; Both[S] = &In; Both[1 - S] = &Foe; FDragon &D = *T.Dragons[S], &E = *T.Dragons[1 - S]; const bool bDragon = K >= Tries; const float Side = 0.13f * float(K % Tries - 4) + 0.02f; for (int I = 0; I < B.Count; ++I) { B.X[size_t(I)] = -500.f; B.Z[size_t(I)] = 700.f; }
		auto Put = [&](FDragon& Q, int Who, float X, float Z, float Yaw) { Q.Pos = {X, HeightAt(X, Z) + Rigs[Who].Stand, Z}; Q.Yaw = Yaw; Q.Pitch = 0; Q.Speed = 0; Q.Vel = {}; T.Claws[Who].Stance = EStance::Ground; T.Claws[Who].Clock = 2.f; }; Put(D, S, 150, 340, 0); const float Away = L * (0.27f + 0.015f * float(K % Tries)); FVec At{150 + std::sin(Side) * Away, 0, 340 + std::cos(Side) * Away}; if (bDragon) { Foe.WantYaw = 1.57f; Put(E, 1 - S, 150 + std::sin(Side) * L * 0.5f, 340 + std::cos(Side) * L * 0.5f, 1.57f); At = E.Pos; } else E.Pos = {-700, 200, 0}; At.Y = HeightAt(At.X, At.Z) + 1.f;
		int N = 0; for (int I = 0; I < B.Count && !bDragon && N < 9; ++I) if (B.Side[size_t(I)] != S) { B.X[size_t(I)] = At.X + 0.9f * float(N % 3 - 1); B.Z[size_t(I)] = At.Z + 0.9f * float(N / 3 - 1); B.Y[size_t(I)] = HeightAt(B.X[size_t(I)], B.Z[size_t(I)]); ++N; }
		B.Step(1e-4f); const int Before = B.Alive[1 - S]; const float Was = E.Health; bool bHit = false; for (int F = 0; F < int(3.5f * Hz); ++F) { In.WantYaw = 0; In.bAt = true; In.At = At; In.bClaw = F == int(1.2f * Hz); T.Step(Dt, Both); bHit |= T.Count(S, EClawEvent::Rake) > 0; if (T.Claws[S].Clawing()) Far = std::max(Far, D.Speed); }
		if (bDragon) { Foes += E.Health < Was - 5.f; } else { Hits += bHit; Slain += Before - B.Alive[1 - S]; } Slip = std::max(Slip, std::hypot(D.Pos.X - 150.f, D.Pos.Z - 340.f)); Check(T.bSound && T.bAbove && T.bRoom, "the body broke in a swipe"); Check(T.Count(S, EClawEvent::Rake) + T.Count(S, EClawEvent::Swipe) > 0, "a swipe did nothing at all"); Check(!T.Claws[S].Clawing() && T.Claws[S].Stance == EStance::Ground, "a swipe did not end");
	}
	std::printf("  dragon %d, %3.0f Hz, claws on the ground: %d of %d at men hit and killed %d, %d of %d at a dragon; stepped %.1f m at most\n", S, Hz, Hits, Tries, Slain, Foes, Tries, Slip); Check(Hits >= Tries - 1, "a swipe misses the men in front"); Check(Foes >= Tries - 2, "a swipe misses the dragon in front"); Check(Slip < L * 0.4f, "a swipe carries it too far");
}
// Two dragons pass each other. Bitten as they meet, the jaws must be on the other one, and the neck first if it is in reach; bitten far too early, on nothing.
static void Pass(FBeastRig* Rigs, bool bLed = false)
{
	int Caught = 0, Necks = 0, Early = 0; const int Tries = 9; for (int K = 0; K < Tries * 2; ++K)
	{
		FStage T(Rigs); FClawInput In[2]; In[0].bOwn = In[0].bPlayer = In[1].bOwn = true; const FClawInput* Both[2] = {&In[0], &In[1]}; const bool bEarly = K >= Tries; const float Dt = 1 / 60.f, Aside = 4.f * float(K % Tries - 4), Up = 3.f * float(K % 3 - 1); T.A.Pos = {150, 150, 240}; T.A.Yaw = 0; T.B.Pos = {150 + Aside, 150 + Up, 450}; T.B.Yaw = 3.1416f; bool bAsked = false; float Off = 1e9f; T.Claws[1].bLed = bLed;
		for (int F = 0; F < 60 * 6; ++F)
		{
			const FVec To = T.B.Pos - T.A.Pos; const float Far = To.Length(); In[0].WantYaw = bAsked ? T.A.Yaw : std::atan2(To.X, To.Z); In[0].WantPitch = std::atan2(To.Y, std::hypot(To.X, To.Z)); In[1].WantYaw = 3.1416f; In[0].bBite = !bAsked && Far < (bEarly ? 190.f : 62.f); bAsked |= In[0].bBite; T.Step(Dt, Both); const FClaws& C = T.Claws[0];
			if (T.Count(0, EClawEvent::Bite) && Off > 1e8f) { Off = (C.Body.Mouth() - T.Claws[1].Body.Joint(C.Gripped())).Length(); for (const int J : Rigs[1].Neck) Necks += C.Gripped() == J; if (!bEarly) ++Caught; else ++Early; Check(Off < Rigs[1].Long * 0.06f + Rigs[0].Long * 0.07f + 1.5f, "bit what the jaws were not on"); }
		}
		Check(T.bRoom, "a wing or the tail left the space it is drawn in"); Check(T.bSound && T.bClear, "the body broke in passing"); Check(!bLed || !T.Count(0, EClawEvent::LetGo), "held a dragon that the story flies");
	}
	std::printf("  passing dragons: %d of %d bitten in time, %d of them by the neck; %d of %d bitten far too early\n", Caught, Tries, Necks, Early, Tries); Check(Caught >= Tries - 2 && Necks * 2 >= Caught, "a well timed bite misses"); Check(Early == 0, "a bite reaches too far");
}
// Four minutes of dragons that fly themselves: the fire must land on men.
static void Fire(FBeastRig* Rigs)
{
	FStage T(Rigs); const FClawInput* None[2] = {}; T.Battle->Time = 60.f; int On = 0, All = 0; const float Dt = 1 / 30.f; for (int F = 0; F < 30 * 240; ++F)
	{
		T.Battle->Step(Dt); T.Battle->Events.clear(); T.Step(Dt, None); for (int S = 0; S < 2; ++S) if (T.Claws[S].Flies() && T.Dragons[S]->bBreathing && T.Dragons[S]->bScorching && !T.Dragons[S]->Fighting()) { ++All; bool bMen = false; T.Battle->Near(T.Dragons[S]->Hit.X, T.Dragons[S]->Hit.Z, 9.f, [&](int K, float) { bMen |= T.Battle->Side[size_t(K)] != S; }); On += bMen; }
	}
	std::printf("  fire on the ground: %.0f%% of it among the enemy, %d killed\n", 100.f * On / std::max(1, All), T.A.FireKills + T.B.FireKills); Check(All > 30 && On > All * 0.7f, "the fire falls on empty ground");
}
static void Bolt(FBeastRig* Rigs)
{
	FStage T(Rigs); FClawInput In; In.bOwn = true; const FClawInput* Both[2] = {&In, &In}; for (int F = 0; F < 60; ++F) T.Step(1 / 60.f, Both); const float Was = T.A.Health; T.A.Pierce(20.f, T.A.Pos + FVec{12 * std::cos(T.A.Yaw), 0, -12 * std::sin(T.A.Yaw)}, {std::cos(T.A.Yaw), 0.3f, -std::sin(T.A.Yaw)}, true); float Roll = 0; for (int F = 0; F < 60; ++F) { T.Step(1 / 60.f, Both); Roll = std::max(Roll, std::fabs(T.A.Roll)); }
	std::printf("  a bolt in the wing: %.0f health, rolled %.2f\n", Was - T.A.Health, Roll); Check(T.A.Health < Was - 19.f && T.Count(0, EClawEvent::Pierced) == 1 && Roll > 0.15f, "a bolt did nothing"); Check(T.bRoom, "a wing or the tail left the space it is drawn in"); Check(T.bSound, "the body broke");
}
// The nine-phase siege flies its dragons itself: they must stay above the roofs and turn as heavy animals do.
static void Story()
{
	auto B = std::make_unique<FBattle>(948u); FDragon A(0), R(1); FSiege S(*B, 0, &A, &R); const FDragon* D[2] = {&A, &R}; float Least = 1e9f, Snap = 0, Was[2] = {}; FVec At[2]; float Low[3] = {}; const float Dt = 1 / 30.f;
	for (int F = 0; F < 30 * 900 && !S.Done; ++F)
	{
		B->Step(Dt); B->Events.clear(); for (int I = 0; I < 2; ++I) if (S.Sky[size_t(I)].Flying && B->Time > 1.f)
		{
			const FVec P = D[I]->Pos; if ((P - At[I]).Length() < 3.f) Snap = std::max(Snap, std::fabs(D[I]->Roll - Was[I]) / Dt); At[I] = P; Was[I] = D[I]->Roll; const FVec Out{std::cos(D[I]->Yaw), 0, -std::sin(D[I]->Yaw)};
			for (const float Reach : {-0.8f, -0.4f, 0.f, 0.4f, 0.8f}) { const float X = P.X + Out.X * 23.f * Reach, Z = P.Z + Out.Z * 23.f * Reach, Roof = std::max(HeightAt(X, Z), Town::RoofAt(X, Z) - 3.f); if (P.Y - Roof < Least) { Least = P.Y - Roof; Low[0] = X; Low[1] = float(S.Stage); Low[2] = Z; } }
		}
	}
	std::printf("  the siege's own dragons: never less than %.1f m over a roof (stage %.0f, %.0f %.0f), lean by at most %.1f radians a second\n", Least, Low[1], Low[0], Low[2], Snap); Check(S.Done, "the siege did not end"); Check(Least > 9.f, "the story flies a dragon into a house"); Check(Snap < 1.2f, "a dragon of the story turns over in one jump");
}
// Men are lifted out of a battle that goes on around them, carried and dropped. Nobody may be left hanging, and in the siege, whose men follow
// their jobs step by step, nobody who fell may walk on.
static void Lifted(bool bSiege)
{
	auto B = std::make_unique<FBattle>(948u, bSiege ? 1.f : 0.25f); FDragon A(0), R(1); std::unique_ptr<FSiege> S; if (bSiege) S = std::make_unique<FSiege>(*B, 0, &A, &R); FRandom Dice(5); const float Dt = 1 / 30.f; int Up = 0, Lost = 0, Alive = 0, Walked = 0, Moved = 0, Last = -1; FVec At; float Held = 0, Dropped = 0; std::vector<int> Gone;
	for (int F = 0; F < 30 * 420; ++F)
	{
		B->Step(Dt); B->Events.clear();
		if (Last >= 0 && B->Aloft(Last))
		{
			if (Held > 0.f) { At = At + FVec{4, 9, 6} * Dt; if (!B->Carry(Last, At, {4, 9, 6}, 1.f, Dt)) ++Lost; Held -= Dt; if (Held <= 0.f) { B->Drop(Last, {4, 9, 6}, true); Dropped = 0.f; } if (B->Y[size_t(Last)] < At.Y - 1.5f) ++Moved; }
			else if ((Dropped += Dt) > 12.f) { ++Lost; Last = -1; }
		}
		else if (Last >= 0) { if (B->Dead[size_t(Last)] <= 0.f) ++Alive; else Gone.push_back(Last); Last = -1; }
		else if (F % 45 == 0) { const int I = int(Dice.Next() * float(B->Count)); if (B->Dead[size_t(I)] > 0.f || B->Out[size_t(I)]) continue; At = B->Stands(I) + FVec{0, 1.2f, 0}; Last = B->Snatch(At, 2.f, 1 - B->Side[size_t(I)]); if (Last >= 0) { ++Up; Held = 2.5f; } }
	}
	for (const int I : Gone) Walked += B->Dead[size_t(I)] <= 0.f; std::array<int, 2> Count{}; for (int I = 0; I < B->Count; ++I) Count[B->Side[size_t(I)]] += B->Dead[size_t(I)] <= 0.f && !B->Out[size_t(I)];
	std::printf("  %d men lifted out of the %s: %d fell dead, %d lived\n", Up, bSiege ? "siege" : "battle", int(Gone.size()), Alive); Check(Up > 30, "nobody could be lifted"); Check(!Lost && !Moved, "a man was lost in the air"); Check(!Walked && Alive == 0, "a man walked on after a deep fall"); Check(bSiege || (Count[0] == B->Alive[0] && Count[1] == B->Alive[1]), "the count of the living is wrong");
}
int main(int Count, char** Words)
{
	std::setvbuf(stdout, nullptr, _IOLBF, 0); const bool bSiege = Count > 2 && !std::strcmp(Words[2], "siege"), bClaws = Count > 2 && !std::strcmp(Words[2], "claws"); Town::SelectSiege(bSiege); if (bSiege) Story(); Lifted(bSiege);
	const std::string Folder = std::string(Count > 1 ? Words[1] : "unreal/Strand/Content/StrandData") + "/";
	for (const bool bWingsOnly : {false, true})
	{
		FBeastRig Rigs[2]; if (!Read(Folder + "dragon_pale", bWingsOnly, Rigs[0]) || !Read(Folder + "dragon_rust", bWingsOnly, Rigs[1])) { std::printf("cannot read the dragons in %s\n", Folder.c_str()); return 1; }
		if (!bWingsOnly && !bClaws)
		{
			for (const auto& Rig : Rigs) for (int Hz : {24, 60, 144, 0}) TailMotion(Rig, Hz);
			FoldedWing(Rigs[0], Folder + "dragon_pale_wingskin.smesh"); FoldedWing(Rigs[1], Folder + "dragon_rust_wingskin.smesh");
		}
		std::printf("%d and %d joints, %s\n", int(Rigs[0].Joints.size()), int(Rigs[1].Joints.size()), Rigs[0].bWingWalk ? "walking on their wings" : "on four legs"); if (bSiege) { Men(Rigs, false); Men(Rigs, true); Pass(Rigs, true); for (int S = 0; S < 2; ++S) { Snatch(Rigs, S, 60.f); Rake(Rigs, S, true, 60.f); } Streets(Rigs, 0); if (Rigs[0].bWingWalk && !bWingsOnly) break; continue; } for (const float Hz : {30.f, 60.f, 144.f}) { if (!bClaws) { Tread(Rigs, Hz); Air(Rigs, Hz); } for (int S = 0; S < 2; ++S) { Snatch(Rigs, S, Hz); Rake(Rigs, S, false, Hz); Swipe(Rigs, S, Hz); } } if (bClaws) { if (Rigs[0].bWingWalk && !bWingsOnly) break; continue; } Bolt(Rigs); Men(Rigs, false); Men(Rigs, true); Pass(Rigs); Streets(Rigs, 0); Streets(Rigs, 1); Fire(Rigs); Minds(Rigs); if (Rigs[0].bWingWalk && !bWingsOnly) break;
	}
	std::printf(Failed ? "%d checks failed\n" : "all good\n", Failed); return Failed ? 1 : 0;
}
