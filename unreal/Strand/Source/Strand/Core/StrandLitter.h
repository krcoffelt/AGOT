// Everything small that lies or grows on the field and stops nobody: where each piece goes, in plain C++17, so that it can be tried and drawn without Unreal.
#pragma once
#include <vector>

namespace Strand
{
enum class ELitter : unsigned char { PebblesA, PebblesB, PebblesC, WrackA, WrackB, Kelp, SeakaleA, SeakaleB, Samphire, Docks, DriftA, DriftB, ArrowsTeal, ArrowsRust, Planks, Charred, WheelBroken, Coil, CloakTeal, CloakRust, CloakDun, ClodsA, ClodsB, Shot, Crate, BoulderA, BoulderB, BoulderC, ScreeA, ScreeB, Count };
// the model's file name, and how many metres off it is still drawn (0: always)
struct FLitterKind { const char* Name; float Far; };
const FLitterKind& LitterKind(ELitter Kind);
// Sink: how deep it sits, in metres. bLean: it lies along the slope
struct FLitter { ELitter Kind; float X, Z, Yaw, Size, Sink; bool bLean; };
std::vector<FLitter> ScatterLitter();
}
