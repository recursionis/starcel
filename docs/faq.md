# FAQ

## Does it run on Linux or Mac?

Not yet. Unreal, Python and UnrealEnginePython all support Linux and macOS, so a port is possible but untested. Pull requests are welcome.

## Is it stable?

Not yet. A stable release is planned.

## Can I use a newer Python or Unreal Engine 5?

Starcel needs Python 3.9 and UE 4.27.2. Python's C API changed in 3.10 and UnrealEnginePython needs work for UE 5, so upgrading is a project of its own. `system_tools/interop.py` (untested) can call a newer Python from Starcel, slowly.

## Can I make a 2D UI?

It isn't recommended. Build the UI from 3D objects; the screen attached to each pawn's camera can show them flat. If you need 2D, UnrealEnginePython supports Qt through Slate, and Tkinter or Qt work in a separate window.

## AR and VR?

AR glasses and glove hand tracking are in development. If you drive the player with an AR/VR quaternion, check that the quaternion conventions match; Unreal is left-handed with Z up.

## Is it safe?

Local use is as safe as running Python locally. On servers, use a whitelist. See [Servers](advanced/servers.md).

## Where do I get help?

- Python: r/LearnPython, YouTube and Python forums
- Unreal: YouTube, Unreal's Discord and forum
- Starcel: [Discord](https://discord.gg/nAfm6knz) and [GitHub issues](https://github.com/recursionis/starcel/issues)

## Why Unreal?

Unreal's renderer is excellent and fast, and the Python bindings make it quick to script. Unity, Panda3D, UPBGE and NVIDIA Omniverse were tried and didn't have what Starcel needs.

## Where does the name come from?

`*` is the wildcard that can mean anything, Starcel runs in the cells of a spreadsheet, and "cel" is for acceleration. Also: you are a star.

![Dimension selector](assets/DimSelectorOverride.png)
