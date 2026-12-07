@echo off
setlocal EnableExtensions EnableDelayedExpansion
title AI Engineering Design Assistant

rem ---------------------------------------------------------------------------
rem  Starts the backend (FastAPI, port 8000) and the frontend (Next.js, 3000)
rem  in their own windows, waits for the API, then opens the browser.
rem
rem  Safe to double-click. On a fresh checkout it installs dependencies first.
rem ---------------------------------------------------------------------------

set "ROOT=%~dp0"
set "BACKEND=%ROOT%backend"
set "FRONTEND=%ROOT%frontend"
set "VENV_PY=%BACKEND%\.venv\Scripts\python.exe"

echo ===========================================
echo   AI Engineering Design Assistant
echo ===========================================
echo.

rem --- Backend dependencies --------------------------------------------------
if not exist "%VENV_PY%" (
    echo [setup] Creating the Python virtual environment...
    python -m venv "%BACKEND%\.venv"
    if errorlevel 1 (
        echo [error] Could not create the virtual environment.
        echo         Check that Python 3.12+ is installed and on your PATH.
        goto :fail
    )
    echo [setup] Installing backend packages...
    "%VENV_PY%" -m pip install --quiet -r "%BACKEND%\requirements.txt"
    if errorlevel 1 (
        echo [error] Backend package installation failed.
        goto :fail
    )
)

rem --- CAD kernel --------------------------------------------------------------
rem  A venv created before Goal 2 has no Open CASCADE bindings. The app would
rem  still start, but geometry analysis would be unavailable, so bring the
rem  environment up to date with requirements.txt.
"%VENV_PY%" -c "import OCP" >nul 2>&1
if errorlevel 1 (
    echo [setup] Installing the CAD geometry engine ^(Open CASCADE, ~130 MB^)...
    "%VENV_PY%" -m pip install --quiet -r "%BACKEND%\requirements.txt"
    if errorlevel 1 (
        echo [warn]  CAD engine install failed. The app will start, but geometry
        echo         analysis will show as unavailable until it is installed.
    )
)

rem --- Frontend dependencies -------------------------------------------------
if not exist "%FRONTEND%\node_modules" (
    echo [setup] Installing frontend packages. This can take a few minutes...
    pushd "%FRONTEND%"
    call npm install --no-audit --no-fund
    set "NPM_RC=!errorlevel!"
    popd
    if not "!NPM_RC!"=="0" (
        echo [error] Frontend package installation failed.
        echo         If this repeats, pause OneDrive sync and try again.
        goto :fail
    )
)

rem --- Launch ----------------------------------------------------------------
rem  Each server gets its own window so its log stays readable and Ctrl+C
rem  stops only that one.
echo [start] Backend   http://localhost:8000
start "AIEDA backend" /d "%BACKEND%" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"

echo [start] Frontend  http://localhost:3000
start "AIEDA frontend" /d "%FRONTEND%" cmd /k "npm run dev"

rem --- Wait for the API so the app does not open showing "API offline" -------
echo.
echo [wait] Waiting for the API to answer...
set /a TRIES=0

:waitloop
curl -s -o nul http://127.0.0.1:8000/api/v1/health
if not errorlevel 1 goto ready
set /a TRIES+=1
if %TRIES% geq 40 goto slow
timeout /t 1 /nobreak >nul
goto waitloop

:ready
echo [ok]   API is up.
goto openapp

:slow
echo [warn] The API did not answer within 40 seconds.
echo        Check the "AIEDA backend" window for the reason.

:openapp
start "" http://localhost:3000
echo.
echo Both servers are running in their own windows.
echo Close those windows (or press Ctrl+C in them) to stop the app.
echo.
echo Keep the browser window focused - animations and the 3D viewport
echo only run while the window has focus.
echo.
pause
exit /b 0

:fail
echo.
pause
exit /b 1
