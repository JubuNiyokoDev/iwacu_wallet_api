@echo off
echo ========================================
echo   IwacuWallet - Demarrage Complet
echo ========================================
echo.

REM Activer l'environnement virtuel si il existe
if exist venv\Scripts\activate.bat (
    echo Activation environnement virtuel...
    call venv\Scripts\activate.bat
)

echo.
echo Demarrage des services...
echo.

REM Démarrer Django dans un nouveau terminal
start "Django Server" cmd /k "python manage.py runserver 0.0.0.0:8000"
timeout /t 3 /nobreak >nul

REM Démarrer Celery Worker dans un nouveau terminal
start "Celery Worker" cmd /k "celery -A iwacutechapi worker -l info --pool=solo"
timeout /t 3 /nobreak >nul

REM Démarrer Celery Beat dans un nouveau terminal
start "Celery Beat" cmd /k "celery -A iwacutechapi beat -l info"

echo.
echo ========================================
echo   Tous les services sont demarres!
echo ========================================
echo.
echo Django Server: http://localhost:8000
echo Celery Worker: Synchronisation automatique active
echo Celery Beat: Verification transactions active
echo.
echo Appuyez sur une touche pour fermer cette fenetre...
pause >nul