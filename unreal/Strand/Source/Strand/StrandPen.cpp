#include "StrandPen.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Fonts/SlateFontInfo.h"
#include "Framework/Application/SlateApplication.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/SlateRenderer.h"
#include "RenderUtils.h"
#include "TextureResource.h"

DEFINE_LOG_CATEGORY_STATIC(LogStrandPen, Log, All);

FLinearColor StrandInk::Hex(const TCHAR* Code, float Alpha) { FLinearColor C = FLinearColor::FromSRGBColor(FColor::FromHex(Code)); C.A = Alpha; return C; }
const FLinearColor StrandInk::Bone(0.863f, 0.791f, 0.645f), StrandInk::Soft(0.624f, 0.552f, 0.407f), StrandInk::Ink(0.0037f, 0.0033f, 0.003f), StrandInk::Lamp(0.896f, 0.468f, 0.107f), StrandInk::Blood(1.f, 0.144f, 0.074f), StrandInk::Water(0.212f, 0.397f, 0.456f), StrandInk::Deep(0.048f, 0.107f, 0.133f), StrandInk::White(1.f, 1.f, 1.f);

namespace
{
FString Folder() { return FPaths::ProjectContentDir() / TEXT("StrandData/screens"); }
const TCHAR* FaceFiles[int32(EStrandFace::Count)] = {TEXT("title.ttf"), TEXT("name.ttf"), TEXT("name_bold.ttf"), TEXT("body.ttf"), TEXT("body_bold.ttf")};
constexpr float SheetSize = 1024.f;

// the sheet with four smaller copies of itself, so that signs stay smooth when drawn small
UTexture2D* LoadSheet(const FString& File)
{
	FImage Image; if (!FImageUtils::LoadImage(*File, Image)) { UE_LOG(LogStrandPen, Error, TEXT("%s is missing"), *File); return nullptr; } Image.ChangeFormat(ERawImageFormat::BGRA8, EGammaSpace::sRGB);
	int32 X = Image.SizeX, Y = Image.SizeY; TArray<uint8> Now; Now.Append(Image.RawData.GetData(), int32(Image.RawData.Num()));
	UTexture2D* T = UTexture2D::CreateTransient(X, Y, PF_B8G8R8A8); if (!T) return nullptr; T->SRGB = true; T->Filter = TF_Trilinear; T->AddressX = T->AddressY = TA_Clamp; T->NeverStream = true;
	for (int32 Level = 0; Level < 5; ++Level)
	{
		if (Level)
		{
			const int32 HX = X / 2, HY = Y / 2; TArray<uint8> Half; Half.SetNumUninitialized(HX * HY * 4);
			for (int32 J = 0; J < HY; ++J) for (int32 I = 0; I < HX; ++I) for (int32 C = 0; C < 4; ++C) { const int32 A = (J * 2 * X + I * 2) * 4 + C, B = A + X * 4; Half[(J * HX + I) * 4 + C] = uint8((Now[A] + Now[A + 4] + Now[B] + Now[B + 4] + 2) / 4); }
			Now = MoveTemp(Half); X = HX; Y = HY; T->GetPlatformData()->Mips.Add(new FTexture2DMipMap(X, Y, 1));
		}
		auto& Bulk = T->GetPlatformData()->Mips[Level].BulkData; Bulk.Lock(LOCK_READ_WRITE); void* Data = Bulk.Realloc(Now.Num()); FMemory::Memcpy(Data, Now.GetData(), Now.Num()); Bulk.Unlock();
	}
	T->UpdateResource(); return T;
}
}

UTexture2D* FStrandPen::Open()
{
	TArray<FString> Rows; FFileHelper::LoadFileToStringArray(Rows, *(Folder() / TEXT("signs.csv")));
	for (const FString& Row : Rows) { TArray<FString> P; if (Row.ParseIntoArray(P, TEXT(","), false) < 6) continue; FSign S; S.From = FVector2D(FCString::Atof(*P[1]), FCString::Atof(*P[2])); S.Size = FVector2D(FCString::Atof(*P[3]), FCString::Atof(*P[4])); S.Corner = FCString::Atof(*P[5]); Signs.Add(P[0], S); }
	Rows.Reset(); if (!FFileHelper::LoadFileToStringArray(Rows, *(Folder() / TEXT("words.csv")))) UE_LOG(LogStrandPen, Error, TEXT("words.csv is missing: the screens have no words"));
	for (const FString& Row : Rows) { FString Name, Line; if (Row.Split(TEXT(","), &Name, &Line)) Words.Add(Name.TrimStartAndEnd(), Line.TrimStartAndEnd().TrimQuotes().Replace(TEXT("\\n"), TEXT("\n"))); }
	for (int32 I = 0; I < int32(EStrandFace::Count); ++I) Faces[I] = MakeShared<FStandaloneCompositeFont>(NAME_None, FPaths::ConvertRelativePathToFull(Folder() / FaceFiles[I]), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	Sheet = LoadSheet(Folder() / TEXT("signs.png")); return Sheet;
}
void FStrandPen::Start(UCanvas* InCanvas) { Canvas = InCanvas; U = FMath::Max(0.1f, FMath::Min(Canvas->ClipX / 1920.f, Canvas->ClipY / 1080.f)); W = Canvas->ClipX / U; H = Canvas->ClipY / U; Alpha = 1.f; }
FString FStrandPen::Say(const TCHAR* Name) const { const FString* S = Words.Find(Name); return S ? *S : FString(); }

// ---------------------------------------------------------------- words
namespace
{
// fonts are measured in points, of which there are 72 to 96 pixels
FSlateFontInfo Info(const TSharedPtr<const FCompositeFont>& Face, float Pixels) { return FSlateFontInfo(Face, FMath::Max(4.f, FMath::RoundToFloat(Pixels)) * 0.75f); }
FVector2D Measure(const FString& S, const FSlateFontInfo& Font) { if (!FSlateApplication::IsInitialized()) return FVector2D::ZeroVector; return FVector2D(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, Font)); }
}
float FStrandPen::Long(const FString& S, EStrandFace Face, float Size) const { return float(Measure(S, Info(Faces[int32(Face)], Size * U)).X) / U; }
float FStrandPen::Text(const FString& S, float X, float Y, EStrandFace Face, float Size, const FLinearColor& Colour, float Align, float Shadow)
{
	if (S.IsEmpty()) return 0.f; const FSlateFontInfo Font = Info(Faces[int32(Face)], Size * U); const FVector2D Box = Measure(S, Font); if (Face == EStrandFace::Name || Face == EStrandFace::NameBold) Y -= Size * 0.055f; if (Alpha * Colour.A <= 0.01f) return float(Box.X) / U;
	FCanvasTextItem T(FVector2D(FMath::RoundToDouble(X * U - Box.X * Align), FMath::RoundToDouble(Y * U - Box.Y * 0.5)), FText::FromString(S), Font, StrandInk::Fade(Colour, Alpha)); T.BlendMode = SE_BLEND_Translucent;
	if (Shadow > 0.f) T.EnableShadow(StrandInk::Fade(StrandInk::Ink, Shadow * Alpha * Colour.A), FVector2D(1.0, 2.0) * FMath::Max(1.f, Size * U / 64.f)); Canvas->DrawItem(T); return float(Box.X) / U;
}
float FStrandPen::Wrapped(const FString& S, float X, float Y, float Width, EStrandFace Face, float Size, const FLinearColor& Colour, float Line, float Align)
{
	TArray<FString> Paragraphs; S.ParseIntoArray(Paragraphs, TEXT("\n"));
	for (const FString& P : Paragraphs)
	{
		TArray<FString> Pieces; P.ParseIntoArray(Pieces, TEXT(" ")); FString Row; auto Put = [&] { Text(Row, X, Y + Size * Line * 0.5f, Face, Size, Colour, Align); Y += Size * Line; };
		for (const FString& Piece : Pieces) { const FString Next = Row.IsEmpty() ? Piece : Row + TEXT(" ") + Piece; if (!Row.IsEmpty() && Long(Next, Face, Size) > Width) { Put(); Row = Piece; } else Row = Next; } if (!Row.IsEmpty()) Put();
	}
	return Y;
}

// ---------------------------------------------------------------- shapes
void FStrandPen::Tile(const FVector2D& At, const FVector2D& Size, const FVector2D& From, const FVector2D& To, const FLinearColor& Colour, float Turn)
{
	if (!Sheet || !Sheet->GetResource() || Size.X <= 0.0 || Size.Y <= 0.0) return; FCanvasTileItem T(At, Sheet->GetResource(), Size, From / SheetSize, To / SheetSize, StrandInk::Fade(Colour, Alpha)); T.BlendMode = SE_BLEND_Translucent;
	if (Turn != 0.f) { T.Rotation = FRotator(0.f, Turn, 0.f); T.PivotPoint = FVector2D(0.5, 0.5); } Canvas->DrawItem(T);
}
void FStrandPen::Rect(float X, float Y, float Wide, float High, const FLinearColor& Colour)
{
	if (Wide <= 0.f || High <= 0.f) return; const FVector2D A(FMath::RoundToDouble(X * U), FMath::RoundToDouble(Y * U)), B(FMath::RoundToDouble((X + Wide) * U), FMath::RoundToDouble((Y + High) * U));
	FCanvasTileItem T(A, FVector2D(FMath::Max(1.0, B.X - A.X), FMath::Max(1.0, B.Y - A.Y)), StrandInk::Fade(Colour, Alpha)); T.BlendMode = SE_BLEND_Translucent; Canvas->DrawItem(T);
}
void FStrandPen::Sign(const FString& Name, float X, float Y, float Size, const FLinearColor& Colour, float Turn)
{
	if (const FSign* S = Signs.Find(Name)) Tile(FVector2D(X - Size * 0.5f, Y - Size * 0.5f) * U, FVector2D(Size, Size) * U, S->From, S->From + S->Size, Colour, Turn);
}
void FStrandPen::SignPart(const FString& Name, float X, float Y, float Wide, float High, float Top, const FLinearColor& Colour)
{
	Top = FMath::Clamp(Top, 0.f, 1.f); if (const FSign* S = Signs.Find(Name)) Tile(FVector2D(X, Y + High * Top) * U, FVector2D(Wide, High * (1.f - Top)) * U, S->From + FVector2D(0.0, S->Size.Y * Top), S->From + S->Size, Colour);
}
void FStrandPen::Frame(const FString& Name, float X, float Y, float Wide, float High, const FLinearColor& Colour)
{
	const FSign* S = Signs.Find(Name); if (!S) return; const double C = S->Corner, K = FMath::Min3(C * 0.5, Wide * 0.5, High * 0.5);      // the sheet is drawn at twice the size
	const double PX[4] = {FMath::RoundToDouble(X * U), FMath::RoundToDouble((X + K) * U), FMath::RoundToDouble((X + Wide - K) * U), FMath::RoundToDouble((X + Wide) * U)}, PY[4] = {FMath::RoundToDouble(Y * U), FMath::RoundToDouble((Y + K) * U), FMath::RoundToDouble((Y + High - K) * U), FMath::RoundToDouble((Y + High) * U)};
	const double TX[4] = {S->From.X, S->From.X + C, S->From.X + S->Size.X - C, S->From.X + S->Size.X}, TY[4] = {S->From.Y, S->From.Y + C, S->From.Y + S->Size.Y - C, S->From.Y + S->Size.Y};
	const bool bHollow = Name.Contains(TEXT("_")); for (int32 J = 0; J < 3; ++J) for (int32 I = 0; I < 3; ++I) if (!(bHollow && I == 1 && J == 1)) Tile(FVector2D(PX[I], PY[J]), FVector2D(PX[I + 1] - PX[I], PY[J + 1] - PY[J]), FVector2D(TX[I], TY[J]), FVector2D(TX[I + 1], TY[J + 1]), Colour);
}
void FStrandPen::Shade(float X, float Y, float Wide, float High, TArrayView<const FStrandStop> Stops, bool bAcross)
{
	TArray<FCanvasUVTri> Tris; const FVector2D From = FVector2D(X, Y) * U, Size = FVector2D(Wide, High) * U;
	for (int32 I = 0; I + 1 < Stops.Num(); ++I)
	{
		const FStrandStop &A = Stops[I], &B = Stops[I + 1]; if (B.At <= A.At || (A.Alpha <= 0.f && B.Alpha <= 0.f)) continue; const FLinearColor CA = StrandInk::Fade(StrandInk::Ink, A.Alpha * Alpha), CB = StrandInk::Fade(StrandInk::Ink, B.Alpha * Alpha);
		auto Spot = [&](float Along, float Over) { return From + (bAcross ? FVector2D(Along * Size.X, Over * Size.Y) : FVector2D(Over * Size.X, Along * Size.Y)); };
		auto Add = [&](const FVector2D& P0, const FLinearColor& C0, const FVector2D& P1, const FLinearColor& C1, const FVector2D& P2, const FLinearColor& C2) { FCanvasUVTri T; T.V0_Pos = P0; T.V1_Pos = P1; T.V2_Pos = P2; T.V0_UV = T.V1_UV = T.V2_UV = FVector2D::ZeroVector; T.V0_Color = C0; T.V1_Color = C1; T.V2_Color = C2; Tris.Add(T); };
		Add(Spot(A.At, 0), CA, Spot(B.At, 0), CB, Spot(B.At, 1), CB); Add(Spot(A.At, 0), CA, Spot(B.At, 1), CB, Spot(A.At, 1), CA);
	}
	if (!Tris.Num()) return; FCanvasTriangleItem Item(Tris, GWhiteTexture); Item.BlendMode = SE_BLEND_Translucent; Canvas->DrawItem(Item);
}
float FStrandPen::Key(const FString& S, float X, float Y, float Least)
{
	const float Wide = KeyWide(S, Least); Frame(TEXT("key"), X, Y - 22.f, Wide, 44.f, StrandInk::Fade(StrandInk::Ink, 0.72f)); Frame(TEXT("key_edge"), X, Y - 22.f, Wide, 44.f, StrandInk::Bone); Text(S, X + Wide * 0.5f, Y, EStrandFace::BodyBold, 24.f, StrandInk::Bone, 0.5f, 0.f); return Wide;
}
