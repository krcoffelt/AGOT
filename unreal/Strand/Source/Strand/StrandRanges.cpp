#include "StrandRanges.h"
#include "Core/StrandPlanGround.h"
#include "Core/StrandSim.h"
#include "Core/StrandGround.h"
#include "StrandAssets.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "StaticMeshResources.h"

namespace StrandField
{
namespace
{
using namespace Strand;

// Long summit axes form shoulders and saddles around the river valley.
struct FSummit { float X, Z, Height, Along, Across, Bearing; };
constexpr FSummit Peaks[] = {
	{-2170,-330, 590, 1440,960, 1.25f}, {-2960,-1380, 968, 1740,1210, .56f},
	{-2510,-2020, 804, 1620,950,-.43f}, {-1680,-2910, 1080, 2070,1400,.68f},
	{-550,-2010, 515, 1590,830,-.27f}, {450,-2740, 810, 1820,1280,.36f},
	{1280,-2560, 955, 1710,1150,-.74f}, {1960,-1430, 510, 1260,910,.78f},
	{3040,-1640, 1140, 2210,1430,-.82f}, {2590,-520, 747, 1580,1090,1.24f},
	{3580,540, 885, 2160,1540,.65f}, {2380,1090, 492, 1390,760,-.83f},
	{2830,2550, 926, 2050,1220,.36f}, {1740,1850, 339, 900,510,.31f},
	{1060,3300, 673, 1530,760,-.21f}, {-1430,2660, 572, 1490,810, .49f},
	{-2380,1650, 765, 1980,1040,1.22f}, {-1760,980, 257, 890,480,-.47f},
	{-4560,220, 1270, 2720,1900,-.79f}, {4400,-1170, 1450, 2530,1800,.62f},
	{100,-4490, 1290, 3100,1890,-.17f}, {-3670,-3310, 1390, 2540,1730,-.35f},
};

float RangeHeight(float X, float Z, float FromEdge, bool bLayout)
{
	auto Noise = [](float U, float V) { return FMath::PerlinNoise2D(FVector2D(U,V)); };
	const float U = X + 184*Noise(X*.0016f, Z*.0012f) + 35*Noise(X*.004f,Z*.005f);
	const float V = Z + 211*Noise(X*.0013f+8, Z*.0018f) + 40*Noise(X*.005f+9,Z*.004f);
	float High = 0, Shoulder = 0;
	for (const FSummit& Peak : Peaks)
	{
		const float DX = U-Peak.X, DZ = V-Peak.Z;
		if (FMath::Abs(DX) > Peak.Along || FMath::Abs(DZ) > Peak.Along) continue;
		const float S = FMath::Sin(Peak.Bearing), C = FMath::Cos(Peak.Bearing);
		const float A = (DX*C + DZ*S)/Peak.Along, B = (DZ*C - DX*S)/Peak.Across;
		const float H = Peak.Height * (1.f - FMath::Pow(A*A + B*B, .77f));
		Shoulder = FMath::Max(Shoulder, FMath::Min(High, H));
		High = FMath::Max(High, H);
	}
	const bool bReach = bLayout || (Town::IsSiege() && Z >= HalfD);
	const float Reach = FMath::SmoothStep(0.f, bReach ? 660.f : 320.f, FromEdge);
	const float Hills = 91.f + 90*Noise(U*.0027f, V*.0023f) + 23*Noise(U*.006f,V*.008f);
	float H = FMath::Max((High+.13f*Shoulder)*(.24f+.31f*FMath::SmoothStep(600.f,3000.f,FromEdge)), Hills);
	// Cut gullies on several scales. Higher rock faces have more relief than the shore.
	float Erosion = 0, Frequency = .0035f, Weight = 1;
	for (int I = 0; I < 5; ++I)
	{
		Erosion += Weight * (.245f - FMath::Abs(Noise(U*Frequency, V*Frequency)));
		Frequency *= 2.13f;
		Weight *= .53f;
	}
	H += Erosion * (13.f + H*.128f) + 5*Noise(X*.024f,Z*.019f);
	if (bReach)
	{
		// Stack lower, staggered ridges behind the town to reveal the valley.
		H *= .46f + .26f*FMath::SmoothStep(900.f, 2500.f, FromEdge);
		H += 16.f*Noise(U*.0032f,V*.002f);
	}
	H = FMath::Lerp(H, -45.f, FMath::SmoothStep(3930.f, 5200.f, FromEdge));
	if (bLayout)
    {
        // Continue the plan beyond the playable rim, including both river mouths.
        const float Land = Plan::Height(X,-Z);
        const float Valley=FMath::Lerp(Land,H*.66f+18.f,FMath::SmoothStep(0.f,680.f,FromEdge));
        const float Bank=FMath::Abs(X-Plan::RiverX(-Z))-Plan::RiverWidth(-Z);
        return FMath::Lerp(Valley,Land,(1-FMath::SmoothStep(0.f,31.f,Bank))*
            (1-FMath::SmoothStep(475.f,718.f,FromEdge)));
    }
    const float Apron = FMath::Lerp(EarthAt(X*1000.f/(1000.f+FromEdge), Z*1000.f/(1000.f+FromEdge)), H, Reach);
	if (Town::IsSiege() && X<=-HalfW)
	{
		const float Track=Ground::DownstreamZ(X);
		const float D=FMath::Abs(Z-Track);
		const float Bed=FMath::Lerp(TideLow-3.1f,Apron,FMath::SmoothStep(12.f,72.f+.22f*FromEdge,D));
		return FMath::Lerp(Apron,Bed,FMath::SmoothStep(0.f,36.f,FromEdge)*(1.f-FMath::SmoothStep(470.f,920.f,FromEdge)));
	}
	if (!bReach) return Apron;
	// Carry the stream beyond the simulation grid into a fold in the hills.
	const float Off=FMath::Abs(X-Ground::ChannelX(Z))-Ground::ChannelWidth(Z);
	const float StreamWeight=FMath::SmoothStep(0.f,39.f,FromEdge)*(1.f-FMath::SmoothStep(460.f,760.f,FromEdge));
	const float Shelf=FMath::Lerp(TideLow-2.5f,Apron,FMath::SmoothStep(-8.f,50.f,Off));
	return FMath::Lerp(Apron,Shelf,StreamWeight);
}

void Canopy(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, UStaticMesh* Mesh,
	const TArray<FTransform>& Trees, const TCHAR* Label)
{
	if (!Mesh || Trees.IsEmpty()) return;
	Keep.Add(Mesh);
	auto* C = NewObject<UInstancedStaticMeshComponent>(Owner);
	C->SetupAttachment(Owner->GetRootComponent());
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetCastShadow(false);
	C->SetAffectDynamicIndirectLighting(false);
	C->SetCullDistances(245000,290000);
	C->AddInstances(Trees,false,true);
	C->RegisterComponent();
	UE_LOG(LogTemp,Display,TEXT("StrandField: %d %s"),Trees.Num(),Label);
}

// The trees too far off for needle cards. Whorls of separate, drooping boughs leave
// gaps to see the hill through, so the outline is ragged like a spruce and never a cone.
// Every tree of the wood is this one mesh, turned, stretched and tinted by its place.
UStaticMesh* RidgePine(AActor* Owner, UMaterialInterface* Mat)
{
	TArray<TArray<FStrandVertex>> V;
	TArray<TArray<uint32>> I;
	constexpr float Top = 16.4f;
	for (int L=0; L<2; ++L)
	{
		auto& Points = V.AddDefaulted_GetRef();
		auto& Indices = I.AddDefaulted_GetRef();
		const int Layers = L ? 9 : 16, Count = L ? 4 : 6;
		FRandomStream R(341);
		auto Add = [&](FVector3f P, FVector3f N, float Shade)
		{
			FStrandVertex Q{};
			Q.P = P;
			Q.N = N.GetSafeNormal();
			Q.Shade = Shade;
			return uint32(Points.Add(Q));
		};
		auto Stem = [](float Y) { const float T = Y/Top; return FVector3f(.42f*T*T,Y,.21f*T); };
		// a bare foot, then the leader standing out of the top
		for (int K=0; K<2; ++K)
		{
			const FVector3f Side = K ? FVector3f(0,0,.19f) : FVector3f(.19f,0,0);
			const uint32 A = Add(Stem(-.6f)-Side,Side,.1f);
			Add(Stem(-.6f)+Side,Side,.1f);
			Add(Stem(Top),FVector3f(0,1,0),.5f);
			Indices.Append({A,A+1,A+2});
		}
		for (int Layer=0; Layer<Layers; ++Layer)
		{
			const float T = (Layer+R.FRandRange(-.22f,.22f))/(Layers-.4f);
			const float Y = 1.7f+(Top-2.4f)*FMath::Max(0.f,T);
			// widest a little above the lowest boughs, which are half dead
			const float Reach = 3.5f*FMath::Pow(1.f-FMath::Clamp(T,0.f,.96f),.78f)*(Layer ? 1.f : .62f)+.24f;
			const FVector3f Root = Stem(Y);
			for (int J=0; J<Count; ++J)
			{
				if (R.FRand() < .09f) continue;
				const float A = (J+R.FRandRange(-.32f,.32f))*UE_TWO_PI/Count+2.4f*Layer;
				const float D = Reach*R.FRandRange(.6f,1.2f);
				const FVector3f Out(FMath::Cos(A),0,FMath::Sin(A)), Across(-Out.Z,0,Out.X);
				const float Rise = R.FRandRange(-.06f,.12f)+.3f*T, Fall = R.FRandRange(.42f,.8f)*(1.f-.4f*T);
				const float Half = D*(L ? .52f : R.FRandRange(.3f,.44f));
				const float Light = R.FRandRange(.7f,1.25f)*(.6f+.5f*T);
				const FVector3f Mid = Root+Out*(D*.6f)+FVector3f(0,D*(Rise-.42f*Fall),0);
				const FVector3f Tip = Root+Out*D+FVector3f(0,D*(Rise-Fall),0);
				const FVector3f Hang(0,-(.42f+.62f*Half),0);
				const FVector3f N = Out*.55f+FVector3f(0,.8f,0);
				const uint32 B = Add(Root+FVector3f(0,.12f,0),N,.12f*Light);
				Add(Mid-Across*Half+Hang,N-Across*.7f,.27f*Light);
				Add(Mid,N,.36f*Light);
				Add(Mid+Across*Half+Hang,N+Across*.7f,.27f*Light);
				Add(Tip,N,.52f*Light);
				Indices.Append({B,B+1,B+2, B,B+2,B+3, B+1,B+4,B+2, B+2,B+4,B+3});
			}
		}
	}
	auto* Mesh = StrandAssets::BuildMesh(Owner,V,I,Mat);
	if (FStaticMeshRenderData* Data = Mesh->GetRenderData()) Data->ScreenSize[1].Default = .045f;
	return Mesh;
}
}

// A graded apron starts at the simulation boundary. Each face has the same
// radial samples at its corners. Independent meshes allow view-frustum culling.
void BuildRanges(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep, bool bLayout)
{
	using namespace Strand;
	auto* Mat = StrandAssets::Material(TEXT("M_FieldHighland"));
	TArray<FTransform> Trees, EdgeTrees;
	FRandomStream R(1923);
	FRandomStream EdgeRand(541);
	constexpr int Rings = 113;
	const FVector2f Rim[] = {{-HalfW,-HalfD}, {HalfW,-HalfD}, {HalfW,HalfD}, {-HalfW,HalfD}};
	for (int Side = 0; Side < 4; ++Side)
	{
		const int Steps = Side%2 ? 208 : 312, Row = Steps+1;
		TArray<TArray<FStrandVertex>> Vertices;
		TArray<TArray<uint32>> Triangles;
		auto& V = Vertices.AddDefaulted_GetRef();
		auto& Faces = Triangles.AddDefaulted_GetRef();
		V.Reserve((Rings+1)*Row);
		Faces.Reserve(Rings*Steps*6);
		for (int J = 0; J <= Rings; ++J)
		{
			const float Dist = J == 0 ? 0.f : 5200.f*FMath::Pow((J-1.f)/(Rings-1.f),1.65f);
			for (int I = 0; I < Row; ++I)
			{
				const FVector2f P = FMath::Lerp(Rim[Side], Rim[(Side+1)%4], float(I)/Steps)*(1+Dist*.001f);
				FStrandVertex Q{};
				const float H = RangeHeight(P.X,P.Y,Dist,bLayout);
				Q.P = FVector3f(P.X, H - (J == 0 ? 13.f : 0.f), P.Y);
				Q.UV = P*.003f;
				Q.Shade = 1;
				V.Add(Q);
				if (!I || !J) continue;
				const uint32 D = J*Row+I, B = D-Row;
				Faces.Append({B-1, B, D-1, B, D, D-1});
			}
		}
		for (int J = 0; J <= Rings; ++J)
			for (int I = 0; I < Row; ++I)
			{
				const int K = J*Row+I;
				const FVector3f Along = V[K+(I<Steps)].P - V[K-(I>0)].P;
				const FVector3f Out = V[K+Row*(J<Rings)].P - V[K-Row*(J>1)].P;
				V[K].N = FVector3f::CrossProduct(Along, Out).GetSafeNormal();
			}
		// Sample the actual triangles so trees stay rooted on the coarser outer rings.
		for (int J=3; J<49; ++J)
			for (int I=0; I<Steps; ++I)
			{
				const int Base = J*Row+I;
				const FVector3f A = V[Base].P, B = V[Base+1].P, C = V[Base+Row].P, D = V[Base+Row+1].P;
				const float Rain = FMath::PerlinNoise2D(FVector2D(A.X*.0053f,A.Z*.0053f))
					+.48f*FMath::PerlinNoise2D(FVector2D(A.X*.024f,A.Z*.021f));
				if (A.Y>165 || A.Y<2 || Rain<-.13f || V[Base].N.Y<.67f) continue;
				const int Count = FMath::Clamp(int((Rain+.18f)*9.f),1,6);
				for (int K=0; K<Count; ++K)
				{
					const float U = R.FRand(), W = R.FRand();
					const FVector3f P = U+W < 1 ? A+(B-A)*U+(C-A)*W : D+(C-D)*(1-U)+(B-D)*(1-W);
					if (P.Y<2 || P.Y>R.FRandRange(94,170)) continue;
					const float S = R.FRandRange(.55f,1.39f), H = S*R.FRandRange(.81f,1.38f);
					const float Yaw = R.FRand()*360;
					// The first rings have much less surface area than the outer
					// triangles. Thin them and feather the change of representation.
					const float Dist = FMath::Max(FMath::Abs(P.X)-HalfW,FMath::Abs(P.Z)-HalfD);
					const float Spread = FMath::SmoothStep(8.f,390.f,Dist);
					if (EdgeRand.FRand() > .19f+.81f*Spread) continue;
					const bool Detailed = EdgeRand.FRand() > FMath::SmoothStep(330.f,640.f,Dist);
					const float HeightBase = Detailed ? 1.31f*H : H;
					const bool bValley = bLayout || (Town::IsSiege() && Side == 2);
					if (bValley && (Rain < .055f || (Dist < 135.f && Rain < .26f))) continue;
					const float Height = bValley ? .62f*HeightBase : HeightBase;
					(Detailed ? EdgeTrees : Trees).Emplace(FRotator(0,Yaw,0),
						ToUnreal(P.X,P.Y-.16f,P.Z),FVector(S,S,Height));
				}
			}
		auto* Mesh = StrandAssets::BuildMesh(Owner, Vertices, Triangles, Mat);
		Keep.Add(Mesh);
		auto* C = NewObject<UStaticMeshComponent>(Owner);
		C->SetupAttachment(Owner->GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->SetAffectDynamicIndirectLighting(false);
		C->RegisterComponent();
	}
	auto* Pine = StrandAssets::LoadMesh(Owner,{TEXT("field_pine_lod2.smesh")},
		StrandAssets::Material(TEXT("M_FieldPine")));
	Canopy(Owner,Keep,Pine,EdgeTrees,TEXT("woodland edge pines"));
	Canopy(Owner,Keep,RidgePine(Owner,Mat),Trees,TEXT("distant conifers"));
}
}
