@echo off
setlocal
pushd "%~dp0" || goto folder
if not exist "curator.py" goto missing
if not exist "editorial.py" goto missing
if not exist "grouping.py" goto missing
if not exist "copy.json" goto missing
set "runner=py -3"
py -3 -I -B -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto start
set "runner=python"
python -I -B -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1
if not errorlevel 1 goto start
echo Install Python 3.10 or newer from https://www.python.org/downloads/windows/
echo Enable the Python launcher or add Python to PATH, then reopen Start.cmd.
goto failed

:start
echo Profile Curator ^| Review public GitHub projects
echo Keep this window open. If the browser does not open, copy the link below.
echo Select End review in the browser to finish. Nothing is published.
%runner% -B curator.py --open
if errorlevel 1 goto stopped
popd
exit /b 0

:stopped
echo Review stopped. Check the message above. If GitHub is unavailable, retry later.
goto failed
:missing
echo Keep Start.cmd beside curator.py, editorial.py, grouping.py and copy.json.
:failed
popd
goto close
:folder
echo Cannot open the Profile Curator folder.
:close
pause
exit /b 1
