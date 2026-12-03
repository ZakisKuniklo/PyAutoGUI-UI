@echo off
setlocal EnableExtensions EnableDelayedExpansion

set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

set "CHECK_ONLY=0"
set "USE_CONSOLE=0"
set "APP_ARGS="

:parse_args
if "%~1"=="" goto :after_args
if /I "%~1"=="--check-only" (
    set "CHECK_ONLY=1"
    shift
    goto :parse_args
)
if /I "%~1"=="--console" (
    set "USE_CONSOLE=1"
    shift
    goto :parse_args
)
set "APP_ARGS=!APP_ARGS! "%~1""
shift
goto :parse_args
:after_args

set "PYTHON_EXE="
set "PYTHONW_EXE="
set "USE_PY_LAUNCHER=0"

rem 1. Prioriza virtualenv local (.venv ou venv)
if exist "%APP_DIR%.venv\Scripts\python.exe" (
    call :try_python "%APP_DIR%.venv\Scripts\python.exe"
)
if not defined PYTHON_EXE if exist "%APP_DIR%venv\Scripts\python.exe" (
    call :try_python "%APP_DIR%venv\Scripts\python.exe"
)

rem 2. Tenta python no PATH (ignora stub quebrado da Microsoft Store)
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where python 2^>nul') do (
        if not defined PYTHON_EXE call :try_python "%%P"
    )
)

rem 3. Tenta Python Install Manager (%LOCALAPPDATA%\Python\pythoncore-*)
if not defined PYTHON_EXE (
    for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-*") do (
        if not defined PYTHON_EXE if exist "%%~fD\python.exe" (
            call :try_python "%%~fD\python.exe"
        )
    )
)

rem 4. Tenta instalacoes padrao do Python no Windows
if not defined PYTHON_EXE (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
        if not defined PYTHON_EXE if exist "%%~fD\python.exe" (
            call :try_python "%%~fD\python.exe"
        )
    )
)
if not defined PYTHON_EXE (
    for /d %%D in ("C:\Python3*") do (
        if not defined PYTHON_EXE if exist "%%~fD\python.exe" (
            call :try_python "%%~fD\python.exe"
        )
    )
)

rem 5. Fallback para o launcher py -3
if not defined PYTHON_EXE (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PYTHON_EXE=py"
        set "USE_PY_LAUNCHER=1"
    )
)

if not defined PYTHON_EXE (
    echo [ERRO] Python 3.10+ nao encontrado neste computador.
    echo Instale o Python em https://www.python.org/downloads/ marcando "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

rem Localiza pythonw correspondente para abrir sem janela de console
if "%USE_PY_LAUNCHER%"=="1" (
    set "PYTHONW_EXE=pyw"
) else (
    for %%F in ("%PYTHON_EXE%") do set "PY_DIR=%%~dpF"
    if exist "!PY_DIR!pythonw.exe" (
        set "PYTHONW_EXE=!PY_DIR!pythonw.exe"
    ) else (
        set "PYTHONW_EXE=%PYTHON_EXE%"
    )
)

rem Verifica dependencias (tkinter, pyautogui, openpyxl)
if "%USE_PY_LAUNCHER%"=="1" (
    py -3 -c "import tkinter, pyautogui, openpyxl" >nul 2>&1
) else (
    "%PYTHON_EXE%" -c "import tkinter, pyautogui, openpyxl" >nul 2>&1
)

if errorlevel 1 (
    echo [INFO] Dependencias ausentes detectadas. Instalando requirements.txt...
    if "%USE_PY_LAUNCHER%"=="1" (
        py -3 -m pip install -r "%APP_DIR%requirements.txt"
    ) else (
        "%PYTHON_EXE%" -m pip install -r "%APP_DIR%requirements.txt"
    )
    if errorlevel 1 (
        echo.
        echo [ERRO] Falha ao instalar dependencias. Verifique sua conexao e tente:
        echo        pip install -r requirements.txt
        pause
        exit /b 1
    )
)

if "%CHECK_ONLY%"=="1" (
    echo [OK] Python: %PYTHON_EXE%
    echo [OK] PythonW: %PYTHONW_EXE%
    exit /b 0
)

if "%USE_CONSOLE%"=="1" (
    if "%USE_PY_LAUNCHER%"=="1" (
        py -3 "%APP_DIR%main.py" %APP_ARGS%
    ) else (
        "%PYTHON_EXE%" "%APP_DIR%main.py" %APP_ARGS%
    )
    exit /b %errorlevel%
)

if "%USE_PY_LAUNCHER%"=="1" (
    start "" pyw -3 "%APP_DIR%main.py" %APP_ARGS%
) else (
    start "" "%PYTHONW_EXE%" "%APP_DIR%main.py" %APP_ARGS%
)
exit /b 0

:try_python
"%~1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_EXE=%~1"
)
exit /b 0
