@echo off
rem ---------------------------------------------------------------------------
rem  Start the local offline AI model server (llama.cpp) for all five apps.
rem  Runs entirely on this PC: http://127.0.0.1:8080  (no internet, no API key).
rem
rem  Defaults (override with environment variables if yours live elsewhere):
rem    LLAMA_SERVER = %USERPROFILE%\ai\llama.cpp\llama-server.exe
rem    AI_MODEL     = %USERPROFILE%\ai\models\qwen2.5-1.5b-instruct-q4_k_m.gguf
rem    AI_PORT      = 8080
rem    AI_THREADS   = NUMBER_OF_PROCESSORS - 2  (at least 4)
rem ---------------------------------------------------------------------------
setlocal

set "SERVER=%LLAMA_SERVER%"
if "%SERVER%"=="" set "SERVER=%USERPROFILE%\ai\llama.cpp\llama-server.exe"

set "MODEL=%AI_MODEL%"
if "%MODEL%"=="" set "MODEL=%USERPROFILE%\ai\models\qwen2.5-1.5b-instruct-q4_k_m.gguf"

set "PORT=%AI_PORT%"
if "%PORT%"=="" set "PORT=8080"

set "THREADS=%AI_THREADS%"
if "%THREADS%"=="" (
  set /a THREADS=%NUMBER_OF_PROCESSORS% - 2
  if %THREADS% LSS 4 set "THREADS=4"
)

if not exist "%SERVER%" (
  echo [x] llama-server.exe was not found at:
  echo     %SERVER%
  echo.
  echo     Download the Windows CPU build from:
  echo     https://github.com/ggml-org/llama.cpp/releases
  echo     Unpack it into "%USERPROFILE%\ai\llama.cpp" or set LLAMA_SERVER.
  exit /b 1
)

if not exist "%MODEL%" (
  echo [x] The model file was not found at:
  echo     %MODEL%
  echo.
  echo     Download qwen2.5-1.5b-instruct-q4_k_m.gguf from:
  echo     https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF
  echo     Save it in "%USERPROFILE%\ai\models" or set AI_MODEL.
  exit /b 1
)

echo Local AI starting on http://127.0.0.1:%PORT%  ^(%THREADS% threads^)
echo Model: %MODEL%
echo Press Ctrl+C to stop.
echo.

"%SERVER%" -m "%MODEL%" --host 127.0.0.1 --port %PORT% -c 4096 -t %THREADS% -b 512 -ub 512 -np 1 --no-webui
