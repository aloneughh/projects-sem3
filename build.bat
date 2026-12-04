@echo off
cd /d "%~dp0"
echo Building Smart Traffic Intersection Controller...

where g++ >nul 2>&1
if %errorlevel%==0 (
g++ -std=c++17 -O2 SmartTraffic.cpp -o SmartTraffic.exe -lgdi32 -luser32
if %errorlevel%==0 (
echo [SUCCESS] Built SmartTraffic.exe using g++!
echo Run SmartTraffic.exe for GUI, or "SmartTraffic.exe --interactive" for Console Mode.
pause
exit /b 0
)
)

where cl >nul 2>&1
if %errorlevel%==0 (
cl /std:c++17 /O2 /EHsc SmartTraffic.cpp user32.lib gdi32.lib /Fe:SmartTraffic.exe
if %errorlevel%==0 (
echo [SUCCESS] Built SmartTraffic.exe using MSVC!
pause
exit /b 0
)
)

echo [ERROR] No C++ compiler (g++ or cl) found in PATH!
echo Please install MinGW-w64 or open SmartTraffic.cpp in Visual Studio / CodeBlocks.
pause
exit /b 1
