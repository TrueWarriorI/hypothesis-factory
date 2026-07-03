@echo off
REM Скрипт запуска backend и frontend одной командой.
REM Открывает два отдельных окна консоли: одно для backend на порту 8000,
REM второе для frontend на порту 5173. Каждое окно можно закрыть
REM независимо, не затрагивая второй процесс.
REM
REM Оба процесса запускаются внутри conda-окружения nornickel, поскольку
REM npm установлен именно в это окружение через conda install nodejs,
REM а не в системный PATH.
REM
REM Переменные окружения для backend читаются из файла backend\.env,
REM отдельный ввод команд set перед запуском не требуется.

echo Запуск Фабрики гипотез
echo.

set PROJECT_DIR=%~dp0

REM Поиск установки Anaconda. CONDA_EXE задается системой автоматически
REM при запуске из Anaconda Prompt, что покрывает большинство случаев.
if defined CONDA_EXE (
    set CONDA_BAT=%CONDA_EXE:python.exe=condabin\conda.bat%
) else (
    if exist "%USERPROFILE%\anaconda3\condabin\conda.bat" (
        set CONDA_BAT=%USERPROFILE%\anaconda3\condabin\conda.bat
    ) else if exist "%USERPROFILE%\miniconda3\condabin\conda.bat" (
        set CONDA_BAT=%USERPROFILE%\miniconda3\condabin\conda.bat
    ) else if exist "C:\ProgramData\anaconda3\condabin\conda.bat" (
        set CONDA_BAT=C:\ProgramData\anaconda3\condabin\conda.bat
    ) else (
        echo Не удалось автоматически найти conda.bat.
        echo Откройте этот файл в текстовом редакторе и укажите путь
        echo вручную в переменной CONDA_BAT.
        pause
        exit /b 1
    )
)

echo Используется conda.bat: %CONDA_BAT%
echo.

REM Временный файл для запуска backend. Отдельный файл исключает
REM проблему вложенных кавычек при передаче составной команды
REM напрямую в start cmd /k "...".
set BACKEND_TEMP=%TEMP%\hf_start_backend.bat
echo @echo off > "%BACKEND_TEMP%"
echo call "%CONDA_BAT%" activate nornickel >> "%BACKEND_TEMP%"
echo cd /d "%PROJECT_DIR%backend" >> "%BACKEND_TEMP%"
echo uvicorn app.main:app --reload --port 8000 >> "%BACKEND_TEMP%"

REM Временный файл для запуска frontend. npm доступен только внутри
REM того же conda-окружения nornickel, где он был установлен через
REM conda install nodejs, поэтому активация обязательна и здесь.
set FRONTEND_TEMP=%TEMP%\hf_start_frontend.bat
echo @echo off > "%FRONTEND_TEMP%"
echo call "%CONDA_BAT%" activate nornickel >> "%FRONTEND_TEMP%"
echo cd /d "%PROJECT_DIR%frontend" >> "%FRONTEND_TEMP%"
echo npm run dev >> "%FRONTEND_TEMP%"

echo Запуск backend в отдельном окне...
start "backend" cmd /k "%BACKEND_TEMP%"

echo Ожидание запуска backend перед стартом frontend...
timeout /t 3 /nobreak > nul

echo Запуск frontend в отдельном окне...
start "frontend" cmd /k "%FRONTEND_TEMP%"

echo.
echo Оба сервера запускаются в отдельных окнах.
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://127.0.0.1:5173
echo.
echo Данное окно можно закрыть, серверы продолжат работать
echo в своих отдельных окнах.
