// How a horse and its rider are posed each frame, as skinning matrices for the bone texture. Header only, no engine.
// The horse's clips come from horse.sanim. The rider has no clips: he is placed on the moving back of the horse, his feet in
// the irons and his hands on the reins, and everything he does with his arms is layered over that.
#pragma once
#include "StrandHorse.h"
#include <algorithm>
#include <cmath>
#include <cstring>

namespace Strand
{
struct FV3 { float X = 0, Y = 0, Z = 0; };
inline FV3 operator+(FV3 A, FV3 B) { return {A.X + B.X, A.Y + B.Y, A.Z + B.Z}; }
inline FV3 operator-(FV3 A, FV3 B) { return {A.X - B.X, A.Y - B.Y, A.Z - B.Z}; }
inline FV3 operator*(FV3 A, float K) { return {A.X * K, A.Y * K, A.Z * K}; }
inline float Dot(FV3 A, FV3 B) { return A.X * B.X + A.Y * B.Y + A.Z * B.Z; }
inline FV3 Cross(FV3 A, FV3 B) { return {A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X}; }
inline float Len(FV3 A) { return std::sqrt(Dot(A, A)); }
inline FV3 Unit(FV3 A) { const float L = Len(A); return L > 1e-7f ? A * (1.f / L) : FV3{0, 1, 0}; }
inline FV3 Mix(FV3 A, FV3 B, float K) { return A + (B - A) * K; }

struct FTurn      // a rotation, rows of a 3x3 matrix
{
	FV3 A{1, 0, 0}, B{0, 1, 0}, C{0, 0, 1};
	FV3 operator()(FV3 V) const { return {Dot(A, V), Dot(B, V), Dot(C, V)}; }
	FTurn operator*(const FTurn& O) const { const FTurn T = O.Back(); return {{Dot(A, T.A), Dot(A, T.B), Dot(A, T.C)}, {Dot(B, T.A), Dot(B, T.B), Dot(B, T.C)}, {Dot(C, T.A), Dot(C, T.B), Dot(C, T.C)}}; }
	FTurn Back() const { return {{A.X, B.X, C.X}, {A.Y, B.Y, C.Y}, {A.Z, B.Z, C.Z}}; }
	static FTurn About(FV3 N, float W) { N = Unit(N); const float S = std::sin(W), K = std::cos(W), T = 1 - K; return {{K + N.X * N.X * T, N.X * N.Y * T - N.Z * S, N.X * N.Z * T + N.Y * S}, {N.Y * N.X * T + N.Z * S, K + N.Y * N.Y * T, N.Y * N.Z * T - N.X * S}, {N.Z * N.X * T - N.Y * S, N.Z * N.Y * T + N.X * S, K + N.Z * N.Z * T}}; }
	static FTurn Pitch(float W) { return About({1, 0, 0}, W); }      // positive bows forward
	static FTurn Yaw(float W) { return About({0, 1, 0}, W); }        // positive turns to the left
	static FTurn Roll(float W) { return About({0, 0, 1}, W); }       // positive tips to the right
	static FTurn Columns(FV3 X, FV3 Y, FV3 Z) { return {{X.X, Y.X, Z.X}, {X.Y, Y.Y, Z.Y}, {X.Z, Y.Z, Z.Z}}; }
	// carries the bone From and the side its joint folds to onto To
	static FTurn Carry(FV3 From, FV3 FromSide, FV3 To, FV3 ToSide)
	{
		const auto Frame = [](FV3 D, FV3 S) { D = Unit(D); const FV3 N = Unit(Cross(D, S)); return Columns(Cross(N, D), D, N); }; return Frame(To, ToSide) * Frame(From, FromSide).Back();
	}
};

namespace HorseRig      // the joints of tools/horse/rig.py that the rider and the reins touch
{
constexpr int Joints = 42, Pelvis = 1, Loin = 2, Chest = 3, Withers = 4, Neck1 = 5, Neck2 = 6, Neck3 = 7, Head = 8, Jaw = 9, EarL = 10, EarR = 11;
}

inline FV3 Through(const float* M, FV3 P) { return {M[0] * P.X + M[1] * P.Y + M[2] * P.Z + M[3], M[4] * P.X + M[5] * P.Y + M[6] * P.Z + M[7], M[8] * P.X + M[9] * P.Y + M[10] * P.Z + M[11]}; }
inline FTurn TurnOf(const float* M) { const FV3 X = Unit({M[0], M[4], M[8]}), Y0 = {M[1], M[5], M[9]}, Z = Unit(Cross(X, Y0)); return FTurn::Columns(X, Cross(Z, X), Z); }
inline void Put(float* M, const FTurn& R, FV3 Rest, FV3 At) { const FV3 T = At - R(Rest); const float N[12] = {R.A.X, R.A.Y, R.A.Z, T.X, R.B.X, R.B.Y, R.B.Z, T.Y, R.C.X, R.C.Y, R.C.Z, T.Z}; std::memcpy(M, N, sizeof N); }

// The horse: two clips mixed, then what this moment adds to them (the slope under it, the lean of a turn, ears, breath).
// Rows is the clip table's first and last row for each move; Poses its rows of Joints x 12 floats.
struct FHorseRows { const float* Poses = nullptr; float First[size_t(EHorseMove::Count)] = {}, Last[size_t(EHorseMove::Count)] = {}; };
struct FHorseMood { float Ears = 0, Look = 0, Nod = 0; };      // Ears: 0 forward to 1 pinned back; Look and Nod turn the head, radians

inline void PoseHorse(const FHorseRows& T, const FHorse& H, const FHorseMood& Mood, float* Out)
{
	const auto Sample = [&](EHorseMove Move, float At, float Weight)
	{
		const float R = T.First[size_t(Move)] + (T.Last[size_t(Move)] - T.First[size_t(Move)]) * std::clamp(At, 0.f, 1.f), Lo = std::floor(R), F = R - Lo; const float* A = T.Poses + size_t(Lo) * HorseRig::Joints * 12;
		const float* B = Lo + 1 <= T.Last[size_t(Move)] ? A + HorseRig::Joints * 12 : A; for (int I = 0; I < HorseRig::Joints * 12; ++I) Out[I] += Weight * (A[I] + (B[I] - A[I]) * F);
	};
	std::memset(Out, 0, sizeof(float) * HorseRig::Joints * 12); const float K = H.Mix * H.Mix * (3 - 2 * H.Mix); Sample(H.Move, H.At, K); if (K < 1.f) Sample(H.Was, H.WasAt, 1.f - K);
	// neck, head and ears turn about their own joints, each carrying what hangs from it
	const auto Twist = [&](int Joint, FV3 Rest, const FTurn& R, std::initializer_list<int> Bones) { const FV3 At = Through(Out + Joint * 12, Rest); for (int I : Bones) { float* M = Out + I * 12; const FTurn B{{M[0], M[1], M[2]}, {M[4], M[5], M[6]}, {M[8], M[9], M[10]}}; const FV3 P = R(FV3{M[3], M[7], M[11]} - At) + At; const FTurn N = R * B; const float V[12] = {N.A.X, N.A.Y, N.A.Z, P.X, N.B.X, N.B.Y, N.B.Z, P.Y, N.C.X, N.C.Y, N.C.Z, P.Z}; std::memcpy(M, V, sizeof V); } };
	if (std::fabs(Mood.Look) + std::fabs(Mood.Nod) > .002f)
	{
		const FTurn Third = FTurn::Yaw(Mood.Look / 3) * FTurn::Pitch(Mood.Nod / 3); Twist(HorseRig::Neck1, {0, 1.340f, .560f}, Third, {5, 6, 7, 8, 9, 10, 11, 38, 39, 40, 41}); Twist(HorseRig::Neck2, {0, 1.560f, .680f}, Third, {6, 7, 8, 9, 10, 11, 39, 40, 41}); Twist(HorseRig::Neck3, {0, 1.760f, .790f}, Third, {7, 8, 9, 10, 11, 40, 41});
	}
	if (Mood.Ears > .01f) for (int S = 0; S < 2; ++S) { const float X = S ? -1.f : 1.f; const FTurn B = TurnOf(Out + HorseRig::Head * 12); Twist(HorseRig::EarL + S, {.047f * X, 2.005f, .941f}, B * FTurn::Pitch(-.95f * Mood.Ears) * B.Back(), {HorseRig::EarL + S}); }
	// the whole animal leans into the turn and follows the slope, about the ground beneath it
	const float Slope = H.Pitch * (H.Move == EHorseMove::Rear ? .4f : .85f); const FTurn Tilt = FTurn::Roll(-H.Lean * .8f) * FTurn::Pitch(-Slope);
	for (int I = 0; I < HorseRig::Joints; ++I) { float* M = Out + I * 12; for (int C = 0; C < 4; ++C) { const FV3 V = Tilt({M[C], M[C + 4], M[C + 8]}); M[C] = V.X; M[C + 4] = V.Y; M[C + 8] = V.Z; } M[7] += H.Up; }
}

// The seventeen joints of the soldiers' kit
namespace Man
{
enum { Pelvis, Waist, Ribs, Collar, Head, ShoulderL, ElbowL, WristL, HipL, KneeL, AnkleL, ShoulderR, ElbowR, WristR, HipR, KneeR, AnkleR, Joints };
constexpr FV3 Rest[Joints] = {{0, 1, 0}, {0, 1.12f, 0}, {0, 1.28f, 0}, {0, 1.5f, 0}, {0, 1.59f, .01f}, {.195f, 1.445f, -.005f}, {.35929313f, 1.2184327f, -.02f}, {.49083725f, 1.0131373f, .015f}, {.1f, .95f, 0}, {.115f, .52f, .015f}, {.12f, .095f, -.02f},
	{-.195f, 1.445f, -.005f}, {-.35929313f, 1.2184327f, -.02f}, {-.49083725f, 1.0131373f, .015f}, {-.1f, .95f, 0}, {-.115f, .52f, .015f}, {-.12f, .095f, -.02f}};
}

enum class EArms : uint8_t { Reins, Strike, Guard, Couch, Point, Carry, Draw };      // Couch: the lance or spear levelled for the charge. Carry: the weapon held ready at his side. Draw: a bow, At is how far it is drawn
struct FSeat      // what the rider is doing
{
	EArms Arms = EArms::Reins; bool bLeft = false, bShield = false; float At = 0, Weight = 0;      // At runs 0 to 1 through a strike; Weight fades the arms in and out
	float Look = 0, Tilt = 0;      // where he looks, radians left of the horse's heading, and up
	float Hurt = 0, Mount = 1;     // Mount runs 0 to 1 from standing at the left stirrup to sitting in the saddle
};

// Horse is what PoseHorse made; Out takes Man::Joints x 12 floats, in the horse's own space
inline void PoseRider(const FHorse& H, const float* Horse, const FSeat& S, float* Out)
{
	const float* Back = Horse + HorseRig::Chest * 12; const FTurn B = TurnOf(Back); const float Pi = 3.14159265f;
	const auto Smooth = [](float A, float C, float V) { V = std::clamp((V - A) / (C - A), 0.f, 1.f); return V * V * (3 - 2 * V); };
	// He sits deep at a walk and a canter, rises to every other beat of the trot, and stands forward in the irons at a gallop and over a jump.
	const float Now = H.Mix * H.Mix * (3 - 2 * H.Mix); const auto Of = [&](EHorseMove M) { return (H.Move == M ? Now : 0.f) + (H.Was == M ? 1.f - Now : 0.f); };
	const float Phase = H.Move == EHorseMove::Trot ? H.At : H.WasAt, Rise = Of(EHorseMove::Trot) * std::max(0.f, std::sin(2 * Pi * Phase)) * .075f, Light = Of(EHorseMove::Gallop) + .8f * Of(EHorseMove::Jump), Rear = Of(EHorseMove::Rear), Sit = Of(EHorseMove::Stop), Beat = (H.Move == EHorseMove::Canter ? H.At : H.WasAt);
	const float Steep = std::atan2(B({0, 0, 1}).Y, std::hypot(B({0, 0, 1}).X, B({0, 0, 1}).Z));      // how far the horse's back points up
	FV3 P = Through(Back, {0, 1.655f + Rise + .070f * Light, .035f + .05f * Light - .03f * Sit});
	// his back stays nearly upright whatever the horse does; that is what riding is
	const float Fold = .06f + .10f * Of(EHorseMove::Trot) + .05f * Of(EHorseMove::Canter) * std::sin(2 * Pi * Beat) + .52f * Light - .22f * Sit + .40f * Rear + .3f * S.Hurt;
	const FTurn Level = FTurn::Yaw(std::atan2(B({0, 0, 1}).X, B({0, 0, 1}).Z)), Lean = FTurn::Roll(-H.Lean * .35f);
	const FTurn Hip = Level * Lean * FTurn::Pitch(-Steep * .55f + Fold * .55f - .10f);
	float Twist = std::clamp(S.Look, -1.1f, 1.1f) * .5f, Bow = 0, Tip = 0; const float Side = S.bLeft ? 1.f : -1.f, W = S.Weight;
	const float Draw = S.Arms == EArms::Strike ? Smooth(0.f, .32f, S.At) * (1 - Smooth(.34f, .56f, S.At)) : 0.f, Cut = S.Arms == EArms::Strike ? Smooth(.34f, .54f, S.At) * (1 - Smooth(.66f, 1.f, S.At)) : 0.f;
	Twist += W * (S.bLeft ? .30f * Draw + .55f * Cut : -.55f * Draw - .10f * Cut); Bow += W * (.10f * Draw + .32f * Cut); Tip += W * -Side * (.05f * Draw + .26f * Cut);      // he leans out over the side he strikes to
	if (S.Arms == EArms::Couch) { Bow += .12f * W; Twist -= .12f * W; }
	if (S.Arms == EArms::Draw) Twist += W * -.62f;      // the bow shoulder comes round towards the mark
	const FTurn Waist = Level * Lean * FTurn::Pitch(-Steep * .30f + Fold * .8f + Bow * .5f) * FTurn::Yaw(Twist * .35f) * FTurn::Roll(Tip * .45f), Ribs = Level * Lean * FTurn::Pitch(-Steep * .15f + Fold + Bow) * FTurn::Yaw(Twist * .8f) * FTurn::Roll(Tip), Collar = Ribs * FTurn::Yaw(Twist * .1f);
	const float Face = std::clamp(S.Look, -1.5f, 1.5f); const FTurn Head = Level * FTurn::Yaw(std::fabs(S.Look) < 1.55f ? Face * .92f : Face) * FTurn::Pitch(Fold * .12f - S.Tilt * .7f + .25f * S.Hurt);
	using namespace Man; FV3 At[Joints]; FTurn R[Joints]; const auto Off = [](int A, int C) { return Rest[C] - Rest[A]; };
	At[Pelvis] = P; R[Pelvis] = Hip; At[Man::Waist] = P + Hip(Off(Pelvis, Man::Waist)); R[Man::Waist] = Waist; At[Man::Ribs] = At[Man::Waist] + Waist(Off(Man::Waist, Man::Ribs)); R[Man::Ribs] = Ribs; At[Man::Collar] = At[Man::Ribs] + Ribs(Off(Man::Ribs, Man::Collar)); R[Man::Collar] = Collar; At[Man::Head] = At[Man::Collar] + Collar(Off(Man::Collar, Man::Head)); R[Man::Head] = Head;
	const auto Limb = [&](int Top, FV3 From, FV3 Goal, FV3 Pole, FV3 RestPole)
	{      // two bones reaching for a point, the middle joint pushed out towards Pole
		const FV3 U = Off(Top, Top + 1), L = Off(Top + 1, Top + 2); const float A = Len(U), C = Len(L); FV3 D = Goal - From; float Far = Len(D); const float Most = (A + C) * .998f; if (Far > Most) { D = D * (Most / Far); Far = Most; Goal = From + D; }
		const FV3 N = Unit(D); Pole = Unit(Pole - N * Dot(Pole, N)); const float Along = (A * A - C * C + Far * Far) / (2 * Far), Out2 = std::sqrt(std::max(0.f, A * A - Along * Along)); const FV3 Mid = From + N * Along + Pole * Out2;
		At[Top] = From; At[Top + 1] = Mid; At[Top + 2] = Goal; const FV3 Bent = Unit(Mid - (From + Goal) * .5f + Pole * .02f); R[Top] = FTurn::Carry(U, RestPole, Mid - From, Bent); R[Top + 1] = FTurn::Carry(L, RestPole, Goal - Mid, Bent);
	};
	for (int K = 0; K < 2; ++K)
	{
		const float X = K ? -1.f : 1.f; const int HipJ = K ? HipR : HipL; const FV3 Hold = At[Pelvis] + Hip(Off(Pelvis, HipJ));
		// the ball of the foot rests on the iron, heel down, toe a little out; the knee lies against the saddle flap
		const FV3 Iron = Through(Back, {.362f * X, .800f, .100f - .06f * Light + .10f * (Sit + Rear)}); const FTurn Foot = Level * FTurn::Yaw(.30f * X) * FTurn::Pitch(-.20f - .1f * Light);
		const FV3 Ankle = Iron - Foot(FV3{0, -.095f, .125f}); Limb(HipJ, Hold, Ankle, B({.62f * X, .12f, 1.f}), {0, 0, 1}); R[HipJ + 2] = Foot; At[HipJ + 2] = Ankle;
	}
	// hands: a little above the withers, together, following the horse's mouth
	const FV3 Bit = Through(Horse + HorseRig::Head * 12, {0, 1.40f, 1.28f}); const FV3 Quiet = At[Pelvis] + Level({0, .235f, .33f + .05f * Light});
	for (int K = 0; K < 2; ++K)
	{
		const float X = K ? -1.f : 1.f; const int Top = K ? ShoulderR : ShoulderL; const FV3 From = At[Man::Ribs] + Ribs(Off(Man::Ribs, Top)); const FV3 Rein = Mix(Quiet, Bit, .055f + .05f * Rear) + Level(K == 0 && S.bShield ? FV3{.27f, -.07f, -.04f} : FV3{.062f * X, 0, 0});
		FV3 Goal = Rein, Pole = Level(K == 0 && S.bShield ? FV3{.55f, -.8f, -.45f} : FV3{.75f * X, -.55f, -.65f}); FTurn Hand = FTurn::Carry(Off(Top + 1, Top + 2), {0, 0, 1}, Level({-.20f * X, -.15f, 1.f}), Level({-X * .8f, .5f, 0})); bool bFree = true;
		if (S.Arms == EArms::Draw && W > 0.f)
		{      // the bow arm straight at the mark, the string to the corner of his mouth
			const float Turned = std::clamp(S.Look, -2.1f, 2.1f); const FV3 Aim = Level(FV3{std::sin(Turned) * std::cos(S.Tilt), std::sin(S.Tilt), std::cos(Turned) * std::cos(S.Tilt)}); const FV3 Grip = At[Man::Collar] + Aim * .62f + FV3{0, -.02f, 0};
			Goal = Mix(Rein, K == 0 ? Grip : Grip - Aim * (.10f + .46f * S.At) + FV3{0, .02f, 0}, W); Pole = Mix(Pole, K == 0 ? FV3{0, -1.f, 0} : Cross(Aim, FV3{0, 1, 0}) * .5f - Aim + FV3{0, .15f, 0}, W);
			Limb(Top, From, Goal, Pole, {0, 0, -1}); R[Top + 2] = W < .5f ? Hand : K == 0 ? FTurn::Carry(Off(Top + 1, Top + 2), {0, 0, 1}, Aim, {0, 1, 0}) : R[Top + 1]; continue;
		}
		if (K == 1 && W > 0.f && S.Arms != EArms::Reins)
		{      // the sword arm. Goals are in the frame of the ribs, from the shoulder.
			FV3 To{}, Elbow{-.8f, -.3f, -.5f};
			if (S.Arms == EArms::Strike)
			{
				const FV3 High = S.bLeft ? FV3{.16f, .40f, .02f} : FV3{-.22f, .40f, -.22f}, Low = S.bLeft ? FV3{.56f, -.22f, .26f} : FV3{-.40f, -.42f, .16f}, After = S.bLeft ? FV3{.34f, -.34f, .16f} : FV3{-.30f, -.38f, -.30f}, Ready{-.17f, -.33f, .20f};
				To = S.At < .34f ? Mix(Ready, High, Smooth(0, .30f, S.At)) : S.At < .54f ? Mix(High, Low, Smooth(.34f, .54f, S.At)) + FV3{0, 0, .24f * std::sin(Pi * Smooth(.34f, .54f, S.At))} : S.At < .70f ? Mix(Low, After, Smooth(.54f, .70f, S.At)) : Mix(After, Ready, Smooth(.70f, 1.f, S.At));
			}
			else if (S.Arms == EArms::Guard) { To = S.bLeft ? FV3{.30f, .10f, .32f} : FV3{-.20f, .06f, .36f}; }
			else if (S.Arms == EArms::Couch) { const float Thrust = Smooth(.12f, .45f, S.At) * (1 - Smooth(.52f, .95f, S.At)); To = {-.10f, -.30f + .30f * Smooth(.15f, .8f, S.Look), .06f + .34f * Thrust - .16f * Smooth(0.f, .12f, S.At) * (1 - Smooth(.12f, .3f, S.At))}; Elbow = {-.6f, .1f, -1.f}; }
			else if (S.Arms == EArms::Point) To = {-.16f, .16f, .52f};
			else To = {-.17f, -.33f, .20f};
			Goal = Mix(Rein, From + Ribs(To), W); Pole = Mix(Pole, Ribs(Elbow), W); bFree = W < .5f;
		}
		Limb(Top, From, Goal, Pole, {0, 0, -1}); R[Top + 2] = bFree ? Hand : R[Top + 1]; if (K == 1 && S.Arms == EArms::Couch && W >= .5f) R[Top + 2] = Level * FTurn::Yaw(std::clamp(S.Look, -1.3f, 1.1f)) * FTurn::Pitch(.05f - std::clamp(S.Tilt, -.6f, .4f) * .7f);      // the point goes where he looks, over the horse's neck or beside it
		if (K == 1 && S.Arms == EArms::Carry && W >= .5f) R[Top + 2] = Level * FTurn::Roll(.16f) * FTurn::Pitch(-1.22f - .1f * Light);      // point up, clear of the horse's neck
	}
	if (S.Mount < 1.f)
	{      // left foot in the iron, up, and the right leg over: the body travels, the limbs above have already found their places
		const float Lift = Smooth(.18f, .62f, S.Mount), Over = Smooth(.45f, .90f, S.Mount); const FV3 Move = FV3{.58f * (1 - Over), -.62f * (1 - Lift), -.10f * (1 - Over)}; const float Bend = std::sin(Pi * std::clamp(S.Mount, 0.f, 1.f));
		for (int I = 0; I < Joints; ++I) if (I < HipL || (I > AnkleL && I < HipR)) At[I] = At[I] + Level(Move);
		const FV3 HL = At[Pelvis] + Hip(Off(Pelvis, HipL)), HR = At[Pelvis] + Hip(Off(Pelvis, HipR)), FootL = At[AnkleL], FootR = At[AnkleR]; const FV3 Ground{HR.X + .05f, .095f, HR.Z - .10f}, Swing = Through(Back, {-.05f, 1.95f, -.55f});
		Limb(HipL, HL, S.Mount < .15f ? Mix(FV3{HL.X, .095f, HL.Z}, FootL, Smooth(0, .15f, S.Mount)) : FootL, Level({.5f, .2f, 1}), {0, 0, 1}); const FV3 G = S.Mount < .25f ? Ground : S.Mount < .62f ? Mix(Ground, Swing, Smooth(.25f, .62f, S.Mount)) : Mix(Swing, FootR, Smooth(.62f, 1.f, S.Mount));
		Limb(HipR, HR, G, Level({-.6f, .3f - Bend * .2f, 1}), {0, 0, 1}); (void)Bend;
	}
	for (int I = 0; I < Joints; ++I) Put(Out + I * 12, R[I], Rest[I], At[I]);
}

// The two extra joints of an archer: the middle of the string, and the arrow with its nock at the origin and its point along +z.
// Drawn is 0 to 1; without an arrow on the string it is shrunk to nothing. Out is what PoseRider filled, with room for 19 joints.
inline void PoseBow(float* Out, float Drawn, bool bArrow)
{
	using namespace Man; const float* Hand = Out + WristL * 12; std::memcpy(Out + 17 * 12, Hand, 12 * sizeof(float)); constexpr FV3 String{.535f, 1.085f, .040f}; const FV3 Still = Through(Hand, String), Pull = Through(Out + WristR * 12, Rest[WristR]);
	const FV3 Nock = Mix(Still, Pull, std::clamp(Drawn * 3.f, 0.f, 1.f)), Shift = Nock - Still; Out[17 * 12 + 3] += Shift.X; Out[17 * 12 + 7] += Shift.Y; Out[17 * 12 + 11] += Shift.Z;
	const FV3 Grip = Through(Hand, Rest[WristL]), Z = Unit(Grip - Nock), X = Unit(Cross(FV3{0, 1, 0}, Z)), Y = Cross(Z, X); const float K = bArrow ? 1.f : 0.f;
	const float M[12] = {X.X * K, Y.X * K, Z.X * K, Nock.X, X.Y * K, Y.Y * K, Z.Y * K, Nock.Y, X.Z * K, Y.Z * K, Z.Z * K, Nock.Z}; std::memcpy(Out + 18 * 12, M, sizeof M);
}
}
