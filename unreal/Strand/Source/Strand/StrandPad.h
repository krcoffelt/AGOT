#pragma once
#include "CoreMinimal.h"

// Reads a PlayStation DualSense directly, by cable or Bluetooth, and passes it to the game as an ordinary gamepad. Unreal on Windows only
// reads controllers that speak Xbox's interface, which a DualSense does not.
class FStrandPad
{
public:
	~FStrandPad() { Close(); }
	void Tick(float Dt);
	static bool IsPlayStation() { return bOpen; }      // for the button names on the screen
private:
	void Find(); void Close(); void Take(const uint8* Data, int32 Offset, bool bShort); void Send();
	void* Device = nullptr; void* Pending = nullptr; bool bReading = false; int32 Size = 0; float Wait = 0; uint8 Report[256] = {};
	uint32 Now = 0, Was = 0; float Axis[6] = {};      // left x, left y, right x, right y, left trigger, right trigger
	static bool bOpen;
};
