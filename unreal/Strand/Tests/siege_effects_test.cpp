// Link against the same Core objects as siege_evac_test. No Unreal renderer required.
#include "StrandFx.h"
#include "StrandSiege.h"
#include <cstdio>

using namespace Strand;
#define CHECK(X) do { if (!(X)) { std::printf("FAIL line %d: %s\n", __LINE__, #X); return 1; } } while (0)

int main()
{
    Town::SelectSiege(true);
    FBattle B(948, .35f); // hold the fixture roster constant across play-balance changes
    FDragon A(0), D(1);
    const FDragon* Pair[] = {&A, &D};
    FSiege S(B, 0, &A, &D);
    FFx Fx;
    auto Frame = [&](FVec Eye) {
        for (auto& Sheet : Fx.New) Sheet.clear();
        Fx.Step(B, Pair, Eye, {0,0,1}, 1.f/30);
    };
    const FVec Gate{0,14,620}, West{Town::PostX-10,12,Town::PostZ};
    S.Stage = 5;
    Frame(Gate);
    CHECK(Fx.Timber.empty());
    S.Timber = 0;
    S.Cleared = true;
    for (int I=0; I<4; ++I) S.Ignite({0,14,633},0);
    CHECK(S.Broken && B.Portal[0]==0);
    Frame(Gate);
    CHECK(Fx.Timber.size()==16 && Fx.New[size_t(ESheet::Spark)].size()>=32);
    for (auto& T : Fx.Timber)
    {
        CHECK(T.Velocity.Z!=0 && T.Life>0 && T.Life<2.f);
        CHECK(T.Position(T.Life).Y < T.Origin.Y);
    }
    S.RamWork = 1;
    Frame(West);
    CHECK(Fx.Timber.size()==FFx::MaxTimber);
    for (int I=16; I<FFx::MaxTimber; ++I) CHECK(Fx.Timber[I].Velocity.X!=0);
    for (int I=0; I<80; ++I) Frame(West);
    CHECK(Fx.Timber.empty());
    Fx.Reset();
    Frame(Gate);
    Frame(West);
    CHECK(Fx.Timber.empty());
    Fx.Reset();
    S.Broken=false;
    S.RamWork=0;
    Frame(Gate);
    S.Broken=true;
    S.RamWork=1;
    Frame({700,100,600});
    Frame(Gate);
    Frame(West);
    CHECK(Fx.Timber.empty());
    std::puts("North breach, west ram, lifetime, repeat frames and late start passed");

    S.Stage = 8;
    for (int J=0; J<6; ++J)
    {
        Fx.Reset();
        S.District.fill(0);
        S.District[J]=1;
        int Flames=0, Left=0, Right=0;
        const auto P=Hearths[J];
        for (int I=0; I<120; ++I)
        {
            Frame(P);
            for (const auto& C : Fx.New[size_t(ESheet::Fire)])
            {
                if (C.Look!=ELook::Flame || (C.At-P).Length()>15.f) continue;
                ++Flames;
                const float Clearance = C.At.Y-HeightAt(C.At.X,C.At.Z);
                if (J==2 || J==4)
                {
                    CHECK(Clearance>4 && Clearance<10);
                    const float Side=C.At.Z-P.Z;
                    if (Side<0) ++Left; else ++Right;
                }
                else CHECK(std::abs(Clearance-.85f)<.01f);
            }
        }
        CHECK(Flames>=20 && Flames<=25);
        if (J==2 || J==4) CHECK(Left && Right);
        S.District[J]=0;
        for (int I=0; I<40; ++I)
        {
            Frame(P);
            for (const auto& C : Fx.New[size_t(ESheet::Fire)])
                CHECK(C.Look!=ELook::Flame || (C.At-P).Length()>15.f);
        }
        std::printf("District %d: %d flames in 4 s, clearance and quenching passed\n",J,Flames);
    }
    S.Trench[4].Heat=1;
    for (int I=0; I<30; ++I) Frame({0,14,Ditch});
    bool Lit=false;
    for (const auto& G : Fx.Glows) if (std::abs(G.At.Z-Ditch)<1 && G.At.Y>HeightAt(0,Ditch)) Lit=true;
    CHECK(Lit);
    std::puts("Nearby trench light passed");
}
