@echo off
REM ================================================================
REM  누구나 실행 가능한 단일 exe 로 빌드
REM  결과물: dist\sugang_macro.exe
REM ================================================================
chcp 65001 >nul

echo [1/2] 의존성 설치...
python -m pip install -r requirements.txt pyinstaller

echo [2/2] exe 빌드...
python -m PyInstaller --onefile --console --name sugang_macro sugang_macro.py

echo.
echo 완료: dist\sugang_macro.exe
pause
