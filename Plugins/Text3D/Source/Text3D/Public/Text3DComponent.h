// Copyright Epic Games, Inc. All Rights Reserved.

#pragma once
#include "Mesh.h"
#include "BevelType.h"

#include "CoreMinimal.h"
#include "UObject/ObjectMacros.h"
#include "UObject/TextProperty.h"
#include "Text3DComponent.generated.h"


UENUM()
enum class EText3DVerticalTextAlignment : uint8
{
	FirstLine		UMETA(DisplayName = "First Line"),
	Top				UMETA(DisplayName = "Top"),
	Center			UMETA(DisplayName = "Center"),
	Bottom			UMETA(DisplayName = "Bottom"),
};

UENUM()
enum class EText3DHorizontalTextAlignment : uint8
{
	Left			UMETA(DisplayName = "Left"),
	Center			UMETA(DisplayName = "Center"),
	Right			UMETA(DisplayName = "Right"),
};


UCLASS(ClassGroup = (Text3D), meta=(BlueprintSpawnableComponent))
class TEXT3D_API UText3DComponent final : public USceneComponent
{
	GENERATED_BODY()

public:
	UText3DComponent();

	virtual void OnRegister() override;
	virtual void OnUnregister() override;

#if WITH_EDITOR
	virtual void PostEditChangeProperty(struct FPropertyChangedEvent& PropertyChangedEvent) override;
#endif

	/** The text to generate a 3d mesh */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetText, Category = "Text3D", meta = (MultiLine = true))
	FText Text;

	/** Size of the extrude */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetExtrude, Category = "Text3D", Meta = (ClampMin = 0))
	float Extrude;

	/** Size of bevel */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetBevel, Category = "Text3D", Meta = (EditCondition = "!bOutline", ClampMin = 0))
	float Bevel;

	/** Bevel Type */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetBevelType, Category = "Text3D", Meta = (EditCondition = "!bOutline"))
	EText3DBevelType BevelType;

	/** Bevel Segments (Defines the amount of tesselation for the bevel part) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetBevelSegments, Category = "Text3D", Meta = (EditCondition = "!bOutline", ClampMin = 1, ClampMax = 15))
	int32 BevelSegments;

	/** Generate Outline */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetOutline, Category = "Text3D")
	bool bOutline;

	/** Material for the front part */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetFrontMaterial, Category = "Text3D")
	class UMaterialInterface* FrontMaterial;

	/** Material for the bevel part */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetBevelMaterial, Category = "Text3D", Meta = (EditCondition = "!bOutline"))
	class UMaterialInterface* BevelMaterial;

	/** Material for the extruded part */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetExtrudeMaterial, Category = "Text3D")
	class UMaterialInterface* ExtrudeMaterial;

	/** Material for the back part */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetBackMaterial, Category = "Text3D")
	class UMaterialInterface* BackMaterial;

	/** Text font */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetFont, Category = "Text3D")
	class UFont* Font;

	/** Horizontal text alignment */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetHorizontalAlignment, Category = "Text3D")
	EText3DHorizontalTextAlignment HorizontalAlignment;

	/** Vertical text alignment */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetVerticalAlignment, Category = "Text3D")
	EText3DVerticalTextAlignment VerticalAlignment;

	/** Text kerning */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetKerning, Category = "Text3D")
	float Kerning;

	/** Extra line spacing */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetLineSpacing, Category = "Text3D")
	float LineSpacing;

	/** Extra word spacing */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetWordSpacing, Category = "Text3D")
	float WordSpacing;

	/** Enables a maximum width to the 3D Text */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetHasMaxWidth, Category = "Text3D", meta = (InlineEditConditionToggle))
	bool bHasMaxWidth;

	/** Sets a maximum width to the 3D Text */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetMaxWidth, Category = "Text3D", meta = (EditCondition = "bHasMaxWidth", ClampMin = 1))
	float MaxWidth;

	/** Enables a maximum height to the 3D Text */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetHasMaxHeight, Category = "Text3D", meta = (InlineEditConditionToggle))
	bool bHasMaxHeight;

	/** Sets a maximum height to the 3D Text */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetMaxHeight, Category = "Text3D", meta = (EditCondition = "bHasMaxHeight", ClampMin = 1))
	float MaxHeight;

	/** Should the mesh scale proportionally when Max Width/Height is set */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, BlueprintSetter = SetScaleProportionally, Category = "Text3D")
	bool bScaleProportionally;

	/**
	 * Style flags per character of Text: 1 = bold, 2 = italic, 4 = underline (add them to combine).
	 * Indexed by Unicode character, so a character outside the BMP (two UTF-16 units) has one entry,
	 * matching Python string indices. Characters past the end of the array have no style.
	 * Use SetCharacterStyle to change it; it is kept as-is when Text changes, so callers that
	 * insert or delete characters should call InsertCharacterStyles / RemoveCharacterStyles first.
	 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, AdvancedDisplay, Category = "Text3D|Style")
	TArray<uint8> CharacterStyles;

	/**
	 * Delegate called after text is rebuilt
	 */
	DECLARE_MULTICAST_DELEGATE(FTextGenerated);
	FTextGenerated& OnTextGenerated()				{ return TextGeneratedDelegate; }


	/** Set the text value and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetText(const FText& Value);

	/** Set the text font and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetFont(class UFont* const InFont);

	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetOutline(const bool bValue);

	/** Set the text extrusion size and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetExtrude(const float Value);

	/** Set the 3d bevel value */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetBevel(const float Value);

	/** Set the 3d bevel type */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetBevelType(const EText3DBevelType Value);

	/** Set the amount of segments that will be used to tesselate the Bevel */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetBevelSegments(const int32 Value);


	/** Set the text front material */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetFrontMaterial(class UMaterialInterface* Value);

	/** Set the text bevel material */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetBevelMaterial(class UMaterialInterface* Value);

	/** Set the text extrude material */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetExtrudeMaterial(class UMaterialInterface* Value);

	/** Set the text back material */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetBackMaterial(class UMaterialInterface* Value);

	/** Set the kerning value and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetKerning(const float Value);

	/** Set the line spacing value and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetLineSpacing(const float Value);

	/** Set the word spacing value and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetWordSpacing(const float Value);

	/** Set the horizontal alignment value and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetHorizontalAlignment(const EText3DHorizontalTextAlignment value);

	/** Set the vertical alignment and signal the primitives to be rebuilt */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetVerticalAlignment(const EText3DVerticalTextAlignment value);

	/** Enable / Disable a Maximum Width */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetHasMaxWidth(const bool Value);

	/** Set the Maximum Width - If width is larger, mesh will scale down to fit MaxWidth value */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetMaxWidth(const float Value);

	/** Enable / Disable a Maximum Height */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetHasMaxHeight(const bool Value);

	/** Set the Maximum Height - If height is larger, mesh will scale down to fit MaxHeight value */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetMaxHeight(const float Value);

	/** Set if the mesh should scale proportionally when Max Width/Height is set */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetScaleProportionally(const bool Value);

	/** Freeze mesh rebuild, to avoid unnecessary mesh rebuilds when setting a few properties together */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D")
	void SetFreeze(const bool bFreeze);

	/** Turn style flags (1 = bold, 2 = italic, 4 = underline) on or off for Count characters from Start, then rebuild */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D|Style")
	void SetCharacterStyle(const int32 Start, const int32 Count, const int32 StyleFlags, const bool bEnable);

	/** Style flags of one character (0 if it has none) */
	UFUNCTION(BlueprintPure, Category = "Rendering|Components|Text3D|Style")
	int32 GetCharacterStyle(const int32 Index) const;

	/**
	 * True if every character in the range has all of StyleFlags. Whitespace is ignored unless the
	 * range is only whitespace, so a selection that includes the spaces between words still counts as bold.
	 */
	UFUNCTION(BlueprintPure, Category = "Rendering|Components|Text3D|Style")
	bool HasCharacterStyle(const int32 Start, const int32 Count, const int32 StyleFlags) const;

	/** Make room for Count new characters at Index, giving them StyleFlags. Does not rebuild: call before setting the new Text. */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D|Style")
	void InsertCharacterStyles(const int32 Index, const int32 Count, const int32 StyleFlags);

	/** Drop the styles of Count characters from Index. Does not rebuild: call before setting the new Text. */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D|Style")
	void RemoveCharacterStyles(const int32 Index, const int32 Count);

	/** Remove all character styles and rebuild */
	UFUNCTION(BlueprintCallable, Category = "Rendering|Components|Text3D|Style")
	void ClearCharacterStyles();


	int32 GetGlyphCount();
	USceneComponent* GetGlyphKerningComponent(int32 Index);
	UStaticMeshComponent* GetGlyphMeshComponent(int32 Index);

private:
	UPROPERTY(Transient)
	class USceneComponent* TextRoot;

	FTextGenerated TextGeneratedDelegate;

	bool bPendingBuild;
	bool bFreezeBuild;

	TSharedPtr<struct FText3DShapedText> ShapedText;
	TArray<TSharedPtr<int32>> CachedCounterReferences;

	UPROPERTY(Transient)
	TArray<USceneComponent*> CharacterKernings;

	UPROPERTY(Transient)
	TArray<UStaticMeshComponent*> CharacterMeshes;

	/** Underline bars, one per run of underlined characters on a line. Kept apart from CharacterMeshes so glyph indices stay one mesh per visible character. */
	UPROPERTY(Transient)
	TArray<UStaticMeshComponent*> UnderlineMeshes;

	/** Apply CharacterStyles to the shaped glyphs of String: bold/italic glyph variants, bold advance, underline flags */
	void ApplyCharacterStyles(const FString& String);
	void TrimCharacterStyles();
	void ClearUnderlines();
	void BuildUnderlines();

	class UMaterialInterface* GetMaterial(const EText3DGroupType Type) const;
	void SetMaterial(const EText3DGroupType Type, class UMaterialInterface* Material);


	void Rebuild();
	void UpdateTransforms();
	void ClearTextMesh();
	void BuildTextMesh(const bool bCleanCache = false);
	void CheckBevel();
	float MaxBevel() const;

	void UpdateMaterial(const EText3DGroupType Type, class UMaterialInterface* Material);

	void CalculateTextWidth();
	float GetTextHeight();
	FVector GetTextScale();
	FVector GetLineLocation(int32 LineIndex);
};
