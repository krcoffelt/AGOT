#pragma once
#include "CoreMinimal.h"
#include <array>

class AStrandHUD;
class UWorld;

// One local player. Preview edits live in Draft until Apply, and display
// changes get a timed confirmation before any preference is written.
class FStrandSettings
{
public:
	static FStrandSettings& Get();
	void Load(UWorld* World);
	void Open();
	bool IsOpen() const { return bOpen; }
	void Draw(AStrandHUD& HUD);
	float MouseScale() const { return Current[Mouse]*.01f; }
	float StickScale() const { return Current[Stick]*.01f; }
	float InvertSign() const { return Current[Invert] ? -1.f : 1.f; }
	float BlurScale() const { return Current[Blur]*.01f; }
	float SwayScale() const { return Current[Sway]*.01f; }      // of a bow held drawn for long
	bool ShowMap() const { return Current[Map]!=0; }
	bool ShowSubtitles() const { return Current[Subtitles]!=0; }

private:
	enum ERow { Display, Resolution, Rate, Upscale, Shadows, Lighting, Effects, Sync,
		Mouse, Stick, Invert, Blur, Sway, Map, Subtitles, Count };
	using FValues=std::array<int32,Count>;
	FStrandSettings();
	void Save();
	void ApplyGraphics() const;
	void Change(int Direction);
	FString Value(int Index) const;
	void Preview(bool bRestore);
	FValues Current, Draft, Defaults;
	int Focus=0, Page=0;
	bool bOpen=false, bLoaded=false, bGraphics=false;
	double ConfirmUntil=0;
	FIntPoint PreviousSize=FIntPoint::ZeroValue, LaunchSize=FIntPoint::ZeroValue;
	int32 PreviousMode=0, LaunchMode=0;
};
