@echo off
echo ============================================
echo   RetinAI Biometric Attendance System v2.0
echo ============================================
echo.
echo Starting Flask server...
echo Open browser at: http://127.0.0.1:5000
echo Login: admin / admin123
echo.
cd /d "%~dp0"
python app.py
pause
