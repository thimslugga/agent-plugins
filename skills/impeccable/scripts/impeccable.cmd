@echo off
setlocal
set "arch=x64"
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "arch=arm64"
set "bin=%~dp0bin\windows-%arch%\impeccable.exe"
if not exist "%bin%" (
  echo Local-edition engine missing. Read the project files directly or build the local edition. 1>&2
  exit /b 1
)
"%bin%" %*
exit /b %errorlevel%
