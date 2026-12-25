#pragma once
#include "StrandSkinning.h"
#include "Engine/Texture2D.h"
#include "StrandAssets.h"

// One row of 3x4 transforms, and below it the row of the frame before for
// the motion vectors. The two ribbons share one upload, including
// stitched edges and keepers. Sampling uses the ordinary equipment shader.
struct FStrandReinSkin
{
	using FLine = Strand::FRein;
	using FPoint = Strand::FVec;
	static constexpr int32 Joints = 2 * (FLine::Links + 1);
	FLine Lines[2];
	FStrandNeck Neck;
	float Squeeze[2]={};
	UTexture2D* Texture = nullptr;
	FVector LastVelocity = FVector::ZeroVector;
	TArray<float> Was;      // the row sent last; empty when the reins were not drawn a frame ago

	FStrandRig Open()
	{
		Texture = UTexture2D::CreateTransient(Joints*3, 2, PF_A32B32G32R32F);
		Texture->SRGB = false;
		Texture->NeverStream = true;
		Texture->Filter = TF_Nearest;
		Texture->CompressionSettings = TC_HDR_F32;
		Texture->UpdateResource();
		FStrandRig Rig;
		Rig.Bones = Texture;
		Rig.Joints = Joints;
		Rig.Rows = 2;
		return Rig;
	}
	void Reset() { for (auto& Line : Lines) Line.Active = false; Was.Reset(); }

	void Step(float Dt, const Strand::FDragon& D, const FQuat& Rotation, float Stroke, bool Mounted,
		const FStrandRig& Rig, const FTransform& Seat, const float* Clips)
	{
		const auto Field=Neck.Skin(Rig,Seat,Clips);
		const FVector Velocity(D.Vel.X, D.Vel.Z, D.Vel.Y);
		const FVector Acceleration = Lines[0].Active && Dt > 1.e-5f ?
			((Velocity-LastVelocity)/Dt).GetClampedToMaxSize(24.) : FVector::ZeroVector;
		LastVelocity = Velocity;
		const FVector G = Rotation.UnrotateVector(FVector(0,0,-9.81) - Acceleration*.58);
		const FPoint Load{float(G.X), float(G.Z) + Stroke*5.4f, float(G.Y) - .0017f*D.Speed*D.Speed};
		const float Steer = FMath::Clamp(D.YawRate*.94f - D.Roll*.72f,-1.f,1.f);
		for (int I=0; I<2; ++I)
		{
			const int Side = I*2-1;
			const float Pull = .24f + .10f*Stroke + FMath::Max(0.f, Steer*Side)*.85f
				+ .14f*FMath::Abs(D.Pitch) + (D.bBreathing ? .32f : 0.f);
			auto& Line=Lines[I];
			const bool Enter=!Line.Active || Line.OnBoard!=Mounted;
			Line.Advance(Dt,Side,D.Side ? 1.39f/1.18f : 1.f,Mounted,Pull,Load,&Field);
			// Feel the elastic load immediately beyond each fist. A deflection
			// around a crest tightens that hand even with steering held still.
			float Stretch=0.f;
			for (int J=0; J<4; ++J)
				Stretch+=FMath::Max(0.f,(Line.Pos[J+1]-Line.Pos[J]).Length()/(Line.Length[J]*Line.Give)-1.f);
			const float Target=FMath::Clamp(Line.Pressure*.91f + Stretch*6.f,0.f,1.f);
			Squeeze[I]=Enter ? Target : FMath::Lerp(Squeeze[I],Target,1.f-FMath::Exp(-20.f*Dt));
		}
		Upload();
	}
private:
	static FVector Raw(const FPoint& P) { return FVector(P.X,P.Y,P.Z); }
	void Upload()
	{
		constexpr uint32 Bytes = Joints*12*sizeof(float);
		float* Values = new float[Joints*24];
		float* Write = Values;
		for (const auto& Line : Lines)
		{
			for (int I=0; I<=FLine::Links; ++I)
			{
				const int A = FMath::Max(0,I-1), B = FMath::Min(FLine::Links,I+1);
				const FQuat Q = FQuat::FindBetweenNormals(Raw((Line.Rest[B]-Line.Rest[A]).Unit()),
					Raw((Line.Pos[B]-Line.Pos[A]).Unit()));
				const FVector Offset = Raw(Line.Pos[I])-Q.RotateVector(Raw(Line.Rest[I]));
				const FVector X=Q.GetAxisX(), Y=Q.GetAxisY(), Z=Q.GetAxisZ();
				for (int Row=0; Row<3; ++Row)
				{
					*Write++=float(X[Row]); *Write++=float(Y[Row]); *Write++=float(Z[Row]); *Write++=float(Offset[Row]);
				}
			}
		}
		FMemory::Memcpy(Values+Joints*12,Was.Num() ? Was.GetData() : Values,Bytes);
		Was.SetNumUninitialized(Joints*12);
		FMemory::Memcpy(Was.GetData(),Values,Bytes);
		static const FUpdateTextureRegion2D Region(0,0,0,0,Joints*3,2);
		Texture->UpdateTextureRegions(0,1,&Region,Bytes,16,reinterpret_cast<uint8*>(Values),
			[](uint8* Buffer, const FUpdateTextureRegion2D*) { delete[] reinterpret_cast<float*>(Buffer); });
	}
};
