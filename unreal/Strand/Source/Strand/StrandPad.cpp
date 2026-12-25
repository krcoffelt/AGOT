#include "StrandGameMode.h"
#include "StrandBattle.h"
#include "StrandSettings.h"
#include "Engine/World.h"
#include "Core/StrandPadReport.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/GameViewportClient.h"
#include "UnrealClient.h"

#if PLATFORM_WINDOWS
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SWidget.h"
#include "Windows/WindowsApplication.h"
#include "Null/NullPlatformApplicationMisc.h"
#include "Windows/WindowsHWrapper.h"

// Foreground gamepads only. Never claim keyboard/mouse devices, request
// exclusive access, change pairing, or write to the controller.
class FStrandPad final : public IWindowsMessageHandler
{
	TSharedPtr<FWindowsApplication> App;
	HANDLE Device=nullptr;
	HANDLE Ignored=nullptr;
	bool Registered=false, Connected=false;
	Strand::Pad::Sample Current{};
	uint32 Previous=0, Latched=0;
	const bool SiegePad=FParse::Param(FCommandLine::Get(),TEXT("SiegePadTest"));
    const bool SiegeKeys=FParse::Param(FCommandLine::Get(),TEXT("SiegeKeysTest"));
    const bool Test=SiegePad || SiegeKeys || FParse::Param(FCommandLine::Get(),TEXT("StrandPadTest"));
	int32 Frame=0;
	double LastPacket=0, NextCheck=0, NextNote=0;

	static bool InFront()
	{
		DWORD Process=0;
		::GetWindowThreadProcessId(::GetForegroundWindow(),&Process);
		return Process==::GetCurrentProcessId();
	}
	// Whatever takes the focus from the game (a tool window, a changed display mode, a window that opened behind another) used to
	// silence the controller until the mouse was used, because only the mouse gives the focus back. A press on the controller now
	// does it too, and the log names what had taken it.
	bool Reclaim(FViewport& View)
	{
		const bool Asked=Latched || Current.Buttons || FMath::Max(FMath::Abs(Current.Axis[0]),FMath::Abs(Current.Axis[1]))>.6f;
		if (!Asked || !InFront()) return false;
		auto& Slate=FSlateApplication::Get();
		const double Clock=FPlatformTime::Seconds();
		if (Clock>=NextNote)
		{
			NextNote=Clock+2.;
			const TSharedPtr<SWidget> Holder=Slate.GetUserFocusedWidget(0);
			UE_LOG(LogTemp,Warning,TEXT("StrandPad: the game had lost the focus to %s (application active %d). Taking it back."),
				Holder ? *Holder->ToString() : TEXT("nothing"),int(Slate.IsActive()));
		}
		Slate.SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);
		return View.HasFocus();
	}
	// Another library may take the registration away. Without it Windows sends no more reports, and nothing says so.
	void KeepListening()
	{
		const double Clock=FPlatformTime::Seconds();
		if (!App || Clock<NextCheck) return;
		NextCheck=Clock+2.;
		if (Clock-LastPacket<2. || !InFront()) return;
		UINT N=0;
		if (::GetRegisteredRawInputDevices(nullptr,&N,sizeof(RAWINPUTDEVICE))==UINT(-1)) return;
		TArray<RAWINPUTDEVICE> Now;
		Now.SetNumUninitialized(N);
		if (N && ::GetRegisteredRawInputDevices(Now.GetData(),&N,sizeof(RAWINPUTDEVICE))==UINT(-1)) return;
		for (const auto& R:Now) if (R.usUsagePage==1 && R.usUsage==5) return;
		const RAWINPUTDEVICE Gamepad{1,5,RIDEV_DEVNOTIFY,nullptr};
		Registered=::RegisterRawInputDevices(&Gamepad,1,sizeof(Gamepad))!=0;
		UE_LOG(LogTemp,Warning,TEXT("StrandPad: the registration was gone. Registered again: %d"),int(Registered));
	}

	void Receive(const uint8* Bytes,uint32 Size)
	{
		Strand::Pad::Sample Next;
		if (!Strand::Pad::Decode(Bytes,Size,Next)) return;
		Latched|=Next.Buttons&~Current.Buttons;
		Current=Next;
		Connected=true;
		LastPacket=FPlatformTime::Seconds();
	}

public:
	FStrandPad()
	{
		// Offscreen games may use the null application even on Windows.
		if (Test || !FSlateApplication::IsInitialized() || FNullPlatformApplicationMisc::IsUsingNullApplication()
			|| FParse::Param(FCommandLine::Get(),TEXT("RenderOffscreen"))
			|| FParse::Param(FCommandLine::Get(),TEXT("NoDualSense"))) return;
		App=StaticCastSharedPtr<FWindowsApplication>(FSlateApplication::Get().GetPlatformApplication());
		if (!App) return;
		// Respect an existing registration (e.g. another input plug-in).
		UINT N=0;
		if (::GetRegisteredRawInputDevices(nullptr,&N,sizeof(RAWINPUTDEVICE))==UINT(-1)) return;
		TArray<RAWINPUTDEVICE> Existing;
		Existing.SetNumUninitialized(N);
		if (N && ::GetRegisteredRawInputDevices(Existing.GetData(),&N,sizeof(RAWINPUTDEVICE))==UINT(-1)) return;
		bool Shared=false;
		for (const auto& R:Existing) if (R.usUsagePage==1 && R.usUsage==5) Shared=true;
		if (!Shared)
		{
			const RAWINPUTDEVICE Gamepad{1,5,RIDEV_DEVNOTIFY,nullptr};
			Registered=::RegisterRawInputDevices(&Gamepad,1,sizeof(Gamepad))!=0;
			if (!Registered) { UE_LOG(LogTemp,Warning,TEXT("StrandPad: registration failed (%u)"),::GetLastError()); return; }
		}
		App->AddMessageHandler(*this);
		UE_LOG(LogTemp,Display,TEXT("StrandPad: listening for DualSense USB and Bluetooth gamepads"));
	}
	~FStrandPad()
	{
		if (App) App->RemoveMessageHandler(*this);
		if (Registered)
		{
			const RAWINPUTDEVICE Remove{1,5,RIDEV_REMOVE,nullptr};
			::RegisterRawInputDevices(&Remove,1,sizeof(Remove));
		}
	}

	bool ProcessMessage(HWND, uint32 Msg, WPARAM W, LPARAM L, int32&) override
	{
		if (Msg==WM_INPUT_DEVICE_CHANGE)
		{
			if (W==GIDC_REMOVAL && reinterpret_cast<HANDLE>(L)==Device) { Device=nullptr; Current={}; Latched=0; }
			Ignored=nullptr;
		}
		if (Msg!=WM_INPUT || GET_RAWINPUT_CODE_WPARAM(W)!=RIM_INPUT) return false;
		RAWINPUTHEADER Header{};
		UINT Bytes=sizeof(Header);
		const auto Handle=reinterpret_cast<HRAWINPUT>(L);
		if (::GetRawInputData(Handle,RID_HEADER,&Header,&Bytes,sizeof(Header))!=sizeof(Header) ||
			Header.dwType!=RIM_TYPEHID || !Header.hDevice || Header.hDevice==Ignored) return false;
		if (Header.hDevice!=Device)
		{
			RID_DEVICE_INFO Info{};
			Bytes=Info.cbSize=sizeof(Info);
			if (::GetRawInputDeviceInfoW(Header.hDevice,RIDI_DEVICEINFO,&Info,&Bytes)==UINT(-1) ||
				Info.dwType!=RIM_TYPEHID || Info.hid.usUsagePage!=1 || Info.hid.usUsage!=5 ||
				Info.hid.dwVendorId!=0x054c || (Info.hid.dwProductId!=0x0ce6 && Info.hid.dwProductId!=0x0df2))
			{ Ignored=Header.hDevice; return false; }
			// A controller that comes back over Bluetooth, or by cable, has a new handle. Let it replace one that has gone quiet.
			if (Device && FPlatformTime::Seconds()-LastPacket<.5) return false;
			Device=Header.hDevice;
			UE_LOG(LogTemp,Display,TEXT("StrandPad: DualSense connected"));
		}
		alignas(RAWINPUT) uint8 Buffer[4096];
		Bytes=sizeof(Buffer);
		const UINT Read=::GetRawInputData(Handle,RID_INPUT,Buffer,&Bytes,sizeof(Header));
		constexpr size_t Start=offsetof(RAWINPUT,data)+offsetof(RAWHID,bRawData);
		if (Read>sizeof(Buffer) || Read<Start) return false;
		const auto& Hid=reinterpret_cast<const RAWINPUT*>(Buffer)->data.hid;
		if (Hid.dwSizeHid && Hid.dwCount<=(Read-Start)/Hid.dwSizeHid)
			for (UINT I=0;I<Hid.dwCount;++I) Receive(Buffer+Start+I*Hid.dwSizeHid,Hid.dwSizeHid);
		return false; // leave dispatch and cleanup to Unreal
	}

	void Check(AStrandController& PC)
	{
		if (!Test) return;
		auto* Game=PC.GetWorld()->GetAuthGameMode<AStrandGameMode>();
		if (!Game || !Game->Battle) return;
		const auto& B=*Game->Battle;
        if((SiegePad || SiegeKeys) && B.Sim && B.Sim->Story)
        {
            const auto& S=*B.Sim->Story;
            if(Frame==26 || Frame==51 || Frame==67 || Frame==83 || Frame==106 || Frame==130 || Frame==155)
            {
                UE_LOG(LogTemp,Display,TEXT("SIEGE_INPUT frame=%d hero=%d duty=%d mounted=%d engine=%d bolts=%d view=%d guard=%.2f swing=%.2f z=%.2f"),
                    Frame,B.HeroIndex,int(S.Duty),int(S.Mounted),int(S.Engine),S.Bolts,int(B.FirstPerson()),
                    B.Fighter?B.Fighter->Guard:0.f,B.Fighter?B.Fighter->Attack:0.f,B.Fighter?B.Fighter->Pos.Z:B.Dragons[0]->Pos.Z);
                if(Frame==67 || Frame==130) FScreenshotRequest::RequestScreenshot(FString::Printf(TEXT("Role%d_%d.png"),B.HeroIndex,Frame),true,false);
            }
            return;
        }
		if (Frame==166 || Frame==178 || Frame==196 || Frame==219 || Frame==235)
			UE_LOG(LogTemp,Display,TEXT("StrandPadTest frame %d settings %d hero %d waiting %d guard %.2f attack %.2f"),
				Frame,int(FStrandSettings::Get().IsOpen()),B.HeroIndex,int(B.AwaitingControl()),
				B.Fighter ? B.Fighter->Guard : 0.f,B.Fighter ? B.Fighter->Attack : 0.f);
		if (Frame==40 || Frame==60 || Frame==85 || Frame==110 || Frame==150)
			UE_LOG(LogTemp,Display,TEXT("StrandPadTest frame %d waiting %d stick %.2f fire %d breathing %d firstperson %d paused %d"),
				Frame,int(B.AwaitingControl()),PC.GetInputAnalogKeyState(EKeys::Gamepad_LeftY),
				int(PC.IsInputKeyDown(EKeys::Gamepad_RightTrigger)),int(B.Dragons[B.Hero().Side]->bBreathing),
				int(B.FirstPerson()),int(B.Phase==EStrandPhase::Paused));
	}

	void Pump(AStrandController& PC, float Dt)
	{
		using namespace Strand::Pad;
		if (Test)
		{
			// Route fixtures through the same key-state accumulator as a pad.
			uint8 Packet[64]={1,128,128,128,128,0,0,0,8};
			++Frame;
			if(SiegePad)
            {
                if(Frame==20 || Frame==32 || Frame==43) Packet[8]|=128;
                if(Frame==60) Packet[9]|=128;
                if(Frame>=70 && Frame<=75) Packet[8]|=32;
                if(Frame>=84 && Frame<=92) Packet[6]=255;
                if(Frame==97) Packet[8]|=16;
                if(Frame>=110 && Frame<132) Packet[5]=255;
                if(Frame>=142) { Packet[6]=255; Packet[2]=0; }
            }
            else if(SiegeKeys)
            {
                auto Press=[&](FKey Key,int Start,int End){
                    if(Frame!=Start && Frame!=End) return;
                    PC.InputKey(FInputKeyEventArgs::CreateSimulated(Key,Frame==Start?IE_Pressed:IE_Released,
                        Frame==Start?1.f:0.f,1,INPUTDEVICEID_NONE,false,PC.GetWorld()->GetGameViewport()->Viewport));
                };
                Press(EKeys::Tab,20,22); Press(EKeys::V,60,62); Press(EKeys::R,70,75);
                Press(EKeys::LeftMouseButton,84,92); Press(EKeys::X,97,99);
                Press(EKeys::RightMouseButton,110,132); Press(EKeys::LeftMouseButton,142,157); Press(EKeys::W,142,157);
            }
            else {
            if (Frame==30) Packet[8]|=32;
			if (Frame>=45 && Frame<70) { Packet[2]=0; Packet[3]=202; Packet[6]=255; }
			if (Frame==75) Packet[9]=128;
			if (Frame==95 || Frame==130) Packet[9]=32;
			// Enter the role picker, inspect the Controls tab and cancel.
			// Select the first swordswoman, join, guard and then strike.
			if (Frame==155) Packet[8]=2;
			if (Frame==160) Packet[8]|=128;
			if (Frame==164) Packet[9]=2;
			if (Frame==167) Packet[8]=2;
			if (Frame==172) Packet[8]|=64;
			if (Frame==180) Packet[8]=6;
			if (Frame==184) Packet[8]=0;
			if (Frame==190 || Frame==200) Packet[8]|=32;
			if (Frame>=206 && Frame<=219) Packet[5]=255;
			if (Frame>=225) Packet[6]=255; }
			Receive(Packet,sizeof(Packet));
		}
		if (!Test) KeepListening();
		if (!Connected && !Previous) return;
		auto* Client=PC.GetWorld()->GetGameViewport();
		FViewport* View=Client ? Client->Viewport : nullptr;
		if (!Test && (!View || (!View->HasFocus() && !Reclaim(*View)))) { Current={}; Latched=0; }
		const FKey Keys[]={EKeys::Gamepad_FaceButton_Bottom,EKeys::Gamepad_FaceButton_Right,
			EKeys::Gamepad_FaceButton_Left,EKeys::Gamepad_FaceButton_Top,EKeys::Gamepad_LeftShoulder,
			EKeys::Gamepad_RightShoulder,EKeys::Gamepad_LeftTrigger,EKeys::Gamepad_RightTrigger,
			EKeys::Gamepad_Special_Left,EKeys::Gamepad_Special_Right,EKeys::Gamepad_LeftThumbstick,
			EKeys::Gamepad_RightThumbstick,EKeys::Gamepad_DPad_Up,EKeys::Gamepad_DPad_Right,
			EKeys::Gamepad_DPad_Down,EKeys::Gamepad_DPad_Left};
		static_assert(UE_ARRAY_COUNT(Keys)==Strand::Pad::Count);
		uint32 Now=Current.Buttons|Latched;
		// Match the digital thumbstick keys emitted by XInput for menu navigation.
		const float Values[]={Current.Axis[1],Current.Axis[0],-Current.Axis[1],-Current.Axis[0]};
		const FKey Directions[]={EKeys::Gamepad_LeftStick_Up,EKeys::Gamepad_LeftStick_Right,
			EKeys::Gamepad_LeftStick_Down,EKeys::Gamepad_LeftStick_Left};
		for (int I=0; I<4; ++I)
		{
			const uint32 Bit=1u<<(Strand::Pad::Count+I);
			if (Values[I]>((Previous&Bit) ? .42f : .68f)) Now|=Bit;
			if ((Now^Previous)&Bit)
				PC.InputKey(FInputKeyEventArgs::CreateSimulated(Directions[I],(Now&Bit) ? IE_Pressed : IE_Released,
					(Now&Bit) ? 1.f : 0.f,1,INPUTDEVICEID_NONE,false,View));
		}
		for (int I=0; I<Strand::Pad::Count; ++I)
		{
			const uint32 Bit=1u<<I;
			if ((Now^Previous)&Bit)
				PC.InputKey(FInputKeyEventArgs::CreateSimulated(Keys[I],(Now&Bit) ? IE_Pressed : IE_Released,
					(Now&Bit) ? 1.f : 0.f,1,INPUTDEVICEID_NONE,false,View));
		}
		Previous=Now;
		Latched=0;
		const FKey Axes[]={EKeys::Gamepad_LeftX,EKeys::Gamepad_LeftY,EKeys::Gamepad_RightX,
			EKeys::Gamepad_RightY,EKeys::Gamepad_LeftTriggerAxis,EKeys::Gamepad_RightTriggerAxis};
		for (int I=0; I<6; ++I)
		{
			auto Args=FInputKeyEventArgs::CreateSimulated(Axes[I],IE_Axis,Current.Axis[I],1,INPUTDEVICEID_NONE,false,View);
			Args.DeltaTime=Dt;
			PC.InputKey(Args);
		}
		if (!Device && !Test) Connected=false;
	}
};
#endif

void AStrandController::ProcessPlayerInput(float Dt,bool Paused)
{
#if PLATFORM_WINDOWS
	if (IsLocalController() && IsRunningGame())
	{
		if (!Pad) Pad=MakeShared<FStrandPad>();
		Pad->Pump(*this,Dt);
	}
#endif
	Super::ProcessPlayerInput(Dt,Paused);
#if PLATFORM_WINDOWS
	if (Pad) Pad->Check(*this);
#endif
}

void AStrandController::EndPlay(const EEndPlayReason::Type Reason)
{
	Pad.Reset();
	Super::EndPlay(Reason);
}
