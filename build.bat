@echo off
echo === フォルダオープナー ビルド ===
pip install pyinstaller
pyinstaller ^
  --noconsole ^
  --onefile ^
  --name "FolderOpener" ^
  main.py
echo.
echo ビルド完了: dist\FolderOpener.exe
pause
