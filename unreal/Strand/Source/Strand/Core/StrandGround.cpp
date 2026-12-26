#include "StrandGround.h"
#include "StrandSim.h"
#include <cmath>

namespace Strand::Ground
{
namespace
{
constexpr int Cell = 10, Columns = int(FieldW) / Cell, Rows = int(FieldD) / Cell;
int Column(float X) { return std::clamp(int((X + HalfW) / Cell), 0, Columns - 1); }
int Row(float Z) { return std::clamp(int((Z-MinZWorld)/Cell),0,Rows-1); }
struct FSurveyCell { std::vector<int> IDs; float Top=-1000; };
std::vector<FSurveyCell> Survey(Columns*Rows);
std::vector<FPlant> Trunks;
std::vector<FCampItem> Fires;
// A conservative, continuous flight envelope. The walker still uses exact solids.
// Pad the crowns for a wing tip between samples and taper the approach on all sides.
constexpr int Pitch=5, NX=int(FieldW)/Pitch+1, NZ=int(FieldD)/Pitch+1;
std::vector<float> Skyline;
void Stamp(float X,float Z,float R,float H)
{
    const int I=int((X+HalfW)/Pitch), J=int((Z-MinZWorld)/Pitch), N=int(R/Pitch)+1;
    for(int B=std::max(0,J-N);B<=std::min(NZ-1,J+N);++B)
        for(int A=std::max(0,I-N);A<=std::min(NX-1,I+N);++A)
            Skyline[B*NX+A]=std::max(Skyline[B*NX+A],H);
}
void BuildSkyline()
{
    Skyline.resize(NX*NZ);
    for(int J=0;J<NZ;++J) for(int I=0;I<NX;++I)
        Skyline[J*NX+I]=HeightAt(I*Pitch-HalfW,MinZWorld+J*Pitch);
    for(int Z=590;Z<1050;Z+=2) for(int X=-286;X<=286;X+=2) {
        const float Top=Town::RoofAt(float(X),float(Z));
        if(Top>-500) Stamp(float(X),float(Z),5.f,Top);
    }
    for(int J=0;J<Rows;++J) for(int I=0;I<Columns;++I) {
        float Top=Survey[J*Columns+I].Top;
        if(Top>-500) Stamp((I+.5f)*Cell-HalfW,MinZWorld+(J+.5f)*Cell,5.f,Top);
    }
    for(int Dir:{1,-1}) for(int J=0;J<NZ;++J) for(int I=0;I<NX;++I) {
        const int K=Dir>0 ? J*NX+I : NX*NZ-1-J*NX-I;
        if(I) Skyline[K]=std::max(Skyline[K],Skyline[K-Dir]-Pitch*.46f);
        if(J) Skyline[K]=std::max(Skyline[K],Skyline[K-Dir*NX]-Pitch*.46f);
    }
}
}
void BeginSurvey()
{
    Trunks.clear(); Fires.clear(); Skyline.clear();
    for(auto& C:Survey) { C.IDs.clear(); C.Top=-1000; }
}
void SurveyProp(float X,float Z,float Radius,float Top,bool Fire)
{
    if(Fire) { Fires.push_back({ECamp::Fire,X,Z,0,1,.73f}); return; }
    Skyline.clear();
    const int Id=int(Trunks.size());
    Trunks.push_back({EKind::Pine,X,Z,1,0,Radius});
    const float Pad=Radius+3;
    for(int J=Row(Z-Pad);J<=Row(Z+Pad);++J) for(int I=Column(X-Pad);I<=Column(X+Pad);++I) {
        auto& C=Survey[J*Columns+I];
        C.IDs.push_back(Id); C.Top=std::max(C.Top,Top);
    }
}
const std::vector<FPlant>& Landmarks() { return Trunks; }
const std::vector<FCampItem>& Camp() { return Fires; }
float Canopy(float X,float Z)
{
    if(Skyline.empty()) BuildSkyline();
    const float U=std::clamp((X+HalfW)/Pitch,0.f,float(NX-1)), V=std::clamp((Z-MinZWorld)/Pitch,0.f,float(NZ-1));
    const int I=std::min(int(U),NX-2), J=std::min(int(V),NZ-2);
    const float* P=Skyline.data()+J*NX+I;
    const float A=P[0]+(P[1]-P[0])*(U-I), B=P[NX]+(P[NX+1]-P[NX])*(U-I);
    return A+(B-A)*(V-J);
}
bool Clear(float& X,float& Z,float Radius)
{
    for(int Id:Survey[Row(Z)*Columns+Column(X)].IDs) {
        const auto& P=Trunks[Id];
        float A=X-P.X,B=Z-P.Z,R=P.Radius+Radius;
        if(A*A+B*B>=R*R) continue;
        const float D=std::hypot(A,B);
        X=P.X+(D>.0001f?A/D:1.f)*(R+.001f);
        Z=P.Z+(D>.0001f?B/D:0.f)*(R+.001f);
        return true;
    }
    return false;
}
float RiverBank(float X, float Z, float Bed)
{
	if (Z <= 560.f) return Bed;
	const float Edge = 587.f + 12.f*std::sin(X*.021f) + 10.f*std::sin(X*.009f);
	const float D = Z - Edge;
	const float Spur = std::hypot((X-83.f)*.95f, Z-751.f);
	const float T = std::clamp((143.f-Spur)/101.f, 0.f, 1.f);
	const float H = 1.3f + .082f*D + 29.f*T*T*(3.f-2.f*T) + 1.8f*std::sin(.023f*X+.04f*Z);
	const float Blend = std::clamp((D+4.f)/28.f,0.f,1.f);
	return Bed + Blend*Blend*(3.f-2.f*Blend)*(H-Bed);
}

namespace
{
float Ease(float T) { T = std::clamp(T, 0.f, 1.f); return T*T*(3.f - 2.f*T); }

// A tilted, grassed-over spur. Both ends have zero slope where they join the plain.
float Spur(float X, float Z, float CX, float CZ, float Width, float Depth, float Tilt)
{
	const float U = (X - CX) / Width, V = (Z - CZ - Tilt * (X - CX)) / Depth;
	const float T = std::max(0.f, 1.f - U * U - V * V);
	return T * T;
}

// From the tree line down to the old river terraces. Work in metres so the cut
// of the road, slopes, and distances to the ford stay independent of mesh density.
float Pasture(float X, float Z)
{
	const float Bank = Ease((215.f - Z) / 145.f);
	const float Flats = Ease((Z - 74.f) / 90.f) * Ease((337.f - Z) / 84.f) * Ease((std::abs(X) - 66.f) / 57.f);
	const float Blend = Ease((675.f - std::abs(X)) / 285.f) * Ease((600.f + Z) / 185.f);
	if ((Bank + Flats) * Blend == 0.f) return 0.f;

	// Avoid unnaturally straight contours. The two army approaches each run
	// along a shoulder interrupted by a shallow dip before the broken arches.
	const float U = X + 9.f*std::sin(.024f*Z - .007f*X) + 4.f*std::sin(.038f*X + .019f*Z);
	const float V = Z + 7.f*std::sin(.021f*X + .014f*Z) + 3.f*std::sin(.049f*Z - .024f*X);
	const float West = 8.5f*Spur(U,V,-253,-178,238,132,.34f)
	                 + 4.6f*Spur(U,V,-175,  32,171, 89,-.44f)
	                 + 2.9f*Spur(U,V, -95, -68, 83, 77,.11f);
	const float East = 9.7f*Spur(U,V, 217,-246,205,146,-.23f)
	                 + 5.4f*Spur(U,V, 138, -51,149,101,.47f)
	                 + 3.8f*Spur(U,V, 279,  83,166, 96,-.27f);
	const float North = 6.7f*Spur(U,V,-47,-390,337,142,.08f)
	                  + 3.5f*Spur(U,V, 82,-152, 72,109,.56f);
	const float Terrace = 1.7f * Ease((90.f - V - 21.f*std::sin(.029f*U)) / 46.f);
	const float Creek = std::abs(X - 190.f - 46.f*std::sin(Z*.011f + 2.1f) - 9.f*std::sin(Z*.031f));
	const float Levee = .56f*(1.f - Ease(std::abs(Creek - 21.f) / 16.f)) * Ease((Z+180.f)/140.f);

	const float Track = (1.f - Ease((std::abs(Z - CartTrack(X)) - 2.1f) / 3.9f)) * Ease((430.f - std::abs(X))/50.f);
	const float Swales = .58f*std::sin(.073f*U + .048f*V) * std::sin(.021f*U - .069f*V)
	                   + .24f*std::sin(.12f*U - .153f*V + 1.3f*std::sin(.091f*X));
	const float Turf = .064f*std::sin(.46f*X + .24f*V) * std::sin(.26f*U - .37f*Z)
	                 + .034f*std::sin(.76f*V - .36f*U + std::sin(.63f*X));
	const float Relief = West + East + North + Terrace + Levee + Swales + Turf - (.16f + .73f*Turf)*Track;

	// Long gravel bars scallop the rising waterline on either side of the ford.
	// The lower runnels between them stay open as the river rises.
	const float Bars = 2.8f*Spur(U,V,-249,173,117,54,-.22f)
	                 + 1.7f*Spur(U,V,-154,253, 82,46, .18f)
	                 + 2.3f*Spur(U,V, 196,173, 98,60, .36f)
	                 + 1.5f*Spur(U,V, 258,268,118,34,-.14f);
	return Blend * (Bank * Ease((std::abs(X) - 8.f) / 48.f) * Relief
	              + Flats * (Bars + .28f*Swales + Turf));
}
}

float Foothills(float X, float Z)
{
	const float Side = Ease((std::abs(X) - 315.f)/400.f);
	const float Back = Ease((-Z - 375.f)/240.f) * Ease((std::abs(X) - 15.f)/160.f);
	const float Rise = std::max(Side, Back) * Ease((300.f - Z)/290.f);
	const float Field = Pasture(X, Z);
	if (Rise <= 0.f) return Field;
	const float Fold = std::sin(X*.010f + Z*.006f + 1.4f*std::sin(Z*.009f));
	const float Ridge = std::sin(Z*.017f - X*.006f + .62f*std::sin(X*.024f));
	const float Dune = std::sin(Z*.064f + X*.026f + std::sin(X*.077f - Z*.031f));
	return Field + Rise * (29.f + 14.f*Fold + 9.f*Ridge + 1.55f*Dune);
}
}
