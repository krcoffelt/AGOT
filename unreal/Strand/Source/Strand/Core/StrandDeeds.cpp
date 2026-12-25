#include "StrandDeeds.h"
#include <algorithm>
#include <cmath>

namespace Strand
{
const std::array<FGift, 8> Gifts{{
	{"The Warhorn", "Swordsmen near you charge and will not break. The worse you are hurt, the harder they fight.", 70.f, 0.016f, 0.014f, 0.35f, 0.10f, 0.f, 70.f, 14.f, 130.f},
	{"Set Spears", "Companies near you close up and hold their ground, and no charge moves them.", 80.f, 0.028f, 0.014f, 0.35f, 0.f, 0.f, 55.f, 16.f, 90.f},
	{"Mark the Target", "Every bowman in range shoots at the company you are aiming at.", 120.f, 0.012f, 0.022f, 0.15f, 0.f, 0.8f, 45.f, 14.f, 260.f},
	{"Roar", "Your dragon's roar shakes every enemy company below you.", 130.f, 0.008f, 0.034f, 0.f, 0.f, 0.f, 80.f, 5.f, 150.f},
	{"Rally to Me", "Broken companies turn back to you, and those near you take new heart and fight harder.", 110.f, 0.034f, 0.022f, 0.50f, 0.f, 0.15f, 75.f, 12.f, 170.f},
	{"Into the Breach", "Companies near you follow you in at a run and hit harder.", 65.f, 0.016f, 0.034f, 0.50f, 0.20f, 0.f, 55.f, 11.f, 80.f},
	{"Loose Together", "Bowmen near you shoot far faster, at the company you are aiming at.", 130.f, 0.014f, 0.018f, 0.15f, 0.f, 1.2f, 50.f, 10.f, 150.f},
	{"Follow the Wings", "The host cheers as you pass over, and companies below you press forward.", 130.f, 0.020f, 0.012f, 0.12f, 0.12f, 0.f, 60.f, 12.f, 190.f},
}};

void FDeeds::Kill(int Men, bool bLeader)
{
	if (Hero < 0 || (Men <= 0 && !bLeader)) return; const bool bRider = Hero == 3 || Hero == 7;      // a dragon burns dozens in a breath, so each counts for less
	const float Worth = float(std::max(0, Men)) * (bRider ? 0.004f : 0.06f) + (bLeader ? 0.45f : 0.f); Renown = std::min(1.f, Renown + Worth); Ready = std::min(1.f, Ready + Worth * 0.5f);
}
void FDeeds::Fell() { Renown *= 0.25f; Left = 0; bUp = false; }
void FDeeds::Update(float Dt, float InX, float InZ, float Wounds, bool bStanding)
{
	if (Hero < 0) return; X = InX; Z = InZ; Hurt = std::clamp(Wounds, 0.f, 1.f); if (bUp && !bStanding) Fell(); bUp = bStanding;
	Renown = std::max(0.f, Renown - Dt * (0.008f + 0.014f * Renown)); Left = std::max(0.f, Left - Dt); if (bUp && Left <= 0.f) Ready = std::min(1.f, Ready + Dt / Gifts[size_t(Hero)].Price);
}
bool FDeeds::Use(float AtX, float AtZ, int InQuarry)
{
	if (!CanUse()) return false; Ready = 0; Left = Gifts[size_t(Hero)].Lasts; SpotX = AtX; SpotZ = AtZ; Quarry = InQuarry; return true;
}
FTouch FDeeds::Touch(const FTouched& Who) const
{
	FTouch T; if (Hero < 0 || !bUp) return T; const FGift& G = Gifts[size_t(Hero)]; const float D = std::hypot(Who.X - X, Who.Z - Z), Near = std::clamp(1.4f - D / G.Radius, 0.f, 1.f), Weight = Near * (0.4f + 0.6f * Renown); const bool bFriend = Who.Side == Side, bCalled = Left > 0.f && D < G.Reach;
	if (!bFriend)
	{
		T.Heart = -G.Dread * Weight; if (!bCalled) return T;
		if (Hero == 3) { T.Heart -= 0.05f * (1.2f - D / G.Reach); } else if (Hero == 0 || Hero == 5) T.Heart -= 0.012f; return T;
	}
	if (Who.bBroken) { T.bReturn = bCalled && Hero == 4; return T; }
	const float Rage = Hero == 0 ? 1.f + 0.8f * Hurt : 1.f, Kin = Who.bOwn ? 1.5f : 1.f; T.Heart = G.Heart * Weight * Kin; T.Skill = G.Skill * Weight * Rage * Kin; T.Haste = 1.f + G.Haste * Weight; T.Volley = 1.f + (Who.bBow ? G.Volley * Weight : 0.f);
	if (!bCalled) return T;
	switch (Hero)
	{
	case 0: if (Who.bOwn) { T.bCharge = true; T.Floor = 0.25f; T.Skill += 0.35f * Rage; } else T.Heart += 0.02f; break;
	case 1: if (!Who.bBow) { T.bBrace = true; T.Floor = 0.2f; T.Skill += 0.3f; } break;
	case 2: if (Who.bBow) { T.Quarry = Quarry; T.Volley += 0.35f; } break;
	case 4: T.Heart += 0.05f; T.Floor = 0.12f; T.Skill += 0.4f; break;
	case 5: if (!Who.bBow) { T.bCharge = true; T.Haste += 0.15f; T.Skill += 0.45f; } break;
	case 6: if (Who.bBow) { T.Quarry = Quarry; T.Volley += 1.1f; } break;
	case 7: T.Heart += 0.02f; if (!Who.bBow) { T.bCharge = true; T.Skill += 0.2f; } break;
	default: break;
	}
	return T;
}
float FDeeds::Pressure() const { return Hero < 0 || !bUp ? 0.f : (Hero == 3 || Hero == 7 ? 0.04f : 0.09f) * std::max(0.f, Renown - 0.15f); }
}
