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
echo.
echo ビルド完了: dist\FolderOpener.exe
pause
