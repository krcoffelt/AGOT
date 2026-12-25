#include "Modules/ModuleManager.h"

#if PLATFORM_WINDOWS
#include "Performance/MaxTickRateHandlerModule.h"
#include "HAL/PlatformTime.h"
#include "HAL/PlatformProcess.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Windows/WindowsHWrapper.h"

// A hidden window on Windows 11 can lose 1 ms sleep granularity. Sleep to
// a per-process deadline with a high-resolution timer, then yield the
// last fraction of a millisecond. Keep Unreal's own clock and delta times.
class FStrandGameModule final : public FDefaultGameModuleImpl, public IMaxTickRateHandlerModule
{
	HANDLE Timer=nullptr;
	double Deadline=0, Cadence=0;
	float Rate=0;
	bool Enabled=true;
	uint32 Flags=0;

public:
	void StartupModule() override
	{
		FDefaultGameModuleImpl::StartupModule();
		if (!FApp::IsGame() || IsRunningDedicatedServer() || IsRunningCommandlet()
			|| FParse::Param(FCommandLine::Get(),TEXT("StrandDefaultPacing"))) return;
		::DisableProcessWindowsGhosting();      // keep the loading screen up while the field is built, not a white "Not Responding" copy
		Initialize();
		if (Timer)
		{
			IModularFeatures::Get().RegisterModularFeature(GetModularFeatureName(),this);
			UE_LOG(LogTemp,Display,TEXT("Strand: high resolution frame timer ready"));
		}
	}
	void ShutdownModule() override
	{
		if (Timer)
		{
			IModularFeatures::Get().UnregisterModularFeature(GetModularFeatureName(),this);
			::CloseHandle(Timer);
			Timer=nullptr;
		}
		FDefaultGameModuleImpl::ShutdownModule();
	}

	void Initialize() override
	{
		if (!Timer) Timer=::CreateWaitableTimerExW(nullptr,nullptr,CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
			TIMER_MODIFY_STATE|SYNCHRONIZE);
	}
	void SetEnabled(bool Value) override { Enabled=Value; Rate=0; }
	bool GetEnabled() override { return Enabled; }
	bool GetAvailable() override { return Timer!=nullptr; }
	void SetFlags(uint32 Value) override { Flags=Value; }
	uint32 GetFlags() override { return Flags; }

	bool HandleMaxTickRate(float Target) override
	{
		if (!Enabled || !Timer || Target<30.f || Target>240.f || FApp::UseFixedTimeStep())
		{
			Rate=0;
			return false;
		}
		const double Now=FPlatformTime::Seconds(), Interval=1.0/Target;
		if (Target!=Rate)
		{
			Rate=Target;
			Cadence=Deadline=Now+Interval;
			return false;
		}
		constexpr double Margin=.00055;
		const double Remain=Deadline-Now;
		if (Remain>Margin)
		{
			LARGE_INTEGER Timeout;
			Timeout.QuadPart=-FMath::Max<int64>(1,int64((Remain-Margin)*1.e7));
			if (!::SetWaitableTimer(Timer,&Timeout,0,nullptr,nullptr,false) ||
				::WaitForSingleObject(Timer,50)!=WAIT_OBJECT_0)
			{
				Enabled=false;
				return false;
			}
		}
		while (FPlatformTime::Seconds()<Deadline) FPlatformProcess::SleepNoStats(0);
		// Preserve cadence across small overruns. Spread recovery over
		// several frames, shortening any one interval by at most 2.5%.
		// Never chase missed deadlines after a load or a large stall.
		const double Finish=FPlatformTime::Seconds();
		if (Finish-Cadence>Interval*.4) Cadence=Finish;
		Cadence+=Interval;
		Deadline=FMath::Max(Cadence,Finish+Interval*.975);
		return true;
	}
};
IMPLEMENT_PRIMARY_GAME_MODULE(FStrandGameModule, Strand, "Strand");
#else
IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, Strand, "Strand");
#endif
