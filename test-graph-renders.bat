@echo off
rem Renders the ganja.js style graphs in an empty map and checks the pictures
rem (Content/Scripts/ue_math/test_ga_graph.py). Does not run main.py: the game
rem instance is told, for this process only, to start the tests instead.
rem Exit code 0 = all passed. Pictures: Saved\GraphRenders
setlocal
set "UE=%ProgramFiles%\Epic Games\UE_4.27\Engine\Binaries\Win64\UE4Editor.exe"
set "OUT=%~dp0Saved\GraphRenders\results.txt"
set "GI=[/Script/Starcel9.StarcelGameInstance]"
del "%OUT%" 2>nul
start "" /wait "%UE%" "%~dp0Starcel9.uproject" /Engine/Maps/Entry?game=/Script/Engine.GameModeBase -game -RenderOffScreen -windowed -ResX=320 -ResY=180 -unattended -nopause -nosplash -nosound -log=GraphRenders.log -ini:Game:%GI%:MainPythonModule=ue_math.test_ga_graph,%GI%:MainPythonClass=RenderTests
if not exist "%OUT%" (
    echo The tests did not start, see Saved\Logs\GraphRenders.log
    exit /b 2
)
type "%OUT%"
findstr /b "FAIL" "%OUT%" >nul && exit /b 1
findstr /c:"checks passed" "%OUT%" >nul || exit /b 2
exit /b 0
