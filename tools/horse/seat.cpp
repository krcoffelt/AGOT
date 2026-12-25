// Pose a horse and its rider with the game's own code and write the matrices, so that ride.py can show them without Unreal.
//   c++ -std=c++17 -O2 -I../../unreal/Strand/Source/Strand/Core seat.cpp -o seat && ./seat horse.sanim out.bin Clip,at,arms,left,armsAt,look[,mount[,lean]] ...
#include "StrandSeat.h"
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <string>
using namespace Strand;
int main(int C, char** V)
{
	if (C < 4) return 2;
	std::ifstream F(V[1], std::ios::binary); const std::vector<char> B((std::istreambuf_iterator<char>(F)), {}); uint32_t Head[3]; std::memcpy(Head, B.data() + 4, 12); if (Head[0] != HorseRig::Joints || Head[1] != size_t(EHorseMove::Count)) { std::puts("not our horse"); return 1; }
	std::vector<float> Rows(Head[2] * size_t(Head[0]) * 12); FHorseRows T; std::vector<std::string> Names;
	for (uint32_t I = 0; I < Head[1]; ++I) { const char* P = B.data() + 16 + I * 28; uint32_t R[2]; std::memcpy(R, P + 16, 8); T.First[I] = float(R[0]); T.Last[I] = float(R[1]); Names.push_back(std::string(P, strnlen(P, 16))); }
	std::memcpy(Rows.data(), B.data() + 16 + Head[1] * 28, Rows.size() * 4); T.Poses = Rows.data(); std::ofstream O(V[2], std::ios::binary);
	for (int A = 3; A < C; ++A)
	{
		std::vector<std::string> W(1); for (const char* P = V[A]; *P; ++P) { if (*P == ',') W.emplace_back(); else W.back() += *P; } const auto N = [&](size_t I, float D) { return I < W.size() ? float(std::atof(W[I].c_str())) : D; };
		FHorse H; for (size_t I = 0; I < Names.size(); ++I) if (Names[I] == W[0]) H.Move = H.Was = EHorseMove(I);
		H.At = H.WasAt = N(1, 0); H.Lean = N(7, 0); FSeat S; S.Arms = EArms(int(N(2, 0))); S.bLeft = N(3, 0) > 0; S.At = N(4, 0); S.Weight = S.Arms == EArms::Reins ? 0.f : 1.f; S.Look = N(5, 0); S.Mount = N(6, 1); S.bShield = true;
		float Horse[HorseRig::Joints * 12], Rider[(Man::Joints + 2) * 12]; PoseHorse(T, H, {}, Horse); PoseRider(H, Horse, S, Rider); PoseBow(Rider, S.Arms == EArms::Draw ? S.At : 0.f, S.Arms == EArms::Draw);
		for (float X : Rider) if (!std::isfinite(X)) { std::printf("%s: the rider came apart\n", V[A]); return 1; }
		O.write(reinterpret_cast<char*>(Horse), sizeof Horse); O.write(reinterpret_cast<char*>(Rider), sizeof Rider);
	}
}
