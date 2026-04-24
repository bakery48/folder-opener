@echo off
echo === フォルダオープナー ビルド ===
pip install pyinstaller
pyinstaller ^
  --noconsole ^
  --onefile ^
  --name "FolderOpener" ^
  --hidden-import win32com.client ^
  --hidden-import win32gui ^
  --hidden-import pythoncom ^
  --hidden-import pystray._win32 ^
  main.py

if %ERRORLEVEL% neq 0 (
    echo ビルド失敗
    pause
    exit /b 1
)

echo.
echo ビルド完了: dist\FolderOpener.exe

REM ---- コード署名 (sign.bat があれば実行) ----
if exist sign.bat (
    echo.
    echo コード署名を実行中...
    call sign.bat
) else (
    echo.
    echo [注意] sign.bat が見つかりません。EXE は署名されていません。
    echo        Windows Smart App Control にブロックされる場合は sign.bat を実行してください。
)

pause
