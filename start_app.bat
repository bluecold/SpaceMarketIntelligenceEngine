@echo off
title Space Sentiment Index
cd /d "%~dp0"

echo ============================================
echo   Space Sentiment Index (SMIE)
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] No se encontro Python en el PATH.
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo [AVISO] No se encontro frontend\dist\index.html.
    echo Compilando el frontend...
    pushd frontend
    call npm run build
    if errorlevel 1 (
        popd
        echo [ERROR] Fallo la compilacion del frontend.
        pause
        exit /b 1
    )
    popd
    echo.
)

echo Iniciando servidor en http://127.0.0.1:8000 ...
echo Presiona Ctrl+C para detener la aplicacion.
echo.

start "" /b cmd /c "timeout /t 3 /nobreak >nul && start http://127.0.0.1:8000"

python -m app.main

echo.
pause
