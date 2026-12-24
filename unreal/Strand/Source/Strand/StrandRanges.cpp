#include "StrandRanges.h"
#include "Core/StrandSim.h"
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

float RangeHeight(float X, float Z, float FromEdge)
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
	const float Reach = FMath::SmoothStep(0.f, 320.f, FromEdge);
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
	H = FMath::Lerp(H, -45.f, FMath::SmoothStep(3930.f, 5200.f, FromEdge));
	return FMath::Lerp(HeightAt(X*1000.f/(1000.f+FromEdge), Z*1000.f/(1000.f+FromEdge)), H, Reach);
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

// Needle cards are worthwhile in the first belt above the river. Beyond it
// vary the length, dip and light of individual boughs around a leaning leader.
UStaticMesh* RidgePine(AActor* Owner, UMaterialInterface* Mat)
{
	TArray<TArray<FStrandVertex>> V;
	TArray<TArray<uint32>> I;
	for (int L=0; L<2; ++L)
	{
		auto& Points = V.AddDefaulted_GetRef();
		auto& Indices = I.AddDefaulted_GetRef();
		const int Layers = L ? 4 : 7, Count = L ? 8 : 12;
		FRandomStream R(341);
		for (int Layer=0; Layer<Layers; ++Layer)
		{
			const float T = float(Layer)/(Layers-1);
			const float Y = 10.8f*T;
			const float Reach = 3.85f - 2.51f*T*T;
			const FVector3f Stem(.68f*T*T,Y,.29f*T);
			const uint32 Start = Points.Num();
			FStrandVertex Q{};
			Q.P = Stem + FVector3f(.22f,5.7f-1.7f*T,0);
			Q.N = FVector3f(0,1,0);
			Q.Shade = .21f+.38f*T;
			Points.Add(Q);
			for (int J=0; J<Count; ++J)
			{
				const float A = (J+R.FRandRange(-.19f,.19f))*UE_TWO_PI/Count + .78f*Layer;
				const float D = Reach * (J%2 ? R.FRandRange(.34f,.69f) : R.FRandRange(.78f,1.16f));
				const float DX = FMath::Cos(A), DZ = FMath::Sin(A);
				Q.P = Stem + FVector3f(D*DX, R.FRandRange(-.85f,.83f)+(J%2)*1.24f, D*DZ);
				Q.N = FVector3f(DX, R.FRandRange(.12f,.71f), DZ).GetSafeNormal();
				Q.Shade = (J%2 ? .11f : .31f) * R.FRandRange(.5f,1.5f);
				Points.Add(Q);
				Indices.Append({Start,Start+1+J,Start+1+(J+1)%Count});
			}
		}
	}
	auto* Mesh = StrandAssets::BuildMesh(Owner,V,I,Mat);
	if (FStaticMeshRenderData* Data = Mesh->GetRenderData()) Data->ScreenSize[1].Default = .032f;
	return Mesh;
}
}

// A graded apron starts at the simulation boundary. Each face has the same
// radial samples at its corners. Independent meshes allow view-frustum culling.
void BuildRanges(AActor* Owner, TArray<TObjectPtr<UObject>>& Keep)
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
				const float H = RangeHeight(P.X,P.Y,Dist);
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
					const bool Detailed = EdgeRand.FRand() > FMath::SmoothStep(110.f,285.f,Dist);
					const float Height = Detailed ? 1.31f*H : H;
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
