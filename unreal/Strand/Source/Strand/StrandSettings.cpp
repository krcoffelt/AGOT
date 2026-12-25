#include "StrandSettings.h"
#include "StrandScreens.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"
#include "TimerManager.h"
#include "UnrealClient.h"

namespace
{
constexpr const TCHAR* Section=TEXT("Strand.Preferences");
const FIntPoint Sizes[]={{0,0},{1280,720},{1600,900},{1920,1080},{2560,1440},{3840,2160}};
constexpr int32 Caps[]={30,60,90,120,144,0};
struct FChoice
{
	const TCHAR* Key;
	const TCHAR* Name;
	int Low, High, Step;
};
const FChoice Choices[]={
	{TEXT("Mode"),TEXT("Window mode"),0,3,1},
	{TEXT("Size"),TEXT("Output resolution"),0,5,1},
	{TEXT("Limit"),TEXT("Frame limit"),0,5,1},
	{TEXT("Scale"),TEXT("Rendering"),0,2,1},
	{TEXT("Shadows"),TEXT("Shadow detail"),0,3,1},
	{TEXT("Lighting"),TEXT("Lighting and reflections"),0,3,1},
	{TEXT("Effects"),TEXT("Atmosphere and effects"),0,3,1},
	{TEXT("Sync"),TEXT("Vertical sync"),0,1,1},
	{TEXT("Mouse"),TEXT("Mouse sensitivity"),25,225,5},
	{TEXT("Stick"),TEXT("Right stick sensitivity"),25,225,5},
	{TEXT("Invert"),TEXT("Invert vertical look"),0,1,1},
	{TEXT("Blur"),TEXT("Motion blur"),0,150,25},
	{TEXT("Sway"),TEXT("Bow sway on a long draw"),0,100,25},
	{TEXT("Map"),TEXT("Tactical map"),0,1,1},
	{TEXT("Subtitles"),TEXT("Dialogue subtitles"),0,1,1}
};
FViewport* GameViewport()
{
	return GEngine && GEngine->GameViewport ? GEngine->GameViewport->Viewport : nullptr;
}
void SetVar(const TCHAR* Name,int Value)
{
	// Launch profiles run through ExecCmds, so match their priority.
	if (auto* C=IConsoleManager::Get().FindConsoleVariable(Name))
		C->Set(Value,ECVF_SetByConsole);
}
int GetVar(const TCHAR* Name)
{
	const auto* C=IConsoleManager::Get().FindConsoleVariable(Name);
	return C ? C->GetInt() : 0;
}
}

FStrandSettings& FStrandSettings::Get()
{
	static FStrandSettings Instance;
	return Instance;
}

FStrandSettings::FStrandSettings()
{
	static_assert(UE_ARRAY_COUNT(Choices)==Count);
	Defaults={0,0,1,0,2,2,2,0,100,100,0,100,100,1,1};
	Current=Draft=Defaults;
}

void FStrandSettings::Load(UWorld* World)
{
	bOpen=bLoaded=bGraphics=false;
	Current=Defaults;
	if (!World || !GConfig) return;
	// Game startup runs launcher console commands after BeginPlay.
	FTimerHandle Init;
	World->GetTimerManager().SetTimer(Init,[this]()
	{
		if (auto* View=GameViewport())
		{
			LaunchSize=View->GetSizeXY();
			LaunchMode=int32(View->GetWindowMode());
		}
		Current[Shadows]=GetVar(TEXT("sg.ShadowQuality"));
		Current[Lighting]=GetVar(TEXT("sg.GlobalIlluminationQuality"));
		Current[Effects]=GetVar(TEXT("sg.EffectsQuality"));
		Current[Sync]=GetVar(TEXT("r.VSync"));
		Current[Upscale]=GetVar(TEXT("r.DynamicRes.OperationMode"))==0 ? 1 : 0;
		if (FParse::Param(FCommandLine::Get(),TEXT("StrandSettingsShot")))
		{
			bLoaded=true;
			Open();
			return;
		}
		GConfig->GetBool(Section,TEXT("OverrideGraphics"),bGraphics,GGameUserSettingsIni);
		for (int I=0; I<Count; ++I)
		{
			int32 N=Current[I];
			if (I<Rate || I>=Mouse || bGraphics)
				GConfig->GetInt(Section,Choices[I].Key,N,GGameUserSettingsIni);
			Current[I]=FMath::Clamp(N,Choices[I].Low,Choices[I].High);
		}
		Draft=Current;
		bLoaded=true;
		if (bGraphics) ApplyGraphics();
		if (Current[Display] || Current[Resolution]) Preview(false);
		ConfirmUntil=0;
	},.15f,false);
}

void FStrandSettings::Open()
{
	Draft=Current;
	bOpen=true;
	ConfirmUntil=0;
	Page=Focus=0;
}

void FStrandSettings::ApplyGraphics() const
{
	const int Limit=Caps[Current[Rate]];
	SetVar(TEXT("t.MaxFPS"),Limit);
	SetVar(TEXT("r.VSync"),Current[Sync]);
	SetVar(TEXT("sg.ShadowQuality"),Current[Shadows]);
	SetVar(TEXT("sg.GlobalIlluminationQuality"),Current[Lighting]);
	SetVar(TEXT("sg.ReflectionQuality"),Current[Lighting]);
	SetVar(TEXT("sg.EffectsQuality"),Current[Effects]);
	const int Mode=Current[Upscale];
	SetVar(TEXT("r.DynamicRes.OperationMode"),Mode==0 ? 2 : 0);
	SetVar(TEXT("r.ScreenPercentage"),Mode==2 ? 75 : 100);
	SetVar(TEXT("r.AntiAliasingMethod"),Mode==1 ? 2 : 4);
	if (Mode==1)
	{
		SetVar(TEXT("r.TemporalAA.Quality"),2);
		if (auto* Weight=IConsoleManager::Get().FindConsoleVariable(TEXT("r.TemporalAACurrentFrameWeight")))
			Weight->Set(.12f,ECVF_SetByConsole);
	}
	SetVar(TEXT("r.DynamicRes.MinScreenPercentage"),58);
	SetVar(TEXT("r.DynamicRes.MaxScreenPercentage"),100);
	SetVar(TEXT("r.DynamicRes.TargetedGPUHeadRoomPercentage"),17);
	SetVar(TEXT("r.DynamicRes.FrameTimeBudget"),Limit ? FMath::Max(6,900/Limit) : 15);
	SetVar(TEXT("r.TSR.History.ScreenPercentage"),100);
	SetVar(TEXT("r.VolumetricRenderTarget.Mode"),Current[Effects]==3 ? 1 : 0);
	SetVar(TEXT("r.VolumetricCloud.ViewRaySampleMaxCount"),Current[Effects]==3 ? 128 : 72);
	SetVar(TEXT("r.Shadow.Virtual.SMRT.RayCountDirectional"),Current[Shadows]==3 ? 6 : 3);
	SetVar(TEXT("r.Lumen.ScreenProbeGather.IntegrateDownsampleFactor"),Current[Lighting]==3 ? 1 : 2);
	SetVar(TEXT("r.Streaming.PoolSize"),Current[Resolution]==5 || (!Current[Resolution] && LaunchSize.X>=3840) ? 4096 : 3072);
	SetVar(TEXT("r.Streaming.Boost"),2);
}

void FStrandSettings::Save()
{
	for (int I=Display; I<Mouse; ++I) if (Draft[I]!=Current[I]) bGraphics=true;
	Current=Draft;
	if (bGraphics) ApplyGraphics();
	for (int I=0; I<Count; ++I)
		GConfig->SetInt(Section,Choices[I].Key,Current[I],GGameUserSettingsIni);
	GConfig->SetBool(Section,TEXT("OverrideGraphics"),bGraphics,GGameUserSettingsIni);
	GConfig->Flush(false,GGameUserSettingsIni);
	ConfirmUntil=0;
	bOpen=false;
}

void FStrandSettings::Preview(bool bRestore)
{
	auto* View=GameViewport();
	if (!View) return;
	if (!bRestore)
	{
		PreviousSize=View->GetSizeXY();
		PreviousMode=int32(View->GetWindowMode());
	}
	const EWindowMode::Type Modes[]={EWindowMode::Type(LaunchMode),EWindowMode::Windowed,
		EWindowMode::WindowedFullscreen,EWindowMode::Fullscreen};
	const auto Mode=bRestore ? EWindowMode::Type(PreviousMode) : Modes[Draft[Display]];
	const FIntPoint Size=bRestore ? PreviousSize : Draft[Resolution]==0 ? LaunchSize : Sizes[Draft[Resolution]];
	UGameUserSettings::RequestResolutionChange(Size.X,Size.Y,Mode,false);
	ConfirmUntil=bRestore ? 0. : FPlatformTime::Seconds()+15.;
}

FString FStrandSettings::Value(int I) const
{
	const int N=Draft[I];
	const TCHAR* Quality[]={TEXT("Low"),TEXT("Medium"),TEXT("High"),TEXT("Epic")};
	const TCHAR* Modes[]={TEXT("As launched"),TEXT("Windowed"),TEXT("Borderless"),TEXT("Fullscreen")};
	const TCHAR* Render[]={TEXT("Adaptive TSR"),TEXT("Native TAA"),TEXT("75% TSR")};
	switch (I)
	{
	case Display: return Modes[N];
	case Resolution:
		if (Draft[Display]==2) return TEXT("Desktop");
		return N ? FString::Printf(TEXT("%d  ×  %d"),Sizes[N].X,Sizes[N].Y) : FString(TEXT("As launched"));
	case Rate: return Caps[N] ? FString::Printf(TEXT("%d fps"),Caps[N]) : FString(TEXT("Uncapped"));
	case Upscale: return Render[N];
	case Shadows: case Lighting: case Effects: return Quality[N];
	case Blur: case Sway: if (!N) return TEXT("Off"); [[fallthrough]];
	case Mouse: case Stick: return FString::Printf(TEXT("%d%%"),N);
	default: return N ? TEXT("On") : TEXT("Off");
	}
}

void FStrandSettings::Change(int Direction)
{
	const auto& C=Choices[Focus];
	int& N=Draft[Focus];
	if (Focus==Resolution && Draft[Display]==2) return;
	N+=Direction*C.Step;
	if (C.Step>1) N=FMath::Clamp(N,C.Low,C.High);
	else if (N>C.High) N=C.Low;
	else if (N<C.Low) N=C.High;
}

void FStrandSettings::Draw(AStrandHUD& HUD)
{
	auto* PC=HUD.GetOwningPlayerController();
	if (!PC || !HUD.Canvas) return;
	const float U=HUD.U, W=HUD.Canvas->ClipX, H=HUD.Canvas->ClipY;
	const float Width=FMath::Min(W-84*U,1150*U), Mid=W*.5f, X=Mid-Width*.5f;
	const float Left=X+46*U, Right=X+Width-46*U, Inner=Right-Left;
	const FLinearColor Ink(.009f,.012f,.014f,.95f), Brass(.82f,.56f,.236f),
		Bone(.96f,.88f,.70f), Muted(.62f,.57f,.47f), Active(.13f,.094f,.052f,.95f),
		Idle(.036f,.039f,.042f,.82f), Seam(.37f,.25f,.115f,.68f);
	auto Key=[&](const FKey& K) { return PC->WasInputKeyJustPressed(K); };
	const bool Back=Key(EKeys::Escape)||Key(EKeys::Gamepad_FaceButton_Right);
	const bool Accept=Key(EKeys::Enter)||Key(EKeys::Gamepad_FaceButton_Bottom);
	const bool SaveKey=Key(EKeys::Gamepad_FaceButton_Left)||Key(EKeys::SpaceBar);
	const bool Pad=HUD.bUsingPad;
	HUD.DrawRect(FLinearColor(.002f,.004f,.007f,.65f),0,0,W,H);
	HUD.Gradient(X,62*U,Width,956*U,Ink,FLinearColor(.003f,.005f,.009f,.94f),true);
	HUD.Frame(X,62*U,Width,956*U,Seam,true);
	HUD.Rule(X+Width*.25f,62*U,Width*.5f);
	HUD.Text(TEXT("Settings"),Left,89*U,Bone,49);
	if (auto* View=GameViewport())
	{
		const auto Size=View->GetSizeXY();
		HUD.Text(FString::Printf(TEXT("%d  ×  %d"),Size.X,Size.Y),Right,106*U,Muted,22,1.f);
	}
	if (ConfirmUntil>0.)
	{
		const double Remain=ConfirmUntil-FPlatformTime::Seconds();
		HUD.Text(TEXT("Keep this display mode?"),Mid,396*U,Bone,42,.5f);
		HUD.Text(FString::Printf(TEXT("Restoring the previous display in %d seconds"),FMath::Max(0,FMath::CeilToInt32(Remain))),
			Mid,465*U,Muted,25,.5f);
		HUD.Bar(Mid-290*U,525*U,580*U,4*U,float(Remain/15.),Brass);
		const bool Keep=HUD.Button(Pad ? TEXT("Cross    Keep") : TEXT("Enter    Keep"),
			Mid-290*U,582*U,280*U,65*U,Brass,Ink,25);
		const bool Revert=HUD.Button(Pad ? TEXT("Circle    Revert") : TEXT("Esc    Revert"),
			Mid+10*U,582*U,280*U,65*U,Active,Bone,25);
		if (Remain<=0. || Back || Revert)
		{
			Preview(true);
			Draft[Display]=Current[Display];
			Draft[Resolution]=Current[Resolution];
		}
		else if (Accept || Keep) Save();
		return;
	}
	if (Back) { bOpen=false; return; }
	if (!bLoaded) return;

	auto Select=[&](int Tab) { Page=Tab; Focus=Page ? Mouse : Display; };
	if (Key(EKeys::Tab)||Key(EKeys::Gamepad_LeftShoulder)||Key(EKeys::Gamepad_RightShoulder)) Select(1-Page);
	for (int I=0; I<2; ++I)
	{
		const float Start=Left+I*Inner*.5f;
		const TCHAR* Name=I ? TEXT("Controls and HUD") : TEXT("Graphics and display");
		if (HUD.Button(Name,Start,166*U,Inner*.5f,60*U,Page==I ? Active : Idle,Page==I ? Bone : Muted,25)) Select(I);
		if (Page==I) HUD.DrawRect(Brass,Start,224*U,Inner*.5f,2*U);
	}
	const int First=Page ? Mouse : Display, End=Page ? Count : Mouse;
	if (Key(EKeys::Up)||Key(EKeys::Gamepad_DPad_Up)||Key(EKeys::Gamepad_LeftStick_Up)) Focus=Focus==First ? End-1 : Focus-1;
	if (Key(EKeys::Down)||Key(EKeys::Gamepad_DPad_Down)||Key(EKeys::Gamepad_LeftStick_Down)) Focus=Focus==End-1 ? First : Focus+1;
	if (Key(EKeys::Left)||Key(EKeys::Gamepad_DPad_Left)||Key(EKeys::Gamepad_LeftStick_Left)) Change(-1);
	if (Accept || Key(EKeys::Right)||Key(EKeys::Gamepad_DPad_Right)||Key(EKeys::Gamepad_LeftStick_Right)) Change(1);
	for (int I=First; I<End; ++I)
	{
		const float Step=Page ? 56.f : 65.f, Tall=Step-5.f, Drop=(60.f-Tall)*.5f;      // the second page has a row more, above the list of keys
		const float Y=(248+Step*(I-First))*U;
		const bool Hover=HUD.Over(Left,Y,Inner,Tall*U);
		const bool Disabled=I==Resolution && Draft[Display]==2;
		const float A=Right-348*U, B=Right-52*U;
		if (Hover && HUD.bClicked)
		{
			Focus=I;
			Change(HUD.Mouse.X>=A && HUD.Mouse.X<A+52*U ? -1 : 1);
		}
		const bool Selected=Focus==I;
		const auto Tint=Disabled ? Muted : Selected ? Brass : Bone;
		if (Selected || Hover) HUD.Gradient(Left,Y,Inner,Tall*U,Selected ? Active : Idle,Idle);
		if (Selected) HUD.Diamond(Left+6*U,Y+.5f*Tall*U,6,Brass,2);
		HUD.Text(Choices[I].Name,Left+24*U,Y+(17-Drop)*U,Disabled ? Muted : Bone,25);
		HUD.Text(Value(I),Right-174*U,Y+(16-Drop)*U,Tint,26,.5f);
		if (!Disabled)
		{
			for (int Direction : {-1,1})
			{
				const float Edge=Direction<0 ? A : B;
				if (Hover && HUD.Mouse.X>=Edge && HUD.Mouse.X<Edge+52*U)
					HUD.DrawRect(Seam,Edge,Y+4*U,52*U,(Tall-8)*U);
				const float CX=Edge+26*U;
				for (int Sign : {-1,1}) HUD.DrawLine(CX+Direction*4*U,Y+.5f*Tall*U,CX-Direction*4*U,Y+(.5f*Tall+Sign*9)*U,Tint,2*U);
			}
		}
		HUD.DrawRect(Seam,Left,Y+(Tall+1)*U,Inner,U);
	}
	if (Page)
	{
		HUD.Text(TEXT("BATTLE CONTROLS"),Left,651*U,Brass,20);
		HUD.Text(Pad ? TEXT("R2    Strike or shoot      L2    Guard or aim      Circle    Dodge") :
			TEXT("Left click    Strike or shoot      Right click    Guard or aim      Space    Dodge"),Left,689*U,Bone,23);
		HUD.Text(Pad ? TEXT("In flight     R2    Breathe fire      L2    Orbit      Right stick    Steer") :
			TEXT("In flight     Left click    Breathe fire      Right click    Orbit      Mouse    Steer"),Left,731*U,Muted,23);
	}
	HUD.Text(Pad ? TEXT("L1 / R1    Tabs       D-pad    Adjust       Square    Apply       Circle    Back") :
		TEXT("Tab    Switch page       Arrows    Adjust       Space    Apply       Esc    Back"),Mid,799*U,Muted,21,.5f);
	const float BW=(Inner-32*U)/3.f;
	const bool Cancel=HUD.Button(TEXT("Back"),Left,853*U,BW,66*U,Idle,Bone,25);
	const bool Preset=HUD.Button(Pad ? (Page ? TEXT("Triangle   Reset") : TEXT("Triangle   4K adaptive")) :
		(Page ? TEXT("Reset controls") : TEXT("4K adaptive")),Left+BW+16*U,853*U,BW,66*U,Active,Bone,25);
	const bool Commit=HUD.Button(TEXT("Apply"),Right-BW,853*U,BW,66*U,Brass,Ink,25);
	if (Preset || Key(EKeys::Gamepad_FaceButton_Top)||Key(EKeys::R))
	{
		for (int I=First; I<End; ++I) Draft[I]=Defaults[I];
		if (!Page) { Draft[Display]=3; Draft[Resolution]=5; }
	}
	if (Cancel) { bOpen=false; return; }
	if (Commit || SaveKey)
	{
		if (Current[Display]!=Draft[Display] || Current[Resolution]!=Draft[Resolution]) Preview(false);
		else Save();
		return;
	}
	const TCHAR* Hint=Focus==Blur ? TEXT("Blur rises when you sprint, are hit or fly fast, and stays low while you turn.") : Focus==Sway ? TEXT("A bow held at full draw begins to sway after two seconds. Off keeps it still.") : Page ? TEXT("Look sensitivity affects both ground combat and flight.") :
		Focus==Upscale ? TEXT("Adaptive TSR varies internal resolution to keep the frame rate steady.") :
		Focus==Resolution || Focus==Display ? TEXT("Borderless uses the desktop resolution. Confirm a new mode within 15 seconds.") :
		TEXT("4K adaptive targets 60 fps at 3840 × 2160 with dynamic resolution.");
	HUD.Text(Hint,Mid,953*U,Muted,21,.5f);
}
