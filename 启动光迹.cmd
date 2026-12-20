@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "LP_HOME=%LIGHTPATH_HOME%"
if not defined LP_HOME if defined CODEX_HOME set "LP_HOME=%CODEX_HOME%\runtimes\lightpath-video"
if not defined LP_HOME set "LP_HOME=%USERPROFILE%\.codex\runtimes\lightpath-video"
if exist "%LP_HOME%\Scripts\python.exe" goto private
py -3.12 -V >nul 2>&1
if not errorlevel 1 goto py312
py -3 -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto py3
python -c "import sys;sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto normal
echo 未找到 Python 3.11 或更新版本。可以先看本地演示，编辑时推荐安装 Python 3.12。
if "%~1"=="" if exist "%~dp0START.html" start "" "%~dp0START.html"
if "%~1"=="" pause
exit /b 1
:private
"%LP_HOME%\Scripts\python.exe" -B -X utf8 "%~dp0start.py" %*
goto done
:py312
py -3.12 -B -X utf8 "%~dp0start.py" %*
goto done
:py3
py -3 -B -X utf8 "%~dp0start.py" %*
goto done
:normal
python -B -X utf8 "%~dp0start.py" %*
:done
set "LP_CODE=%errorlevel%"
if not "%LP_CODE%"=="0" if "%~1"=="" pause
exit /b %LP_CODE%
