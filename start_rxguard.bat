@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

echo ========================================
echo          RxGuard v1.0 - start lokalny
echo ========================================
echo.

where py >nul 2>&1
if errorlevel 1 goto no_python

if exist ".venv\Scripts\python.exe" goto install_packages

echo Tworzenie srodowiska projektu...
py -3 -m venv .venv
if errorlevel 1 goto venv_failed

:install_packages
echo.
echo Instalowanie lub sprawdzanie bibliotek...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto pip_failed

echo.
echo Uruchamiam RxGuard. Otworzy sie przegladarka.
echo Aby zatrzymac aplikacje, wroc do tego okna i nacisnij Ctrl+C.
echo.
.venv\Scripts\python.exe -m streamlit run app.py

echo.
echo Aplikacja zostala zatrzymana.
pause
goto end

:no_python
echo Nie znaleziono launchera Python o nazwie py.
echo Sprawdz instalacje Pythona i uruchom w CMD: py --version
pause
goto end

:venv_failed
echo Nie udalo sie utworzyc srodowiska Python.
echo Sprawdz dostepne wersje poleceniem: py -0p
pause
goto end

:pip_failed
echo Instalacja bibliotek nie powiodla sie.
echo Sprawdz polaczenie z internetem i skopiuj caly komunikat bledu.
pause
goto end

:end
endlocal
