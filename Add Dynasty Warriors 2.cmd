@echo off
rem Makes the Dynasty Warriors 2 battlefields and Blue from your own Dynasty Warriors 2 disc image (USA, .iso or .bin).
rem Run Install.cmd first. Then drop the image on this file, or start it and paste the image's path.
setlocal
title DW3XL test version - Dynasty Warriors 2
set "IMAGE=%~1"
if not exist "%~dp0kit\local_env.cmd" goto :not_installed
if not exist "%~dp0kit\disc_path.txt" goto :not_installed
call "%~dp0kit\local_env.cmd"
if not defined IMAGE set /p "IMAGE=Path of your Dynasty Warriors 2 disc image: "
if not defined IMAGE goto :failed
set "IMAGE=%IMAGE:"=%"
if not exist "%IMAGE%" goto :no_image
set "PYTHONPATH=%~dp0tools\dw2-python"
"%DW3_PY%" -c "import numpy, PIL" >nul 2>nul
if not errorlevel 1 goto :make
echo This needs two free Python packages, numpy and Pillow (about 30 MB). They go into this folder only.
choice /c YN /m "Download them now from pypi.org"
if errorlevel 2 goto :failed
"%DW3_PY%" -m pip install --quiet --disable-pip-version-check --target "%~dp0tools\dw2-python" numpy pillow || goto :failed
:make
"%DW3_PY%" -W ignore "%~dp0dw3xl\dw2\make.py" "%IMAGE%" || goto :failed
echo.
echo Done. The battlefields are the last eight rows of FREE MODE, XTREME. Start Play.cmd.
if "%~2"=="" pause
exit /b 0

:not_installed
echo Run Install.cmd first: the Dynasty Warriors 3: Xtreme Legends disc is needed too.
goto :failed
:no_image
echo There is no file with that name.
:failed
echo Not finished. The game works without this, as the normal version does.
if "%~2"=="" pause
exit /b 1
