// A dragon's body, worked out bone by bone every frame in plain C++17. No engine types.
// The clips say roughly how it holds itself; on top of them the tail follows the hips with increasing lag and rests on the ground,
// the neck and the wings follow through with weight, and the feet hang in the air, reach for the ground, and stay where they are put.
// What it decides to do (land, walk, bite, seize another dragon) is in StrandClaws.h. Tests/beast_test.cpp runs both on their own.
#pragma once
#include "StrandHeroes.h"
#include <functional>
#include <string>
#include <vector>

namespace Strand
{
struct FQuatf4 { float X = 0, Y = 0, Z = 0, W = 1; };
struct FAxes { FVec X{1, 0, 0}, Y{0, 1, 0}, Z{0, 0, 1}; FVec Out(const FVec& V) const { return X * V.X + Y * V.Y + Z * V.Z; } FVec In(const FVec& V) const { return {X.Dot(V), Y.Dot(V), Z.Dot(V)}; } };
FAxes Facing(float Yaw, float Pitch, float Roll);      // the way a dragon's body lies: Z to the nose, Y up through the back, X to its left

struct FBeastJoint { std::string Name; int Parent = -1; FVec Rest; };
struct FBeastClip { std::string Name; int First = 0, Last = 0; float Seconds = 1; };

// one skeleton with its clips, shared by every dragon that wears it
class FBeastRig
{
public:
	// Bones: the text of a .sbone file, which tools/dragonkit/beast_rig.py explains. Rows: three rows of four floats a joint, as in the .sanim files.
	// Nothing here depends on what the bones are called or on how many legs, tail bones or fingers there are.
	// "Glide" is the one clip it must have. A dragon with no "Idle" gets a standing pose made from the pose it was modelled in, wings folded.
	bool Load(const std::string& Bones, const std::vector<FBeastClip>& InClips, const float* Rows, int RowCount, int JointCount);
	const FBeastClip* Clip(const char* Name) const;
	struct FLeg { int Hip = -1, Knee = -1, Foot = -1; float Side = 1; bool bFore = false, bWing = false; std::vector<int> Toes; }; struct FWingBones { int Arm = -1, Fore = -1, Hand = -1, Claw = -1; std::vector<int> Fingers, Tips; std::vector<float> Order, TipOrder; float Side = 1; };
	std::vector<FBeastJoint> Joints; std::vector<FBeastClip> Clips; std::vector<FQuatf4> Turns; std::vector<FVec> Offsets;      // for every clip row, how each joint is turned against its parent and where it sits from it
	std::vector<int> Tail, Neck, Spine; std::vector<FLeg> Legs; std::array<FWingBones, 2> Wings; std::vector<uint8_t> Part;      // Part: 0 trunk, 1 leg, 2 wing, 3 neck and head, 4 saddle and rider
	FQuatf4 CollarTurn; FVec CollarAt;      // the saddle as the neck under the harness sees it
	int Root = 0, Hips = 0, Chest = 0, Head = 0, Jaw = -1, Seat = -1, Collar = -1; FVec Mouth, Saddle; float Stand = 4.7f, Long = 20.f; bool bWingWalk = false;      // Stand: how high the flying point sits above the soles. bWingWalk: its folded wings are its front feet
private:
	void MakeStand(); void Place(int Row, std::vector<FQuatf4>& Turn, std::vector<FVec>& At) const;
};

// what the body is asked to show this frame. Metres and seconds in the battle's axes
struct FBeastWish
{
	FVec Pos, Vel; float Yaw = 0, Pitch = 0, Roll = 0, YawRate = 0, Flap = 0, FlapAmount = 0.5f;      // Flap: how far through a wingbeat, 0 to 2 pi, counted as FDragon::Flap is
	float Ground = 0;                                    // 0 flying, 1 standing on its feet
	float Reach = 0;                                     // legs stretched toward the ground before it is touched
	float Fold = 0;                                      // wings folded away
	float Fire = 0, Beat = 0, Coil = 0, Jaw = 0;         // Beat: hard wing strokes; Coil: -1 neck drawn back, 1 thrown forward; Jaw: 0 shut, 1 wide
	float Thrash = 0, Limp = 0, Crouch = 0;              // Thrash: shaking what is in the jaws; Limp: hurt and hanging; Crouch: before a leap
	FVec Look{0, 0, 1}; bool bGrip = false; FVec Grip; float GripPull = 0;      // Look: a direction. Grip: a point the mouth should be at, and how firmly
	std::array<FVec, 4> Claw{}; std::array<float, 4> ClawPull{}, Clench{};      // for each leg: a point its talons should be at, how firmly, and the toes: -1 spread wide, 1 shut
	float Ridden = 0;                                    // 1 while the player looks out from its back: the wings then keep clear of the eye
	std::function<float(float, float)> GroundAt;
};
struct FFootfall { FVec At; float Weight = 0; int Leg = 0; };

// All the space a dragon's body can fill, in its own axes with the origin under its feet, for one metre of its length. The wings beat far above and below
// the pose the model was made in, so whatever decides if it is in view has to ask this and not the model. Tests/beast_test.cpp holds the bodies to it.
struct FBeastRoom { FVec Low{-0.85f, -0.5f, -0.85f}, High{0.85f, 0.85f, 0.5f}; };

class FBeastBody
{
public:
	void Reset(const FBeastRig* InRig, float Length);
	void Step(float Dt, const FBeastWish& Wish);
	bool Collar(float* Row) const;      // where the rider's harness lies: on the neck, not on the saddle, or it would float off when the neck bends. Twelve floats as in Rows, from the saddle's space
	void Jolt(const FVec& Push) { Shove = Shove + Push; }      // a blow or a landing: everything loose swings with it. Metres a second
	const std::vector<float>& Rows() const { return Out; }     // twelve floats a joint, ready for the bone texture
	FVec Mouth() const { return ToWorld(MouthAt); } FVec Saddle() const { return ToWorld(SaddleAt); } FVec Joint(int I) const { return ToWorld(Place[size_t(I)]); }
	FVec ToWorld(const FVec& P) const { return Spot + Frame.Out(P * Size); } FVec ToModel(const FVec& P) const { return Frame.In(P - Spot) * (1.f / Size); }
	const FBeastRig* Rig = nullptr; float Size = 1; FAxes Frame; FVec Spot;      // where to draw it: Spot is under its feet
	std::vector<FFootfall> Footfalls;      // feet that came down in the last step
	bool Planted(int Leg) const { return Feet[size_t(Leg)].Swing < 0.f; } FVec Sole(int Leg) const { return Feet[size_t(Leg)].At; }
	FVec Talon(int Leg) const { const size_t F = size_t(Rig->Legs[size_t(Leg)].Foot); return ToWorld(Place[F] + Spun(Turn[F], Grip(size_t(Leg)))); }      // the middle of what this foot can close on
	float LegReach(int Leg) const { return LegSpan[size_t(Leg)] * Size; }      // from its hip to its ankle at full stretch, metres
	FVec Up(int Joint, const FVec& V) const;      // turns a direction from a joint's rest pose into the battle's axes
private:
	struct FSpring { float X = 0, V = 0; void To(float Goal, float Stiff, float Damp, float Dt) { V += ((Goal - X) * Stiff - V * Damp) * Dt; X += V * Dt; } };
	struct FFoot { FVec At, From; float Swing = -1, Length = 0.4f, Rest = 0; };
	void Blend(float Dt, const FBeastWish& W); void Forward(int From = 0); void Bend(int Joint, const FVec& Axis, float Angle); void Aim(int Joint, const FVec& Was, const FVec& Now, float Most = 9.f);
	FVec Grip(size_t Leg) const; static FVec Spun(const FQuatf4& Q, const FVec& V); void Stretch(size_t Leg, const FVec& To, float Firm, const FQuatf4& Foot); void Clutch(float Dt, const FBeastWish& W);
	void Limbs(float Dt, const FBeastWish& W); void Walk(float Dt, const FBeastWish& W); void Plant(float Dt, const FBeastWish& W); void Trail(float Dt, const FBeastWish& W); void Seize(const FBeastWish& W, float Dt); void Clear(const FBeastWish& W); void ClearGround(const FBeastWish& W);
	std::vector<FQuatf4> Local, Turn; std::vector<FVec> Place, Offset; std::vector<float> Out; FVec MouthAt, SaddleAt, Shove, WasPos, WasVel, Pull;
	std::vector<FVec> Palm, Fist; std::vector<float> LegSpan; std::array<FVec, 4> ClawAt{}; std::array<float, 4> ClawMix{}, Shut{};
	std::vector<FFoot> Feet; std::vector<FVec> TailDirection, TailVelocity, TailRest, Home; std::vector<FQuatf4> HomeTurn; FVec GripAt; std::vector<float> Links; FSpring NeckYaw, NeckPitch, HeadYaw, HeadPitch, JawAt, Squat, Sway, Twist, Hang; std::vector<FSpring> LegSwing, LegSpread; FSpring Tip[2], Wrist[2], Lift[2], FoldLag[2];
	float Load = 0, LegLong = 4, Clock = 0, Gait = 0, Stride = 0, HandWas[2] = {0, 0}, FlyRow = 0, FlyMix = 0, DiveMix = 0, FireMix = 0, Grab = 0, TailPhase = 0; bool bFresh = true;
};
}
