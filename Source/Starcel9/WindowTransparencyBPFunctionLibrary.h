// WindowTransparencyBPFunctionLibrary.h

#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "WindowTransparencyBPFunctionLibrary.generated.h"

/**
 * Controls transparency of the game window on Windows (D3D11).
 *
 * Works in standalone (-game) and packaged builds. In the editor / PIE every function is a
 * no-op that returns false, because the "game window" there belongs to the editor.
 * Also a no-op on dedicated servers and other platforms.
 *
 * Required in DefaultEngine.ini, [/Script/Engine.RendererSettings]:
 *   r.PostProcessing.PropagateAlpha=2   scene alpha must survive the tonemapper
 *   r.DefaultBackBufferPixelFormat=0    8 bit alpha (the default format only has 2 bits)
 *   r.D3D11.UseAllowTearing=0           flip-model swap chains ignore window alpha
 */
UCLASS()
class STARCEL9_API UWindowTransparencyBPFunctionLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    /**
     * Per-pixel transparency: wherever nothing is rendered, the desktop shows through.
     * A sky sphere counts as something rendered, so hide it first.
     * @param bKeepBorder - If true, keeps the title bar and border
     * @return true if the window is now transparent
     */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static bool EnableWindowTransparency(bool bKeepBorder = false);

    /** Undo EnableWindowTransparency / EnableChromaKeyTransparency and restore the window style. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static void DisableWindowTransparency();

    /** True while per-pixel or chroma key transparency is active. */
    UFUNCTION(BlueprintPure, Category = "Window|Transparency")
        static bool IsWindowTransparencyEnabled();

    /**
     * Fallback that only needs r.D3D11.UseAllowTearing=0: pixels that are exactly this color
     * become transparent. All or nothing per pixel, so edges are hard.
     */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static bool EnableChromaKeyTransparency(int32 R = 0, int32 G = 255, int32 B = 0, bool bKeepBorder = true);

    /** Undo EnableChromaKeyTransparency. Does nothing if chroma key is not active. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static void DisableChromaKeyTransparency();

    /** Keep the window above all others. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static bool SetWindowTopmost(bool bTopmost);

    /** Live wallpaper mode: put the window behind the desktop icons. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static bool SetAsDesktopBackground();

    /** Undo SetAsDesktopBackground. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static void RestoreFromDesktopBackground();

    /** OS-level click-through: all mouse input goes to whatever is behind the window. */
    UFUNCTION(BlueprintCallable, Category = "Window|Transparency")
        static bool SetClickThrough(bool bEnable);

    /**
     * True if an actor is under the OS cursor. Works while click-through is on, so it can drive
     * SetClickThrough for per-pixel click-through.
     */
    UFUNCTION(BlueprintCallable, meta = (WorldContext = "WorldContextObject"), Category = "Window|Transparency")
        static bool HasContentUnderMouse(UObject* WorldContextObject);
};
