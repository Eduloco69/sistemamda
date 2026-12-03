@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "DIAS=30"
set "CARPETA=%~dp0..\logs"
set "SIMULAR=0"

:leer_parametros
if "%~1"=="" goto validar
if /I "%~1"=="/SIMULAR" (
    set "SIMULAR=1"
) else (
    echo %~1| findstr /R "^[0-9][0-9]*$" >nul
    if !errorlevel! EQU 0 (
        set "DIAS=%~1"
    ) else (
        set "CARPETA=%~1"
    )
)
shift
goto leer_parametros

:validar
if %DIAS% LSS 1 (
    echo [ERROR] Los dias deben ser 1 o mas.
    exit /b 1
)

if not exist "%CARPETA%\" (
    echo [ERROR] No existe la carpeta: %CARPETA%
    exit /b 1
)

for %%I in ("%CARPETA%") do set "CARPETA=%%~fI"

echo ============================================================
echo  Limpieza de logs
echo  Carpeta : %CARPETA%
echo  Elimina : archivos .log con %DIAS% dias o mas de antiguedad
if "%SIMULAR%"=="1" echo  Modo    : SIMULACION (no se borra nada)
echo ============================================================

set "TOTAL=0"
for /f "delims=" %%F in ('forfiles /p "%CARPETA%" /s /m *.log /d -%DIAS% /c "cmd /c echo @path" 2^>nul') do (
    set /a TOTAL+=1
    if "%SIMULAR%"=="1" (
        echo [SIMULAR] %%~F
    ) else (
        del /f /q "%%~F" >nul 2>&1
        if exist "%%~F" (
            echo [ERROR]   No se pudo eliminar %%~F
        ) else (
            echo [BORRADO] %%~F
        )
    )
)

if %TOTAL% EQU 0 (
    echo No hay logs con %DIAS% dias o mas de antiguedad.
) else (
    if "%SIMULAR%"=="1" (
        echo Total que se eliminaria: %TOTAL% archivo^(s^)
    ) else (
        echo Total procesados: %TOTAL% archivo^(s^)
    )
)

endlocal
exit /b 0
