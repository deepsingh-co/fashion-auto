@echo off
title Fashion-Auto Studio
cd /d C:\fashion-auto
echo ============================================
echo   Fashion-Auto Studio - Dashboard starting
echo   http://localhost:8765
echo   (band karne ke liye ye window CLOSE karein)
echo ============================================
start "" http://localhost:8765
python -m uvicorn app.main:app --host 0.0.0.0 --port 8765
pause
