// From unreal/Strand: g++ -std=c++17 -O2 -ISource/Strand/Core Tests/blur_test.cpp -o /tmp/blur && /tmp/blur
#include "StrandBlur.h"
#include <cstdio>
using namespace Strand;
static int Bad = 0; static void Check(bool b, const char* What, float V) { std::printf("%s  %-62s %.3f\n", b ? "ok  " : "FAIL", What, V); Bad += !b; }
static float Go(FBlur& B, FBlurSense& S, float Speed, float TurnRate, float Seconds, float Hz = 60) { float A = 0; for (int I = 0, N = int(Seconds * Hz); I < N; ++I) { S.X += Speed / Hz; S.Yaw += TurnRate / Hz; A = B.Step(S, 1 / Hz); } return A; }
int main()
{
	FBlur B; FBlurSense S; float V = Go(B, S, 0, 0, 2); Check(std::fabs(V - FBlur::Calm) < 0.01f, "standing: a little", V); V = Go(B, S, 4, 0, 2); Check(V < 0.13f, "walking: the same", V);
	V = Go(B, S, 8, 0, 2); Check(V > 0.4f, "sprinting: strong", V); const float Fast = V; V = Go(B, S, 8, 4, 0.1f); Check(V < 0.13f, "sprinting and spinning round: held back at once", V); V = Go(B, S, 8, 0, 1.f); Check(V > 0.38f, "looking ahead again: strong again", V); V = Go(B, S, 0, 0, 2); Check(V < 0.13f, "stopping: fades", V);
	S.Hurt = 0.4f; V = Go(B, S, 0, 0, 0.034f); Check(V > 0.38f, "struck: a jolt", V); V = Go(B, S, 0, 0, 1.f); Check(V < 0.14f, "and gone within a second", V); S.X += 300; V = Go(B, S, 0, 0, 0.034f); Check(V < 0.14f, "carried to another place: no blur", V);
	FBlur A30, A120; FBlurSense S30, S120; const float P = Go(A30, S30, 8, 0, 0.3f, 30), Q = Go(A120, S120, 8, 0, 0.3f, 120); Check(std::fabs(P - Q) < 0.05f, "the same at 30 and 120 frames a second, difference", std::fabs(P - Q));
	FBlur D; FBlurSense F; F.bFlying = true; F.Walk = 20; F.Run = 64; V = Go(D, F, 13, 0, 2); Check(V < 0.13f, "gliding slowly: a little", V); V = Go(D, F, 42, 0, 2); Check(V > 0.25f && V < Fast, "cruising: less than a sprint, so that the ground stays readable", V); V = Go(D, F, 68, 0, 2); Check(V > Fast, "diving: the strongest", V); V = Go(D, F, 60, 1.f, 1); Check(V > 0.35f, "banking hard at speed: still streaks", V); S.Yaw = 3.14f; Go(B, S, 0, 0, 1); S.Yaw = -3.14f; V = Go(B, S, 8, 0, 1.f); Check(V > 0.3f, "looking across the turn from +180 to -180 degrees", V); return Bad;
}
