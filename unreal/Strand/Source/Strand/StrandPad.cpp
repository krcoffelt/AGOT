#include "StrandPad.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericApplicationMessageHandler.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "Misc/App.h"

bool FStrandPad::bOpen = false;

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <windows.h>
extern "C" {
#include <hidsdi.h>
}
#include "Windows/HideWindowsPlatformTypes.h"

void FStrandPad::Find()
{
	UINT Count = 0; if (::GetRawInputDeviceList(nullptr, &Count, sizeof(RAWINPUTDEVICELIST)) != 0 || !Count) return;
	TArray<RAWINPUTDEVICELIST> List; List.SetNumZeroed(Count); const UINT Got = ::GetRawInputDeviceList(List.GetData(), &Count, sizeof(RAWINPUTDEVICELIST)); if (Got == UINT(-1)) return;
	for (UINT I = 0; I < Got; ++I)
	{
		RID_DEVICE_INFO Info = {}; Info.cbSize = sizeof(Info); UINT Bytes = sizeof(Info); if (List[I].dwType != RIM_TYPEHID || ::GetRawInputDeviceInfoW(List[I].hDevice, RIDI_DEVICEINFO, &Info, &Bytes) == UINT(-1)) continue;
		if (Info.hid.dwVendorId != 0x054C || (Info.hid.dwProductId != 0x0CE6 && Info.hid.dwProductId != 0x0DF2) || Info.hid.usUsagePage != 1 || Info.hid.usUsage != 5) continue;
		WCHAR Path[512] = {}; UINT Letters = 511; if (::GetRawInputDeviceInfoW(List[I].hDevice, RIDI_DEVICENAME, Path, &Letters) == UINT(-1)) continue;
		HANDLE File = ::CreateFileW(Path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, nullptr); if (File == INVALID_HANDLE_VALUE) continue;
		PHIDP_PREPARSED_DATA Parsed = nullptr; HIDP_CAPS Caps = {}; if (::HidD_GetPreparsedData(File, &Parsed)) { ::HidP_GetCaps(Parsed, &Caps); ::HidD_FreePreparsedData(Parsed); }
		Size = Caps.InputReportByteLength; if (Size < 10 || Size > int32(sizeof(Report))) { ::CloseHandle(File); continue; }
		::HidD_SetNumInputBuffers(File, 2);      // only the newest state matters
		OVERLAPPED* Over = new OVERLAPPED(); Over->hEvent = ::CreateEventW(nullptr, 1, 0, nullptr); Device = File; Pending = Over; bReading = false; bOpen = true; UE_LOG(LogTemp, Display, TEXT("Strand: reading a DualSense, %d bytes a report"), Size); return;
	}
}
void FStrandPad::Close()
{
	if (!Device) return; OVERLAPPED* Over = static_cast<OVERLAPPED*>(Pending); DWORD Got = 0; if (bReading) { ::CancelIoEx(Device, Over); ::GetOverlappedResult(Device, Over, &Got, 1); }
	::CloseHandle(Over->hEvent); delete Over; ::CloseHandle(Device); Device = Pending = nullptr; bReading = bOpen = false; Now = 0; FMemory::Memzero(Axis);
}
void FStrandPad::Tick(float Dt)
{
	if (!Device) { Wait -= Dt; if (Wait > 0.f) return; Wait = 2.f; Find(); if (!Device) return; }
	OVERLAPPED* Over = static_cast<OVERLAPPED*>(Pending);
	for (int32 Turn = 0; Turn < 8; ++Turn)
	{
		if (!bReading) { ::ResetEvent(Over->hEvent); if (!::ReadFile(Device, Report, Size, nullptr, Over) && ::GetLastError() != ERROR_IO_PENDING) { Close(); break; } bReading = true; }
		DWORD Got = 0; if (!::GetOverlappedResult(Device, Over, &Got, 0)) { if (::GetLastError() == ERROR_IO_INCOMPLETE) break; bReading = false; Close(); break; }
		bReading = false; if (Report[0] == 0x31) Take(Report, 2, false); else if (Report[0] == 0x01) Take(Report, 1, Size > 64);      // over Bluetooth it sends a shorter layout until something asks for the long one
	}
	Send();
}
#else
void FStrandPad::Find() {}
void FStrandPad::Close() {}
void FStrandPad::Tick(float Dt) {}
#endif

namespace
{
// the order of the bits in Now
const FGamepadKeyNames::Type* const Names[] = {&FGamepadKeyNames::FaceButtonLeft, &FGamepadKeyNames::FaceButtonBottom, &FGamepadKeyNames::FaceButtonRight, &FGamepadKeyNames::FaceButtonTop, &FGamepadKeyNames::LeftShoulder, &FGamepadKeyNames::RightShoulder,
	&FGamepadKeyNames::LeftTriggerThreshold, &FGamepadKeyNames::RightTriggerThreshold, &FGamepadKeyNames::SpecialLeft, &FGamepadKeyNames::SpecialRight, &FGamepadKeyNames::LeftThumb, &FGamepadKeyNames::RightThumb,
	&FGamepadKeyNames::DPadUp, &FGamepadKeyNames::DPadRight, &FGamepadKeyNames::DPadDown, &FGamepadKeyNames::DPadLeft, &FGamepadKeyNames::LeftStickUp, &FGamepadKeyNames::LeftStickRight, &FGamepadKeyNames::LeftStickDown, &FGamepadKeyNames::LeftStickLeft};
const FGamepadKeyNames::Type* const Axes[] = {&FGamepadKeyNames::LeftAnalogX, &FGamepadKeyNames::LeftAnalogY, &FGamepadKeyNames::RightAnalogX, &FGamepadKeyNames::RightAnalogY, &FGamepadKeyNames::LeftTriggerAnalog, &FGamepadKeyNames::RightTriggerAnalog};
}
void FStrandPad::Take(const uint8* Data, int32 Offset, bool bShort)
{
	const uint8* D = Data + Offset; const uint8 Face = D[bShort ? 4 : 7], Rest = D[bShort ? 5 : 8], Left = D[bShort ? 7 : 4], Right = D[bShort ? 8 : 5]; auto Centre = [](uint8 V) { return FMath::Clamp((float(V) - 127.5f) / 127.5f, -1.f, 1.f); };
	Axis[0] = Centre(D[0]); Axis[1] = -Centre(D[1]); Axis[2] = Centre(D[2]); Axis[3] = -Centre(D[3]); Axis[4] = Left / 255.f; Axis[5] = Right / 255.f;
	Now = uint32(Face >> 4) | uint32(Rest & 0x03) << 4 | uint32(Left > 40) << 6 | uint32(Right > 40) << 7 | uint32(Rest & 0x30) << 4 | uint32(Rest & 0xC0) << 4;
	const uint8 Hat = Face & 0x0F; if (Hat < 8) { if (Hat == 7 || Hat <= 1) Now |= 1u << 12; if (Hat >= 1 && Hat <= 3) Now |= 1u << 13; if (Hat >= 3 && Hat <= 5) Now |= 1u << 14; if (Hat >= 5) Now |= 1u << 15; }
	Now |= uint32(Axis[1] > 0.5f) << 16 | uint32(Axis[0] > 0.5f) << 17 | uint32(Axis[1] < -0.5f) << 18 | uint32(Axis[0] < -0.5f) << 19;
}
void FStrandPad::Send()
{
	if (!FSlateApplication::IsInitialized()) return; FSlateApplication& App = FSlateApplication::Get(); const IPlatformInputDeviceMapper& Map = IPlatformInputDeviceMapper::Get(); const FPlatformUserId User = Map.GetPrimaryPlatformUser(); const FInputDeviceId Id = Map.GetDefaultInputDevice();
	const bool bMine = FApp::HasFocus(); const uint32 State = bMine ? Now : 0, Changed = State ^ Was; Was = State;      // nothing reaches the game from behind another window
	for (int32 I = 0; I < 6; ++I) App.OnControllerAnalog(*Axes[I], User, Id, bMine ? Axis[I] : 0.f);
	for (int32 I = 0; I < int32(UE_ARRAY_COUNT(Names)); ++I) if (Changed >> I & 1u) { if (State >> I & 1u) App.OnControllerButtonPressed(*Names[I], User, Id, false); else App.OnControllerButtonReleased(*Names[I], User, Id, false); }
}
