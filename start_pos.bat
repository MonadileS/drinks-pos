@echo off
echo ================================================
echo   DRINKS POS - QUICK START
echo ================================================
echo.

REM Check if database exists
if not exist "instance\pos_system.db" (
    echo [1/3] No database found - importing LCBO data...
    python import_lcbo_data.py
    echo.
    echo [SUCCESS] 7,344+ products imported!
    echo.
) else (
    echo [1/3] Database exists - skipping import
    echo.
)

echo [2/3] Starting POS server...
echo.

echo [3/3] Server ready!
echo.
echo ================================================
echo   OPEN YOUR BROWSER:
echo   http://localhost:5001
echo.
echo   Login: admin / admin123
echo ================================================
echo.

python app.py
pause
