@echo off
REM ============================================================
REM  FolderOpener コード署名スクリプト
REM
REM  【Smart App Control について】
REM  Windows 11 の Smart App Control (SAC) は署名なし EXE を
REM  問答無用でブロックします。回避策は 2 つ:
REM
REM  [個人利用の場合 — 推奨]
REM    Windowsセキュリティ → アプリとブラウザーのコントロール
REM    → スマート アプリ コントロールの設定 → オフ
REM    ※ 自己署名では SAC はバイパスできません
REM
REM  [配布する場合]
REM    信頼された CA から EV コード署名証明書を購入して署名
REM    DigiCert / Sectigo 等 (年間 $300〜500 程度)
REM
REM  このスクリプトは「自己署名証明書」で署名します。
REM  → SmartScreen の「詳細情報→実行」が使えるようになります
REM  → SAC がオンの場合は依然ブロックされます
REM ============================================================

set EXE=dist\FolderOpener.exe
set CERT_NAME=FolderOpenerSelfSign
set PFX=FolderOpener_self.pfx
set PFX_PASS=folderopener_temp

if not exist "%EXE%" (
    echo エラー: %EXE% が見つかりません。先に build.bat を実行してください。
    pause
    exit /b 1
)

REM signtool.exe のパスを探す
set SIGNTOOL=
for /f "delims=" %%i in ('where signtool 2^>nul') do set SIGNTOOL=%%i
if not defined SIGNTOOL (
    for /f "delims=" %%i in ('dir /b /s "C:\Program Files (x86)\Windows Kits\10\bin\*\x64\signtool.exe" 2^>nul') do set SIGNTOOL=%%i
)
if not defined SIGNTOOL (
    echo エラー: signtool.exe が見つかりません。
    echo Windows SDK をインストールしてください:
    echo   https://developer.microsoft.com/ja-jp/windows/downloads/windows-sdk/
    pause
    exit /b 1
)
echo signtool: %SIGNTOOL%

REM 自己署名証明書を作成 (なければ)
if not exist "%PFX%" (
    echo 自己署名証明書を作成中...
    powershell -NoProfile -Command ^
        "$cert = New-SelfSignedCertificate -Subject 'CN=%CERT_NAME%' -Type CodeSigningCert -CertStoreLocation Cert:\CurrentUser\My -NotAfter (Get-Date).AddYears(5); $pw = ConvertTo-SecureString '%PFX_PASS%' -AsPlainText -Force; Export-PfxCertificate -Cert $cert -FilePath '%PFX%' -Password $pw | Out-Null; Write-Host '証明書を作成しました: %PFX%'"
    if %ERRORLEVEL% neq 0 (
        echo 証明書の作成に失敗しました。
        pause
        exit /b 1
    )
)

REM EXE に署名
echo 署名中: %EXE%
"%SIGNTOOL%" sign /fd SHA256 /p "%PFX_PASS%" /f "%PFX%" /t http://timestamp.digicert.com "%EXE%"

if %ERRORLEVEL% neq 0 (
    echo 署名に失敗しました。
    pause
    exit /b 1
)

echo.
echo 署名完了。SmartScreen の「詳細情報→実行」で起動できます。
echo SAC がオンの場合は上記コメントの手順でオフにしてください。
pause
