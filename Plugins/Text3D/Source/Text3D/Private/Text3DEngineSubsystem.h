// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once
#include "CoreMinimal.h"
#include "Subsystems/EngineSubsystem.h"
#include "Text3DPrivate.h"
#include "BevelType.h"
#include "ContourNode.h"
#include "Text3DEngineSubsystem.generated.h"


/** Set on glyph indices that belong to the fallback face instead of the font's own face */
constexpr uint32 FallbackGlyphFlag = 0x80000000;

/** Set on glyph indices to get a synthetic bold / italic version of the glyph (separate cached mesh) */
constexpr uint32 BoldGlyphFlag = 0x40000000;
constexpr uint32 ItalicGlyphFlag = 0x20000000;
constexpr uint32 GlyphStyleFlags = BoldGlyphFlag | ItalicGlyphFlag;

/** How much synthetic bold thickens a glyph, in 26.6 units at FontSize (FreeType's own choice: 1/24 em) */
constexpr int32 BoldGlyphStrength = FontSize * 64 / 24;

/** Synthetic italic slant as a 16.16 shear factor (about 12 degrees, same as FreeType's oblique) */
constexpr int32 ItalicGlyphShear = 0x0366A;

USTRUCT()
struct FCachedFontMeshes
{
	GENERATED_BODY()

public:
	FCachedFontMeshes();

	int32 GetCacheCount();
	TSharedPtr<int32> GetCacheCounter();

	UPROPERTY()
	TMap<uint32, class UStaticMesh*> Glyphs;

private:
	TSharedPtr<int32> CacheCounter;
};

USTRUCT()
struct FCachedFontData
{
	GENERATED_BODY()

public:
	FCachedFontData();
	~FCachedFontData();

	FT_Face GetFreeTypeFace();

	/** Face used for characters the font doesn't have (Segoe UI Symbol), null if unavailable */
	FT_Face GetFallbackFace();

	const FString& GetFontName();

	void LoadFreeTypeFace();
	void ClearFreeTypeFace();

	bool Cleanup();

	uint32 GetTypefaceFontDataHash();
	TSharedPtr<int32> GetCacheCounter();
	TSharedPtr<int32> GetMeshesCacheCounter(bool bOutline, float Extrude, float Bevel, EText3DBevelType BevelType, float BevelSegments);

	UStaticMesh* GetGlyphMesh(uint32 GlyphIndex, bool bOutline, float Extrude, float Bevel, EText3DBevelType BevelType, float BevelSegments);
	TSharedContourNode GetGlyphContours(uint32 GlyphIndex);

	UPROPERTY()
	class UFont* Font;

	UPROPERTY()
	TMap<uint32, FCachedFontMeshes> Meshes;

	TMap<uint32, TSharedContourNode> Glyphs;

private:
	FT_Face FreeTypeFace;
	FT_Face FallbackFace;
	bool bFallbackLoaded;
	TArray<uint8> FallbackData;
	FString FontName;
	TArray<uint8> Data;
	TSharedPtr<int32> CacheCounter;
	uint32 TypefaceFontDataHash;
};

UCLASS()
class TEXT3D_API UText3DEngineSubsystem : public UEngineSubsystem
{
	GENERATED_BODY()

public:	
	UText3DEngineSubsystem();

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;


	void Reset();
	void Cleanup();
	FCachedFontData& GetCachedFontData(class UFont* Font);

	UPROPERTY()
	class UMaterial* DefaultMaterial;

private:
	bool CleanupTimerCallback(float DeltaTime);

	UPROPERTY()
	TMap<uint32, FCachedFontData> CachedFonts;

	FDelegateHandle CleanupTickerHandle;
};
