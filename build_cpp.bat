@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0backend"

echo Installing pybind11...
pip install pybind11

echo Finding Python paths...
for /f "delims=" %%i in ('python -c "import sysconfig; print(sysconfig.get_path('include'))"') do set PYTHON_INCLUDE=%%i

echo Python include: %PYTHON_INCLUDE%

echo Compiling cpp_algorithms.cpp...
g++ -O3 -shared -std=c++17 -fPIC -I"%PYTHON_INCLUDE%" cpp_algorithms.cpp -o cpp_algorithms.pyd -lpython3.14

if errorlevel 1 (
    echo Build failed!
    exit /b 1
)

echo Build successful! Output: cpp_algorithms.pyd
endlocal