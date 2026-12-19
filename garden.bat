@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

set "PY="
py -3 -V >nul 2>&1 && set "PY=py -3"
if not defined PY (
  python -V >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo [x] Python not found in PATH. Install Python and retry.
  pause
  exit /b 1
)

:menu
echo.
echo ====================================================
echo   Gardenia Automata - gardens
echo ====================================================
echo   1. New garden (scaffold + npm install)
echo   2. Add image target from sticker image (8th Wall CLI)
echo   3. Register image targets added in Studio (targets.js)
echo   4. Sync core/ into all gardens
echo   5. Check core/ copies did not drift
echo   6. Open garden folder in Explorer
echo   0. Exit
echo.
set "CHOICE="
set /p "CHOICE=Choose: "
if "%CHOICE%"=="1" goto :new_garden
if "%CHOICE%"=="2" goto :add_target
if "%CHOICE%"=="3" goto :register
if "%CHOICE%"=="4" goto :sync
if "%CHOICE%"=="5" goto :check
if "%CHOICE%"=="6" goto :open
if "%CHOICE%"=="0" goto :end
goto :menu

:new_garden
echo.
set "SLUG="
set /p "SLUG=Garden slug (lowercase, dashes, e.g. rudbeckia-hirta): "
if not defined SLUG goto :menu
set "TITLE="
set /p "TITLE=Title (Enter = same as slug): "
if defined TITLE (
  %PY% scripts\new_garden.py "%SLUG%" --title "%TITLE%"
) else (
  %PY% scripts\new_garden.py "%SLUG%"
)
echo.
set "IMG="
set /p "IMG=Sticker image path (drag the file here, Enter = skip): "
if not defined IMG goto :new_done
set "IMG=%IMG:"=%"
set "CROP="
set /p "CROP=Crop left,top,width in pixels (Enter = centered 3:4 default): "
if not defined CROP goto :new_target_default
set "CROP=%CROP:"=%"
%PY% scripts\add_image_target.py "%SLUG%" "%IMG%" --crop "%CROP%"
goto :new_done
:new_target_default
%PY% scripts\add_image_target.py "%SLUG%" "%IMG%"
:new_done
echo.
pause
goto :menu

:add_target
echo.
echo Gardens in gardens\:
dir /b /ad gardens
echo.
set "SLUG="
set /p "SLUG=Garden slug: "
if not defined SLUG goto :menu
set "IMG="
set /p "IMG=Sticker image path (drag the image file here): "
if not defined IMG goto :menu
set "IMG=%IMG:"=%"
set "CROP="
set /p "CROP=Crop left,top,width in pixels (Enter = centered 3:4 default): "
if not defined CROP goto :target_default
set "CROP=%CROP:"=%"
%PY% scripts\add_image_target.py "%SLUG%" "%IMG%" --crop "%CROP%"
goto :target_done
:target_default
%PY% scripts\add_image_target.py "%SLUG%" "%IMG%"
:target_done
echo.
pause
goto :menu

:register
echo.
echo Gardens in gardens\:
dir /b /ad gardens
echo.
set "SLUG="
set /p "SLUG=Garden slug: "
if not defined SLUG goto :menu
%PY% scripts\new_garden.py --register-target "%SLUG%"
echo.
pause
goto :menu

:sync
echo.
%PY% scripts\sync_core.py
echo.
pause
goto :menu

:check
echo.
%PY% scripts\sync_core.py --check
echo.
pause
goto :menu

:open
echo.
echo Gardens in gardens\:
dir /b /ad gardens
echo.
set "SLUG="
set /p "SLUG=Garden slug: "
if not defined SLUG goto :menu
if not exist "gardens\%SLUG%" (
  echo [x] no such folder: gardens\%SLUG%
  pause
  goto :menu
)
explorer "gardens\%SLUG%"
goto :menu

:end
endlocal
