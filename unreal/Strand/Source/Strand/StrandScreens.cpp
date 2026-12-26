#include "StrandScreens.h"
#include "StrandGameMode.h"
#include "Engine/Canvas.h"
#include "Camera/CameraComponent.h"
#include "CanvasItem.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "GlobalRenderResources.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "StrandSettings.h"
#include "Styling/CoreStyle.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StrandBattle.h"
#include "StrandCavalry.h"
#include "Core/StrandPlace.h"
#include "Core/StrandPlanGround.h"
#include "Core/StrandTown.h"
#include "Core/StrandScorpion.h"
#include "UnrealClient.h"

using namespace Strand;

namespace
{
const FLinearColor Wash(.019f,.024f,.031f,.83f);
const FLinearColor Bone(0.97f, 0.90f, 0.77f), Dim(0.62f, 0.56f, 0.46f), Ink(0.003f, 0.005f, 0.009f), Crimson(0.84f, 0.22f, 0.16f), Emerald(0.17f, 0.65f, 0.36f), Gold(0.79f, 0.56f, 0.26f), Flaming(1.f, 0.42f, 0.09f), Alarm(1.f, 0.10f, 0.05f);
FLinearColor Colours(int32 S) { return S ? Emerald : Crimson; }
FLinearColor Fade(FLinearColor C, float A) { C.A = A; return C; }
const TCHAR* Stories[2] = {
	TEXT("Lord Ormund Hightower has taken Tumbleton for the Greens. Cross the north field, break the gate and win back the castle for Queen Rhaenyra."),
	TEXT("Hold Tumbleton for King Aegon II. Fight them in the north field, on the gate road and at the walls, and keep the castle until nightfall.")
};
// What the page keeps while the level is loaded again for the other battle. The HUD itself is made anew.
struct FCrossing { bool bOn=false, bPad=false; int32 Pick=0; };
FCrossing Crossing;

// Canvas quads with independent edge colours keep broad fades smooth at any resolution.
void TintedQuad(UCanvas& Target, const FTexture* Texture, float X,float Y,float W,float H,
	FLinearColor A,FLinearColor B,bool Vertical=false,float S=0,float T=0,float DS=1,float DT=1)
{
	FCanvasUVTri Top, Bottom;
	Top.V0_Pos=Bottom.V0_Pos={X,Y};
	Top.V1_Pos={X+W,Y};
	Top.V2_Pos=Bottom.V1_Pos={X+W,Y+H};
	Bottom.V2_Pos={X,Y+H};
	Top.V0_UV=Bottom.V0_UV={S,T};
	Top.V1_UV={S+DS,T};
	Top.V2_UV=Bottom.V1_UV={S+DS,T+DT};
	Bottom.V2_UV={S,T+DT};
	Top.V0_Color=Bottom.V0_Color=A;
	Top.V1_Color=Vertical ? A : B;
	Top.V2_Color=Bottom.V1_Color=B;
	Bottom.V2_Color=Vertical ? B : A;
	FCanvasTriangleItem Item(Top,Texture);
	Item.TriangleList.Add(Bottom);
	Item.BlendMode=SE_BLEND_Translucent;
	Target.DrawItem(Item);
}
}

void AStrandHUD::LoadArt()
{
	if (bArtLoaded) return;
	bArtLoaded=true;
	const FString Root=FPaths::ProjectContentDir()/TEXT("Interface");
	Portraits[0]=FImageUtils::ImportFileAsTexture2D(Root/TEXT("Blacks.png"));
	Portraits[1]=FImageUtils::ImportFileAsTexture2D(Root/TEXT("Greens.png"));
	const FString Face=Root/TEXT("Marcellus-Regular.ttf");
	if (FPaths::FileExists(Face))
		DisplayFace=MakeShared<FCompositeFont>(FName(TEXT("Regular")),Face,EFontHinting::Default,EFontLoadingPolicy::LazyLoad);
}

void AStrandHUD::Portrait(int Index,float X,float Y,float W,float H,float Alpha,bool bFeather)
{
	UTexture2D* Atlas=Portraits[Index/4];
	if (!Atlas || !Atlas->GetResource()) return;
	// The two atlases follow roster order. Inset the UVs to avoid sampling adjacent paintings.
	const float DS=.494f, DT=FMath::Min(.496f,DS*H/(1.5f*W));
	const float S=(Index%2)*.5f+.003f, T=((Index%4)/2)*.5f+.002f;
	const auto Tint=Fade(FLinearColor::White,Alpha);
	const float Edge=bFeather ? .29f : 0;
	if (bFeather)
		TintedQuad(*Canvas,Atlas->GetResource(),X,Y,W*Edge,H,Fade(Tint,0),Tint,false,S,T,DS*Edge,DT);
	TintedQuad(*Canvas,Atlas->GetResource(),X+W*Edge,Y,W*(1-Edge),H,Tint,Tint,false,S+DS*Edge,T,DS*(1-Edge),DT);
}

void AStrandHUD::Gradient(float X,float Y,float W,float H,FLinearColor Start,FLinearColor End,bool bVertical)
{
	TintedQuad(*Canvas,GWhiteTexture,X,Y,W,H,Start,End,bVertical);
}

void AStrandHUD::Frame(float X,float Y,float W,float H,FLinearColor Tint,bool bAccented)
{
	const float Line=FMath::Max(U,1.f);
	for (int I=0;I<2;++I)
	{
		DrawRect(Tint,X,Y+I*(H-Line),W,Line);
		DrawRect(Tint,X+I*(W-Line),Y,Line,H);
		if (!bAccented) continue;
		for (int J=0;J<2;++J)
		{
			DrawRect(Gold,X+J*(W-17*U),Y+I*(H-3*U),17*U,3*U);
			DrawRect(Gold,X+J*(W-3*U),Y+I*(H-17*U),3*U,17*U);
		}
	}
}

void AStrandHUD::Rule(float X,float Y,float W)
{
	const float Mid=X+W*.5f;
	const auto Brass=Fade(Gold,.8f);
	Gradient(X,Y,W*.5f-10*U,U,Fade(Gold,0),Brass);
	Gradient(Mid+10*U,Y,W*.5f-10*U,U,Brass,Fade(Gold,0));
	Diamond(Mid,Y,6,Gold);
	DrawRect(Gold,Mid-U,Y-U,2*U,2*U);
}

bool AStrandHUD::Over(float X,float Y,float W,float H) const
{
	return !bUsingPad && Mouse.X>=X && Mouse.X<X+W && Mouse.Y>=Y && Mouse.Y<Y+H;
}

bool AStrandHUD::Prompt(const FString& Key,const FString& Action,float X,float Y,float W)
{
	const bool Hover=Over(X,Y,W,58*U);
	const bool Shape=bUsingPad && (Key==TEXT("Square") || Key==TEXT("Triangle") || Key==TEXT("Circle"));
	const float KW=Shape ? 34*U : FMath::Max(35.f,Key.Len()*10.f+18.f)*U;
	if (Shape)
	{
		const int Sides=Key==TEXT("Triangle") ? 3 : Key==TEXT("Square") ? 4 : 24;
		const float Step=UE_TWO_PI/Sides, Start=Sides==4 ? UE_PI*.25f : -UE_HALF_PI;
		const float Radius=(Sides==3 ? 16 : Sides==4 ? 15 : 12)*U;
		auto Corner=[&](float A){ return FVector2D(X+KW*.5f+Radius*FMath::Cos(A),Y+29*U+Radius*FMath::Sin(A)); };
		for (int I=0;I<Sides;++I)
		{
			const auto P=Corner(Start+I*Step), Q=Corner(Start+(I+1)*Step);
			DrawLine(P.X,P.Y,Q.X,Q.Y,Gold,2.6f*U);
		}
	}
	else
	{
		Frame(X,Y+12*U,KW,34*U,Hover ? Gold : Fade(Dim,.68f));
		Text(Key,X+KW*.5f,Y+19*U,Gold,19,.5f);
	}
	Text(Action,X+KW+13*U,Y+17*U,Hover ? Gold : Bone,23);
	return Hover && bClicked;
}

void AStrandHUD::Text(const FString& S, float X, float Y, const FLinearColor& Colour, float Size, float Align)
{
	// Rasterize at the requested output size, including on a UHD display.
	// Magnifying the small cached HUD glyphs makes thin strokes blur.
	struct FLabel : FCanvasTextStringViewItem
	{
		using FCanvasTextStringViewItem::FCanvasTextStringViewItem;
		FVector2D Measure() const { return GetTextSize(1.f); }
	};
	if (S.IsEmpty()) return;
	FSlateFontInfo Font=GEngine->GetLargeFont()->GetLegacySlateFontInfo();
	Font.Size=FMath::Max(8,FMath::RoundToInt(Size*U*.63f));
	if (Size>=30.f && DisplayFace)
	{
		Font=FSlateFontInfo(DisplayFace,Font.Size);
		Font.LetterSpacing=Size>=60.f ? 58 : 22;
	}
	else if (Size>=30.f) Font=FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),Font.Size);
	FLabel Label(FVector2D::ZeroVector,FStringView(S),Font,Colour);
	// Slate composite faces have no UFont. Canvas still queries the
	// UFont for cache type and blend mode before using the Slate face.
	Label.Font=GEngine->GetLargeFont();
	const FVector2D Bounds=Label.Measure();
	if (Bounds.Y<=0.) return;
	const double Scale=Size*U/Bounds.Y;
	Label.Scale=FVector2D(Scale,Scale);
	Label.Position=FVector2D(FMath::RoundToDouble(X-Bounds.X*Align*Scale),FMath::RoundToDouble(Y));
	if (Colour.R>.05f) Label.EnableShadow(Fade(Ink,.90f*Colour.A),FVector2D(U,1.5f*U));
	Canvas->DrawItem(Label);
}
void AStrandHUD::Wrapped(const FString& S, float X, float Y, float W, const FLinearColor& Colour, float Size)
{
	TArray<FString> Words; S.ParseIntoArray(Words, TEXT(" ")); FString Line; UFont* F = GEngine->GetLargeFont(); float A = 0, H = 1; GetTextSize(TEXT("Ag"), A, H, F, 1.f); const float K = Size * U / FMath::Max(1.f, H);
	for (const FString& Word : Words) { const FString Next = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word; float NW = 0, NH = 0; GetTextSize(Next, NW, NH, F, K); if (NW > W && !Line.IsEmpty()) { Text(Line, X, Y, Colour, Size); Y += Size * 1.3f * U; Line = Word; } else Line = Next; } Text(Line, X, Y, Colour, Size);
}
void AStrandHUD::Bar(float X, float Y, float W, float H, float Fill, const FLinearColor& Colour, bool bFromRight)
{
	DrawRect(Fade(Ink,.85f),X-U,Y-U,W+2*U,H+2*U);
	DrawRect(Fade(Dim,.22f),X,Y,W,H);
	const float N=W*FMath::Clamp(Fill,0.f,1.f);
	if (N<=0.f) return;
	const float Start=bFromRight ? X+W-N : X;
	Gradient(Start,Y,N,H,Colour,Fade(Colour*.42f,1),true);
	DrawRect(Fade(Bone,.52f),Start,Y,N,U);
}
bool AStrandHUD::Button(const FString& S, float X, float Y, float W, float H, const FLinearColor& Fill, const FLinearColor& TextColour, float Size)
{
	const bool bOver=Over(X,Y,W,H);
	const bool Primary=TextColour.R<.05f;
	const FLinearColor Base=bOver ? FMath::Lerp(Fill,Primary ? Bone : Gold,Primary ? .28f : .12f) : Fill;
	Gradient(X,Y,W,H,Base,Fade(Base*(Primary ? .58f : .36f),Base.A),true);
	Frame(X,Y,W,H,Primary ? Bone : Fade(Gold,bOver ? 1.f : .28f));
	if (Primary) Frame(X+4*U,Y+4*U,W-8*U,H-8*U,Fade(Ink,.56f));
	else if (bOver) DrawRect(Gold,X,Y+H-2*U,W,2*U);
	if (!S.IsEmpty()) Text(S,X+W*.5f,Y+(H-Size*U)*.5f,TextColour,Size,.5f);
	return bOver && bClicked;
}
// Run with -StrandMelee=3 -StrandSeed=948 -StrandUITest -benchmark -fps=30
// -benchmarkseconds=8. Preview the settings page without applying any changes.
void AStrandHUD::CaptureInterface(AStrandBattle& B)
{
	auto Capture=[](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(Name,true,false); };
	switch (++InterfaceFrame)
	{
	case 30: Capture(TEXT("UI-Bridge.png")); break;
	case 35: Capture(TEXT("UI-Combat.png")); break;
	case 38: B.SetPaused(true); break;
	case 51: Capture(TEXT("UI-Pause.png")); break;
	case 60: PauseAction(B,1); bUsingPad=true; break;
	case 74: Capture(TEXT("UI-Fighters.png")); break;
	case 86: bChoosing=false; bUsingPad=false; B.ToMenu(); break;
	case 101: Pick^=4; Side=Pick/4; break;
	case 116: Capture(TEXT("UI-Opposition.png")); break;
	case 121: Pick^=4; Side=Pick/4; break;
	case 140: Capture(TEXT("UI-Menu.png")); break;
	case 145: Capture(TEXT("UI-Results.png")); break;
	case 150: StoryPage=0; break;
	case 161: Capture(TEXT("UI-Chronicle.png")); break;
	case 172: StoryPage=-1; FStrandSettings::Get().Open(); break;
	case 191: Capture(TEXT("UI-Settings.png")); break;
	default: break;
	}
}

void AStrandHUD::DrawHUD()
{
	Super::DrawHUD();
	if (FParse::Param(FCommandLine::Get(),TEXT("SiegeScenery")) || FParse::Param(FCommandLine::Get(),TEXT("CastPhotos")) || FParse::Param(FCommandLine::Get(),TEXT("TumbletonPlan"))) return;
	auto* Mode=GetWorld()->GetAuthGameMode<AStrandGameMode>();
	auto* PC=GetOwningPlayerController();
	if (!Mode || !Mode->Battle || !Mode->Battle->Sim || !PC || !Canvas) return;
	auto& B=*Mode->Battle;
	LoadArt();
	U=FMath::Min(Canvas->ClipY/1080.f,Canvas->ClipX/1440.f);
	if (LeaveIn>=0)
	{
		// Loading holds the last picture on the screen, so make sure that it is this one.
		Loading(!Town::IsSiege(),1.f);
		if (LeaveIn>0) --LeaveIn;
		else B.ChangeBattle();
		return;
	}
	if (Crossing.bOn)
	{
		bUsingPad=Crossing.bPad;
		Pick=Crossing.Pick;
		Side=Pick/4;
		Crossing.bOn=false;
		Curtain=1.6f;
	}
	static const bool InspectUI=FParse::Param(FCommandLine::Get(),TEXT("StrandUITest")) &&
		!FParse::Param(FCommandLine::Get(),TEXT("StrandPadTest"));
	if (InspectUI && !B.IsDemo())
	{
		CaptureInterface(B);
		// Exercise the results layout without changing the simulation's winner.
		if (InterfaceFrame==145) { Results(B,B.Hero().Side); return; }
	}
	auto Press=[&](const FKey& Key){ return !B.IsDemo() && PC->WasInputKeyJustPressed(Key); };
	bClicked=Press(EKeys::LeftMouseButton);
	float MX=-1, MY=-1;
	PC->GetMousePosition(MX,MY);
	Mouse=FVector2D(MX,MY);
	if (bClicked) bUsingPad=false;
	for (const FKey& Key : {EKeys::RightMouseButton,EKeys::Escape,EKeys::Enter,EKeys::Tab,EKeys::LeftShift,EKeys::SpaceBar,
		EKeys::W,EKeys::A,EKeys::S,EKeys::D,EKeys::Q,EKeys::E,EKeys::R,EKeys::F,EKeys::G,EKeys::C,EKeys::V,EKeys::P,EKeys::B,
		EKeys::Up,EKeys::Down,EKeys::Left,EKeys::Right})
		if (Press(Key)) bUsingPad=false;
	for (const FKey& Key : {EKeys::Gamepad_Special_Right,EKeys::Gamepad_FaceButton_Bottom,EKeys::Gamepad_FaceButton_Right,
		EKeys::Gamepad_Special_Left,EKeys::Gamepad_LeftTrigger,EKeys::Gamepad_RightTrigger,
		EKeys::Gamepad_LeftStick_Left,EKeys::Gamepad_LeftStick_Right,
		EKeys::Gamepad_FaceButton_Top,EKeys::Gamepad_FaceButton_Left,EKeys::Gamepad_LeftStick_Up,EKeys::Gamepad_LeftStick_Down,
		EKeys::Gamepad_DPad_Left,EKeys::Gamepad_DPad_Right,EKeys::Gamepad_DPad_Down,EKeys::Gamepad_DPad_Up,
		EKeys::Gamepad_LeftShoulder,EKeys::Gamepad_RightShoulder,EKeys::Gamepad_RightThumbstick,
		EKeys::Gamepad_LeftThumbstick,EKeys::Gamepad_RightStick_Left,EKeys::Gamepad_RightStick_Right})
		if (Press(Key)) bUsingPad=true;
	auto& Settings=FStrandSettings::Get();
	if (Settings.IsOpen()) { Settings.Draw(*this); return; }
	const bool Back=Press(EKeys::Escape) || Press(EKeys::Gamepad_FaceButton_Right);
	const bool Pause=Press(EKeys::P) || Press(EKeys::Gamepad_Special_Right);
	const bool Accept=Press(EKeys::Enter) || Press(EKeys::Gamepad_FaceButton_Bottom);
	const bool Navigating=B.Phase!=EStrandPhase::Playing;
	const bool Left=Press(EKeys::Left) || Press(EKeys::Gamepad_DPad_Left) || (Navigating && Press(EKeys::Gamepad_LeftStick_Left));
	const bool Right=Press(EKeys::Right) || Press(EKeys::Gamepad_DPad_Right) || (Navigating && Press(EKeys::Gamepad_LeftStick_Right));
	const bool Up=Press(EKeys::Up) || Press(EKeys::Gamepad_DPad_Up) || (Navigating && Press(EKeys::Gamepad_LeftStick_Up));
	const bool Down=Press(EKeys::Down) || Press(EKeys::Gamepad_DPad_Down) || (Navigating && Press(EKeys::Gamepad_LeftStick_Down));
	if (Press(EKeys::V) || Press(EKeys::Gamepad_RightThumbstick)) B.ToggleView();

	if (bLeaving)
	{
		// Staying is chosen first, so a second press of the same button cannot close the game.
		if (Back) bLeaving=false;
		else if (Left || Right || Up || Down) LeaveFocus^=1;
		else if (Accept) Leave(LeaveFocus==1);
	}
	else if (StoryPage>=0)
	{
		if (Back) StoryPage=-1;
		else if (Left) StoryPage=FMath::Max(0,StoryPage-1);
		else if (Right || Accept) StoryPage=StoryPage>=3 ? -1 : StoryPage+1;
	}
	else if (B.Phase==EStrandPhase::Menu || bChoosing)
	{
		if (Back && bChoosing) { bChoosing=false; B.SetPaused(false); }
		else if (Back) AskToLeave();
		else if (Accept) { bChoosing=false; B.Begin(Pick); }
		else if (Press(EKeys::Gamepad_FaceButton_Top) || Press(EKeys::G)) Settings.Open();
		else if (Press(EKeys::Gamepad_FaceButton_Left) || Press(EKeys::C)) StoryPage=0;
		else if (!bChoosing && (Press(EKeys::Gamepad_RightTrigger) || Press(EKeys::B))) Cross();
		else if (!bChoosing && (Press(EKeys::Gamepad_Special_Left) || Press(EKeys::T))) B.Sound.SetDialogueEnabled(!B.Sound.DialogueEnabled());
		else
		{
			if (Press(EKeys::Gamepad_LeftShoulder) || Press(EKeys::Gamepad_RightShoulder) || Press(EKeys::Tab)) Pick^=4;
			if (Left || Right) Pick^=1;
			if (Up || Down) Pick^=2;
			const FKey Keys[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight};
			for (int I=0; I<8; ++I) if (Press(Keys[I])) Pick=I;
			Side=Pick/4;
		}
	}
	else if (B.Phase==EStrandPhase::Playing)
	{
		if (Pause || Press(EKeys::Escape) || (Right && B.IsMelee()))
		{
			B.SetPaused(true);
			PauseFocus=0;
			Pick=B.HeroIndex;
			Side=Pick/4;
			bChoosing=Right && B.IsMelee();
		}
	}
	else if (B.Phase==EStrandPhase::Paused)
	{
		if (Back || Pause) B.SetPaused(false);
		else
		{
			if (Up || Down) PauseFocus=(PauseFocus+(Up ? 6 : 1))%7;
			if (Accept) PauseAction(B,PauseFocus);
		}
	}
	else if (B.Phase==EStrandPhase::Over)
	{
		if (Accept) B.Begin(B.HeroIndex);
		else if (Back) B.ToMenu();
	}
	const bool Cursor=B.Phase!=EStrandPhase::Playing;
	if (PC->bShowMouseCursor!=Cursor)
	{
		if (auto* Mine=Cast<AStrandController>(PC)) Mine->UseMouse(Cursor);
	}
	// In the siege Tab and Square also change the post or the target, and let go of a ladder. Those come first.
	const auto* Siege=B.Phase==EStrandPhase::Playing ? B.Sim->Story : nullptr;
	const bool Taken=Siege && B.Fighter && (Siege->Stage==1 || Siege->Engine || Siege->Carrying || Siege->Lifting || Siege->Climbing(B.Sim->Player));
	bAsking=!B.IsDemo() && !Taken && (PC->IsInputKeyDown(EKeys::Tab) || PC->GetInputKeyTimeDown(EKeys::Gamepad_FaceButton_Left)>.25f);      // a tap on Square mounts a horse
	if (B.InspectingMount()) return;
	// The page behind the question is still drawn, but the mouse cannot reach it.
	const bool Question=bLeaving, Click=bClicked;
	const FVector2D At=Mouse;
	if (Question) { bClicked=false; Mouse=FVector2D(-1,-1); }
	if (B.Phase==EStrandPhase::Menu || bChoosing) Menu(B);
	else if (B.Phase==EStrandPhase::Playing)
	{
		// The offscreen test previews the combat overlay on the same frozen camera.
		if (B.AwaitingControl() && !(InspectUI && InterfaceFrame==35)) Entry(B);
		else if (B.Telling.Director.HasCamera()) Scene(B);
		else { Display(B); Bands(B); }
	}
	else if (B.Phase==EStrandPhase::Paused) PauseMenu(B);
	else Results(B,B.Sim->Winner);
	if (Curtain>0.f)
	{
		Loading(Town::IsSiege(),FMath::Min(1.f,Curtain));
		Curtain-=FMath::Min(.05f,GetWorld()->GetDeltaSeconds());
	}
	if (!Question) return;
	bClicked=Click;
	Mouse=At;
	LeaveQuestion(B.Phase==EStrandPhase::Paused);
}

void AStrandHUD::Cross()
{
	Crossing={true,bUsingPad,Pick};
	LeaveIn=4;
}
void AStrandHUD::Loading(bool bSiege,float Alpha)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f,Y=H*.5f-190*U;
	DrawRect(Fade(FLinearColor(.006f,.008f,.012f),Alpha),0,0,W,H);
	Gradient(0,H*.62f,W,H*.38f,Fade(Colours(0)*.04f,0),Fade(Colours(0)*.04f,Alpha),true);
	Text(TEXT("T U M B L E T O N      /      1 3 0   A C"),Mid,Y,Fade(Gold,Alpha),21,.5f);
	Text(bSiege ? TEXT("The siege of the town") : TEXT("The open battle"),Mid,Y+38*U,Fade(Bone,Alpha),66,.5f);
	if (Alpha>.99f) Rule(Mid-300*U,Y+140*U,600*U);
	Text(bSiege ? TEXT("Nine phases, from the muster below the wall to the road out of the fire.") : TEXT("Two whole armies, from the camp to the castle. Five places to hold."),Mid,Y+178*U,Fade(Bone,Alpha),26,.5f);
	Text(TEXT("The field is being laid out. This can take a while."),Mid,Y+290*U,Fade(Dim,Alpha),22,.5f);
}

void AStrandHUD::AskToLeave() { bLeaving=true; LeaveFocus=0; }
void AStrandHUD::Leave(bool bQuit)
{
	bLeaving=false;
	if (bQuit) UKismetSystemLibrary::QuitGame(this,GetOwningPlayerController(),EQuitPreference::Quit,false);
}
void AStrandHUD::LeaveQuestion(bool bInBattle)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f;
	U=FMath::Min(Canvas->ClipY/1080.f,W/1440.f);
	const float Wide=760*U,High=310*U,X=Mid-Wide*.5f,Y=(H-High)*.5f;
	DrawRect(Fade(Ink,.72f),0,0,W,H);
	DrawRect(Fade(Ink,.97f),X,Y,Wide,High);
	Frame(X,Y,Wide,High,Fade(Gold,.47f),true);
	Text(TEXT("Leave the game?"),Mid,Y+38*U,Bone,48,.5f);
	Text(bInBattle ? TEXT("This battle is not saved.") : TEXT("You will return to the desktop."),Mid,Y+107*U,Dim,24,.5f);
	const TCHAR* Labels[]={TEXT("Stay"),TEXT("Quit to desktop")};
	for (int I=0; I<2; ++I)
	{
		const bool Chosen=I==LeaveFocus;
		if (Button(Labels[I],X+(40+350*I)*U,Y+165*U,330*U,64*U,Chosen ? Gold : Wash,Chosen ? Ink : Bone,25)) { Leave(I==1); return; }
	}
	Text(bUsingPad ? TEXT("D-pad to select     Cross to confirm     Circle to stay") :
		TEXT("Arrows to select     Enter to confirm     Esc to stay"),Mid,Y+254*U,Dim,21,.5f);
}
void AStrandHUD::Menu(AStrandBattle& B)
{
	const float W=Canvas->ClipX, H=Canvas->ClipY;
	if (StoryPage>=0) { DrawRect(Fade(Ink,.65f),0,0,W,H); Chronicle(); return; }
	U=FMath::Min(U,W/1660.f);
	const float Y=(H-1080*U)*.5f, X=FMath::Max(82*U,(W-1890*U)*.5f);
	const float Col=828*U, Half=404*U, Footer=Y+949*U;
	const float ArtW=FMath::Min(W-X-Col,810*U);
	const float ArtX=FMath::Min(W-ArtW,X+1150*U);
	const float ArtHeight=FMath::Min(1080*U,ArtW*1.5f);
	const float ArtTop=FMath::Max(0.f,Y);
	const double Now=FPlatformTime::Seconds();

	// Handle the mouse before painting so selection and biography change together.
	for (int I=0;I<2;++I)
		if (bClicked && Over(X+424*I*U,Y+269*U,Half,103*U))
		{
			Side=I;
			Pick=I*4+Pick%4;
		}
	for (int I=0;I<4;++I)
		if (bClicked && Over(X+424*(I%2)*U,Y+(541+150*(I/2))*U,Half,132*U)) Pick=Side*4+I;
	if (Pick!=LastPick) { SelectedAt=Now; LastPick=Pick; }
	const float Reveal=FMath::Clamp(float(Now-SelectedAt)*4.5f,0.f,1.f);
	const float Ease=1-(1-Reveal)*(1-Reveal);
	DrawRect(Fade(Ink,.35f),0,0,W,H);
	Gradient(0,0,X+Col,H,Fade(Ink,.99f),Fade(Ink,.83f));
	Gradient(X+Col,0,400*U,H,Fade(Ink,.83f),Fade(Ink,0));
	Portrait(Pick,ArtX,ArtTop,ArtW,ArtHeight,.60f+.4f*Ease,true);
	if (ArtX+ArtW<W-1)
	{
		Gradient(ArtX+ArtW-180*U,0,180*U,H,Fade(Ink,0),Ink);
		Gradient(ArtX+ArtW,0,W-ArtX-ArtW,H,Ink,Fade(Ink,.25f));
	}
	if (ArtTop>0)
	{
		DrawRect(Ink,0,0,W,ArtTop);
		Gradient(0,ArtTop,W,72*U,Ink,Fade(Ink,0),true);
	}
	Gradient(0,Y+433*U,W,516*U,Fade(Ink,0),Ink,true);
	Gradient(0,Y+450*U,W,499*U,Fade(Ink,0),Fade(Ink,.48f),true);
	DrawRect(Ink,0,Footer,W,H-Footer);

	Text(bChoosing ? TEXT("R E S T A R T    T H E    B A T T L E    O F") : TEXT("T H E    F I R S T    B A T T L E    O F"),X,Y+68*U,Gold,21);
	Text(TEXT("TUMBLETON"),X-5*U,Y+90*U,Bone,98);
	Text(bChoosing ? TEXT("THE REACH     /     130 AC") : bUsingPad ? TEXT("R2     Change battle") : TEXT("B     Change battle"),X+Col,Y+69*U,Dim,20,1);
	// Which battle: two tabs over the title. The other one loads the level again.
	for (int I=0; I<2 && !bChoosing; ++I)
	{
		const float TX=X+424*I*U, TY=Y+10*U;
		const bool Chosen=Town::IsSiege()==(I==0), Hover=!Chosen && Over(TX,TY,Half,44*U);
		Gradient(TX,TY,Half,44*U,Chosen ? Fade(Gold*.24f,.97f) : Wash,Chosen ? Fade(Gold*.09f,.97f) : Fade(Wash,.4f));
		DrawRect(Chosen ? Gold : Fade(Dim,Hover ? .8f : .3f),TX,TY+42*U,Half,2*U);
		Text(I ? TEXT("The open battle") : TEXT("The siege"),TX+18*U,TY+10*U,Chosen ? Gold : Hover ? Bone : Dim,24);
		Text(I ? TEXT("Two armies, five places") : TEXT("Nine phases"),TX+Half-16*U,TY+13*U,Dim,18,1);
		if (Hover && bClicked) Cross();
	}
	Rule(X,Y+201*U,Col);
	Text(TEXT("A L L E G I A N C E"),X,Y+222*U,Gold,22);
	Text(bUsingPad ? TEXT("L1  /  R1     Switch sides") : TEXT("TAB     Switch sides"),X+Col,Y+223*U,Dim,20,1);
	for (int I=0;I<2;++I)
	{
		const float BX=X+424*I*U, BY=Y+269*U;
		const bool Chosen=I==Side, Hover=Over(BX,BY,Half,103*U);
		const auto Tint=Colours(I);
		Gradient(BX,BY,Half,103*U,Fade(Tint*(Chosen ? .30f : .09f),.96f),Wash);
		Frame(BX,BY,Half,103*U,Chosen ? Gold : Fade(Dim,Hover ? .8f : .24f),Chosen);
		const float CX=BX+43*U;
		// House banners carry the Footly caltrop and the beacon of Oldtown.
		DrawRect(Fade(Tint*.48f,1),CX-24*U,BY,48*U,65*U);
		auto Mark=[&](int A,int B0,int C,int D,float Thickness=2.f)
		{
			DrawLine(CX+A*U,BY+B0*U,CX+C*U,BY+D*U,Bone,Thickness*U);
		};
		for (int Sign : {-1,1})
		{
			DrawLine(CX+Sign*24*U,BY+65*U,CX,BY+85*U,Tint,2*U);
			if (!I)
			{
				Mark(Sign*15,53,0,37); Mark(Sign*15,53,0,45);
				Mark(0,18,Sign*4,42); Mark(0,41,Sign*2,61);
			}
			else
			{
				Mark(Sign*11,57,Sign*7,30); Mark(Sign*12,31,0,31);
				Mark(Sign*12,57,0,57); Mark(Sign*3,57,Sign*3,47);
			}
		}
		if (I) Diamond(CX,BY+21*U,6,Gold,3);
		Text(ANSI_TO_TCHAR(Armies[I].Name),BX+85*U,BY+14*U,Bone,33);
		Text(FString::FormatAsNumber(Armies[I].Men),BX+Half-19*U,BY+22*U,Dim,21,1);
		Text(I ? TEXT("Aegon II   /   House Hightower") : TEXT("Rhaenyra   /   House Footly"),BX+86*U,BY+59*U,Chosen ? Bone : Dim,21);
	}
	Wrapped(Town::IsSiege() ? (Side?TEXT("Hold the walls for Hightower. Keep a road open for the families in the market."):TEXT("Take Tumbleton for the Blacks. Scale the wall with the Wolves and bring the mounted centre through.")) : Stories[Side],X,Y+395*U,Col,Bone,24);
	Text(TEXT("C H O O S E    F I G H T E R"),X,Y+494*U,Gold,22);
	Text(bUsingPad ? TEXT("D-pad     Select") : TEXT("Arrows   or   1 – 8     Select"),X+Col,Y+495*U,Dim,20,1);
	for (int I=0;I<4;++I)
	{
		const int Index=Side*4+I;
		const auto& Q=Town::IsSiege()?SiegeHero(Index):Heroes[Index];
		const float BX=X+424*(I%2)*U,BY=Y+(541+150*(I/2))*U;
		const bool Chosen=Index==Pick,Hover=Over(BX,BY,Half,132*U);
		Gradient(BX,BY,Half,132*U,Chosen ? Fade(Gold*.24f,.97f) : Wash,Chosen ? Fade(Gold*.09f,.97f) : Fade(Wash,.4f));
		Portrait(Index,BX+U,BY+U,115*U,130*U,Chosen || Hover ? 1.f : .72f);
		Frame(BX,BY,Half,132*U,Chosen ? Gold : Fade(Dim,Hover ? .8f : .24f),Chosen);
		Text(ANSI_TO_TCHAR(Q.Name),BX+133*U,BY+30*U,Chosen ? Gold : Bone,27);
		Text(ANSI_TO_TCHAR(Q.Role),BX+134*U,BY+73*U,Dim,21);
		if (!bUsingPad) Text(FString::FromInt(Index+1),BX+Half-13*U,BY+9*U,Dim,17,1);
		if (Chosen) Diamond(BX+Half,BY+66*U,6,Gold,3);
	}
	Insignia(Pick%4,X+25*U,Y+882*U,Gold);
	Wrapped(ANSI_TO_TCHAR((Town::IsSiege()?SiegeHero(Pick):Heroes[Pick]).Text),X+67*U,Y+869*U,Col-67*U,Gold,24);

	const float BioWidth=FMath::Min(686*U,ArtW-66*U);
	const float Center=ArtX+ArtW*.5f, Lift=14*(1-Ease)*U;
	Text(FString(ANSI_TO_TCHAR((Town::IsSiege()?SiegeHero(Pick):Heroes[Pick]).Role)).ToUpper(),Center,Y+635*U+Lift,Gold,22,.5f);
	Text(ANSI_TO_TCHAR((Town::IsSiege()?SiegeHero(Pick):Heroes[Pick]).Name),Center,Y+666*U+Lift,Bone,64,.5f);
	Rule(Center-240*U,Y+755*U,480*U);
	Wrapped(Town::IsSiege()?ANSI_TO_TCHAR(SiegeHero(Pick).Text):UTF8_TO_TCHAR(Backstories[Pick]),Center-BioWidth*.5f,Y+788*U,BioWidth,Bone,24);

	const float R=W-X;
	Gradient(0,Footer,W,U,Fade(Gold,.15f),Gold);
	const float Row=Footer+34*U;
	if (Prompt(bUsingPad ? TEXT("Square") : TEXT("C"),TEXT("Chronicle"),X,Row,180*U)) StoryPage=0;
	if (Prompt(bUsingPad ? TEXT("Triangle") : TEXT("G"),TEXT("Settings"),X+190*U,Row,160*U)) FStrandSettings::Get().Open();
	if (Prompt(bUsingPad ? TEXT("R3") : TEXT("V"),B.FirstPerson()? TEXT("First person") : TEXT("Third person"),X+360*U,Row,190*U)) B.ToggleView();
	if (bChoosing)
	{
		if (Prompt(bUsingPad ? TEXT("Circle") : TEXT("Esc"),TEXT("Cancel"),X+560*U,Row,202*U)) { bChoosing=false; B.SetPaused(false); }
	}
	else
	{
		if (Prompt(bUsingPad ? TEXT("Create") : TEXT("T"),B.Sound.DialogueEnabled()? TEXT("Voices on") : TEXT("Voices off"),X+560*U,Row,202*U))
			B.Sound.SetDialogueEnabled(!B.Sound.DialogueEnabled());
		if (Prompt(bUsingPad ? TEXT("Circle") : TEXT("Esc"),TEXT("Quit to desktop"),X+774*U,Row,240*U)) AskToLeave();
	}
	const FString Join=FString(bChoosing ? TEXT("RESTART BATTLE") : TEXT("JOIN BATTLE"))+(bUsingPad ? TEXT("      /      Cross") : TEXT("      /      Enter"));
	if (Button(Join,R-402*U,Footer+25*U,402*U,76*U,Gold,Ink,25))
	{
		bChoosing=false;
		B.Begin(Pick);
	}
}

void AStrandHUD::Diamond(float X,float Y,float Radius,const FLinearColor& Colour,float Thickness)
{
	for (int A : {-1,1}) for (int V : {-1,1})
		DrawLine(X+A*Radius*U,Y,X,Y+V*Radius*U,Colour,Thickness*U);
}

// Etched role marks, in local units around the centre of the field.
void AStrandHUD::Insignia(int RoleIndex,float X,float Y,const FLinearColor& Tint)
{
	auto Stroke=[&](float X0,float Y0,float X1,float Y1,float T=2.f)
	{
		DrawLine(X+X0*U,Y+Y0*U,X+X1*U,Y+Y1*U,Tint,T*U);
	};
	if (RoleIndex==0 || RoleIndex==1)
	{
		for (int A : {-1,1})
		{
			Stroke(0,-22,4*A,-12);
			Stroke(4*A,-12,RoleIndex==0 ? 3*A : 0,RoleIndex==0 ? 9 : -4);
		}
		if (RoleIndex==0) { Stroke(-10,9,10,9,3); Diamond(X,Y+20*U,2,Tint); }
		Stroke(0,RoleIndex==0 ? 9 : -15,0,20,2.5f);
	}
	else if (RoleIndex==2)
	{
		for (int A : {-1,1})
		{
			Stroke(-9,A*19,1,A*14); Stroke(1,A*14,7,A*6);
			Stroke(7,A*6,7,0); Stroke(16,0,11,A*4);
		}
		Stroke(-9,-19,-9,19,1); Stroke(-16,0,16,0);
	}
	else
	{
		for (int A : {-1,1})
		{
			Stroke(0,5,7*A,-9); Stroke(7*A,-9,21*A,-15); Stroke(21*A,-15,15*A,4);
			Stroke(15*A,4,11*A,1); Stroke(11*A,1,5*A,11);
			Stroke(5*A,11,0,5); Stroke(7*A,-9,5*A,11,1);
		}
		Stroke(0,1,0,19); Diamond(X,Y-5*U,3,Tint);
	}
}
void AStrandHUD::Entry(const AStrandBattle& B)
{
	U=FMath::Min(U,Canvas->ClipX/1570.f);
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f;
	const auto& Q=B.Hero();
	const bool Rider=Q.Kind==EHeroKind::Rider, Bow=Q.Kind==EHeroKind::Bow;
	Gradient(0,0,W,310*U,Fade(Ink,.88f),Fade(Ink,0),true);
	Gradient(0,H-370*U,W,370*U,Fade(Ink,0),Fade(Ink,.99f),true);
	Text(TEXT("T U M B L E T O N      /      1 3 0   A C"),Mid,45*U,Gold,21,.5f);
	Text(B.Sim->Story ? TEXT("THE SIEGE") : TEXT("THE NORTH FIELD"),Mid,74*U,Bone,71,.5f);
	Rule(Mid-300*U,161*U,600*U);
	Text(TEXT("The battle waits for you"),Mid,182*U,Bone,26,.5f);

	const float X=55*U,Y=H-167*U;
	Portrait(B.HeroIndex,X,Y,103*U,119*U);
	Frame(X,Y,103*U,119*U,Fade(Gold,.8f),true);
	Text(FString(ANSI_TO_TCHAR(Armies[Q.Side].Name)).ToUpper(),X+127*U,Y+3*U,Colours(Q.Side)*1.4f,21);
	Text(ANSI_TO_TCHAR(Q.Name),X+125*U,Y+31*U,Bone,36);
	Text(ANSI_TO_TCHAR(Q.Role),X+127*U,Y+80*U,Dim,23);

	const float Pulse=.5f+.5f*FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(),4.0))*UE_PI*.5f);
	const float Width=FMath::Min(W*.30f,472*U);
	Gradient(Mid-Width*.5f,Y,Width,68*U,Fade(Gold,.18f+.14f*Pulse),Fade(Gold,.03f),true);
	Frame(Mid-Width*.5f,Y,Width,68*U,Fade(Gold,.55f+.4f*Pulse),true);
	Text(TEXT("JOIN BATTLE"),Mid,Y+15*U,Bone,36,.5f);
	Text(bUsingPad ? TEXT("Cross") : TEXT("Enter    /    Cross"),Mid,Y+85*U,Gold,23,.5f);

	const float Right=W-X;
	const bool HoldFire=Rider && B.Sim->Story && B.Sim->Story->Stage<5;
	Text(HoldFire ? TEXT("Dragonfire unlocks in phase V") : Rider ? TEXT("LMB  /  R2     Dragonfire") : Bow ? TEXT("LMB  /  R2     Hold to draw, release to fire") :
		TEXT("LMB  /  R2     Strike"),Right,Y+1*U,Bone,22,1);
	Text(Rider ? TEXT("RMB  /  L2     Orbit") : Bow ? TEXT("RMB  /  L2     Aim") :
		TEXT("RMB  /  L2     Guard or parry"),Right,Y+36*U,Bone,22,1);
	Text(B.Sim->Story ? TEXT("Right arrow  /  D-pad right     Change fighter") : TEXT("1–8  /  D-pad right     Change fighter"),Right,Y+71*U,Bone,22,1);
	Text(TEXT("Esc  /  Options     Pause"),Right,Y+106*U,Dim,21,1);
}

void AStrandHUD::Display(AStrandBattle& B)
{
	const float W=Canvas->ClipX, H=Canvas->ClipY, Mid=W*.5f, CY=H*.5f;
	const FBattle& S=*B.Sim;
	const auto& Q=B.Hero();
	const auto& D=*B.Dragons[Q.Side];
	const auto* F=B.Fighter.Get();
	const bool Rider=!F, Bow=Q.Kind==EHeroKind::Bow;
	const FVec Me=F ? F->Pos : D.Pos;
	const float Facing=F ? F->LookYaw : D.Yaw;
	const FLinearColor Brass=Fade(Gold,.8f);

	// Keep the middle of the sightline clear. The two pennants deplete
	// towards the clock as the armies lose resolve.
	Gradient(0,0,W,140*U,Fade(Ink,.72f),Fade(Ink,0),true);
	Gradient(0,H-170*U,W,170*U,Fade(Ink,0),Fade(Ink,.5f),true);
	const float Wing=FMath::Min(316.f*U,W*.20f);
	for (int Team=0; Team<2; ++Team)
	{
		const float X=Team ? Mid+66*U : Mid-66*U-Wing;
		const FLinearColor Colour=Colours(Team);

		Text(Team? TEXT("G R E E N S") : TEXT("B L A C K S"),X+(Team ? Wing-15*U : 15*U),33*U,Bone,21,Team);
		Text(FString::FormatAsNumber(S.Fielded[Team]),X+(Team ? 15*U : Wing-15*U),31*U,Bone,24,1-Team);
		Bar(X,63*U,Wing,5*U,S.Resolve[Team]*.01f,Colour,!Team);
		Diamond(X+(Team ? Wing : 0),65*U,5,Colour,3);
	}
	Gradient(Mid-60*U,0,120*U,71*U,Fade(Ink,.05f),Fade(Ink,.7f),true);
	for (int Sign : {-1,1})
		DrawLine(Mid+Sign*60*U,71*U,Mid,79*U,Brass,1.5f*U);
	Text(FString::Printf(TEXT("%d:%02d"),int32(S.Time)/60,int32(S.Time)%60),Mid,24*U,Bone,35,.5f);
	Remember(B);
	// Five small marks say who holds what. A name joins its mark for a while when the place changes hands, and all five while the player asks.
	if (bAsking)
	{
		Gradient(Mid-540*U,86*U,540*U,38*U,Fade(Ink,0),Fade(Ink,.47f));
		Gradient(Mid,86*U,540*U,38*U,Fade(Ink,.47f),Fade(Ink,0));
	}
	for (int I=0; I<int(S.Points.size()); ++I)
	{
		const auto& P=S.Points[I];
		const auto Tint=P.bFlooded ? FLinearColor(.36f,.65f,.9f) : P.Owner<0 ? Dim : Colours(P.Owner);
		const TCHAR* State=P.bFlooded ? TEXT("Flooded") : P.Owner<0 ? TEXT("Contested") : P.Owner ? TEXT("Greens") : TEXT("Blacks");
		const float News=FMath::Clamp(PlaceNews[I],0.f,1.f);
		const float X=bAsking ? Mid+((I-2)*186-68)*U : Mid+(I-2)*34*U, Mark=bAsking ? 7 : 5+2.5f*News;
		Diamond(X,(bAsking ? 105 : 99)*U,Mark,Fade(Ink,.8f),4);
		Diamond(X,(bAsking ? 105 : 99)*U,Mark,Tint,2);
		if (bAsking) Text(P.bFlooded ? TEXT("Flooded") : ANSI_TO_TCHAR(P.Name),X+18*U,94*U,Bone,21);
		else if (I==LastPlace && News>0.f)
		{
			Gradient(Mid-190*U,109*U,190*U,25*U,Fade(Ink,0),Fade(Ink,.55f*News));
			Gradient(Mid,109*U,190*U,25*U,Fade(Ink,.55f*News),Fade(Ink,0));
			Text(FString::Printf(TEXT("%s   %s"),ANSI_TO_TCHAR(P.Name),State),Mid,111*U,Fade(FMath::Lerp(Tint,Bone,.45f),News),20,.5f);
		}
	}

	// What is left of the gates and the weak walls, once they are shut in the attackers' faces.
	int Shown=0;
	for (int I=0; I<Town::Portals; ++I) if (S.Front>=AtWalls && S.Portal[I]>0.f && !(S.Open()>>I&1u) && (I==Town::CastleGate ? S.Front>=InMarket : S.Front==AtWalls || S.Portal[I]<1.f))
	{
		const float Row=(144+27*Shown++)*U;
		Text(FString(ANSI_TO_TCHAR(Town::Portal[I].Name)).ToUpper(),Mid-12*U,Row-9*U,Fade(Bone,.85f),16,1);
		Bar(Mid+4*U,Row,150*U,5*U,S.Portal[I],Gold);
	}

	// Identity, resources and immediate context.
	const float Left=125*U, Width=298*U;
	Gradient(0,H-152*U,510*U,122*U,Fade(Ink,.8f),Fade(Ink,0));
	const float SealX=70*U,SealY=H-91*U;
	Diamond(SealX,SealY,41,Brass,2);
	Diamond(SealX,SealY,36,Fade(Colours(Q.Side),.9f),1.5f);
	Insignia(B.HeroIndex%4,SealX,SealY,Gold);
	Text(Rider ? ANSI_TO_TCHAR(DragonNames[Q.Side]) : ANSI_TO_TCHAR(Q.Name),Left,H-140*U,Bone,30);
	Text(FString::Printf(TEXT("%d felled"),S.PlayerKills),Left+Width,H-133*U,Gold,20,1);
	Bar(Left,H-95*U,Width,10*U,F ? F->Health/Q.Health : D.Health/D.MaxHealth,FLinearColor(.73f,.12f,.071f));
	Bar(Left,H-79*U,Width,6*U,F ? F->Stamina : D.Fuel,Gold);
	for (int I=1;I<4;++I)
		DrawRect(Fade(Ink,.66f),Left+Width*I*.25f,H-95*U,2*U,10*U);
	if (S.Deeds.Hero>=0)
	{
		// His power fills as he fights, and drains while it works.
		const FGift& Gift=Gifts[S.Deeds.Hero];
		const bool bNow=S.Deeds.Working(), bCan=S.Deeds.CanUse();
		Bar(Left,H-69*U,Width,4*U,bNow ? S.Deeds.Left/Gift.Lasts : S.Deeds.Ready,bNow ? Crimson : bCan ? Bone : Fade(Bone,.42f));
		if (bNow || bCan)
			Text(bNow ? FString(ANSI_TO_TCHAR(Gift.Name)) : FString::Printf(TEXT("%s   %s"),B.PowerElsewhere() ? (bUsingPad ? TEXT("Create") : TEXT("T")) : bUsingPad ? TEXT("Triangle") : TEXT("R"),ANSI_TO_TCHAR(Gift.Name)),Left,H-36*U,bNow ? Gold : Bone,18);
	}
	if (Rider)
	{
		const float AGL=Me.Y-FMath::Max(S.Tide,HeightAt(Me.X,Me.Z));
		Text(FString::Printf(TEXT("%.0f m/s     %.0f m above ground"),D.Speed,AGL),Left,H-62*U,Bone,19);
	}
	else
	{
		Text(ANSI_TO_TCHAR(Q.Role),Left,H-62*U,Bone,19);
		if (Bow) Text(FString::Printf(TEXT("%s   %d fire arrow%s"),bUsingPad ? (S.Story ? TEXT("L2 + R1") : TEXT("R1")) : TEXT("G"),S.Archery.Brands,S.Archery.Brands==1 ? TEXT("") : TEXT("s")),
			Left+Width,H-62*U,S.Archery.Lit ? Flaming : S.Archery.Brands ? Bone : Dim,18,1);
		if (F->Hurt>.025f)
		{
			// View space +right is -X at a zero heading.
			const float A=Facing-F->HitFrom;
			for (int I=-5; I<5; ++I)
			{
				const float T=A+I*.06f;
				DrawLine(Mid+U*113*FMath::Sin(T),CY-U*113*FMath::Cos(T),
					Mid+U*113*FMath::Sin(T+.06f),CY-U*113*FMath::Cos(T+.06f),
					Fade(Crimson,FMath::Min(1.f,F->Hurt*2.5f)*(1-.12f*FMath::Abs(I))),4*U);
			}
		}
		if (F->GuardBreak>0.f)
		{
			Text(TEXT("GUARD BROKEN"),Mid,CY+63*U,Crimson,22,.5f);
			Bar(Mid-54*U,CY+91*U,108*U,3*U,F->GuardBreak/.48f,Crimson);
		}
		else if (F->RiposteTime()>0.f)
		{
			Text(TEXT("RIPOSTE"),Mid,CY+63*U,Gold,22,.5f);
			Bar(Mid-54*U,CY+91*U,108*U,3*U,F->RiposteTime()/.46f,Gold);
		}
	}

	if (S.Story) SiegePage(B);
	else if (FStrandSettings::Get().ShowMap()) TacticalMap(B);

	const auto& Shot=S.Archery;
	const float Gap=Bow ? 6+23*(1-F->Draw)+9*Shot.Tire()*FStrandSettings::Get().SwayScale() : Rider ? 14 : 6;      // it opens again as the arms tire
	if (Bow || Rider || B.MarkLeft>0 || (F && F->Guard>.2f))
	{
		const auto Tint=B.MarkLeft>0 ? (B.MarkKind ? Crimson : FLinearColor::White) :
			Rider && D.bScorching ? Gold : Bow && Shot.Burning() ? Flaming : Fade(Bone,.88f);
		for (int X : {-1,1}) for (int Y : {-1,1})
			DrawLine(Mid+X*Gap*U,CY+Y*Gap*U,Mid+X*(Gap+6)*U,CY+Y*(Gap+6)*U,Tint,2*U);
	}
	if (Bow && Shot.Points>0 && !F->IsDown())
	{
		// One mark for each point of the streak. They go out all at once with a miss, and fade while nothing is hit.
		const float V=FMath::Clamp((FArchery::Patience-Shot.Since)*.4f,.25f,1.f);
		for (int I=0; I<FArchery::Most; ++I)
			Diamond(Mid+(I-2.5f)*17*U,CY+66*U,3.5f,Fade(I<Shot.Points ? Gold : Dim,I<Shot.Points ? V : .35f),I<Shot.Points ? 3 : 1);
		if (Shot.Level()) Text(Shot.Level()>1 ? TEXT("DEADLY AIM") : TEXT("TRUE AIM"),Mid,CY+78*U,Fade(Gold,V),19,.5f);
	}
	if (Rider && S.Story && S.Story->Stage<5 && B.Phase==EStrandPhase::Playing) Text(TEXT("HOLD FIRE   /   PHASE V"),Mid,CY+44*U,Fade(Gold,.92f),17,.5f);
	else if (Rider && !D.bBreathing && D.Fuel<.12f) Text(TEXT("RECOVERING"),Mid,CY+44*U,Fade(Bone,.92f),17,.5f);
	if (Rider && S.Engines && B.Phase==EStrandPhase::Playing) Scorpions(B);
	DrawRect(Fade(Ink,.85f),Mid-3*U,CY-3*U,6*U,6*U);
	DrawRect(Bone,Mid-1.6f*U,CY-1.6f*U,3.2f*U,3.2f*U);
	if (B.Phase!=EStrandPhase::Playing) return;
	const float Keys=bAsking ? 1.f : FMath::Clamp(KeysLeft,0.f,1.f);
	if (Keys>0.f && W>1650*U)
	{
		Gradient(W-425*U,21*U,425*U,150*U,Fade(Ink,0),Fade(Ink,.73f*Keys));
		auto Hint=[&](int I,const TCHAR* Board,const TCHAR* Pad){ Text(bUsingPad ? Pad : Board,W-42*U,(30+28*I)*U,Fade(Bone,Keys),20,1); };
		if (Rider)
		{
			const bool Walking=B.Grounded();
			if (S.Story && S.Story->Stage<5) Hint(0,TEXT("Hold fire until phase V     RMB   Orbit"),TEXT("Hold fire until phase V     L2   Orbit"));
			else Hint(0,TEXT("LMB   Dragonfire     RMB   Orbit"),TEXT("R2   Dragonfire     L2   Orbit"));
			Hint(1,Walking ? TEXT("WASD   Walk     Shift   Run") : TEXT("W / S   Speed     Shift   Surge"),
				Walking ? TEXT("Left stick   Walk     L3   Run") : TEXT("Left stick   Speed     L3   Surge"));
			if (B.CanBite()) Hint(2,TEXT("E   Bite     Q   Claws     R   Power"),TEXT("R1   Bite     L1   Claws     Triangle   Power"));      // landing has a prompt of its own
			else Hint(2,TEXT("R   Power     Scroll   Zoom"),TEXT("Triangle   Power     L1 / R1   Zoom"));
		}
		else
		{
			if (const auto* Horse=B.Horse(); Horse && Horse->Riding())
			{
				if (Bow) Hint(0,TEXT("Hold LMB   Draw     G   Fire arrow     E   Dismount"),TEXT("Hold R2   Draw     R1   Fire arrow     Square   Dismount"));
				else Hint(0,TEXT("LMB   Strike     RMB   Guard     E   Dismount"),TEXT("R2   Strike     L2   Guard     Square   Dismount"));
				Hint(1,TEXT("W A S D   Ride     Shift   Urge on"),TEXT("Left stick   Ride     L3   Urge on"));
				Hint(2,TEXT("Space   Jump     Ctrl   Rein in, rear"),TEXT("Circle   Jump     Stick back   Rein in"));
			}
			else
			{
				Hint(0,Bow ? TEXT("Hold LMB   Draw     RMB   Aim     G   Fire") : TEXT("LMB   Strike     RMB   Guard"),
					Bow ? (S.Story ? TEXT("Hold R2   Draw     L2   Aim, then R1   Fire") : TEXT("Hold R2   Draw     L2   Aim     R1   Fire")) : TEXT("R2   Strike     L2   Guard"));
				Hint(1,TEXT("Shift   Run     Space   Dodge"),TEXT("L3   Run     Circle   Dodge"));
				if (S.Story) Hint(2,S.Story->Stage==1 ? TEXT("R   Act     Tab   Change post") : TEXT("R   Act     X   Let go     Q  F  E   Orders"),
					S.Story->Stage==1 ? TEXT("Cross   Act     Triangle   Change post") : TEXT("Cross   Act     Square   Let go     D-pad   Orders"));
				else Hint(2,TEXT("R   Power     Q   Charge     F   Follow     E   Hold"),TEXT("Triangle   Power     D-pad   Orders"));
			}
		}
		Hint(3,TEXT("V   View     Esc   Pause"),TEXT("R3   View     Options   Pause"));
		Hint(4,S.Story ? TEXT("Hold Tab   Goal and keys") : TEXT("Hold Tab   Places and keys"),S.Story ? TEXT("Hold Square   Goal and buttons") : TEXT("Hold Square   Places and buttons"));
	}
	if (const auto* Horse=B.Horse(); Horse && Horse->Offer()>=0) Prompt(bUsingPad ? TEXT("Square") : TEXT("E"),Horse->Offer()==1 ? TEXT("Take this horse") : TEXT("Mount"),Mid-95*U,H*.62f,190*U);
	// A dragon on the ground always shows how to leave it. In the air the same button shows only while there is room to land.
	if (Rider && B.Carrying()) Prompt(bUsingPad ? TEXT("L1") : TEXT("Q"),TEXT("Drop him"),Mid-85*U,H-196*U,190*U);
	else if (Rider && (B.Grounded() || B.LandingOffer()==1)) Prompt(bUsingPad ? TEXT("Circle") : TEXT("F"),B.Grounded() ? TEXT("Take off") : TEXT("Land"),Mid-85*U,H-196*U,190*U);
	if (OpeningLeft>0.f) Opening(B);
	if (B.MessageLeft>0.f) Text(B.Message,Mid,OpeningLeft>0.f ? H*.35f : H*.245f,Fade(Bone,FMath::Min(1.f,B.MessageLeft*2.f)),32,.5f);
	if (FStrandSettings::Get().ShowSubtitles() && B.CaptionLeft>0.f) Subtitle(B,W>=1500*U ? H-104*U : 142*U);
}

void AStrandHUD::Opening(const AStrandBattle& B)
{
	const auto& Q=B.Hero();
	const auto* A=B.Sim->Story;
	const bool Rider=Q.Kind==EHeroKind::Rider, Greens=Q.Side==Holder;
	const float Mid=Canvas->ClipX*.5f, Y=Canvas->ClipY*.165f, V=FMath::Min(1.f,OpeningLeft);
	Gradient(Mid-520*U,Y-14*U,520*U,152*U,Fade(Ink,0),Fade(Ink,.76f*V));
	Gradient(Mid,Y-14*U,520*U,152*U,Fade(Ink,.76f*V),Fade(Ink,0));
	Text(bBegun ? TEXT("T H E   B A T T L E   H A S   B E G U N") : TEXT("T H E   S I E G E   O F   T U M B L E T O N"),Mid,Y,Fade(Gold,V),19,.5f);
	Text(A ? ANSI_TO_TCHAR(A->Title()) : ANSI_TO_TCHAR(Armies[Q.Side].Name),Mid,Y+27*U,Fade(Bone,V),50,.5f);
	const TCHAR* Orders=Rider ? (Greens ? TEXT("Guard the skies above Tumbleton") : TEXT("Clear the walls. Beware the engines on the castle")) :
		Greens ? TEXT("Hold Tumbleton until nightfall") : TEXT("Break the north gate and take the castle");
	Text(A ? ANSI_TO_TCHAR(A->Objective()) : Orders,Mid,Y+94*U,Fade(Bone,V),25,.5f);
}
void AStrandHUD::Bands(const AStrandBattle& B)
{
	const auto& D=B.Telling.Director;
	const float W=Canvas->ClipX, H=Canvas->ClipY, Tall=FMath::Max(0.f,(H-W/2.39f)*.5f)*D.Bars;
	if (Tall>.5f)
	{
		DrawRect(FLinearColor::Black,0,0,W,Tall);
		DrawRect(FLinearColor::Black,0,H-Tall,W,Tall);
	}
	if (D.Dark>0.f) DrawRect(FLinearColor(0,0,0,D.Dark),0,0,W,H);
}
void AStrandHUD::Scene(const AStrandBattle& B)
{
	const auto& D=B.Telling.Director;
	const float W=Canvas->ClipX, H=Canvas->ClipY, Mid=W*.5f, Low=H-FMath::Max(0.f,(H-W/2.39f)*.5f)*D.Bars;
	SeenHero=-1;      // the orders and the keys come when the scene is over
	Bands(B);
	const float V=FMath::Clamp((D.WordsAge-.7f)/.8f,0.f,1.f)*FMath::Clamp(((D.Words>=EWords::Won ? 6.6f : 4.8f)-D.WordsAge)/.7f,0.f,1.f);
	TArray<FString> Rows;
	B.Telling.Words().ParseIntoArray(Rows,TEXT("\n"));
	if (Rows.Num() && V>0.f)
	{
		const float Y=Low-(Rows.Num()>1 ? 150 : 112)*U;
		Gradient(Mid-620*U,Y-20*U,620*U,132*U,Fade(Ink,0),Fade(Ink,.5f*V));
		Gradient(Mid,Y-20*U,620*U,132*U,Fade(Ink,.5f*V),Fade(Ink,0));
		Text(Rows[0],Mid,Y,Fade(Bone,V),46,.5f);
		if (Rows.Num()>1) Text(Rows[1],Mid,Y+62*U,Fade(Gold,V),24,.5f);
	}
	else if (FStrandSettings::Get().ShowSubtitles() && B.CaptionLeft>0.f) Subtitle(B,Low-96*U);
	if (D.Into()>2.f && !B.IsDemo()) Text(bUsingPad ? TEXT("Cross   Skip") : TEXT("Space   Skip"),W-40*U,H-46*U,Fade(Dim,.8f),19,1);
}
void AStrandHUD::SiegePage(const AStrandBattle& B)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f,CY=H*.5f;
	const auto& S=*B.Sim;
	const auto& A=*S.Story;
	const auto* F=B.Fighter.Get();
	const FVec Me=F ? F->Pos : B.Dragons[B.Hero().Side]->Pos;

	// The name of the phase stays in the corner. Its orders and tallies follow the opening, then fade until they are asked for.
	const float Name=1.f-FMath::Min(1.f,OpeningLeft), More=(bAsking ? 1.f : FMath::Clamp(DetailLeft,0.f,1.f))*Name;
	if (Name>0.f)
	{
		Gradient(0,18*U,560*U,(46+116*More)*U,Fade(Ink,(.35f+.45f*More)*Name),Fade(Ink,0));
		Text(ANSI_TO_TCHAR(A.Title()),33*U,26*U,Fade(Gold,Name),30);
	}
	if (More>0.f)
	{
		const FString Count=A.Stage>=7 ? FString::Printf(TEXT("%d out     %d lost     %d of 6 districts standing"),A.Saved,A.Lost,A.SavedBlocks()) :
			A.Side ? FString::Printf(TEXT("%d bolts     %d stones     %d oil"),A.Bolts,A.Stones,A.Oil) :
			FString::Printf(TEXT("%d over the wall     Ram %d%%     Beam %d%%"),A.Ladders[0].Over+A.Ladders[1].Over,int(A.RamWork*100),int(A.Lift*100));
		Text(ANSI_TO_TCHAR(A.DutyName()),33*U,63*U,Fade(Dim,More),19);
		Text(ANSI_TO_TCHAR(A.Objective()),33*U,90*U,Fade(Bone,More),21);
		Text(Count,33*U,124*U,Fade(Gold,More),18);
	}

	// The goal is marked where it is. Out of view, an arrow on a ring round the reticle points to it.
	const float Range=(A.Goal-Me).Length();
	if (B.Phase==EStrandPhase::Playing && Range>9.f && !A.Engine)
	{
		const FVector At=ToUnreal(A.Goal.X,A.Goal.Y+2.6f,A.Goal.Z), Way=At-B.View()->GetComponentLocation();
		const FVector P=Project(At);
		const FString Far=FString::Printf(TEXT("%.0f m"),Range);
		const auto Tint=Fade(Gold,.85f);
		if (P.Z>0.f && FVector::DotProduct(Way,B.View()->GetForwardVector())>0.f && P.X>60*U && P.X<W-60*U && P.Y>170*U && P.Y<H-230*U)
		{
			Diamond(P.X,P.Y,8,Fade(Ink,.7f),5);
			Diamond(P.X,P.Y,8,Tint,2.2f);
			Text(Far,P.X,P.Y+13*U,Tint,18,.5f);
		}
		else
		{
			const bool Ahead=FVector::DotProduct(Way,B.View()->GetForwardVector())>0.f;
			FVector2D Out(FVector::DotProduct(Way,B.View()->GetRightVector()),Ahead ? -FVector::DotProduct(Way,B.View()->GetUpVector()) : FMath::Abs(FVector::DotProduct(Way,B.View()->GetForwardVector()))*.25f);
			Out=Out.SizeSquared()>1.f ? Out.GetSafeNormal() : FVector2D(0,1);
			const FVector2D Tip=FVector2D(Mid,CY)+Out*(262*U), Flank(-Out.Y,Out.X), Back=Tip-Out*(15*U);
			for (int Pass=0; Pass<2; ++Pass) for (const float K : {-1.f,1.f})
			{
				const FVector2D Barb=Back+Flank*(K*12*U);
				DrawLine(Tip.X,Tip.Y,Barb.X,Barb.Y,Pass ? Tint : Fade(Ink,.7f),(Pass ? 2.6f : 5.f)*U);
			}
			const FVector2D Label=FVector2D(Mid,CY)+Out*(212*U);
			Text(Far,Label.X,Label.Y-9*U,Tint,18,.5f);
		}
	}

	auto Measure=[&](const FString& Words,float Size)
	{
		float TW=0,TH=0;
		GetTextSize(Words,TW,TH,GEngine->GetLargeFont(),1.f);
		return TW/FMath::Max(1.f,TH)*Size*U;
	};
	if (A.PromptTime>0.f)
	{
		// Shouts on the field look like every other spoken line.
		const FString Words(ANSI_TO_TCHAR(A.Call));
		const float V=FMath::Min(1.f,A.PromptTime*2.f), Half=Measure(Words,23)*.5f+6*U, Edge=60*U, Y=H-92*U;
		const FLinearColor Shade=Fade(Ink,.6f*V);
		Gradient(Mid-Half-Edge,Y,Edge,42*U,Fade(Ink,0),Shade);
		DrawRect(Shade,Mid-Half,Y,2*Half,42*U);
		Gradient(Mid+Half,Y,Edge,42*U,Shade,Fade(Ink,0));
		Text(Words,Mid,Y+8*U,Fade(Bone,V),23,.5f);
	}
	if (!F || F->IsDown()) return;

	// One task at a time, with its key. It dims once it has been read. Other choices show only where there are any.
	const TCHAR *Act=bUsingPad ? TEXT("Cross") : TEXT("R"), *Other=bUsingPad ? TEXT("R1") : TEXT("Ctrl"), *Drop=bUsingPad ? TEXT("Square") : TEXT("X"), *Next=bUsingPad ? TEXT("Triangle") : TEXT("Tab");
	const bool Climbing=A.Climbing(S.Player);
	FString Words, Choice;
	if (A.Engine)
	{
		const TCHAR* Targets[]={TEXT("west ladder"),TEXT("east ladder"),TEXT("ram"),TEXT("dragon")};
		Words=FString::Printf(TEXT("%s   Loose at the %s"),bUsingPad ? TEXT("R2") : TEXT("LMB"),Targets[A.EngineTarget]);
		Choice=FString::Printf(TEXT("%d bolts      %s   Next target      %s   Leave"),A.Bolts,Next,Drop);
	}
	else if (Climbing) Words=FString::Printf(TEXT("%s   Climb      %s   Go down"),bUsingPad ? TEXT("Stick up") : TEXT("W"),bUsingPad ? TEXT("Stick down") : TEXT("S"));
	else if (A.Task!=ETask::None)
	{
		bool Hold=true;
		switch (A.Task)
		{
		case ETask::Climb: case ETask::Shoot: case ETask::Stone: case ETask::Oil: case ETask::Mount: case ETask::Family:
		case ETask::Warn: case ETask::Cover: case ETask::Halt: case ETask::Signal: case ETask::Carry: case ETask::Raise: case ETask::Drive: Hold=false; break;
		default: break;
		}
		Words=FString::Printf(TEXT("%s%s   %s"),Hold ? TEXT("Hold ") : TEXT(""),Act,ANSI_TO_TCHAR(A.Action()));
		if (A.Task==ETask::Signal) Choice=FString::Printf(TEXT("%s      %s   Change post"),ANSI_TO_TCHAR(A.DutyName()),Next);
		else if (A.Task==ETask::Stone) Choice=FString::Printf(TEXT("%d stones      Hold %s   Oil"),A.Stones,Other);
		else if (A.Task==ETask::Oil) Choice=FString::Printf(TEXT("%d oil"),A.Oil);
		else if (A.Task==ETask::Guard) Choice=FString::Printf(TEXT("Hold %s   Halt the column"),Other);
		else if (A.Carrying) Choice=FString::Printf(TEXT("%s   Let go"),Drop);
	}
	if (Words.IsEmpty()) return;
	const float V=bAsking || A.Engine ? 1.f : FMath::Lerp(.5f,1.f,FMath::Clamp(TaskLeft,0.f,1.f)), Y=H-164*U, Half=FMath::Max(Measure(Words,24),Measure(Choice,18))*.5f+20*U;
	Gradient(Mid-Half-50*U,Y-6*U,Half+50*U,(Choice.IsEmpty() ? 40 : 66)*U,Fade(Ink,0),Fade(Ink,.55f*V));
	Gradient(Mid,Y-6*U,Half+50*U,(Choice.IsEmpty() ? 40 : 66)*U,Fade(Ink,.55f*V),Fade(Ink,0));
	Text(Words,Mid,Y,Fade(Gold,V),24,.5f);
	if (!Choice.IsEmpty()) Text(Choice,Mid,Y+33*U,Fade(Bone,V),18,.5f);
	if (A.Task==ETask::Guard) Bar(Mid-110*U,Y+64*U,220*U,4*U,A.Rear/12.f,Gold);
}

// What the display has to notice for itself: a new battle, a place that has changed hands, a new set of keys to learn.
void AStrandHUD::Remember(const AStrandBattle& B)
{
	const FBattle& S=*B.Sim;
	const bool Fresh=S.Time<SeenTime || B.HeroIndex!=SeenHero;
	const float Step=GetWorld()->GetDeltaSeconds();
	const bool Walking=B.Grounded() || (B.Horse() && B.Horse()->Riding());
	KeysLeft=FMath::Max(0.f,KeysLeft-Step);
	OpeningLeft=FMath::Max(0.f,OpeningLeft-Step);
	DetailLeft=FMath::Max(0.f,DetailLeft-Step);
	TaskLeft=FMath::Max(0.f,TaskLeft-Step);
	const int32 Stage=S.Story ? S.Story->Stage : 0, Task=S.Story ? int32(S.Story->Task) : 0;
	if (Fresh || Stage!=SeenStage) { OpeningLeft=Fresh ? 7.f : 6.f; DetailLeft=20.f; bBegun=Fresh; }
	if (Fresh || Task!=SeenTask) TaskLeft=8.f;
	SeenStage=Stage;
	SeenTask=Task;
	if (Fresh) KeysLeft=60.f;
	else if (Walking!=bSeenWalking || bUsingPad!=bSeenPad) KeysLeft=FMath::Max(KeysLeft,15.f);
	for (int I=0; I<int(S.Points.size()) && I<Places; ++I)
	{
		const auto& P=S.Points[I];
		const int32 Now=P.bFlooded ? 2 : P.Owner;
		PlaceNews[I]=Fresh ? 0.f : FMath::Max(0.f,PlaceNews[I]-Step);
		if (!Fresh && Now!=PlaceSeen[I]) { PlaceNews[I]=7.f; LastPlace=I; }
		PlaceSeen[I]=Now;
	}
	SeenTime=S.Time;
	SeenHero=B.HeroIndex;
	bSeenWalking=Walking;
	bSeenPad=bUsingPad;
}
// Four corners close on a scorpion while its crew aims and turn red when it is about to loose. One outside the view is pointed at from a ring
// round the reticle, and a bolt in the air is marked until it has gone by.
void AStrandHUD::Scorpions(const AStrandBattle& B)
{
	const auto& E=*B.Sim->Engines;
	const auto& D=*B.Dragons[B.Hero().Side];
	if (B.Hero().Side==E.Holder || D.Down>0.f) return;
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f,CY=H*.5f,Edge=54*U;
	const float Beat=.5f+.5f*FMath::Sin(float(FMath::Fmod(FPlatformTime::Seconds(),10.0))*28.f);
	const FVector Forward=B.View()->GetForwardVector(),Right=B.View()->GetRightVector(),Above=B.View()->GetUpVector(),From=B.View()->GetComponentLocation();
	auto Find=[&](const FVec& V,FVector2D& Spot)
	{
		const FVector At=ToUnreal(V.X,V.Y,V.Z), To=At-From;
		const FVector P=Project(At);
		if (P.Z>0.f && FVector::DotProduct(To,Forward)>0.f && P.X>Edge && P.X<W-Edge && P.Y>Edge && P.Y<H-Edge) { Spot=FVector2D(P.X,P.Y); return true; }
		// straight behind, it shows below
		const FVector2D Way(FVector::DotProduct(To,Right),-FVector::DotProduct(To,Above));
		Spot=Way.SizeSquared()>1.f ? Way.GetSafeNormal() : FVector2D(0,1);
		return false;
	};
	auto Pointer=[&](const FVector2D& Way,const FLinearColor& Tint,float Long)
	{
		const FVector2D Tip=FVector2D(Mid,CY)+Way*(236*U), Flank(-Way.Y,Way.X), Back=Tip-Way*(Long*U);
		const FVector2D L=Back+Flank*(Long*.8f*U), R=Back-Flank*(Long*.8f*U);
		DrawLine(Tip.X,Tip.Y,L.X,L.Y,Fade(Ink,.7f),6*U); DrawLine(Tip.X,Tip.Y,R.X,R.Y,Fade(Ink,.7f),6*U);
		DrawLine(Tip.X,Tip.Y,L.X,L.Y,Tint,3*U); DrawLine(Tip.X,Tip.Y,R.X,R.Y,Tint,3*U);
	};
	bool Locked=false, Coming=false;
	for (const auto& Bow:E.All)
	{
		if (Bow.State==EEngine::Wrecked) continue;
		const float Far=(Bow.Pivot()-D.Pos).Length();
		if (Far>FScorpions::Sight) continue;
		FVector2D P;
		const bool Seen=Find(Bow.Pivot(),P);
		if (Bow.State!=EEngine::Aim)
		{
			// one that is being wound can do nothing: a hollow mark
			if (Seen) Diamond(P.X,P.Y-22*U,Bow.State==EEngine::Ready ? 5 : 3,Fade(Bow.State==EEngine::Ready ? Gold : Dim,.75f),1.6f);
			continue;
		}
		Locked|=Bow.bLocked;
		const float T=Bow.Steady();
		const FLinearColor Tint=Bow.bLocked ? FMath::Lerp(Alarm,FLinearColor(1,.55f,.35f),Beat*.45f) : FMath::Lerp(Bone,Gold,FMath::Min(1.f,T*1.6f));
		if (!Seen) { Pointer(P,Tint,Bow.bLocked ? 30 : 17+9*T); continue; }
		const float Half=FMath::Lerp(58.f,17.f,FMath::SmoothStep(0.f,.82f,T))*U, Arm=FMath::Min(Half*.62f,15*U);
		for (int Pass=0; Pass<2; ++Pass) for (int X : {-1,1}) for (int Y : {-1,1})
		{
			const auto Ink1=Pass ? Tint : Fade(Ink,.6f);
			const float Thick=(Pass ? (Bow.bLocked ? 3.4f : 2.4f) : 5.6f)*U;
			DrawLine(P.X+X*Half,P.Y+Y*Half,P.X+X*(Half-Arm),P.Y+Y*Half,Ink1,Thick);
			DrawLine(P.X+X*Half,P.Y+Y*Half,P.X+X*Half,P.Y+Y*(Half-Arm),Ink1,Thick);
		}
		Text(FString::Printf(TEXT("%.0f m"),Far),P.X,P.Y+Half+8*U,Tint,19,.5f);
	}
	for (const auto& Shot:E.Bolts)
	{
		if (!Shot.bOn) continue;
		const FVec To=D.Pos-Shot.Pos, Speed=Shot.Vel-D.Vel;
		const float T=To.Dot(Speed)/FMath::Max(1.f,Speed.Dot(Speed));
		if (T<=0.f || (To-Speed*T).Length()>70.f) continue;
		Coming=true;
		FVector2D P;
		const FLinearColor Tint=Alarm;
		if (!Find(Shot.Pos,P)) { Pointer(P,Tint,26); continue; }
		const float R=(9+5*Beat)*U;
		for (int X : {-1,1}) for (int Y : {-1,1}) DrawLine(P.X+X*R,P.Y+Y*R,P.X+X*R*1.9f,P.Y+Y*R*1.9f,Tint,2.6f*U);
	}
	if (Locked || Coming) Text(TEXT("B R E A K   A W A Y"),Mid,CY+150*U,FMath::Lerp(Alarm,FLinearColor(1,.55f,.35f),Beat*.45f),30,.5f);
}
void AStrandHUD::TacticalMap(const AStrandBattle& B)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY;
	const auto& S=*B.Sim;
	const auto& D=*B.Dragons[B.Hero().Side];
	const auto* F=B.Fighter.Get();
	const FVec Me=F ? F->Pos : D.Pos;
	const float Facing=F ? F->LookYaw : D.Yaw;
	const auto Brass=Fade(Gold,.8f);
	// Map the whole column of objectives, widening the scale when a
	// mounted player flies beyond the army. Keep bearings consistent.
	const float MW=204*U,MH=136*U,MX=W-240*U,MY=H-168*U;
	// The attack runs left to right: camp, field, town. East is up the page.
	constexpr float Middle=640.f;
	const float Span=FMath::Max3(1060.f,FMath::Abs(Me.X)*3.2f,(FMath::Abs(Me.Z-Middle)+20.f)*2.05f);
	auto Map=[&](float X,float Z){ return FVector2D(MX+MW*.5f+(Z-Middle)*MW/Span,MY+MH*.5f-X*MW/Span); };
	Gradient(MX,MY-24*U,MW,MH+24*U,Fade(Ink,.86f),FLinearColor(.022f,.016f,.009f,.82f),true);
	Frame(MX,MY-24*U,MW,MH+24*U,Fade(Gold,.38f),true);
	for (int I=1; I<6; ++I) DrawRect(Fade(Dim,.10f),MX+I*MW/6,MY,U,MH);
	for (int I=1; I<4; ++I) DrawRect(Fade(Dim,.10f),MX,MY+I*MH/4,MW,U);
	auto Wall=[&](float X0,float Z0,float X1,float Z1,FLinearColor Tint,float Thick=2.f)
	{
		const auto P=Map(X0,Z0),Q=Map(X1,Z1);
		if (FMath::Min(P.X,Q.X)<MX || FMath::Max(P.X,Q.X)>MX+MW || FMath::Min(P.Y,Q.Y)<MY || FMath::Max(P.Y,Q.Y)>MY+MH) return;
		DrawLine(P.X,P.Y,Q.X,Q.Y,Tint,Thick*U);
	};
	for (float North=-440.f; North<760.f; North+=40.f)
		Wall(Place::X(Plan::RiverX(North)),Place::Z(North),Place::X(Plan::RiverX(North+40.f)),Place::Z(North+40.f),FLinearColor(.024f,.10f,.13f,.95f),FMath::Max(2.f,2.f*Plan::RiverWidth(North)*MW/(Span*U)));
	for (const auto& Piece:Town::Pieces())
	{
		if (Piece.Kind==Town::Keep) { const auto P=Map(Piece.X,Piece.Z); DrawRect(Fade(Bone,.55f),P.X-4*U,P.Y-4*U,8*U,8*U); }
		if (Piece.Kind!=Town::Wall || Piece.Portal>=0) continue;
		const float A=FMath::DegreesToRadians(Piece.Yaw),C=6.2f*Piece.Wide*FMath::Cos(A),E=6.2f*Piece.Wide*FMath::Sin(A);
		Wall(Piece.X-C,Piece.Z-E,Piece.X+C,Piece.Z+E,Fade(Bone,.55f));
	}
	for (int I=0; I<Town::Portals; ++I)
	{
		const auto& G=Town::Portal[I];
		const float C=9.f*FMath::Cos(FMath::DegreesToRadians(G.Yaw)),E=-9.f*FMath::Sin(FMath::DegreesToRadians(G.Yaw));
		Wall(G.X-C,G.Z-E,G.X+C,G.Z+E,S.Portal[I]<=0.f ? Crimson : S.Open()>>I&1u ? Ink : Gold);
	}
	DrawRect(Brass,MX,MY,MW,U);
	for (int I=1;I<12;++I)
	{
		const float Tick=I%3==0 ? 7*U : 3*U;
		DrawRect(Brass,MX+I*MW/12,MY,U,Tick);
		DrawRect(Brass,MX+I*MW/12,MY+MH-Tick,U,Tick);
	}
	for (const auto& Company:S.Companies)
	{
		if (Company.State==EState::Gone) continue;
		const auto P=Map(Company.X,Company.Z);
		if (P.X<MX || P.X>MX+MW || P.Y<MY || P.Y>MY+MH) continue;
		const float X=FMath::Sin(Company.Yaw)*2.25f*U, Y=FMath::Cos(Company.Yaw)*2.25f*U;
		DrawLine(P.X-X,P.Y-Y,P.X+X,P.Y+Y,Fade(Colours(Company.Side),Company.State==EState::Rout ? .32f : .96f),2.2f*U);
	}
	for (const auto& Point:S.Points)
	{
		const auto P=Map(Point.X,Point.Z);
		Diamond(P.X,P.Y,5,Point.bFlooded ? FLinearColor(.36f,.65f,.9f) : Point.Owner<0 ? Bone : Colours(Point.Owner),2);
	}
	if (S.Engines) for (const auto& Bow:S.Engines->All)
	{
		// The ring is as far as a bolt goes. Only those who are shot at need it.
		const auto P=Map(Bow.Deck.X,Bow.Deck.Z);
		if (P.X<MX+4*U || P.X>MX+MW-4*U || P.Y<MY+4*U || P.Y>MY+MH-4*U) continue;
		const bool Gone=Bow.State==EEngine::Wrecked;
		const auto Tint=Gone ? Fade(Dim,.6f) : Bow.State==EEngine::Aim && B.Hero().Side!=S.Engines->Holder ? Alarm : Colours(S.Engines->Holder)*1.5f;
		DrawLine(P.X-4*U,P.Y+3*U,P.X,P.Y-4*U,Tint,1.6f*U);
		DrawLine(P.X+4*U,P.Y+3*U,P.X,P.Y-4*U,Tint,1.6f*U);
		if (Gone || F || B.Hero().Side==S.Engines->Holder) continue;
		const float R=FScorpions::Range*MW/Span;
		for (int I=0; I<40; I+=2)
		{
			const float A0=I*UE_TWO_PI/40, A1=(I+1)*UE_TWO_PI/40;
			const FVector2D Q0(P.X+R*FMath::Sin(A0),P.Y+R*FMath::Cos(A0)), Q1(P.X+R*FMath::Sin(A1),P.Y+R*FMath::Cos(A1));
			// Where the rings overlap, only the outer edge matters.
			const FVector2D Half=(Q0+Q1)*.5;
			bool Inside=false;
			for (const auto& Other:S.Engines->All)
			{
				if (&Other==&Bow || Other.State==EEngine::Wrecked) continue;
				const auto O=Map(Other.Deck.X,Other.Deck.Z);
				Inside|=FVector2D::Distance(Half,FVector2D(O.X,O.Y))<R-U;
			}
			if (Inside) continue;
			if (FMath::Min(Q0.X,Q1.X)<MX || FMath::Max(Q0.X,Q1.X)>MX+MW || FMath::Min(Q0.Y,Q1.Y)<MY || FMath::Max(Q0.Y,Q1.Y)>MY+MH) continue;
			DrawLine(Q0.X,Q0.Y,Q1.X,Q1.Y,Fade(Crimson,.34f),U);
		}
	}
	for (const auto& Mount:B.Dragons)
	{
		if (!F && Mount->Side==B.Hero().Side) continue;      // the player's own mark stands for the two of them
		const auto P=Map(Mount->Pos.X,Mount->Pos.Z);
		if (P.X<MX || P.X>MX+MW || P.Y<MY || P.Y>MY+MH) continue;
		DrawLine(P.X-8*U,P.Y-5*U,P.X,P.Y,Colours(Mount->Side)*1.75f,3*U);
		DrawLine(P.X+8*U,P.Y-5*U,P.X,P.Y,Colours(Mount->Side)*1.75f,3*U);
	}
	const auto Here=Map(Me.X,Me.Z);
	// The player is the one solid shape on the map: an arrowhead with a dark edge, lying over everything else.
	const FVector2D Way(FMath::Cos(Facing),-FMath::Sin(Facing)), Flank(-Way.Y,Way.X), Centre(Here.X,Here.Y);
	auto Arrow=[&](float Size,const FLinearColor& Tint)
	{
		const FVector2D Tip=Centre+Way*(Size*1.25f*U), Notch=Centre-Way*(Size*.35f*U);
		for (const float A : {-1.f,1.f})
		{
			const FVector2D Barb=Centre-Way*(Size*.85f*U)+Flank*(A*Size*.8f*U);
			FCanvasTriangleItem Item(A<0 ? Barb : Tip,A<0 ? Tip : Barb,Notch,GWhiteTexture);      // both halves wind the same way
			Item.SetColor(Tint);
			Item.BlendMode=SE_BLEND_Translucent;
			Canvas->DrawItem(Item);
		}
	};
	Arrow(14,Fade(Ink,.92f));
	Arrow(9.5f,FLinearColor(1.f,.86f,.35f));
	Text(FString::Printf(TEXT("Nightfall in %d min"),FMath::Max(0,FMath::CeilToInt((Nightfall-S.Time)/60.f))),MX+MW*.5f,MY-21*U,Bone,16,.5f);
}
void AStrandHUD::PauseAction(AStrandBattle& B,int Index)
{
	switch (Index)
	{
	case 0: B.SetPaused(false); break;
	case 1: bChoosing=true; Pick=B.HeroIndex; Side=Pick/4; break;
	case 2: FStrandSettings::Get().Open(); break;
	case 3: B.ToggleView(); break;
	case 4: B.Sound.SetDialogueEnabled(!B.Sound.DialogueEnabled()); break;
	case 5: B.ToMenu(); break;
	case 6: AskToLeave(); break;
	}
}

void AStrandHUD::Chronicle()
{
	const float Mid=Canvas->ClipX*.5f, Y=(Canvas->ClipY-1080*U)*.5f;
	const float Width=1240*U,X=Mid-Width*.5f;
	Gradient(X-48*U,Y+78*U,Width+96*U,924*U,Wash,Fade(Ink,.97f),true);
	Frame(X-48*U,Y+78*U,Width+96*U,924*U,Fade(Gold,.38f),true);
	Text(TEXT("T H E    C H R O N I C L E"),Mid,Y+126*U,Gold,22,.5f);
	Text(TEXT("The First Battle of Tumbleton"),Mid,Y+166*U,Bone,54,.5f);
	Rule(X,Y+254*U,Width);
	DrawRect(Fade(Gold,.28f),Mid,Y+315*U,U,398*U);
	for (int I=0;I<2;++I)
	{
		const auto& Chapter=Strand::Scenes[StoryPage*2+I];
        const TCHAR* Head[]={TEXT("A town intact"),TEXT("The missing guard"),TEXT("The Winter Wolves"),TEXT("The concealed ditch"),TEXT("A side road"),TEXT("The mounted centre"),TEXT("False relief"),TEXT("The road out")};
        const TCHAR* Note[]={TEXT("Hightower holds the market and the keep. The Blacks have orders to spare the streets. Their dragon circles while the Wolves prepare to scale the curtain."),TEXT("The defending rider is searching the town on foot. The wall watch has sent men to help. From the west stair you can see the gap in the ranks."),TEXT("Two files carry long ladders. The last man on a ladder can look down on the same ground he crossed with his shield raised."),TEXT("Flame moves along the ditch behind the first wave. A single wet break can carry a file of replacements to the foot of the wall."),TEXT("The fight on the north wall draws in the garrison. Out to the west the ram has a quieter target, the little side gate below the mill road."),TEXT("Even with the beam raised, horse must wait for the main doors to burn. Listen for the horn when the arch is clear."),TEXT("Look back towards the camp. The standards still stand where the reserves waited at muster. A rider approaches from the west."),TEXT("Remember the lane west of the market. The door of the sept is open, and its walls are stone. Both armies may yet need that road.")};
        const int Leaf=StoryPage*2+I;
		const float Left=X+I*662*U;
		Text(Town::IsSiege()?Head[Leaf]:UTF8_TO_TCHAR(Chapter.Title),Left,Y+310*U,Gold,37);
		Wrapped(Town::IsSiege()?Note[Leaf]:UTF8_TO_TCHAR(Chapter.Text),Left,Y+389*U,574*U,Bone,27);
	}
	for (int I=0;I<4;++I)
	{
		const float CX=Mid+(I-1.5f)*44*U;
		Diamond(CX,Y+765*U,8,I==StoryPage ? Gold : Fade(Dim,.55f),I==StoryPage ? 3 : 1);
		if (I==StoryPage) DrawRect(Gold,CX-2*U,Y+763*U,4*U,4*U);
		if (bClicked && Over(CX-20*U,Y+745*U,40*U,40*U)) StoryPage=I;
	}
	DrawRect(Fade(Gold,.3f),X,Y+816*U,Width,U);
	Text(bUsingPad ? TEXT("D-pad to turn the page     Circle to return") : TEXT("Arrow keys to turn the page     Esc to return"),Mid,Y+940*U,Dim,20,.5f);
	const float Row=Y+849*U;
	if (Button(TEXT("Back to fighters"),X,Row,270*U,66*U,Wash,Bone,24)) StoryPage=-1;
	else if (StoryPage>0 && Button(TEXT("Previous"),X+Width-480*U,Row,220*U,66*U,Wash,Bone,24)) --StoryPage;
	else if (Button(StoryPage==3 ? TEXT("Choose fighter") : TEXT("Next"),X+Width-244*U,Row,244*U,66*U,Gold,Ink,24))
		StoryPage=StoryPage==3 ? -1 : StoryPage+1;
}

void AStrandHUD::Subtitle(const AStrandBattle& B, float Y)
{
	const FUtterance& Line = B.Caption;
	if (!Line.Speech) return;
	const float Mid = Canvas->ClipX / 2;
	const float A = B.Phase == EStrandPhase::Over ? 1.f : FMath::Clamp(B.CaptionLeft * 4.f, 0.f, 1.f);
	const FString Caption = UTF8_TO_TCHAR(Line.Speech->Text);
	float TW = 0.f, TH = 0.f;
	GetTextSize(Caption, TW, TH, GEngine->GetLargeFont(), 1.f);
	const float Most = FMath::Min(760 * U, Canvas->ClipX - 90 * U), Shape = TW / FMath::Max(1.f, TH);
	const float Size = FMath::Min(23.f, Most / U / FMath::Max(1.f, Shape));
	// The shade is only as wide as the words.
	const float Half = FMath::Max(Shape * Size * U, 170 * U) * .5f, Edge = 60 * U, High = 58 * U;
	const FLinearColor Shade = Fade(Ink, .6f * A);
	Gradient(Mid - Half - Edge, Y, Edge, High, Fade(Ink, 0), Shade);
	DrawRect(Shade, Mid - Half, Y, 2 * Half, High);
	Gradient(Mid + Half, Y, Edge, High, Shade, Fade(Ink, 0));
	Text(UTF8_TO_TCHAR(Line.Name()), Mid, Y + 5 * U, Fade(Colours(Line.Side()) * 1.55f, A), 17, 0.5f);
	Text(Caption, Mid, Y + 27 * U, Fade(Bone, A), Size, 0.5f);
}

void AStrandHUD::PauseMenu(AStrandBattle& B)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f;
	const FHero& Q=B.Hero();
	DrawRect(Fade(Ink,.66f),0,0,W,H);
	U=FMath::Min(U,W/1660.f);
	const float X=Mid-752*U, Y=H*.5f-370*U;
	Gradient(X,Y,1504*U,740*U,Fade(Ink,.99f),Fade(Ink,.83f));
	Portrait(B.HeroIndex,X+1011*U,Y,493*U,740*U,1,true);
	Gradient(X+1011*U,Y+335*U,493*U,405*U,Fade(Ink,0),Ink,true);
	Frame(X,Y,1504*U,740*U,Fade(Gold,.47f),true);
	Text(TEXT("T U M B L E T O N"),X+42*U,Y+36*U,Gold,21);
	Text(TEXT("Battle paused"),X+40*U,Y+72*U,Bone,54);
	Text(TEXT("C O N T R O L S"),X+416*U,Y+98*U,Gold,21);
	DrawRect(Fade(Gold,.35f),X+42*U,Y+151*U,970*U,U);
	const float HeroX=X+1260*U;
	Text(ANSI_TO_TCHAR(Q.Name),HeroX,Y+553*U,Bone,42,.5f);
	Text(ANSI_TO_TCHAR(Q.Role),HeroX,Y+614*U,Gold,24,.5f);
	Rule(HeroX-160*U,Y+670*U,320*U);
	const TCHAR* Labels[]={TEXT("Resume"),TEXT("Change fighter"),TEXT("Settings"),
		B.FirstPerson()? TEXT("First person") : TEXT("Third person"),
		B.Sound.DialogueEnabled()? TEXT("Voices and text") : TEXT("Text only"),TEXT("Leave the field"),TEXT("Quit to desktop")};
	for (int I=0; I<7; ++I)
	{
		const bool Chosen=I==PauseFocus;
		const float RowY=Y+(187+68*I)*U;
		if (!Button(Labels[I],X+42*U,RowY,318*U,56*U,Chosen ? Gold : Wash,Chosen ? Ink : Bone,23)) continue;
		PauseAction(B,I);
		return;
	}
	const bool Air=Q.Kind==EHeroKind::Rider, Archer=Q.Kind==EHeroKind::Bow;
	const float X1=X+416*U, X2=X+1014*U;
	auto Row=[&](int Index,const TCHAR* Action,const TCHAR* Keys)
	{
		const float R=Y+(189+(Air ? 56 : 49)*Index)*U;
		Text(Action,X1,R,Bone,22);
		Text(Keys,X2,R,Gold,21,1);
		DrawRect(Fade(Gold,.17f),X1,R+35*U,X2-X1,U);
	};
	Row(0,Air ? TEXT("Steer and throttle") : TEXT("Move"),TEXT("Left stick   /   WASD"));
	Row(1,TEXT("Look"),TEXT("Right stick   /   Mouse"));
	if (Air && B.Sim->Story && B.Sim->Story->Stage<5) Row(2,TEXT("Dragonfire"),TEXT("Unlocks in phase V"));
	else Row(2,Air ? TEXT("Dragonfire") : Archer ? TEXT("Hold to draw, release to shoot") : TEXT("Strike"),TEXT("R2   /   Left mouse"));
	Row(3,Air ? TEXT("Orbit") : Archer ? TEXT("Aim") : TEXT("Guard or parry"),TEXT("L2   /   Right mouse"));
	Row(4,Air ? TEXT("Surge, run on the ground") : TEXT("Run"),TEXT("L3   /   Shift"));
	Row(5,Air ? TEXT("Bite     Claws     Land or take off") : TEXT("Dodge"),Air ? TEXT("R1     L1     Circle   /   E     Q     F") : TEXT("Circle   /   Space"));
	if (Air)
	{
		if (B.IsMelee() && !B.Sim->Story) Row(6,TEXT("Change fighter"),TEXT("D-pad right   /   1–8"));
		else Row(6,TEXT("Pause or resume"),TEXT("Options   /   Esc"));
	}
	else
	{
		Row(6,TEXT("Charge, follow, hold"),TEXT("D-pad up, left, down   /   Q, F, E"));
		if (B.Sim->Story) Row(7,TEXT("Act     Let go"),TEXT("Cross     Square   /   R     X"));
		else Row(7,TEXT("Inspect in first person"),TEXT("L1   /   C"));
	}
	if (Archer) Row(8,TEXT("Light a fire arrow"),B.Sim->Story ? TEXT("L2 + R1   /   G") : TEXT("R1   /   G"));
	Row(Air ? 7 : Archer ? 9 : 8,TEXT("Change view"),TEXT("R3   /   V"));
	Text(bUsingPad ? TEXT("D-pad to select     Cross to confirm     Circle to resume") :
		TEXT("Arrows to select     Enter to confirm     Esc to resume"),X+530*U,Y+670*U,Dim,21,.5f);
}

void AStrandHUD::Results(AStrandBattle& B,int Winner)
{
	const float W=Canvas->ClipX,H=Canvas->ClipY,Mid=W*.5f;
	const auto& S=*B.Sim;
	const auto& Q=B.Hero();
	DrawRect(Fade(Ink,.86f),0,0,W,H);
	const float Y=(H-1080*U)*.5f;
	const bool Won=Winner==Q.Side;
	Text(S.Story ? TEXT("I X    /    T H E   R E T R E A T") : Won ? TEXT("V I C T O R Y") : TEXT("D E F E A T"),Mid,Y+46*U,Won ? Gold : Crimson,26,.5f);
	Text(S.Story ? TEXT("Out of the fire") : Won ? TEXT("Tumbleton is yours") : TEXT("Tumbleton is lost"),Mid,Y+90*U,Bone,74,.5f);
	Rule(Mid-458*U,Y+181*U,916*U);
	const TCHAR* Labels[]={TEXT("Blacks lost"),TEXT("Greens lost"),TEXT("Enemies felled"),TEXT("Times fallen")};
	const int Values[]={S.Initial[0]-S.Alive[0],S.Initial[1]-S.Alive[1],S.PlayerKills,B.Falls()};
	for (int I=0;I<4;++I)
	{
		const float CX=Mid+(I-1.5f)*270*U;
		if (I) DrawRect(Fade(Gold,.35f),CX-135*U,Y+211*U,U,61*U);
		Text(FString::FormatAsNumber(Values[I]),CX,Y+198*U,Bone,42,.5f);
		Text(Labels[I],CX,Y+252*U,I<2 ? Colours(I)*1.4f : Gold,22,.5f);
	}
	if (FStrandSettings::Get().ShowSubtitles()) Subtitle(B,Y+300*U);
	const float Width=1120*U, X=Mid-Width*.5f;
	if (!FStrandSettings::Get().ShowSubtitles() || !B.Caption.Speech)
		Text(ANSI_TO_TCHAR(Q.Name),Mid,Y+313*U,Bone,36,.5f);
	if(S.Story)
    {
        const auto& A=*S.Story;
        Text(FString::Printf(TEXT("%d evacuated     /     %d lost     /     %d unaccounted for"),A.Saved,A.Lost,int(A.People.size())-A.Saved-A.Lost),X,Y+406*U,Gold,36);
        Text(FString::Printf(TEXT("%d companies recovered      %d routes open      %d of 6 districts saved"),A.Recovered,A.Exits,A.SavedBlocks()),X,Y+484*U,Bone,29);
        Rule(X,Y+570*U,Width);
        Text(A.Gap?TEXT("The wicket opened before the breach."):TEXT("The wicket stayed barred."),X,Y+619*U,Gold,27);
        Text(A.RamWork>=1?TEXT("The ram opened the side gate and the west road."):TEXT("The ram failed at the side gate."),X,Y+668*U,Bone,25);
        Text(A.Dispersed?TEXT("The warning scattered the reserve."):TEXT("The reserve took the full weight of the first pass."),X,Y+713*U,Bone,25);
        Text(A.Family?TEXT("The rider found the family."):TEXT("The rider is still searching."),X,Y+758*U,Bone,25);
    }
    else {
    Text(UTF8_TO_TCHAR(Strand::Scenes[8+Winner].Title),X,Y+402*U,Gold,31);
	Wrapped(UTF8_TO_TCHAR(Strand::Scenes[8+Winner].Text),X,Y+459*U,Width,Bone,26);
	Rule(X,Y+607*U,Width);
	Text(UTF8_TO_TCHAR(Strand::Scenes[10].Title),X,Y+646*U,Gold,31);
	Wrapped(UTF8_TO_TCHAR(Strand::Scenes[10].Text),X,Y+700*U,Width,Bone,25); }
	if (Button(bUsingPad ? TEXT("Fight again   /   Cross") : TEXT("Fight again   [Enter]"),Mid-330*U,Y+885*U,320*U,68*U,Gold,Ink,25))
		B.Begin(B.HeroIndex);
	else if (Button(bUsingPad ? TEXT("Fighters   /   Circle") : TEXT("Fighters   [Esc]"),Mid+10*U,Y+885*U,320*U,68*U,Wash,Bone,25))
		B.ToMenu();
}
