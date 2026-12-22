// Draws on the canvas for the screens: our own lettering, sharp at any size, the sheet of signs, frames and smooth shades.
// Everything is in design units: the screen is always at least 1920 wide and 1080 high, whatever the monitor.
// The lettering, the signs and the words are files in Content/StrandData/screens, so all of them can be changed without touching code.
#pragma once
#include "CoreMinimal.h"

class UCanvas;
class UTexture2D;
struct FCompositeFont;

enum class EStrandFace : uint8 { Title, Name, NameBold, Body, BodyBold, Count };
struct FStrandStop { float At, Alpha; };      // one step of a shade: how far along, 0 to 1, and how dark

namespace StrandInk
{
	FLinearColor Hex(const TCHAR* Code, float Alpha = 1.f);
	inline FLinearColor Fade(FLinearColor C, float A) { C.A *= A; return C; }
	extern const FLinearColor Bone, Soft, Ink, Lamp, Blood, Water, Deep, White;
}

class FStrandPen
{
public:
	UTexture2D* Open();                                // reads the files. The caller holds the sheet of signs against garbage collection
	void Start(UCanvas* InCanvas);
	float W = 1920, H = 1080, U = 1, Alpha = 1;        // Alpha fades everything that is drawn

	// words: "Name" or "Name.0" and "Name.1" for one army, from words.csv
	FString Say(const TCHAR* Name) const;
	FString Say(const TCHAR* Name, int32 Side) const { return Say(*FString::Printf(TEXT("%s.%d"), Name, Side)); }

	// X is the left, middle or right of the words (Align 0, 0.5, 1) and Y their middle. Gives back the width.
	float Text(const FString& S, float X, float Y, EStrandFace Face, float Size, const FLinearColor& Colour, float Align = 0.f, float Shadow = 0.6f);
	float Long(const FString& S, EStrandFace Face, float Size) const;
	float Wrapped(const FString& S, float X, float Y, float Width, EStrandFace Face, float Size, const FLinearColor& Colour, float Line = 1.4f, float Align = 0.f);      // Y is the top. Gives back the bottom

	void Rect(float X, float Y, float Wide, float High, const FLinearColor& Colour);
	void Sign(const FString& Name, float X, float Y, float Size, const FLinearColor& Colour, float Turn = 0.f);      // X, Y is the middle, Turn in degrees clockwise
	void SignPart(const FString& Name, float X, float Y, float Wide, float High, float Top, const FLinearColor& Colour);      // stretched over a box, showing only what lies below Top, 0 to 1
	void Frame(const FString& Name, float X, float Y, float Wide, float High, const FLinearColor& Colour);
	void Shade(float X, float Y, float Wide, float High, TArrayView<const FStrandStop> Stops, bool bAcross);
	float Key(const FString& S, float X, float Y, float Least = 44.f);      // a key cap with its left edge at X and its middle at Y. Gives back its width
	float KeyWide(const FString& S, float Least = 44.f) const { return FMath::Max(Least, Long(S, EStrandFace::BodyBold, 24.f) + 24.f); }

private:
	struct FSign { FVector2D From = FVector2D::ZeroVector, Size = FVector2D::ZeroVector; float Corner = 0; };
	void Tile(const FVector2D& At, const FVector2D& Size, const FVector2D& From, const FVector2D& To, const FLinearColor& Colour, float Turn = 0.f);
	UCanvas* Canvas = nullptr; UTexture2D* Sheet = nullptr; TMap<FString, FSign> Signs; TMap<FString, FString> Words; TSharedPtr<const FCompositeFont> Faces[int32(EStrandFace::Count)];
};
