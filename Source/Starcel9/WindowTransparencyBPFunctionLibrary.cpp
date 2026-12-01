// WindowTransparencyBPFunctionLibrary.cpp

#include "WindowTransparencyBPFunctionLibrary.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

#define WITH_WINDOW_TRANSPARENCY (PLATFORM_WINDOWS && !UE_SERVER)

#if WITH_WINDOW_TRANSPARENCY
#include "ClearQuad.h"
#include "DynamicRHI.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/IConsoleManager.h"
#include "PipelineStateCache.h"
#include "Rendering/SlateRenderer.h"
#include "RenderingThread.h"
#include "RHICommandList.h"
#include "RHIStaticStates.h"
#include "Widgets/SWindow.h"

#include "Windows/AllowWindowsPlatformTypes.h"
#include <windows.h>
#include <dwmapi.h>
#include "Windows/HideWindowsPlatformTypes.h"
#pragma comment(lib, "Dwmapi.lib")
#endif

DEFINE_LOG_CATEGORY_STATIC(LogWindowTransparency, Log, All);

#if WITH_WINDOW_TRANSPARENCY

namespace StarcelWindowTransparency
{
    enum class EMode : uint8 { None, PerPixel, ChromaKey };

    /** Requested modes, plus the window as it was before we touched it so they can be undone exactly. */
    struct FState
    {
        HWND Hwnd = nullptr;
        LONG_PTR Style = 0;
        LONG_PTR ExStyle = 0;
        RECT RectBeforeDesktop = {};

        EMode Mode = EMode::None;
        COLORREF KeyColor = 0;
        bool bKeepBorder = true;
        bool bClickThrough = false;
        bool bTopmost = false;
        bool bDesktopBackground = false;

        bool IsModified() const
        {
            return Mode != EMode::None || bClickThrough || bTopmost || bDesktopBackground;
        }
    };
    static FState State;

    /** Render thread only: the window whose alpha gets inverted. Compared, never dereferenced. */
    static const SWindow* AlphaWindow_RT = nullptr;
    static FDelegateHandle BackBufferHandle;

    static HWND FindGameWindow()
    {
        if (GIsEditor || !GEngine || !GEngine->GameViewport)
        {
            return nullptr;
        }
        const TSharedPtr<SWindow> Window = GEngine->GameViewport->GetWindow();
        if (!Window.IsValid() || !Window->GetNativeWindow().IsValid())
        {
            return nullptr;
        }
        return static_cast<HWND>(Window->GetNativeWindow()->GetOSWindowHandle());
    }

    /** Returns the game window, recording its original style if nothing is modified yet. */
    static HWND AcquireGameWindow(const TCHAR* Caller)
    {
        const HWND Hwnd = FindGameWindow();
        if (!Hwnd)
        {
            UE_LOG(LogWindowTransparency, Warning,
                TEXT("%s: no standalone game window (editor/PIE is not supported, use Standalone Game or a packaged build)"), Caller);
            return nullptr;
        }
        if (State.Hwnd != Hwnd)
        {
            State = FState();
        }
        if (!State.IsModified())
        {
            State.Hwnd = Hwnd;
            State.Style = GetWindowLongPtrW(Hwnd, GWL_STYLE);
            State.ExStyle = GetWindowLongPtrW(Hwnd, GWL_EXSTYLE);
        }
        return Hwnd;
    }

    /** The only place that turns the requested state into window styles. */
    static void ApplyStyles()
    {
        const HWND Hwnd = State.Hwnd;
        const LONG_PTR CurrentStyle = GetWindowLongPtrW(Hwnd, GWL_STYLE);

        LONG_PTR Style = State.Style;
        if (State.bDesktopBackground)
        {
            Style = (Style & ~(LONG_PTR(WS_OVERLAPPEDWINDOW) | WS_POPUP)) | WS_CHILD;
        }
        else if (State.Mode != EMode::None && !State.bKeepBorder)
        {
            Style = (Style & ~LONG_PTR(WS_OVERLAPPEDWINDOW)) | WS_POPUP;
        }
        // These describe what the window is doing right now, so never restore them from the snapshot.
        const LONG_PTR LiveBits = WS_MINIMIZE | WS_MAXIMIZE | WS_VISIBLE | WS_DISABLED;
        Style = (Style & ~LiveBits) | (CurrentStyle & LiveBits);

        LONG_PTR ExStyle = State.ExStyle;
        if (State.Mode == EMode::ChromaKey || State.bClickThrough)
        {
            ExStyle |= WS_EX_LAYERED;
        }
        if (State.bClickThrough)
        {
            ExStyle |= WS_EX_TRANSPARENT;
        }

        SetWindowLongPtrW(Hwnd, GWL_STYLE, Style);
        SetWindowLongPtrW(Hwnd, GWL_EXSTYLE, ExStyle);

        // A window that becomes layered is not drawn at all until its attributes are set.
        if (State.Mode == EMode::ChromaKey)
        {
            SetLayeredWindowAttributes(Hwnd, State.KeyColor, 255, LWA_COLORKEY);
        }
        else if (ExStyle & WS_EX_LAYERED)
        {
            SetLayeredWindowAttributes(Hwnd, 0, 255, LWA_ALPHA);
        }

        // Topmost can only be changed through SetWindowPos.
        const bool bTopmost = State.bTopmost || (State.ExStyle & WS_EX_TOPMOST) != 0;
        const HWND InsertAfter = State.bDesktopBackground ? HWND_BOTTOM : (bTopmost ? HWND_TOPMOST : HWND_NOTOPMOST);
        SetWindowPos(Hwnd, InsertAfter, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    }

    /** Ask DWM to honour (or ignore) the alpha channel of the window's back buffer. */
    static bool SetDwmAlpha(HWND Hwnd, bool bEnable)
    {
        // An empty blur region means "use alpha, blur nothing". Unlike DwmExtendFrameIntoClientArea(-1)
        // it does not paint the frame, which Windows 10 draws opaque, behind a window with a border.
        const HRGN Region = bEnable ? CreateRectRgn(0, 0, -1, -1) : nullptr;
        DWM_BLURBEHIND Blur = {};
        Blur.dwFlags = bEnable ? (DWM_BB_ENABLE | DWM_BB_BLURREGION) : DWM_BB_ENABLE;
        Blur.fEnable = bEnable;
        Blur.hRgnBlur = Region;
        const HRESULT Result = DwmEnableBlurBehindWindow(Hwnd, &Blur);
        if (Region)
        {
            DeleteObject(Region);
        }
        if (FAILED(Result))
        {
            UE_LOG(LogWindowTransparency, Error, TEXT("DwmEnableBlurBehindWindow failed: 0x%08X"), Result);
            return false;
        }
        return true;
    }

    /**
     * UE4 keeps scene alpha inverted (1 = background, 0 = opaque object) and writes it to the back
     * buffer as is, while DWM wants the opposite (UE5 inverts it in post processing). Draw a full
     * screen quad that only touches alpha: A = 1 * (1 - A).
     */
    static void InvertBackBufferAlpha_RenderThread(SWindow& Window, const FTexture2DRHIRef& BackBuffer)
    {
        if (&Window != AlphaWindow_RT || !BackBuffer.IsValid())
        {
            return;
        }

        FRHICommandListImmediate& RHICmdList = FRHICommandListExecutor::GetImmediateCommandList();
        RHICmdList.Transition(FRHITransitionInfo(BackBuffer, ERHIAccess::Unknown, ERHIAccess::RTV));

        FRHIRenderPassInfo PassInfo(BackBuffer, ERenderTargetActions::Load_Store);
        RHICmdList.BeginRenderPass(PassInfo, TEXT("WindowTransparencyInvertAlpha"));
        RHICmdList.SetViewport(0.f, 0.f, 0.f, BackBuffer->GetSizeX(), BackBuffer->GetSizeY(), 1.f);
        RHICmdList.SetScissorRect(false, 0, 0, 0, 0);

        FClearQuadCallbacks Callbacks;
        Callbacks.PSOModifier = [](FGraphicsPipelineStateInitializer& PSOInit)
        {
            PSOInit.BlendState = TStaticBlendState<CW_ALPHA,
                BO_Add, BF_Zero, BF_One,
                BO_Add, BF_InverseDestAlpha, BF_Zero>::GetRHI();
        };
        const FLinearColor Color(0.f, 0.f, 0.f, 1.f);
        DrawClearQuadMRT(RHICmdList, true, 1, &Color, false, 0.f, false, 0, Callbacks);

        RHICmdList.EndRenderPass();
        RHICmdList.Transition(FRHITransitionInfo(BackBuffer, ERHIAccess::RTV, ERHIAccess::SRVGraphics));
    }

    static void SetAlphaInversion(bool bEnable)
    {
        if (!FSlateApplication::IsInitialized())
        {
            return;
        }
        const SWindow* Window = bEnable ? GEngine->GameViewport->GetWindow().Get() : nullptr;
        ENQUEUE_RENDER_COMMAND(SetTransparencyWindow)([Window](FRHICommandListImmediate&)
        {
            AlphaWindow_RT = Window;
        });
        // The delegate is broadcast on the render thread: let it go idle before editing the list.
        FlushRenderingCommands();

        FSlateRenderer* Renderer = FSlateApplication::Get().GetRenderer();
        if (bEnable && !BackBufferHandle.IsValid())
        {
            BackBufferHandle = Renderer->OnBackBufferReadyToPresent().AddStatic(&InvertBackBufferAlpha_RenderThread);
        }
        else if (!bEnable && BackBufferHandle.IsValid())
        {
            Renderer->OnBackBufferReadyToPresent().Remove(BackBufferHandle);
            BackBufferHandle.Reset();
        }
    }

    static int32 GetCVarInt(const TCHAR* Name, int32 Default)
    {
        const IConsoleVariable* CVar = IConsoleManager::Get().FindConsoleVariable(Name);
        return CVar ? CVar->GetInt() : Default;
    }

    /** With these wrong the window would silently stay opaque, so say what is missing. */
    static bool CheckRendererSettings(bool bNeedsAlpha)
    {
        bool bOk = true;
        const auto Require = [&bOk](bool bCondition, const TCHAR* Setting)
        {
            if (!bCondition)
            {
                UE_LOG(LogWindowTransparency, Error,
                    TEXT("Window transparency needs %s in DefaultEngine.ini [/Script/Engine.RendererSettings] (restart required)"), Setting);
                bOk = false;
            }
        };

        const FString RHIName = GDynamicRHI ? GDynamicRHI->GetName() : TEXT("none");
        if (RHIName != TEXT("D3D11"))
        {
            UE_LOG(LogWindowTransparency, Error, TEXT("Window transparency needs D3D11, running on %s"), *RHIName);
            bOk = false;
        }
        Require(GetCVarInt(TEXT("r.D3D11.UseAllowTearing"), 1) == 0, TEXT("r.D3D11.UseAllowTearing=0"));
        if (bNeedsAlpha)
        {
            Require(GetCVarInt(TEXT("r.PostProcessing.PropagateAlpha"), 0) == 2, TEXT("r.PostProcessing.PropagateAlpha=2"));
            Require(GetCVarInt(TEXT("r.DefaultBackBufferPixelFormat"), 4) == 0, TEXT("r.DefaultBackBufferPixelFormat=0"));
        }
        return bOk;
    }

    static void LeaveCurrentMode()
    {
        if (State.Mode == EMode::PerPixel)
        {
            SetAlphaInversion(false);
            SetDwmAlpha(State.Hwnd, false);
        }
        State.Mode = EMode::None;
    }

    /** The WorkerW window that sits between the wallpaper and the desktop icons. */
    static HWND FindWorkerW()
    {
        const HWND Progman = FindWindowW(L"Progman", nullptr);
        if (!Progman)
        {
            return nullptr;
        }
        // Undocumented message that makes Progman create it.
        SendMessageTimeoutW(Progman, 0x052C, 0xD, 0, SMTO_NORMAL, 1000, nullptr);

        HWND WorkerW = nullptr;
        EnumWindows([](HWND Hwnd, LPARAM Param) -> BOOL
        {
            if (FindWindowExW(Hwnd, nullptr, L"SHELLDLL_DefView", nullptr))
            {
                *reinterpret_cast<HWND*>(Param) = FindWindowExW(nullptr, Hwnd, L"WorkerW", nullptr);
                return 0; // stop enumeration
            }
            return 1;
        }, reinterpret_cast<LPARAM>(&WorkerW));

        // Newer Windows 11 builds make it a child of Progman instead.
        return WorkerW ? WorkerW : FindWindowExW(Progman, nullptr, L"WorkerW", nullptr);
    }
}

#endif // WITH_WINDOW_TRANSPARENCY

bool UWindowTransparencyBPFunctionLibrary::EnableWindowTransparency(bool bKeepBorder)
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    const HWND Hwnd = AcquireGameWindow(TEXT("EnableWindowTransparency"));
    if (!Hwnd || !CheckRendererSettings(true))
    {
        return false;
    }

    LeaveCurrentMode();
    if (!SetDwmAlpha(Hwnd, true))
    {
        ApplyStyles();
        return false;
    }
    SetAlphaInversion(true);
    State.Mode = EMode::PerPixel;
    State.bKeepBorder = bKeepBorder;
    ApplyStyles();

    UE_LOG(LogWindowTransparency, Log, TEXT("Window transparency enabled (border %s)"), bKeepBorder ? TEXT("kept") : TEXT("removed"));
    return true;
#else
    return false;
#endif
}

void UWindowTransparencyBPFunctionLibrary::DisableWindowTransparency()
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    if (State.Mode == EMode::None || State.Hwnd != FindGameWindow())
    {
        return;
    }
    LeaveCurrentMode();
    ApplyStyles();
    UE_LOG(LogWindowTransparency, Log, TEXT("Window transparency disabled"));
#endif
}

bool UWindowTransparencyBPFunctionLibrary::IsWindowTransparencyEnabled()
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    return State.Mode != EMode::None;
#else
    return false;
#endif
}

bool UWindowTransparencyBPFunctionLibrary::EnableChromaKeyTransparency(int32 R, int32 G, int32 B, bool bKeepBorder)
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    const HWND Hwnd = AcquireGameWindow(TEXT("EnableChromaKeyTransparency"));
    if (!Hwnd || !CheckRendererSettings(false))
    {
        return false;
    }

    LeaveCurrentMode();
    State.Mode = EMode::ChromaKey;
    State.KeyColor = RGB(FMath::Clamp(R, 0, 255), FMath::Clamp(G, 0, 255), FMath::Clamp(B, 0, 255));
    State.bKeepBorder = bKeepBorder;
    ApplyStyles();

    UE_LOG(LogWindowTransparency, Log, TEXT("Chroma key transparency enabled (%d, %d, %d)"), R, G, B);
    return true;
#else
    return false;
#endif
}

void UWindowTransparencyBPFunctionLibrary::DisableChromaKeyTransparency()
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    if (State.Mode == EMode::ChromaKey)
    {
        DisableWindowTransparency();
    }
#endif
}

bool UWindowTransparencyBPFunctionLibrary::SetWindowTopmost(bool bTopmost)
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    if (!AcquireGameWindow(TEXT("SetWindowTopmost")))
    {
        return false;
    }
    State.bTopmost = bTopmost;
    ApplyStyles();
    return true;
#else
    return false;
#endif
}

bool UWindowTransparencyBPFunctionLibrary::SetAsDesktopBackground()
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    const HWND Hwnd = AcquireGameWindow(TEXT("SetAsDesktopBackground"));
    if (!Hwnd)
    {
        return false;
    }
    if (State.bDesktopBackground)
    {
        return true;
    }
    const HWND WorkerW = FindWorkerW();
    if (!WorkerW)
    {
        UE_LOG(LogWindowTransparency, Error, TEXT("SetAsDesktopBackground: WorkerW window not found"));
        return false;
    }

    GetWindowRect(Hwnd, &State.RectBeforeDesktop);
    State.bDesktopBackground = true;
    ApplyStyles();
    if (!SetParent(Hwnd, WorkerW))
    {
        UE_LOG(LogWindowTransparency, Error, TEXT("SetAsDesktopBackground: SetParent failed (error %u)"), uint32(GetLastError()));
        State.bDesktopBackground = false;
        ApplyStyles();
        return false;
    }

    RECT Client = {};
    GetClientRect(WorkerW, &Client);
    SetWindowPos(Hwnd, HWND_BOTTOM, 0, 0, Client.right, Client.bottom, SWP_NOACTIVATE | SWP_SHOWWINDOW);
    UE_LOG(LogWindowTransparency, Log, TEXT("Window set as desktop background"));
    return true;
#else
    return false;
#endif
}

void UWindowTransparencyBPFunctionLibrary::RestoreFromDesktopBackground()
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    if (!State.bDesktopBackground || State.Hwnd != FindGameWindow())
    {
        return;
    }
    SetParent(State.Hwnd, nullptr);
    State.bDesktopBackground = false;
    ApplyStyles();
    const RECT& Rect = State.RectBeforeDesktop;
    SetWindowPos(State.Hwnd, nullptr, Rect.left, Rect.top, Rect.right - Rect.left, Rect.bottom - Rect.top, SWP_NOZORDER | SWP_SHOWWINDOW);
    UE_LOG(LogWindowTransparency, Log, TEXT("Window restored from desktop background"));
#endif
}

bool UWindowTransparencyBPFunctionLibrary::SetClickThrough(bool bEnable)
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    if (!AcquireGameWindow(TEXT("SetClickThrough")))
    {
        return false;
    }
    if (State.bClickThrough != bEnable)
    {
        State.bClickThrough = bEnable;
        ApplyStyles();
    }
    return true;
#else
    return false;
#endif
}

bool UWindowTransparencyBPFunctionLibrary::HasContentUnderMouse(UObject* WorldContextObject)
{
#if WITH_WINDOW_TRANSPARENCY
    using namespace StarcelWindowTransparency;
    const HWND Hwnd = FindGameWindow();
    UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
    APlayerController* PC = World ? GEngine->GetFirstLocalPlayerController(World) : nullptr;
    if (!Hwnd || !PC)
    {
        return false;
    }

    // Ask the OS, not Slate: a click-through window receives no mouse messages.
    POINT Cursor = {};
    RECT Client = {};
    if (!GetCursorPos(&Cursor) || !ScreenToClient(Hwnd, &Cursor) || !GetClientRect(Hwnd, &Client) || !PtInRect(&Client, Cursor))
    {
        return false;
    }
    FHitResult Hit;
    return PC->GetHitResultAtScreenPosition(FVector2D(Cursor.x, Cursor.y), ECC_Visibility, true, Hit);
#else
    return false;
#endif
}
