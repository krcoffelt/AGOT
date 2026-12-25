// Whose arms a company carries, on its banner and on every shield in it. Plain C++17 with no engine types.
// The numbers are the cells of T_HouseArms, which tools/armoury/houses.py draws in the same order. 0 means no arms at all.
#pragma once

namespace Strand
{
enum EHouse { NoHouse, Footly, Dustin, Blackwood, Rhaenyra, Hightower, Roxton, Peake, KingAegon, HouseCount };

// The lord a side fights for here, whose arms its heroes and its horsemen bear as well.
inline EHouse HouseOfSide(int Side) { return Side ? Hightower : Footly; }

// Three companies in eight of the Blacks are Footly's, and four in eight of the Greens Hightower's. Neighbours rarely share a house.
inline EHouse HouseOfCompany(int Side, int Company)
{
	constexpr EHouse Shares[2][8]{
		{Footly, Dustin, Blackwood, Footly, Rhaenyra, Dustin, Footly, Blackwood},
		{Hightower, Roxton, Hightower, Peake, Hightower, KingAegon, Hightower, Roxton}};
	return Shares[Side ? 1 : 0][unsigned(Company) % 8u];
}

// The siege gives its men jobs instead of companies; see Cohort in StrandSiege. The ladders and their reserve are the Winter Wolves.
inline EHouse HouseOfCohort(int Cohort)
{
	constexpr EHouse Jobs[11]{Dustin, Dustin, Blackwood, Footly, Footly, Blackwood, Dustin, Hightower, Hightower, Roxton, Peake};
	return Cohort >= 0 && Cohort < 11 ? Jobs[Cohort] : NoHouse;
}
}
