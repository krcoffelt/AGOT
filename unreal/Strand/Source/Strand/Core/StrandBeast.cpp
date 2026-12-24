#include "StrandBeast.h"
#include <sstream>

namespace Strand
{
namespace
{
constexpr float Tau = 6.2831853f;
const FVec AcrossX{1, 0, 0}, UpY{0, 1, 0}, AlongZ{0, 0, 1};
FVec Cross(const FVec& A, const FVec& B) { return {A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X}; }
FVec Mid(const FVec& A, const FVec& B, float T) { return A + (B - A) * T; }
float Sat(float V) { return std::clamp(V, 0.f, 1.f); }
float Ease(float T) { T = Sat(T); return T * T * (3.f - 2.f * T); }
float Near(float Rate, float Dt) { return 1.f - std::exp(-Rate * Dt); }
FQuatf4 operator*(const FQuatf4& A, const FQuatf4& B) { return {A.W * B.X + A.X * B.W + A.Y * B.Z - A.Z * B.Y, A.W * B.Y - A.X * B.Z + A.Y * B.W + A.Z * B.X, A.W * B.Z + A.X * B.Y - A.Y * B.X + A.Z * B.W, A.W * B.W - A.X * B.X - A.Y * B.Y - A.Z * B.Z}; }
FQuatf4 Back(const FQuatf4& Q) { return {-Q.X, -Q.Y, -Q.Z, Q.W}; }
FQuatf4 Even(const FQuatf4& Q) { const float L = 1.f / std::sqrt(std::max(1e-12f, Q.X * Q.X + Q.Y * Q.Y + Q.Z * Q.Z + Q.W * Q.W)); return {Q.X * L, Q.Y * L, Q.Z * L, Q.W * L}; }
FVec Spin(const FQuatf4& Q, const FVec& V) { const FVec U{Q.X, Q.Y, Q.Z}, T = Cross(U, V) * 2.f; return V + T * Q.W + Cross(U, T); }
FQuatf4 About(const FVec& Axis, float Angle) { const float S = std::sin(Angle * 0.5f); return {Axis.X * S, Axis.Y * S, Axis.Z * S, std::cos(Angle * 0.5f)}; }
FQuatf4 Mixed(const FQuatf4& A, const FQuatf4& B, float T) { const float D = A.X * B.X + A.Y * B.Y + A.Z * B.Z + A.W * B.W, S = D < 0.f ? -T : T, R = 1.f - T; return Even({A.X * R + B.X * S, A.Y * R + B.Y * S, A.Z * R + B.Z * S, A.W * R + B.W * S}); }
// the shortest turn that takes one direction to another, by at most Most radians
FQuatf4 Between(const FVec& From, const FVec& To, float Most = 9.f)
{
	const FVec A = From.Unit(), B = To.Unit(), C = Cross(A, B); const float D = std::clamp(A.Dot(B), -1.f, 1.f), S = C.Length(); if (S < 1e-5f) return D > 0.f ? FQuatf4{} : About(std::fabs(A.X) < 0.8f ? Cross(A, AcrossX).Unit() : UpY, std::min(Most, 3.1416f));
	return About(C * (1.f / S), std::min(Most, std::atan2(S, D)));
}
FQuatf4 FromRows(const float* M)      // the turning part of a three by four matrix
{
	const float A = M[0], E = M[5], I = M[10], T = A + E + I; FQuatf4 Q;
	if (T > 0.f) { const float S = std::sqrt(T + 1.f) * 2.f; Q = {(M[9] - M[6]) / S, (M[2] - M[8]) / S, (M[4] - M[1]) / S, 0.25f * S}; }
	else if (A > E && A > I) { const float S = std::sqrt(1.f + A - E - I) * 2.f; Q = {0.25f * S, (M[1] + M[4]) / S, (M[2] + M[8]) / S, (M[9] - M[6]) / S}; }
	else if (E > I) { const float S = std::sqrt(1.f + E - A - I) * 2.f; Q = {(M[1] + M[4]) / S, 0.25f * S, (M[6] + M[9]) / S, (M[2] - M[8]) / S}; }
	else { const float S = std::sqrt(1.f + I - A - E) * 2.f; Q = {(M[2] + M[8]) / S, (M[6] + M[9]) / S, 0.25f * S, (M[4] - M[1]) / S}; }
	return Even(Q);
}
}

FAxes Facing(float Yaw, float Pitch, float Roll)
{
	FAxes A; A.Z = Heading(Yaw, Pitch); const FVec Left{std::cos(Yaw), 0.f, -std::sin(Yaw)}, Up = Cross(A.Z, Left); A.Y = Up * std::cos(Roll) - Left * std::sin(Roll); A.X = Cross(A.Y, A.Z); return A;
}

// ---------------------------------------------------------------- the skeleton
bool FBeastRig::Load(const std::string& Bones, const std::vector<FBeastClip>& InClips, const float* Rows, int RowCount, int JointCount)
{
	Joints.clear(); Tail.clear(); Neck.clear(); Legs.assign(4, {}); Wings = {}; Part.clear(); Clips = InClips; Wings[1].Side = -1.f; std::istringstream File(Bones); std::string Line; enum { Trunk, Leg, Wing, Front };
	while (std::getline(File, Line))
	{
		std::istringstream In(Line); std::string Name, Kind; if (!(In >> Name)) continue;
		if (Name == "mouth") { In >> Mouth.X >> Mouth.Y >> Mouth.Z; continue; } if (Name == "saddle") { In >> Saddle.X >> Saddle.Y >> Saddle.Z; continue; } if (Name == "stand") { In >> Stand; continue; } if (Name == "long") { In >> Long; continue; }
		FBeastJoint J; J.Name = Name; int Number = 0; const int I = int(Joints.size()); if (!(In >> J.Parent >> J.Rest.X >> J.Rest.Y >> J.Rest.Z >> Kind >> Number) || J.Parent >= I) return false; uint8_t P = J.Parent >= 0 ? Part[size_t(J.Parent)] : uint8_t(Trunk);
		if (Kind == "root") Root = I; else if (Kind == "hips") Hips = I; else if (Kind == "chest") Chest = I; else if (Kind == "head") { Head = I; P = Front; } else if (Kind == "jaw") { Jaw = I; P = Front; } else if (Kind == "tail") Tail.push_back(I); else if (Kind == "neck") { Neck.push_back(I); P = Front; }
		else if (Number >= 0 && Number < 4 && (Kind == "hip" || Kind == "knee" || Kind == "foot")) { P = Leg; FLeg& L = Legs[size_t(Number)]; (Kind == "hip" ? L.Hip : Kind == "knee" ? L.Knee : L.Foot) = I; L.Side = Number & 1 ? -1.f : 1.f; L.bFore = Number < 2; }
		else if (Number >= 0 && Number < 2 && (Kind == "arm" || Kind == "fore" || Kind == "hand")) { P = Wing; FWingBones& W = Wings[size_t(Number)]; (Kind == "arm" ? W.Arm : Kind == "fore" ? W.Fore : W.Hand) = I; }
		else if (Number >= 0 && Number < 20 && (Kind == "finger" || Kind == "tip")) { P = Wing; FWingBones& W = Wings[size_t(Number / 10)]; (Kind == "finger" ? W.Fingers : W.Tips).push_back(I); }
		Joints.push_back(J); Part.push_back(P);
	}
	Legs.erase(std::remove_if(Legs.begin(), Legs.end(), [](const FLeg& L) { return L.Hip < 0 || L.Knee < 0 || L.Foot < 0; }), Legs.end());
	const int N = int(Joints.size()); if (!N || N != JointCount || Tail.size() < 2 || Neck.size() < 2 || Wings[0].Hand < 0 || Wings[1].Hand < 0 || !Clip("Glide") || !Clip("Idle")) return false;
	// turn the finished skinning matrices back into how each bone is turned against its parent
	Turns.resize(size_t(RowCount) * N); Roots.resize(size_t(RowCount)); std::vector<FQuatf4> World; World.resize(size_t(N));
	for (int R = 0; R < RowCount; ++R)
	{
		for (int I = 0; I < N; ++I) { const float* M = Rows + (size_t(R) * N + I) * 12; World[size_t(I)] = FromRows(M); const int P = Joints[size_t(I)].Parent; Turns[size_t(R) * N + I] = P < 0 ? World[size_t(I)] : Even(Back(World[size_t(P)]) * World[size_t(I)]); if (I == Root) Roots[size_t(R)] = Spin(World[size_t(I)], Joints[size_t(I)].Rest) + FVec{M[3], M[7], M[11]}; }
	}
	return true;
}
const FBeastClip* FBeastRig::Clip(const char* Name) const { for (const FBeastClip& C : Clips) if (C.Name == Name) return &C; return nullptr; }

// ---------------------------------------------------------------- the body
void FBeastBody::Reset(const FBeastRig* InRig, float Length)
{
	Rig = InRig; Size = Length / Rig->Long; const size_t N = Rig->Joints.size(); Local.assign(N, {}); Turn.assign(N, {}); Place.assign(N, {}); Out.assign(N * 12, 0.f); Feet.assign(Rig->Legs.size(), {}); LegSwing.assign(Rig->Legs.size(), {}); LegSpread = LegSwing; Footfalls.clear();
	Links.clear(); for (size_t I = 1; I < Rig->Tail.size(); ++I) Links.push_back((Rig->Joints[size_t(Rig->Tail[I])].Rest - Rig->Joints[size_t(Rig->Tail[I - 1])].Rest).Length() * Size); Links.push_back(Links.back()); Bead.assign(Links.size() + 1, {}); WasBead = Bead;
	// how it stands: the first row of Idle gives each foot its home under the body
	const FBeastClip& Idle = *Rig->Clip("Idle"); const size_t Row = size_t(Idle.First); for (size_t I = 0; I < N; ++I) Local[I] = Rig->Turns[Row * N + I]; RootAt = Rig->Roots[Row]; Forward(); Home.clear(); HomeTurn.clear(); for (const FBeastRig::FLeg& L : Rig->Legs) { Home.push_back(Place[size_t(L.Foot)]); HomeTurn.push_back(Turn[size_t(L.Foot)]); }
	NeckYaw = NeckPitch = HeadYaw = HeadPitch = JawAt = Squat = Sway = Twist = {}; for (int S = 0; S < 2; ++S) { Tip[S] = Wrist[S] = Lift[S] = {}; HandWas[S] = 0.f; } Shove = WasVel = Pull = {}; Clock = Gait = FlyRow = FlyMix = DiveMix = FireMix = Grab = 0.f; bFresh = true;
}
void FBeastBody::Forward(int From)
{
	for (size_t I = size_t(From); I < Local.size(); ++I) { const int P = Rig->Joints[I].Parent; if (P < 0) { Turn[I] = Local[I]; Place[I] = RootAt; } else { Turn[I] = Turn[size_t(P)] * Local[I]; Place[I] = Place[size_t(P)] + Spin(Turn[size_t(P)], Rig->Joints[I].Rest - Rig->Joints[size_t(P)].Rest); } }
}
void FBeastBody::Bend(int Joint, const FVec& Axis, float Angle) { if (Joint >= 0) Local[size_t(Joint)] = About(Axis, Angle) * Local[size_t(Joint)]; }
// turns a joint in place so that what pointed one way points another
void FBeastBody::Aim(int Joint, const FVec& Was, const FVec& Now, float Most)
{
	const size_t I = size_t(Joint); const int P = Rig->Joints[I].Parent; const FQuatf4 New = Between(Was, Now, Most) * Turn[I]; Local[I] = Even(P < 0 ? New : Back(Turn[size_t(P)]) * New); Forward(Joint);
}
FVec FBeastBody::Up(int Joint, const FVec& V) const { return Frame.Out(Spin(Turn[size_t(Joint)], V)); }

void FBeastBody::Blend(float Dt, const FBeastWish& W)
{
	const size_t N = Local.size(); auto Row = [&](const FBeastClip& C, float T) { return C.First + (C.Last - C.First) * Sat(T); }; auto Turned = [&](float At, size_t I) { const size_t A = size_t(At), B = std::min(A + 1, Rig->Roots.size() - 1); return Mixed(Rig->Turns[A * N + I], Rig->Turns[B * N + I], At - float(A)); };
	const FBeastClip &Glide = *Rig->Clip("Glide"), &Idle = *Rig->Clip("Idle"), *FlyC = Rig->Clip("Fly"), *DiveC = Rig->Clip("Dive"), *FireC = Rig->Clip("Breathe"); const FBeastClip &Fly = FlyC ? *FlyC : Glide, &Dive = DiveC ? *DiveC : Glide, &Fire = FireC ? *FireC : Glide;
	FlyRow = std::fmod(FlyRow + Dt * (0.66f + W.FlapAmount * 0.6f) * (1.f + W.Beat * 0.45f) / Fly.Seconds, 1.f); FlyMix += (std::max(W.Beat, Sat((W.FlapAmount - 0.35f) * 2.6f)) - FlyMix) * Near(3.5f, Dt); DiveMix += (Sat((-W.Pitch - 0.25f) * 3.f) * (1.f - W.Reach) - DiveMix) * Near(3.f, Dt); FireMix += (Sat(W.Fire) - FireMix) * Near(6.f, Dt);
	auto Loop = [&](const FBeastClip& C) { return Row(C, std::fmod(Clock / C.Seconds, 1.f)); }; const float RG = Loop(Glide), RF = Row(Fly, FlyRow), RD = Loop(Dive), RB = Loop(Fire), RI = Loop(Idle); const float Weight[4] = {W.Ground, std::max(W.Ground, W.Reach), W.Fold, W.Ground};
	for (size_t I = 0; I < N; ++I)
	{
		const float G = Weight[Rig->Part[I]]; FQuatf4 Q; if (G < 0.999f) { Q = Turned(RG, I); if (DiveMix > 0.01f) Q = Mixed(Q, Turned(RD, I), DiveMix); if (FlyMix > 0.01f) Q = Mixed(Q, Turned(RF, I), FlyMix); } if (G > 0.001f) Q = G < 0.999f ? Mixed(Q, Turned(RI, I), Ease(G)) : Turned(RI, I);
		if (FireMix > 0.01f && Rig->Part[I] == 3 && int(I) != Rig->Jaw) Q = Mixed(Q, Turned(RB, I), FireMix * 0.7f); Local[I] = Q;
	}
	auto At = [&](float R) { const size_t A = size_t(R), B = std::min(A + 1, Rig->Roots.size() - 1); return Mid(Rig->Roots[A], Rig->Roots[B], R - float(A)); }; RootAt = Mid(Mid(At(RG), At(RF), FlyMix), At(RI), Ease(W.Ground));
}

// everything that swings on the body: legs in the air, wing tips, neck, jaw
void FBeastBody::Limbs(float Dt, const FBeastWish& W)
{
	const float Air = 1.f - W.Ground, Fast = Sat(W.Vel.Length() / 40.f); const FVec Down = Frame.In({0, -1, 0}); const int Steps = std::max(1, int(std::ceil(Dt * 120.f))); const float H = Dt / Steps; auto Run = [&](FSpring& S, float Goal, float Stiff, float Damp) { for (int K = 0; K < Steps; ++K) S.To(Goal, Stiff, Damp, H); return S.X; };
	const float Heave = std::sin(Tau * FlyRow - 0.9f) * FlyMix, Heavy = std::sqrt(1.f / std::clamp(Size, 0.4f, 2.5f)), Soft = Heavy * Heavy;      // large bodies swing more slowly
	for (size_t L = 0; L < Rig->Legs.size(); ++L)
	{      // each hangs from its hip like a weight: it trails with speed, swings against the body, and is never quite still
		const FBeastRig::FLeg& Leg = Rig->Legs[L]; const float Own = float(L) * 2.3f, Idle = 0.07f * std::sin(Clock * (1.1f + 0.17f * L) + Own) + 0.05f * std::sin(Clock * (2.3f + 0.31f * L) + Own * 1.7f);
		const float Trail = (Leg.bFore ? 0.22f : 0.42f) * Fast * (1.f - W.Reach) * (1.f - 0.7f * W.Beat), Swing = Run(LegSwing[L], Air * std::clamp(Trail - Pull.Z * 0.022f - Down.Z * 0.55f + Heave * 0.13f + Idle - W.Reach * 0.38f, -0.9f, 0.9f), 42.f * Soft, 5.5f * Heavy), Spread = Run(LegSpread[L], Air * std::clamp(Down.X * 0.5f + Pull.X * 0.018f + Leg.Side * (0.10f * W.Reach + 0.04f * Heave), -0.6f, 0.6f), 38.f * Soft, 5.f * Heavy);
		Bend(Leg.Hip, AcrossX, Swing); Bend(Leg.Hip, AlongZ, Spread); Bend(Leg.Knee, AcrossX, -LegSwing[L].V * 0.05f * Air + Air * (Leg.bFore ? -0.25f : 0.2f) * Fast * (1.f - W.Reach)); Bend(Leg.Foot, AcrossX, Air * (0.35f * Fast * (1.f - W.Reach) - LegSwing[L].V * 0.07f - W.Reach * 0.35f));
	}
	for (int S = 0; S < 2; ++S)
	{      // the air loads the wing: tips bend against the stroke, and the wrist gives on the way up
		const FBeastRig::FWingBones& B = Rig->Wings[size_t(S)]; const float Hand = Place[size_t(B.Hand)].Y, Rate = bFresh ? 0.f : std::clamp((Hand - HandWas[S]) / std::max(Dt, 1e-3f), -30.f, 30.f), Open = 1.f - W.Fold; HandWas[S] = Hand; const float Gust = 0.03f * std::sin(Clock * 3.1f + S * 1.9f) + 0.02f * std::sin(Clock * 7.3f + S);
		const float Give = Run(Tip[S], Open * std::clamp(-Rate * 0.021f + Pull.Y * 0.010f + Gust * (1.f + 2.f * Fast) + W.Thrash * 0.30f * std::sin(Clock * 11.f + S * 2.f), -0.42f, 0.55f), 150.f * Soft, 13.f * Heavy), Sweep = Run(Wrist[S], Open * std::clamp(Rate * 0.020f, 0.f, 0.34f), 90.f * Soft, 12.f * Heavy), Raise = Run(Lift[S], Open * (B.Side * std::clamp(-W.YawRate * 0.13f, -0.16f, 0.16f) + W.Crouch * 0.4f + W.Thrash * 0.25f * std::sin(Clock * 6.7f + S * 2.6f)) + W.Fold * std::clamp(-Pull.Y * 0.008f, -0.06f, 0.12f), 60.f * Soft, 10.f * Heavy);
		Bend(B.Arm, AlongZ, B.Side * Raise); Bend(B.Hand, AlongZ, B.Side * Give * 0.55f); Bend(B.Hand, UpY, B.Side * Sweep); Bend(B.Fore, UpY, -B.Side * Sweep * 0.45f); for (const int F : B.Tips) Bend(F, AlongZ, B.Side * Give * 0.75f); for (size_t F = 0; F < B.Fingers.size(); ++F) Bend(B.Fingers[F], AlongZ, B.Side * Give * 0.10f * float(F));
	}
	// the trunk bends into a turn, and the hips follow the chest a moment later
	Bend(Rig->Hips, UpY, Run(Twist, std::clamp(-W.YawRate * (0.14f + 0.12f * W.Ground), -0.3f, 0.3f), 26.f * Soft, 7.f * Heavy)); Bend(Rig->Chest, UpY, -Twist.X * 0.5f);
	// the neck swings toward what it looks at with weight; the head is quicker and makes up the difference
	const FVec Eye = Frame.In(W.Look.Unit()); const float Free = 1.f - 0.6f * W.Limp, Yaw = std::clamp(std::atan2(Eye.X, std::max(Eye.Z, -0.2f)), -1.45f, 1.45f) * Free, Pitch = std::clamp(std::asin(std::clamp(Eye.Y, -1.f, 1.f)), -0.95f, 0.8f) * Free;
	Run(NeckYaw, Yaw * 0.72f + Pull.X * 0.012f, 34.f * Soft, 7.5f * Heavy); Run(NeckPitch, Pitch * 0.62f + Pull.Y * 0.010f - 0.5f * W.Limp, 34.f * Soft, 7.5f * Heavy); Run(HeadYaw, Yaw - NeckYaw.X, 110.f * Soft, 15.f * Heavy); Run(HeadPitch, Pitch - NeckPitch.X, 110.f * Soft, 15.f * Heavy);
	const float Count = float(Rig->Neck.size()), Shake = W.Thrash * std::min(1.f, 20.f / std::max(1.f, Rig->Long * Size) + 0.3f), Beat = Clock * 15.f * Heavy;
	for (size_t K = 0; K < Rig->Neck.size(); ++K)
	{
		const float T = float(K) / (Count - 1.f), S = std::cos(3.1416f * T) * (W.Coil < 0.f ? 0.34f : 0.24f) * -W.Coil * 5.f / (Count - 1.f), Live = 0.018f * std::sin(Clock * 0.9f - T * 2.f) + 0.03f * Heave * std::cos(T * 2.f);
		Bend(Rig->Neck[K], UpY, NeckYaw.X / Count + 0.20f * Shake * std::sin(Beat - T * 2.2f)); Bend(Rig->Neck[K], AcrossX, -(NeckPitch.X / Count + S + Live));
	}
	Bend(Rig->Head, UpY, std::clamp(HeadYaw.X, -0.7f, 0.7f) + 0.25f * Shake * std::sin(Beat - 2.6f)); Bend(Rig->Head, AcrossX, -std::clamp(HeadPitch.X, -0.7f, 0.7f)); Bend(Rig->Head, AlongZ, 0.30f * Shake * std::sin(Beat * 0.63f) - 0.25f * std::clamp(W.Roll, -1.f, 1.f) * Air);
	Bend(Rig->Jaw, AcrossX, 0.72f * std::max(0.f, Run(JawAt, std::max({W.Jaw, Sat(W.Fire) * 0.85f, W.Limp * 0.3f}), 420.f, 34.f)));
}

// the feet: planted until the body has moved on, then lifted, swung ahead and put down on whatever ground is there
void FBeastBody::Walk(float Dt, const FBeastWish& W)
{
	const float Length = Rig->Long * Size, Flat = std::hypot(W.Vel.X, W.Vel.Z); if (W.Ground < 0.02f || !W.GroundAt) { for (FFoot& F : Feet) F = {}; Stride = 0; return; }
	const size_t Count = Feet.size(); std::vector<FVec> Want(Count), Move(Count); float Most = 0; for (size_t L = 0; L < Count; ++L) { FVec P = ToWorld({Home[L].X, 0.f, Home[L].Z}); P.Y = W.GroundAt(P.X, P.Z); Want[L] = P; const float A = P.X - W.Pos.X, B = P.Z - W.Pos.Z; Move[L] = {W.Vel.X + W.YawRate * B, 0.f, W.Vel.Z - W.YawRate * A}; Most = std::max(Most, Move[L].Length()); }
	const float Hurry = Sat((Flat / Length - 0.22f) * 3.2f), Reach = Length * (0.30f + 0.30f * Hurry), Off = 0.34f + 0.14f * Hurry, Rate = std::max(Most / Reach, 0.45f / std::sqrt(Size)), Later[4] = {0.25f + 0.25f * Hurry, 0.75f + 0.25f * Hurry, 0.f, 0.5f}; const bool bMoving = Most > Length * 0.035f; if (bMoving) Gait = std::fmod(Gait + Dt * Rate, 1.f);
	Stride += ((bMoving ? 1.f : 0.f) - Stride) * Near(5.f, Dt); bool bLifted = false; for (const FFoot& F : Feet) bLifted |= F.Swing >= 0.f;
	for (size_t L = 0; L < Count; ++L)
	{
		FFoot& F = Feet[L]; if (F.Rest <= 0.f || W.Ground < 0.6f) { F.At = Want[L]; F.Swing = -1.f; F.Rest = 1.f; continue; }      // still coming down
		const size_t Slot = Rig->Legs[L].bFore ? (Rig->Legs[L].Side > 0.f ? 0 : 1) : (Rig->Legs[L].Side > 0.f ? 2 : 3); const float P = std::fmod(Gait + Later[Slot], 1.f), Astray = (F.At - Want[L]).Length();
		if (F.Swing < 0.f && ((bMoving && P < Off * 0.6f) || (!bMoving && !bLifted && Astray > Length * 0.035f) || Astray > Length * 0.27f)) { F.Swing = 0.f; F.From = F.At; F.Length = bMoving ? Off / Rate : 0.42f * std::sqrt(Size); bLifted = true; }
		if (F.Swing < 0.f) continue;
		F.Swing += Dt / F.Length; const float T = std::min(1.f, F.Swing), E = Ease(T); FVec To = Want[L]; if (bMoving) To = To + Move[L] * (std::max(0.f, 1.f - T) * F.Length + 0.5f * (1.f - Off) / Rate); To.Y = W.GroundAt(To.X, To.Z);
		F.At = Mid(F.From, To, E); F.At.Y = std::max(F.At.Y, W.GroundAt(F.At.X, F.At.Z)) + std::sin(3.1416f * std::pow(T, 0.8f)) * Length * (0.026f + 0.03f * Hurry); if (T >= 1.f) { F.Swing = -1.f; F.At = To; Footfalls.push_back({To, (0.35f + 0.65f * Hurry) * Length / 20.f, int(L)}); }
	}
	const float G = Ease(W.Ground);
	for (size_t L = 0; L < Count; ++L)
	{      // two bones between hip and sole; the knee stays on the side it was
		const FBeastRig::FLeg& Leg = Rig->Legs[L]; const FFoot& F = Feet[L]; const float E = Length * 0.03f; const FVec Slope = FVec{W.GroundAt(F.At.X - E, F.At.Z) - W.GroundAt(F.At.X + E, F.At.Z), 2.f * E, W.GroundAt(F.At.X, F.At.Z - E) - W.GroundAt(F.At.X, F.At.Z + E)}.Unit(), Normal = Frame.In(Slope).Unit();
		const float Roll = F.Swing >= 0.f ? std::sin(3.1416f * std::min(1.f, F.Swing)) : 0.f; const FVec A = Place[size_t(Leg.Hip)], B = Place[size_t(Leg.Knee)], C = Place[size_t(Leg.Foot)]; FVec T = Mid(C, ToModel(F.At) + Normal * Home[L].Y, G); const float One = (B - A).Length(), Two = (C - B).Length(); FVec Way = T - A; const float D = std::clamp(Way.Length(), std::fabs(One - Two) * 1.05f + 0.01f, (One + Two) * 0.998f); Way = Way.Unit(); T = A + Way * D;
		FVec Bow = (B - A) - Way * (B - A).Dot(Way); Bow = Bow.Length() < 0.02f ? Cross(Way, AcrossX) : Bow.Unit(); const float Along = (One * One - Two * Two + D * D) / (2.f * D), Out2 = std::sqrt(std::max(0.f, One * One - Along * Along)); const FVec Knee = A + Way * Along + Bow * Out2;
		Aim(Leg.Hip, B - A, Knee - A); Aim(Leg.Knee, Place[size_t(Leg.Foot)] - Place[size_t(Leg.Knee)], T - Place[size_t(Leg.Knee)]);
		const FQuatf4 Flat2 = Between(UpY, Normal) * About(AcrossX, Roll * 0.7f) * HomeTurn[L]; const size_t I = size_t(Leg.Foot); Turn[I] = Mixed(Turn[I], Flat2, G); Local[I] = Even(Back(Turn[size_t(Rig->Joints[I].Parent)]) * Turn[I]); Forward(Leg.Foot);
	}
}

// brings the mouth to a point by bending the neck, a little at each bone
void FBeastBody::Seize(const FBeastWish& W, float Dt)
{
	Grab += ((W.bGrip ? W.GripPull : 0.f) - Grab) * Near(W.bGrip ? 26.f : 7.f, Dt); if (W.bGrip) GripAt = W.Grip; if (Grab < 0.02f) return; const FVec To = ToModel(GripAt); const size_t H = size_t(Rig->Head); const FVec Lips = Rig->Mouth - Rig->Joints[H].Rest;
	for (int Pass = 0; Pass < 4; ++Pass) for (size_t K = Rig->Neck.size() + 1; K-- > 0;) { const int J = K == Rig->Neck.size() ? Rig->Head : Rig->Neck[K]; const FVec Mouth = Place[H] + Spin(Turn[H], Lips), From = Place[size_t(J)]; if ((To - From).Length() > 0.05f) Aim(J, Mouth - From, To - From, 0.16f * Grab); }
}

// the tail is a chain of weights: it keeps its shape by muscle, strongly at the root and hardly at the tip, and the rest is drag, gravity and ground
void FBeastBody::Trail(float Dt, const FBeastWish& W)
{
	const size_t N = Rig->Tail.size(); const float Total = Rig->Long * Size; const int First = Rig->Tail[0], Parent = Rig->Joints[size_t(First)].Parent; const FVec Root = ToWorld(Place[size_t(First)]);
	std::vector<FVec>& Rest = TailRest; Rest.resize(N); for (size_t I = 0; I < N; ++I) Rest[I] = (I + 1 < N ? Rig->Joints[size_t(Rig->Tail[I + 1])].Rest - Rig->Joints[size_t(Rig->Tail[I])].Rest : Rig->Joints[size_t(Rig->Tail[I])].Rest - Rig->Joints[size_t(Rig->Tail[I - 1])].Rest).Unit();
	if (bFresh || (Root - Bead[0]).Length() > Total) { FQuatf4 Q = Turn[size_t(Parent)]; Bead[0] = Root; for (size_t I = 0; I < N; ++I) { Q = Q * Local[size_t(Rig->Tail[I])]; Bead[I + 1] = Bead[I] + Frame.Out(Spin(Q, Rest[I])) * Links[I]; } WasBead = Bead; for (FVec& P : WasBead) P = P - W.Vel * (1.f / 120.f); }
	const int Steps = std::clamp(int(std::ceil(Dt * 120.f)), 1, 12); const float H = Dt / Steps, Ratio = LastH > 0.f ? H / LastH : 1.f; LastH = H; const FVec RootWas = Bead[0]; const float Loose = 1.f - 0.6f * W.Limp, Slow = 1.f / std::sqrt(std::clamp(Size, 0.4f, 2.5f));
	auto Muscle = [&](size_t I, float& Yaw, float& Pitch)
	{
		const float T = float(I) / float(N); const float Lash = 0.05f + 0.05f * W.Ground + 0.10f * Stride * W.Ground; Yaw = Lash * std::sin(Clock * (1.3f + 0.6f * W.Ground) * Slow - T * 4.5f) - W.YawRate * (0.07f - 0.02f * W.Ground) + (Stride * W.Ground) * 0.07f * std::sin(Tau * Gait - T * 4.f) + W.Thrash * 0.24f * std::sin(Clock * 9.f * Slow - T * 5.f) + std::max(0.f, W.Coil) * 0.10f * std::sin(Clock * 12.f - T * 5.f);
		Pitch = 0.045f * FlyMix * (1.f - W.Ground) * std::sin(Tau * FlyRow - 1.2f - T * 4.f) + W.Reach * (1.f - W.Ground) * -0.05f + W.Crouch * 0.08f;
	};
	for (int Step = 1; Step <= Steps; ++Step)
	{
		WasBead[0] = Bead[0]; Bead[0] = Mid(RootWas, Root, float(Step) / Steps); FQuatf4 Q = Turn[size_t(Parent)]; const float Ratio1 = Step == 1 ? Ratio : 1.f;
		for (size_t I = 0; I < N; ++I)
		{
			const float T = float(I + 1) / float(N); FVec& P = Bead[I + 1]; FVec V = (P - WasBead[I + 1]) * (Ratio1 / H); WasBead[I + 1] = P; const float Fast = V.Length(); V = V * std::exp(-(0.35f + 0.011f * Fast * (0.5f + T) / std::max(0.5f, Size)) * H); V.Y -= Gravity * H * (0.6f + 0.4f * W.Ground); V = V + Shove * (H * 5.f * T); P = P + V * H;
			float Yaw, Pitch; Muscle(I, Yaw, Pitch); Q = Q * Local[size_t(Rig->Tail[I])]; const FQuatf4 Held = Q * About(UpY, Yaw) * About(AcrossX, Pitch); const FVec Like = Frame.Out(Spin(Held, Rest[I])); const float Hold = (90.f * (1.f - T) * (1.f - T) + 7.f) * Loose * Slow * Slow; P = P + (Bead[I] + Like * Links[I] - P) * Near(Hold, H);
			if (W.GroundAt) { const float Low = W.GroundAt(P.X, P.Z) + Total * (0.022f - 0.016f * T); if (P.Y < Low) { P.Y = Low; const float Grip = Near(9.f, H); WasBead[I + 1] = {WasBead[I + 1].X + (P.X - WasBead[I + 1].X) * Grip, std::min(WasBead[I + 1].Y, P.Y), WasBead[I + 1].Z + (P.Z - WasBead[I + 1].Z) * Grip}; } }
			FVec Way = (P - Bead[I]).Unit(); const float Turned = Way.Dot(Like), Limit = 0.90f - 0.18f * T; if (Turned < Limit) { const FVec Side = (Way - Like * Turned).Unit(); Way = Like * Limit + Side * std::sqrt(1.f - Limit * Limit); } P = Bead[I] + Way * Links[I];      // no joint bends farther than a tail can
			Q = Even(Between(Spin(Q, Rest[I]), Frame.In(Way)) * Q);
		}
	}
	FQuatf4 Q = Turn[size_t(Parent)]; for (size_t I = 0; I < N; ++I) { const size_t J = size_t(Rig->Tail[I]); const FQuatf4 Free = Q * Local[J]; Turn[J] = Even(Between(Spin(Free, Rest[I]), Frame.In(Bead[I + 1] - Bead[I])) * Free); Place[J] = ToModel(Bead[I]); Local[J] = Even(Back(Q) * Turn[J]); Q = Turn[J]; }
}

void FBeastBody::Step(float Dt, const FBeastWish& W)
{
	Footfalls.clear(); if (!Rig || Dt <= 0.f) return; Clock += Dt; if (bFresh) { WasVel = W.Vel; FlyMix = Sat((W.FlapAmount - 0.35f) * 2.6f); }
	const FVec Gain = (W.Vel - WasVel) * (1.f / Dt); WasVel = W.Vel; Frame = Facing(W.Yaw, W.Pitch, W.Roll); Spot = W.Pos - Frame.Y * (Rig->Stand * Size); FVec Felt = Frame.In(Gain * -1.f - Shove * 9.f); const float Hard = Felt.Length(); if (Hard > 45.f) Felt = Felt * (45.f / Hard); Pull = Mid(Pull, Felt, Near(14.f, Dt)); Shove = Shove * std::exp(-7.f * Dt);
	Blend(Dt, W); Forward(); Limbs(Dt, W);
	// the trunk rides on the legs: it sinks under a landing and before a leap, and rolls a little with each stride
	const int Steps = std::max(1, int(std::ceil(Dt * 120.f))); for (int K = 0; K < Steps; ++K) { Squat.To(-W.Crouch * 0.19f * Rig->Stand + std::clamp(Pull.Y, -40.f, 40.f) * 0.018f * W.Ground, 95.f / std::sqrt(Size), 11.f, Dt / Steps); Sway.To(Stride * W.Ground * std::sin(Tau * Gait) * 0.035f * Rig->Stand, 60.f, 12.f, Dt / Steps); }
	RootAt.Y += std::max(-0.3f * Rig->Stand, Squat.X) * std::max(W.Ground, W.Crouch) + Stride * W.Ground * 0.012f * Rig->Stand * std::sin(2.f * Tau * Gait); RootAt.X += Sway.X; Bend(Rig->Root, AlongZ, Sway.X * 0.10f); Bend(Rig->Hips, UpY, Stride * W.Ground * 0.07f * std::sin(Tau * Gait)); Bend(Rig->Chest, UpY, -Stride * W.Ground * 0.08f * std::sin(Tau * Gait));
	Forward(); Walk(Dt, W); Seize(W, Dt); Trail(Dt, W); bFresh = false;
	for (size_t I = 0; I < Local.size(); ++I)
	{
		const FQuatf4& Q = Turn[I]; const FVec T = Place[I] - Spin(Q, Rig->Joints[I].Rest); float* M = &Out[I * 12]; const float X2 = Q.X + Q.X, Y2 = Q.Y + Q.Y, Z2 = Q.Z + Q.Z, XX = Q.X * X2, YY = Q.Y * Y2, ZZ = Q.Z * Z2, XY = Q.X * Y2, XZ = Q.X * Z2, YZ = Q.Y * Z2, WX = Q.W * X2, WY = Q.W * Y2, WZ = Q.W * Z2;
		M[0] = 1.f - YY - ZZ; M[1] = XY - WZ; M[2] = XZ + WY; M[3] = T.X; M[4] = XY + WZ; M[5] = 1.f - XX - ZZ; M[6] = YZ - WX; M[7] = T.Y; M[8] = XZ - WY; M[9] = YZ + WX; M[10] = 1.f - XX - YY; M[11] = T.Z;
	}
	const size_t H = size_t(Rig->Head), C = size_t(Rig->Chest); MouthAt = Place[H] + Spin(Turn[H], Rig->Mouth - Rig->Joints[H].Rest); SaddleAt = Place[C] + Spin(Turn[C], Rig->Saddle - Rig->Joints[C].Rest);
}
}
