// Whose arms each company carries: a side never bears the other's, every house takes the field, and a man in the siege keeps his.
#include "StrandHouses.h"
#include "StrandSiege.h"
#include <cstdio>
#include <set>
using namespace Strand;
#define CHECK(x) do {if(!(x)) {std::printf("FAIL line %d %s\n",__LINE__,#x);return 1;}} while(0)

static bool Fits(int Side, EHouse House) { return Side ? House>=Hightower && House<HouseCount : House>=Footly && House<Hightower; }

int main()
{
    {
        FBattle B(948);
        std::set<int> Seen;
        for(int Id=0;Id<int(B.Companies.size());++Id)
        {
            const EHouse House=HouseOfCompany(B.Companies[Id].Side,Id);
            CHECK(Fits(B.Companies[Id].Side,House));
            Seen.insert(House);
        }
        CHECK(int(Seen.size())==HouseCount-1);
        for(int Side=0;Side<2;++Side) CHECK(Fits(Side,HouseOfSide(Side)));
    }
    Town::SelectSiege(true);
    FBattle B(948); FDragon A(0),R(1); FSiege S(B,0,&A,&R);
    std::vector<int> First(B.Count);
    auto House=[&](int I){ return S.Cohort[I]>=0 ? HouseOfCohort(S.Cohort[I]) : HouseOfCompany(B.Side[I],B.Company[I]); };
    for(int I=0;I<B.Count;++I) { First[I]=House(I); CHECK(Fits(B.Side[I],House(I))); }
    for(int K=0;K<150*30 && !S.Done;++K) B.Step(1.f/30);
    for(int I=0;I<B.Count;++I) CHECK(House(I)==First[I]);
    std::printf("Every company bears its own side's arms, and keeps them\n");
}
