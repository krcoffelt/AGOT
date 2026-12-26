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
	Joints.clear(); Tail.clear(); Neck.clear(); Spine.clear(); bWingWalk = false; Root = Jaw = Seat = Collar = -1; Legs.assign(4, {}); Wings = {}; Part.clear(); Clips = InClips; Wings[1].Side = -1.f; std::istringstream File(Bones); std::string Line; enum { Trunk, Leg, Wing, Front, Rider };
	while (std::getline(File, Line))
	{
		std::istringstream In(Line); std::string Name, Kind; if (!(In >> Name)) continue;
		if (Name == "mouth") { In >> Mouth.X >> Mouth.Y >> Mouth.Z; continue; } if (Name == "saddle") { In >> Saddle.X >> Saddle.Y >> Saddle.Z; continue; } if (Name == "stand") { In >> Stand; continue; } if (Name == "long") { In >> Long; continue; }
		FBeastJoint J; J.Name = Name; int Number = 0; const int I = int(Joints.size()); if (!(In >> J.Parent >> J.Rest.X >> J.Rest.Y >> J.Rest.Z >> Kind >> Number) || J.Parent >= I) return false; uint8_t P = J.Parent >= 0 ? Part[size_t(J.Parent)] : uint8_t(Trunk);
		if (Kind == "root") Root = I; else if (Kind == "hips") Hips = I; else if (Kind == "chest") Chest = I; else if (Kind == "head") { Head = I; P = Front; } else if (Kind == "jaw") { Jaw = I; P = Front; } else if (Kind == "tail") Tail.push_back(I); else if (Kind == "neck") { Neck.push_back(I); P = Front; }
		else if (Kind == "spine") Spine.push_back(I); else if (Kind == "rider") { if (Seat < 0) Seat = I; P = Rider; } else if (Kind == "toe" && Number >= 0 && Number < 4) { P = Leg; Legs[size_t(Number)].Toes.push_back(I); }
		else if (Number >= 0 && Number < 4 && (Kind == "hip" || Kind == "knee" || Kind == "foot")) { P = Leg; FLeg& L = Legs[size_t(Number)]; (Kind == "hip" ? L.Hip : Kind == "knee" ? L.Knee : L.Foot) = I; L.Side = Number & 1 ? -1.f : 1.f; L.bFore = Number < 2; }
		else if (Number >= 0 && Number < 2 && (Kind == "arm" || Kind == "fore" || Kind == "hand")) { P = Wing; FWingBones& W = Wings[size_t(Number)]; (Kind == "arm" ? W.Arm : Kind == "fore" ? W.Fore : W.Hand) = I; }
		else if (Number >= 0 && Number < 20 && (Kind == "finger" || Kind == "tip")) { P = Wing; FWingBones& W = Wings[size_t(Number / 10)]; if (Kind == "finger") { W.Fingers.push_back(I); W.Order.push_back(float(Number % 10)); } else { W.Tips.push_back(I); W.TipOrder.push_back(float(Number % 10)); } }
		Joints.push_back(J); Part.push_back(P);
	}
	Legs.erase(std::remove_if(Legs.begin(), Legs.end(), [](const FLeg& L) { return L.Hip < 0 || L.Knee < 0 || L.Foot < 0; }), Legs.end());
	const int N = int(Joints.size()); if (!N || N != JointCount || Root < 0 || Tail.size() < 2 || Neck.size() < 2 || Legs.size() < 2 || !Clip("Glide")) return false; for (const FWingBones& W : Wings) if (W.Arm < 0 || W.Fore < 0 || W.Hand < 0 || W.Fingers.empty()) return false;
	if (!Legs[0].bFore) { bWingWalk = true; for (int S = 1; S >= 0; --S) { const FWingBones& W = Wings[size_t(S)]; FLeg L; L.Hip = W.Arm; L.Knee = W.Fore; L.Foot = W.Hand; L.Side = W.Side; L.bFore = L.bWing = true; Legs.insert(Legs.begin(), L); } }
	// turn the finished skinning matrices back into how each bone is turned against its parent
	Turns.resize(size_t(RowCount) * N); Offsets.resize(Turns.size()); std::vector<FQuatf4> World(static_cast<size_t>(N)); std::vector<FVec> At(static_cast<size_t>(N));
	for (int R = 0; R < RowCount; ++R) for (int I = 0; I < N; ++I)
	{
		const float* M = Rows + (size_t(R) * N + I) * 12; const size_t K = size_t(R) * N + I; const int P = Joints[size_t(I)].Parent; World[size_t(I)] = FromRows(M); At[size_t(I)] = Spin(World[size_t(I)], Joints[size_t(I)].Rest) + FVec{M[3], M[7], M[11]};
		Turns[K] = P < 0 ? World[size_t(I)] : Even(Back(World[size_t(P)]) * World[size_t(I)]); Offsets[K] = P < 0 ? At[size_t(I)] : Spin(Back(World[size_t(P)]), At[size_t(I)] - At[size_t(P)]);
	}
	for (const int I : Neck) if (Collar < 0 || Joints[size_t(I)].Rest.Z < Saddle.Z + 0.092f * Long) Collar = I;      // the harness was made to lie this far ahead of the saddle
	if (Seat >= 0) { const size_t J = size_t(Collar), K = size_t(Seat); Place(Clip("Glide")->First, World, At); CollarTurn = Even(Back(World[J]) * World[K]); CollarAt = Spin(Back(World[J]), At[K] - Spin(World[K], Joints[K].Rest) - At[J]); }
	if (!Clip("Idle")) MakeStand(); return true;
}
void FBeastRig::Place(int Row, std::vector<FQuatf4>& Turn, std::vector<FVec>& At) const
{
	const size_t N = Joints.size(); Turn.resize(N); At.resize(N); for (size_t I = 0; I < N; ++I) { const size_t K = size_t(Row) * N + I; const int P = Joints[I].Parent; if (P < 0) { Turn[I] = Turns[K]; At[I] = Offsets[K]; } else { Turn[I] = Even(Turn[size_t(P)] * Turns[K]); At[I] = At[size_t(P)] + Spin(Turn[size_t(P)], Offsets[K]); } }
}
// A standing pose for a dragon that only came with flying ones. It starts from the pose it was modelled in, feet on the ground, lets the body down a little,
// lifts the neck, lowers the tail, and folds the wings: the arm drops to the wrist, which is its front foot, and the fingers close like a fan along its side.
void FBeastRig::MakeStand()
{
	const size_t N = Joints.size(); const int Row = int(Turns.size() / N); const FBeastClip& Glide = *Clip("Glide"); std::vector<FQuatf4> Turn(N); std::vector<FVec> At(N); std::vector<int> Child(N, -1); for (size_t I = N; I-- > 0;) if (Joints[I].Parent >= 0) Child[size_t(Joints[I].Parent)] = int(I);
	std::vector<FQuatf4> Own(N); std::vector<FVec> Off(N); for (size_t I = 0; I < N; ++I) { const int P = Joints[I].Parent; const size_t K = size_t(Glide.First) * N + I; if (Part[I] == 4 || int(I) == Jaw) { Own[I] = Turns[K]; Off[I] = Offsets[K]; } else Off[I] = P < 0 ? Joints[I].Rest : Joints[I].Rest - Joints[size_t(P)].Rest; }
	const float Tall = Joints[size_t(Chest)].Rest.Y, Down = Tall * 0.13f; Off[size_t(Root)].Y -= Down;
	const float C = float(Neck.size()); for (size_t K = 0; K < Neck.size(); ++K) { const float T = float(K) / (C - 1.f); Own[size_t(Neck[K])] = About(AcrossX, (-0.62f + 0.80f * T) * 3.f / C); } Own[size_t(Head)] = About(AcrossX, 0.42f);      // an S: up from the chest, level at the head
	const float Fall = Joints[size_t(Tail[0])].Rest.Y - Down; float Lay = 0.f; for (size_t K = 0; K < Tail.size(); ++K) { const float T = float(K) / float(Tail.size()), Goal = -1.75f * Fall / (Long * 0.55f) * std::max(0.f, 1.f - 1.5f * T); const size_t I = size_t(Tail[K]); const FVec Seg = K + 1 < Tail.size() ? Joints[size_t(Tail[K + 1])].Rest - Joints[I].Rest : FVec{0, 0, -1}; const float Rest = std::atan2(Seg.Y, -Seg.Z), Want = Goal - Rest; Own[I] = About(AcrossX, Want - Lay); Lay = Want; }
	for (FWingBones& W : Wings)
	{
		// A weight-bearing wrist bends back at the elbow, outside the ribs.
		// Set the pole first. The two-link solve below puts the wrist on its mark.
		const float Side=W.Side;
		const FVec Upper=Joints[W.Fore].Rest-Joints[W.Arm].Rest;
		const FVec Lower=Joints[W.Hand].Rest-Joints[W.Fore].Rest;
		const FQuatf4 Arm=Between(Upper,{.58f*Side,-.54f,-.62f});
		const FQuatf4 Fore=Between(Lower,{-.15f*Side,-.64f,.76f});
		const FQuatf4 Palm=About(AcrossX,-.52f)*About(AlongZ,.90f*Side);
		Own[W.Arm]=Arm;
		Own[W.Fore]=Back(Arm)*Fore;
		Own[W.Hand]=Back(Fore)*Palm;

		// Close the fan without reversing its leading and trailing edges.
		// Each membrane rib is a branch of the adjacent finger. Keep those
		// short connecting bones intact and pleat the web between the spars.
		std::vector<FQuatf4> World(N);
		World[W.Hand]=Palm;
		for (size_t K=0; K<W.Fingers.size(); ++K)
		{
			const int I=W.Fingers[K], P=Joints[I].Parent;
			if (Child[I]<0) continue;
			const FVec Ray=Joints[Child[I]].Rest-Joints[I].Rest;
			const bool Web=P!=W.Hand;
			const bool Claw=!Web && Ray.Length()<Long*.035f;
			if (Claw) W.Claw=I;
			const float T=Sat((W.Order[K]+(Web ? .5f : 0.f))*.22222f);
			const auto Segment=[&](int J,bool Outer)
			{
				const FVec Rest=Joints[Child[J]].Rest-Joints[J].Rest;
				if (Claw)
					return Between(Rest,{.12f*Side,Outer ? -.26f : -.59f,1.f});
				const float Elevation=Outer ? -.06f-.04f*T : 1.04f-.41f*T;
				const FVec Way{Side*((Web ? -.045f : .064f)-.07f*T),std::sin(Elevation),-std::cos(Elevation)};
				const FQuatf4 Plane=About(AcrossX,Elevation-1.5707963f)*About(AlongZ,Side*1.47f);
				return Between(Spin(Plane,Rest),Way)*Plane;
			};
			World[I]=Segment(I,false);
			Own[I]=Even(Back(World[P])*World[I]);
			const int J=Child[I];
			if (Child[J]>=0)
				Own[J]=Even(Back(World[I])*Segment(J,true));
		}
	}
	Turns.insert(Turns.end(), Own.begin(), Own.end()); Offsets.insert(Offsets.end(), Off.begin(), Off.end()); Clips.push_back({"Idle", Row, Row, 1.f});
	// bend the arms and legs so that the feet come to the ground they were modelled on
	Place(Row, Turn, At); for (const FLeg& L : Legs)
	{
		const size_t A=size_t(L.Hip), B=size_t(L.Knee), F=size_t(L.Foot);
		FVec T=Joints[F].Rest;
		if (L.bWing)
		{
			// The two meshes have different claw pads despite sharing the
			// skeleton layout. Measured wrist-to-sole depths in bind metres.
			const float Pad=Long>35.f ? .96f : .59f;
			T={Joints[A].Rest.X*1.36f,Pad,Joints[A].Rest.Z+(Joints[B].Rest-Joints[A].Rest).Length()*.66f};
		}
		const float One = (At[B] - At[A]).Length(), Two = (At[F] - At[B]).Length(); FVec Way = T - At[A]; const float D = std::clamp(Way.Length(), std::fabs(One - Two) * 1.05f, (One + Two) * 0.995f); Way = Way.Unit(); T = At[A] + Way * D; FVec Bow = (At[B] - At[A]) - Way * (At[B] - At[A]).Dot(Way); Bow = Bow.Unit(); const float Along = (One * One - Two * Two + D * D) / (2.f * D); const FVec Knee = At[A] + Way * Along + Bow * std::sqrt(std::max(0.f, One * One - Along * Along));
		const FQuatf4 NewA = Between(At[B] - At[A], Knee - At[A]) * Turn[A], Carried = NewA * Turns[size_t(Row) * N + B], NewB = Between(Spin(NewA, Spin(Turns[size_t(Row) * N + B], Offsets[size_t(Row) * N + F])), T - Knee) * Carried; Turns[size_t(Row) * N + A] = Even(Back(Turn[size_t(Joints[A].Parent)]) * NewA); Turns[size_t(Row) * N + B] = Even(Back(NewA) * NewB); Turns[size_t(Row) * N + F] = Even(Back(NewB) * Turn[F]);
	}
}
const FBeastClip* FBeastRig::Clip(const char* Name) const { for (const FBeastClip& C : Clips) if (C.Name == Name) return &C; return nullptr; }

// ---------------------------------------------------------------- the body
bool FBeastBody::Collar(float* Row) const
{
	if (!Rig || Rig->Seat < 0) return false; const size_t J = size_t(Rig->Collar); const FQuatf4 R = Even(Turn[J] * Rig->CollarTurn); const FVec T = Place[J] + Spin(Turn[J], Rig->CollarAt);
	const FVec X = Spin(R, {1, 0, 0}), Y = Spin(R, {0, 1, 0}), Z = Spin(R, {0, 0, 1}); const float M[12] = {X.X, Y.X, Z.X, T.X, X.Y, Y.Y, Z.Y, T.Y, X.Z, Y.Z, Z.Z, T.Z}; std::copy(M, M + 12, Row); return true;
}
void FBeastBody::Reset(const FBeastRig* InRig, float Length)
{
	Rig = InRig; Size = Length / Rig->Long; const size_t N = Rig->Joints.size(); Local.assign(N, {}); Turn.assign(N, {}); Place.assign(N, {}); Offset.assign(N, {}); Out.assign(N * 12, 0.f); Feet.assign(Rig->Legs.size(), {}); LegSwing.assign(Rig->Legs.size(), {}); LegSpread = LegSwing; Footfalls.clear();
	Links.clear(); TailRest.clear();
	for (size_t I=1; I<Rig->Tail.size(); ++I)
	{
		const FVec Link=Rig->Joints[Rig->Tail[I]].Rest-Rig->Joints[Rig->Tail[I-1]].Rest;
		Links.push_back(Link.Length()*Size);
		TailRest.push_back(Link.Unit());
	}
	Links.push_back(Links.back());
	TailRest.push_back(TailRest.back());
	TailDirection.assign(Links.size(),{});
	TailVelocity.assign(Links.size(),{});
	TailPhase=0.f;
	// how it stands: the first row of Idle gives each foot its home under the body
	const FBeastClip& Idle = *Rig->Clip("Idle"); const size_t Row = size_t(Idle.First); for (size_t I = 0; I < N; ++I) { Local[I] = Rig->Turns[Row * N + I]; Offset[I] = Rig->Offsets[Row * N + I]; } Forward(); Home.clear(); HomeTurn.clear(); for (const FBeastRig::FLeg& L : Rig->Legs) { Home.push_back(Place[size_t(L.Foot)]); if (!L.bFore) LegLong = Offset[size_t(L.Knee)].Length() + Offset[size_t(L.Foot)].Length(); HomeTurn.push_back(Turn[size_t(L.Foot)]); }
	Palm.clear(); Fist.clear(); LegSpan.clear(); ClawAt = {}; ClawMix = Shut = {}; for (size_t L = 0; L < Rig->Legs.size(); ++L)
	{      // what a foot closes on lies between its toes; a foot without any has its sole
		const FBeastRig::FLeg& Leg = Rig->Legs[L]; FVec Sum, Ball; int Of = 0, Roots = 0; for (const int J : Leg.Toes) if (std::find(Leg.Toes.begin(), Leg.Toes.end(), Rig->Joints[size_t(J)].Parent) != Leg.Toes.end()) { Sum = Sum + Rig->Joints[size_t(J)].Rest; ++Of; } else { Ball = Ball + Rig->Joints[size_t(J)].Rest; ++Roots; } LegSpan.push_back(Offset[size_t(Leg.Knee)].Length() + Offset[size_t(Leg.Foot)].Length());
		Palm.push_back(!Of ? Spin(Back(HomeTurn[L]), {0, -0.8f * Home[L].Y, 0.1f * LegLong}) : Sum * (1.f / float(Of)) - Rig->Joints[size_t(Leg.Foot)].Rest + FVec{0, -0.04f * LegLong, 0});
		Fist.push_back(!Of ? Palm.back() : Ball * (1.f / float(Roots)) - Rig->Joints[size_t(Leg.Foot)].Rest + FVec{0, -0.20f * LegLong, 0.03f * LegLong});      // shut, the toes hold what is under the ball of the foot
	}
	NeckYaw = NeckPitch = HeadYaw = HeadPitch = JawAt = Squat = Sway = Twist = Hang = {}; Load = 0.f; for (int S = 0; S < 2; ++S) { Tip[S] = Wrist[S] = Lift[S] = FoldLag[S] = {}; HandWas[S] = 0.f; } Shove = WasVel = Pull = {}; Clock = Gait = Stride = FlyRow = FlyMix = DiveMix = FireMix = Grab = 0.f; bFresh = true;
}
void FBeastBody::Forward(int From)
{
	for (size_t I = size_t(From); I < Local.size(); ++I) { const int P = Rig->Joints[I].Parent; if (P < 0) { Turn[I] = Local[I]; Place[I] = Offset[I]; } else { Turn[I] = Turn[size_t(P)] * Local[I]; Place[I] = Place[size_t(P)] + Spin(Turn[size_t(P)], Offset[I]); } }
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
	const size_t N = Local.size(); const FBeastClip &Glide = *Rig->Clip("Glide"), &Idle = *Rig->Clip("Idle"), *FlyC = Rig->Clip("Fly"), *DiveC = Rig->Clip("Dive"), *FireC = Rig->Clip("Breathe"); const FBeastClip &Fly = FlyC ? *FlyC : Glide, &Dive = DiveC ? *DiveC : Glide, &Fire = FireC ? *FireC : Glide;
	{      // The wing is pressed down against the air: it sets off fast, labours through the middle of the stroke, and takes longer over it than over coming up again half folded
		float R = W.Flap / Tau + 0.45f; R -= std::floor(R); constexpr float Pressed = 0.58f; const bool bDown = R < Pressed; const float T = bDown ? R / Pressed : (R - Pressed) / (1.f - Pressed); FlyRow = bDown ? 0.5f * (T + 0.055f * std::sin(Tau * T)) : 0.5f + 0.5f * T;
	}
	// Hard over in a turn the wings carry several times the weight: they are held out and stretched, and hardly beat.
	Load += (Sat((std::fabs(W.Roll) - 0.40f) * 2.4f) * Sat(W.Vel.Length() / 22.f) * (1.f - std::max({W.Ground, W.Reach, W.Fold, W.Thrash, W.Limp})) - Load) * Near(3.f, Dt);
	FlyMix += (std::max(W.Beat, Sat((W.FlapAmount - 0.35f) * 2.6f)) * (1.f - 0.82f * Load) - FlyMix) * Near(3.5f, Dt); DiveMix += (Sat((-W.Pitch - 0.25f) * 3.f) * (1.f - W.Reach) * (1.f - 0.7f * Load) - DiveMix) * Near(3.f, Dt); FireMix += (Sat(W.Fire) - FireMix) * Near(6.f, Dt);
	struct FMoment { size_t A, B; float T; }; auto Row = [&](const FBeastClip& C, float T) { const float R = C.First + (C.Last - C.First) * Sat(T); const size_t A = size_t(R); return FMoment{A * N, std::min(A + 1, size_t(C.Last)) * N, R - float(A)}; }; auto Loop = [&](const FBeastClip& C) { return Row(C, std::fmod(Clock / C.Seconds, 1.f)); };
	FQuatf4 Q; FVec P; auto Turned = [&](const FMoment& M, size_t I, float Mix)
	{
		if (Mix < 0.002f) return; const FQuatf4 New = Mixed(Rig->Turns[M.A + I], Rig->Turns[M.B + I], M.T); const FVec At = Mid(Rig->Offsets[M.A + I], Rig->Offsets[M.B + I], M.T); if (Mix > 0.998f) { Q = New; P = At; } else { Q = Mixed(Q, New, Mix); P = Mid(P, At, Mix); }
	};
	const FMoment RG = Loop(Glide), RF = Row(Fly, FlyRow), RD = Loop(Dive), RB = Loop(Fire), RI = Loop(Idle); const float Weight[5] = {Ease(W.Ground), Ease(std::max(W.Ground, W.Reach)), Ease(W.Fold), Ease(W.Ground), 0.f};
	for (size_t I = 0; I < N; ++I)
	{
		const uint8_t Of = Rig->Part[I]; const float G = Weight[Of]; if (G < 0.998f) { Turned(RG, I, 1.f); Turned(RD, I, DiveMix); Turned(RF, I, FlyMix); } Turned(RI, I, G); if (Of == 3 && int(I) != Rig->Jaw) Turned(RB, I, FireMix * 0.7f * (1.f - W.Ground)); Local[I] = Q; Offset[I] = P;
	}
}

// everything that swings on the body: legs in the air, wing tips, neck, jaw
void FBeastBody::Limbs(float Dt, const FBeastWish& W)
{
	const float Air = 1.f - W.Ground, Fast = Sat(W.Vel.Length() / 40.f); const FVec Down = Frame.In({0, -1, 0}); const int Steps = std::max(1, int(std::ceil(Dt * 120.f))); const float H = Dt / Steps; auto Run = [&](FSpring& S, float Goal, float Stiff, float Damp) { for (int K = 0; K < Steps; ++K) S.To(Goal, Stiff, Damp, H); return S.X; };
	const float Heave = std::sin(Tau * FlyRow - 0.9f) * FlyMix, Heavy = std::sqrt(1.f / std::clamp(Size, 0.4f, 2.5f)), Soft = Heavy * Heavy;      // large bodies swing more slowly
	for (size_t L = 0; L < Rig->Legs.size(); ++L)
	{      // each hangs from its hip like a weight: it trails with speed, swings against the body, and is never quite still
		const FBeastRig::FLeg& Leg = Rig->Legs[L]; if (Leg.bWing) continue; // the wingbeat already drives this arm in flight
		const float Own = float(L) * 2.3f, Idle = 0.07f * std::sin(Clock * (1.1f + 0.17f * L) + Own) + 0.05f * std::sin(Clock * (2.3f + 0.31f * L) + Own * 1.7f);
		const float Trail = (Leg.bFore ? 0.22f : Rig->bWingWalk ? 0.10f : 0.42f) * Fast * (1.f - W.Reach) * (1.f - 0.7f * W.Beat), Swing = Run(LegSwing[L], Air * std::clamp(Trail - Pull.Z * 0.022f - Down.Z * 0.55f + Heave * 0.13f + Idle - W.Reach * 0.38f, -0.9f, 0.9f), 42.f * Soft, 5.5f * Heavy), Spread = Run(LegSpread[L], Air * std::clamp(Down.X * 0.5f + Pull.X * 0.018f + Leg.Side * (0.10f * W.Reach + 0.04f * Heave), -0.6f, 0.6f), 38.f * Soft, 5.f * Heavy);
		Bend(Leg.Hip, AcrossX, Swing); Bend(Leg.Hip, AlongZ, Spread); Bend(Leg.Knee, AcrossX, -LegSwing[L].V * 0.05f * Air + Air * (Leg.bFore ? -0.25f : Rig->bWingWalk ? 0.f : 0.2f) * Fast * (1.f - W.Reach)); Bend(Leg.Foot, AcrossX, Air * (0.35f * Fast * (1.f - W.Reach) - LegSwing[L].V * 0.07f - W.Reach * 0.35f));
	}
	for (int S = 0; S < 2; ++S)
	{      // the air loads the wing: tips bend against the stroke, and the wrist gives on the way up
		const FBeastRig::FWingBones& B = Rig->Wings[size_t(S)]; const float Hand = Place[size_t(B.Hand)].Y, Rate = bFresh ? 0.f : std::clamp((Hand - HandWas[S]) / std::max(Dt, 1e-3f), -30.f, 30.f), Open = 1.f - W.Fold; HandWas[S] = Hand; const float Gust = 0.03f * std::sin(Clock * 3.1f + S * 1.9f) + 0.02f * std::sin(Clock * 7.3f + S);
		const float Give = Run(Tip[S], Open * std::clamp(-Rate * (Rig->bWingWalk ? 0.015f : 0.026f) - Pull.Y * 0.004f * (1.f - Load) + 0.20f * Load + Gust * (1.f + 2.f * Fast) + W.Thrash * 0.30f * std::sin(Clock * 11.f + S * 2.f), -0.42f, 0.55f - 0.31f * W.Ridden), 150.f * Soft, 13.f * Heavy), Sweep = Run(Wrist[S], Open * (1.f - W.Ridden) * std::clamp(Rate * 0.024f, 0.f, Rig->bWingWalk ? 0.28f : 0.38f), 90.f * Soft, 12.f * Heavy), Raise = Run(Lift[S], Open * (B.Side * std::clamp(-W.YawRate * 0.13f, -0.16f, 0.16f) * (1.f - 0.7f * W.Ridden) + 0.10f * Load + W.Crouch * 0.4f + W.Thrash * 0.25f * std::sin(Clock * 6.7f + S * 2.6f)) + W.Fold * (Rig->bWingWalk ? 0.f : std::clamp(-Pull.Y * 0.008f, -0.06f, 0.12f)), 60.f * Soft, 10.f * Heavy);
		Bend(B.Arm, AlongZ, B.Side * Raise); Bend(B.Hand, AlongZ, B.Side * Give * (Rig->bWingWalk ? 0.3f : 0.55f)); Bend(B.Hand, UpY, B.Side * Sweep); Bend(B.Fore, UpY, -B.Side * Sweep * 0.45f); const float Each = 0.75f * float(B.Fingers.size()) / float(std::max<size_t>(1, B.Tips.size())); for (size_t F = 0; F < B.Tips.size(); ++F) Bend(B.Tips[F], AlongZ, B.Side * Give * Each * std::max(0.1f, 1.f - 0.24f * B.TipOrder[F]));      // the last fingers are tied to the body
		 for (size_t F = 0; F < B.Fingers.size(); ++F) Bend(B.Fingers[F], AlongZ, B.Side * Give * 0.10f * B.Order[F]);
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

// No part of an open wing comes near the middle of the back, where the other wing and the rider are, however hard it beats: the whole wing gives way at the shoulder.
void FBeastBody::Clear(const FBeastWish& W)
{
	const float Open = 1.f - Ease(W.Fold), Room = 0.05f * Rig->Long; if (Open < 0.02f) return;
	for (const FBeastRig::FWingBones& B : Rig->Wings) for (int Pass = 0; Pass < 3; ++Pass)
	{
		const FVec Root = Place[size_t(B.Arm)]; float Most = 0.f, Way = 1.f; auto Try = [&](int I)
		{      // how far the wing must turn about the shoulder for this joint to be clear
			const FVec P = Place[size_t(I)]; const float Outward = P.X * B.Side; if (Outward >= Room) return; const float High = P.Y - Root.Y, Need = std::min(0.5f, (Room - Outward) / std::max(0.12f * Rig->Long, std::fabs(High))); if (Need > Most) { Most = Need; Way = High < 0.f ? 1.f : -1.f; }
		};
		for (const int I : B.Fingers) Try(I); for (const int I : B.Tips) Try(I); if (Most < 0.002f) break;
		const size_t A = size_t(B.Arm); Turn[A] = About(AlongZ, B.Side * Way * Most * Open) * Turn[A]; Local[A] = Even(Back(Turn[size_t(Rig->Joints[A].Parent)]) * Turn[A]); Forward(B.Arm);
	}
}

// As the wings open for takeoff or brake on landing, lift from the
// shoulder before a downstroke can drive the leading edge into the soil.
void FBeastBody::ClearGround(const FBeastWish& W)
{
	if (!Rig->bWingWalk || !W.GroundAt || W.Fold>=.92f) return;
	const float Length=Rig->Long*Size;
	if (W.Pos.Y-W.GroundAt(W.Pos.X,W.Pos.Z)>Length) return;
	const float Free=1.f-Ease((W.Fold-.68f)/.24f);
	for (const auto& Wing : Rig->Wings)
	{
		const FVec Shoulder=Place[Wing.Arm];
		float Raise=0.f;
		auto Check=[&](int I,float Margin)
		{
			const FVec V=Place[I]-Shoulder;
			const float Outward=V.X*Wing.Side;
			if (Outward<Rig->Long*.035f) return;
			const FVec P=ToWorld(Place[I]);
			const float Need=(W.GroundAt(P.X,P.Z)+Length*Margin-P.Y)/Size;
			if (Need<=0.f) return;
			const float Radius=std::hypot(Outward,V.Y);
			const float Angle=std::asin(std::clamp((V.Y+Need)/Radius,-1.f,1.f))-std::atan2(V.Y,Outward);
			Raise=std::max(Raise,Angle);
		};
		Check(Wing.Hand,.026f);
		// The long outer web extends beyond the last skinned joint.
		for (size_t K=0; K<Wing.Tips.size(); ++K)
			Check(Wing.Tips[K],Wing.TipOrder[K]<1.f ? .043f : .021f);
		if (Raise>.0001f)
		{
			const int A=Wing.Arm;
			const FQuatf4 Tilt=About(AlongZ,Wing.Side*Free*std::min(Raise,1.1f));
			Local[A]=Even(Back(Turn[Rig->Joints[A].Parent])*Tilt*Turn[A]);
			Forward(A);
		}
	}
}

// the feet: planted until the body has moved on, then lifted, swung ahead and put down on whatever ground is there
void FBeastBody::Walk(float Dt, const FBeastWish& W)
{
	const float Length = Rig->Long * Size, Flat = std::hypot(W.Vel.X, W.Vel.Z); if (W.Ground < 0.02f || !W.GroundAt) { for (FFoot& F : Feet) F = {}; Stride = 0; return; }
	const size_t Count = Feet.size(); std::vector<FVec> Want(Count), Move(Count); float Most = 0; for (size_t L = 0; L < Count; ++L) { FVec P = ToWorld({Home[L].X, 0.f, Home[L].Z}); P.Y = W.GroundAt(P.X, P.Z); Want[L] = P; const float A = P.X - W.Pos.X, B = P.Z - W.Pos.Z; Move[L] = {W.Vel.X + W.YawRate * B, 0.f, W.Vel.Z - W.YawRate * A}; Most = std::max(Most, Move[L].Length()); }
	const float Hurry = Sat((Flat / Length - 0.22f) * 3.2f), Reach = LegLong * Size * (1.55f + 1.25f * Hurry), Off = 0.36f + 0.24f * Hurry, Rate = std::max(Most / Reach, 0.45f / std::sqrt(Size)), Later[4] = {0.25f + 0.25f * Hurry, 0.75f + 0.25f * Hurry, 0.f, 0.5f}; const bool bMoving = Most > Length * 0.035f; if (bMoving) Gait = std::fmod(Gait + Dt * Rate, 1.f);
	Stride += ((bMoving ? 1.f : 0.f) - Stride) * Near(5.f, Dt); bool bLifted = false; for (const FFoot& F : Feet) bLifted |= F.Swing >= 0.f;
	for (size_t L = 0; L < Count; ++L)
	{
		FFoot& F = Feet[L]; if (F.Rest <= 0.f || W.Ground < 0.6f) { F.At = Want[L]; F.Swing = -1.f; F.Rest = 1.f; continue; } if (Rig->Legs[L].bWing && W.Fold < 0.75f) { F.At = Want[L]; F.Swing = -1.f; continue; }      // still coming down
		const size_t Slot = Rig->Legs[L].bFore ? (Rig->Legs[L].Side > 0.f ? 0 : 1) : (Rig->Legs[L].Side > 0.f ? 2 : 3); const float P = std::fmod(Gait + Later[Slot], 1.f), Astray = (F.At - Want[L]).Length();
		if (F.Swing < 0.f && ((bMoving && P < Off * 0.6f) || (!bMoving && !bLifted && Astray > Length * 0.035f) || Astray > Length * 0.27f)) { F.Swing = 0.f; F.From = F.At; F.Length = bMoving ? Off / Rate : 0.42f * std::sqrt(Size); bLifted = true; }
		if (F.Swing < 0.f) continue;
		F.Swing += Dt / F.Length; const float T = std::min(1.f, F.Swing), E = Ease(T); FVec To = Want[L]; if (bMoving) To = To + Move[L] * (std::max(0.f, 1.f - T) * F.Length + 0.5f * (1.f - Off) / Rate); To.Y = W.GroundAt(To.X, To.Z);
		F.At = Mid(F.From, To, E); F.At.Y = std::max(F.At.Y, W.GroundAt(F.At.X, F.At.Z)) + std::sin(3.1416f * std::pow(T, 0.8f)) * Length * (0.026f + 0.03f * Hurry); if (T >= 1.f) { F.Swing = -1.f; F.At = To; Footfalls.push_back({To, (0.35f + 0.65f * Hurry) * Length / 20.f, int(L)}); }
	}
}

void FBeastBody::Plant(float Dt,const FBeastWish& W)
{
	if (W.Ground<.02f || !W.GroundAt) return;
	const float Length=Rig->Long*Size;
	for (size_t L = 0; L < Feet.size(); ++L)
	{      // two bones between hip and sole; the knee stays on the side it was
		const FBeastRig::FLeg& Leg = Rig->Legs[L]; const FFoot& F = Feet[L]; const float G = Ease(W.Ground) * (Leg.bWing ? Ease(W.Fold * 1.6f - 0.6f) : 1.f), E = Length * 0.03f; if (G < 0.002f) continue; const FVec Slope = FVec{W.GroundAt(F.At.X - E, F.At.Z) - W.GroundAt(F.At.X + E, F.At.Z), 2.f * E, W.GroundAt(F.At.X, F.At.Z - E) - W.GroundAt(F.At.X, F.At.Z + E)}.Unit(), Normal = Frame.In(Slope).Unit();
		const float Roll = F.Swing >= 0.f ? std::sin(3.1416f * std::min(1.f, F.Swing)) : 0.f; const FVec A = Place[size_t(Leg.Hip)], B = Place[size_t(Leg.Knee)], C = Place[size_t(Leg.Foot)]; FVec T = Mid(C, ToModel(F.At) + Normal * Home[L].Y, G); const float One = (B - A).Length(), Two = (C - B).Length(); FVec Way = T - A; const float D = std::clamp(Way.Length(), std::fabs(One - Two) * 1.05f + 0.01f, (One + Two) * 0.998f); Way = Way.Unit(); T = A + Way * D;
		// Keep a consistent elbow pole when the wrist passes under
		// the shoulder. Projecting the moving upper arm alone can flip it.
		const FVec Pole=Leg.bWing ? FVec{.76f*Leg.Side,0.f,-1.f} : B-A;
		FVec Bow=Pole-Way*Pole.Dot(Way);
		Bow=Bow.Length()<.02f ? Cross(Way,AcrossX).Unit() : Bow.Unit(); const float Along = (One * One - Two * Two + D * D) / (2.f * D), Out2 = std::sqrt(std::max(0.f, One * One - Along * Along)); const FVec Knee = A + Way * Along + Bow * Out2;
		Aim(Leg.Hip, B - A, Knee - A); Aim(Leg.Knee, Place[size_t(Leg.Foot)] - Place[size_t(Leg.Knee)], T - Place[size_t(Leg.Knee)]);
		const FQuatf4 Flat2 = Between(UpY, Normal) * About(AcrossX, Roll * (Leg.bWing ? -.045f : .7f)) * HomeTurn[L]; const size_t I = size_t(Leg.Foot); Turn[I] = Mixed(Turn[I], Flat2, G); Local[I] = Even(Back(Turn[size_t(Rig->Joints[I].Parent)]) * Turn[I]); Forward(Leg.Foot);
		if (Leg.bWing)
		{
			// The load stays over the planted claw. The long fingers trail the
			// wrist through swing and settle with the animal's breathing.
			const int Side=Leg.Side>0.f ? 0 : 1;
			const auto& Wing=Rig->Wings[Side];
			const float Extension=(Place[I].Z-Home[L].Z)/Rig->Long;
			const float Goal=G*(.013f*std::sin(Clock*1.5f+Side*.32f)-.94f*Extension-.04f*Roll);
			auto& Fan=FoldLag[Side];
			const int Steps=std::max(1,int(std::ceil(Dt*120.f)));
			for (int J=0;J<Steps;++J) Fan.To(std::clamp(Goal,-.12f,.12f),84.f,13.f,Dt/Steps);
			const FQuatf4 Flex=About(AcrossX,Fan.X*G);
			for (int Joint : Wing.Fingers)
			{
				if (Rig->Joints[Joint].Parent!=Leg.Foot || Joint==Wing.Claw) continue;
				Local[Joint]=Even(Back(Turn[I])*Flex*Turn[Joint]);
			}
			Forward(Leg.Foot);
		}
	}
}

// two bones between hip and ankle bring the foot to a point; the knee stays on the side it was
void FBeastBody::Stretch(size_t L, const FVec& To, float G, const FQuatf4& Foot)
{
	const FBeastRig::FLeg& Leg = Rig->Legs[L]; const FVec A = Place[size_t(Leg.Hip)], B = Place[size_t(Leg.Knee)], C = Place[size_t(Leg.Foot)]; FVec T = Mid(C, To, G); const float One = (B - A).Length(), Two = (C - B).Length(); FVec Way = T - A; const float D = std::clamp(Way.Length(), std::fabs(One - Two) * 1.05f + 0.01f, (One + Two) * 0.998f); Way = Way.Unit(); T = A + Way * D;
	FVec Bow = (B - A) - Way * (B - A).Dot(Way); Bow = Bow.Length() < 0.02f ? Cross(Way, AcrossX) : Bow.Unit(); const float Along = (One * One - Two * Two + D * D) / (2.f * D), Out2 = std::sqrt(std::max(0.f, One * One - Along * Along)); const FVec Knee = A + Way * Along + Bow * Out2;
	Aim(Leg.Hip, B - A, Knee - A); Aim(Leg.Knee, Place[size_t(Leg.Foot)] - Place[size_t(Leg.Knee)], T - Place[size_t(Leg.Knee)]);
	const size_t I = size_t(Leg.Foot); Turn[I] = Mixed(Turn[I], Foot, G); Local[I] = Even(Back(Turn[size_t(Rig->Joints[I].Parent)]) * Turn[I]); Forward(Leg.Foot);
}

// the talons: a foot reaches for a point, in the air or on the ground, and its toes spread or close
FVec FBeastBody::Grip(size_t L) const { return Mid(Palm[L], Fist[L], std::clamp(Shut[L], 0.f, 1.f)); }
FVec FBeastBody::Spun(const FQuatf4& Q, const FVec& V) { return Spin(Q, V); }
void FBeastBody::Clutch(float Dt, const FBeastWish& W)
{
	for (size_t L = 0; L < Rig->Legs.size() && L < ClawMix.size(); ++L)
	{
		const float Pull = W.ClawPull[L]; ClawMix[L] += (Pull - ClawMix[L]) * Near(Pull > ClawMix[L] ? 16.f : 6.f, Dt); Shut[L] += (W.Clench[L] - Shut[L]) * Near(18.f, Dt); if (Pull > 0.f) ClawAt[L] = ToModel(W.Claw[L]); const FBeastRig::FLeg& Leg = Rig->Legs[L];
		if (ClawMix[L] > 0.01f) { const FQuatf4 Foot = About(AcrossX, 0.05f + 0.10f * Shut[L]) * HomeTurn[L]; Stretch(L, ClawAt[L] - Spin(Foot, Grip(L)), ClawMix[L], Foot); }
		if (std::fabs(Shut[L]) > 0.01f && !Leg.Toes.empty()) { for (const int J : Leg.Toes) Bend(J, AcrossX, Shut[L] * (Shut[L] > 0.f ? 0.30f : 0.28f)); Forward(Leg.Foot); }
	}
}

// brings the mouth to a point by bending the neck, a little at each bone
void FBeastBody::Seize(const FBeastWish& W, float Dt)
{
	Grab += ((W.bGrip ? W.GripPull : 0.f) - Grab) * Near(W.bGrip ? 26.f : 7.f, Dt); if (W.bGrip) GripAt = W.Grip; if (Grab < 0.02f) return; const FVec To = ToModel(GripAt); const size_t H = size_t(Rig->Head); const FVec Lips = Rig->Mouth - Rig->Joints[H].Rest;
	for (int Pass = 0; Pass < 4; ++Pass) for (size_t K = Rig->Neck.size() + 1; K-- > 0;) { const int J = K == Rig->Neck.size() ? Rig->Head : Rig->Neck[K]; const FVec Mouth = Place[H] + Spin(Turn[H], Lips), From = Place[size_t(J)]; if ((To - From).Length() > 0.05f) Aim(J, Mouth - From, To - From, 0.16f * Grab); }
}

// Follow the animated pose in world space. Each link lags the hips a little
// longer than the preceding one. Use the unmodified clip for the next target
// so a bend at the root cannot be amplified nine times on its way to the tip.
void FBeastBody::Trail(float Dt, const FBeastWish& W)
{
	const size_t N=Rig->Tail.size();
	const float Length=Rig->Long*Size;
	const float Rate=1.f/std::sqrt(std::clamp(Length/32.f,.45f,2.5f));
	const int Parent=Rig->Joints[Rig->Tail.front()].Parent;
	FQuatf4 Pose=Turn[Parent], Previous=Pose;
	FVec Point=ToWorld(Place[Rig->Tail.front()]);
	const bool ResetTrail=bFresh || (W.Pos-WasPos).Length()>Length || Dt>.25f;
	WasPos=W.Pos;
	const float Walk=Stride*W.Ground;
	const float Turning=std::clamp(W.YawRate,-1.5f,1.5f);
	TailPhase=std::fmod(TailPhase+Dt*Rate*(1.17f+.22f*W.Ground+.31f*Walk),Tau);
	const float Sweep=TailPhase+.24f*std::sin(TailPhase+.42f);
	const float Drive=std::clamp(Frame.In(W.Vel).Z/Length,0.f,.5f)*W.Ground;
	// At rest the distal weight sometimes settles on the ground. Let a
	// slow shift of balance change the reach and timing of each sweep.
	const float Settle=W.Ground*(1.f-Stride)*(.56f+.44f*std::sin(Clock*.72f*Rate));
	// During a leap the hips rise before the tip. In level flight there
	// is no such drag along the length of the spine.
	const float Climb=std::clamp(Frame.In(W.Vel).Y/Length,-.55f,.55f);
	const FVec Inertia=Frame.Out(Pull)*.0025f;
	FVec PreviousWay=Frame.Z*-1.f;
	for (size_t I=0; I<N; ++I)
	{
		const int J=Rig->Tail[I];
		const float T=float(I+1)/float(N);
		Pose=Even(Pose*Local[J]);
		// Counterbalance the planted hind leg. The travelling curve grows
		// towards the tip and stays behind the body as it turns.
		const float Free=Ease(T);
		const float Wave=Sweep-4.65f*T;
		const float Step=Tau*Gait-3.45f*T;
		const float SwayAmount=(.08f+.16f*W.Ground+.095f*Walk-.11f*Settle)*(.22f+Free);
		const float Yaw=SwayAmount*std::sin(Wave)
			-.145f*Walk*std::sin(Step)*(.4f+Free)
			-.26f*Turning*Free
			+.24f*W.Thrash*std::sin(Clock*9.f*Rate-T*5.f)
			+.09f*std::max(0.f,W.Coil)*std::sin(Clock*12.f-T*5.f);
		const float Pitch=.085f*FlyMix*(1.f-W.Ground)*std::sin(Tau*FlyRow-1.2f-T*4.f)
			-.05f*W.Reach*(1.f-W.Ground)+.08f*W.Crouch
			+W.Ground*Free*(.062f+.11f*Drive+.055f*Walk*std::cos(Step))
			+T*T*(.105f*W.Ground-.20f*Settle+.11f*std::sin(Wave+1.3f));
		const FQuatf4 Held=Pose*About(UpY,Yaw)*About(AcrossX,Pitch);
		FVec Goal=Frame.Out(Spin(Held,TailRest[I]));
		Goal.Y-=T*(.045f+.075f*W.Ground+.12f*W.Limp+.48f*Climb);
		Goal=(Goal+Inertia*T).Unit();

		// The base follows the spine closely. Distal joints carry momentum
		// past the turn and settle. Integrate the damped spring analytically
		// so changes of frame rate cannot feed energy back into the tail.
		FVec& Dir=TailDirection[I];
		FVec& Speed=TailVelocity[I];
		if (ResetTrail) { Dir=Goal; Speed={}; }
		const float Omega=Rate*(4.1f+18.f*(1.f-T)*(1.f-T))*(1.f-.3f*W.Limp);
		const float Damping=.97f-.35f*Free;
		const float Drag=Omega*Damping, Freq=Omega*std::sqrt(1.f-Damping*Damping);
		const float Decay=std::exp(-Drag*Dt), C=std::cos(Freq*Dt), S=std::sin(Freq*Dt)/Freq;
		const FVec Error=Dir-Goal;
		Dir=(Goal+(Error*C+(Speed+Error*Drag)*S)*Decay).Unit();
		Speed=(Speed*C-(Speed*Drag+Error*(Omega*Omega))*S)*Decay;
		Speed=Speed-Dir*Speed.Dot(Dir);

		// Keep the spine continuous through tight turns. Lift a low link
		// along its arc, retaining both its full length and its heading.
		// The joint stiffens as it nears its limit. A hard stop there would
		// change the speed of the whole tip within one frame.
		const float Limit=I==0 ? .82f : .31f, Give=.5f*Limit;
		const float Asked=std::atan2(Cross(PreviousWay,Dir).Length(),PreviousWay.Dot(Dir));
		const float Bent=Asked<Give ? Asked : Give+(Limit-Give)*std::tanh((Asked-Give)/(Limit-Give));
		FVec Way=Spin(Between(PreviousWay,Dir,Bent),PreviousWay);
		if (W.GroundAt)
		{
			const FVec Next=Point+Way*Links[I];
			const float Floor=W.GroundAt(Next.X,Next.Z)+Length*(.022f-.014f*T);
			const float Rise=std::clamp((Floor-Point.Y)/Links[I],-1.f,.995f);
			// Ease into contact over the last few centimetres.
			const float Blend=.065f;
			if (Rise>Way.Y-Blend)
			{
				const float Soft=std::max(0.f,Blend-std::abs(Rise-Way.Y));
				const float Y=std::min(1.f,std::max(Rise,Way.Y)+Soft*Soft/(4.f*Blend));
				const FVec Flat{Way.X,0,Way.Z};
				Way=Flat.Unit()*std::sqrt(1.f-Y*Y)+UpY*Y;
			}
		}
		Place[J]=ToModel(Point);
		Turn[J]=Even(Between(Spin(Pose,TailRest[I]),Frame.In(Way))*Pose);
		Local[J]=Even(Back(Previous)*Turn[J]);
		Point=Point+Way*Links[I];
		Previous=Turn[J];
		PreviousWay=Way;
	}
}
void FBeastBody::Step(float Dt, const FBeastWish& W)
{
	Footfalls.clear(); if (!Rig || Dt <= 0.f) return; Clock += Dt; if (bFresh) { WasVel = W.Vel; FlyMix = Sat((W.FlapAmount - 0.35f) * 2.6f); }
	const FVec Gain = (W.Vel - WasVel) * (1.f / Dt); WasVel = W.Vel; Frame = Facing(W.Yaw, W.Pitch, W.Roll); Spot = W.Pos - Frame.Y * (Rig->Stand * Size); FVec Felt = Frame.In(Gain * -1.f - Shove * 9.f); const float Hard = Felt.Length(); if (Hard > 45.f) Felt = Felt * (45.f / Hard); Pull = Mid(Pull, Felt, Near(14.f, Dt)); Shove = Shove * std::exp(-7.f * Dt);
	Blend(Dt, W); Forward(); Limbs(Dt, W);
	// Sample this frame's gait before posing the hips. Using the previous
	// step here gives a planted tail an alternating kick at uneven frame times.
	Walk(Dt,W);
	// the trunk rides on the legs: it sinks under a landing and before a leap, and rolls a little with each stride
	const int Steps = std::max(1, int(std::ceil(Dt * 120.f))); for (int K = 0; K < Steps; ++K) { Squat.To(-W.Crouch * 0.19f * Rig->Stand + std::clamp(Pull.Y, -40.f, 40.f) * 0.018f * W.Ground, 95.f / std::sqrt(Size), 11.f, Dt / Steps); Sway.To(Stride * W.Ground * std::sin(Tau * Gait) * 0.035f * Rig->Stand, 60.f, 12.f, Dt / Steps); }
	// In the air the body hangs between its wings: each stroke lifts it, and in a hard turn or at the bottom of a dive it sinks.
	{ const FBeastRig::FWingBones &L = Rig->Wings[0], &R = Rig->Wings[1]; const float High = (Place[size_t(L.Hand)].Y + Place[size_t(R.Hand)].Y - Place[size_t(L.Arm)].Y - Place[size_t(R.Arm)].Y) * 0.5f, Goal = (1.f - W.Ground) * (1.f - 0.6f * W.Ridden) * std::clamp(-0.10f * High * FlyMix + Pull.Y * 0.0045f * Rig->Stand, -0.22f * Rig->Stand, 0.14f * Rig->Stand); for (int K = 0; K < Steps; ++K) Hang.To(Goal, 70.f, 13.f, Dt / Steps); }
	FVec& RootAt = Offset[size_t(Rig->Root)]; RootAt.Y += Hang.X; RootAt.Y += std::max(-0.3f * Rig->Stand, Squat.X) * std::max(W.Ground, W.Crouch) + Stride * W.Ground * 0.012f * Rig->Stand * std::sin(2.f * Tau * Gait); RootAt.X += Sway.X; Bend(Rig->Root, AlongZ, Sway.X * 0.10f); Bend(Rig->Hips, UpY, Stride * W.Ground * 0.07f * std::sin(Tau * Gait)); Bend(Rig->Chest, UpY, -Stride * W.Ground * 0.08f * std::sin(Tau * Gait));
	Forward(); Clear(W); Plant(Dt, W); ClearGround(W); Clutch(Dt, W); Seize(W, Dt); Trail(Dt, W); bFresh = false;
	for (size_t I = 0; I < Local.size(); ++I)
	{
		const FQuatf4& Q = Turn[I]; const FVec T = Place[I] - Spin(Q, Rig->Joints[I].Rest); float* M = &Out[I * 12]; const float X2 = Q.X + Q.X, Y2 = Q.Y + Q.Y, Z2 = Q.Z + Q.Z, XX = Q.X * X2, YY = Q.Y * Y2, ZZ = Q.Z * Z2, XY = Q.X * Y2, XZ = Q.X * Z2, YZ = Q.Y * Z2, WX = Q.W * X2, WY = Q.W * Y2, WZ = Q.W * Z2;
		M[0] = 1.f - YY - ZZ; M[1] = XY - WZ; M[2] = XZ + WY; M[3] = T.X; M[4] = XY + WZ; M[5] = 1.f - XX - ZZ; M[6] = YZ - WX; M[7] = T.Y; M[8] = XZ - WY; M[9] = YZ + WX; M[10] = 1.f - XX - YY; M[11] = T.Z;
	}
	const size_t H = size_t(Rig->Head), C = size_t(Rig->Chest); MouthAt = Place[H] + Spin(Turn[H], Rig->Mouth - Rig->Joints[H].Rest); SaddleAt = Place[C] + Spin(Turn[C], Rig->Saddle - Rig->Joints[C].Rest);
}
}
