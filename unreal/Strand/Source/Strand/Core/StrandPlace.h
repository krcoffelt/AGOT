// Where the town plan lies on the battlefield. The plan (Core/StrandPlan*.h) is drawn in metres east and north of the market cross,
// with the river at height 0. The battle has its own axes: the Blacks come down from the camp in the north towards +z, the middle of the
// north gate is (0,633), and the ground there lies at y 11. Nothing is turned or mirrored, so distances and angles stay the same.
#pragma once

namespace Strand::Place
{
constexpr float East = 20.f, North = 825.f, Lift = 5.f;
constexpr float X(float PlanX) { return PlanX - East; }
constexpr float Z(float PlanZ) { return North - PlanZ; }
constexpr float PlanX(float X) { return X + East; }
constexpr float PlanZ(float Z) { return North - Z; }
}
