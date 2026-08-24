@echo off
title 5inch FDD test
cls
echo ==========================================================
echo   5インチFDD  通電 / ドライブ選択  切り分けテスト
echo ==========================================================
echo.
echo  これから約40秒、ドライブを叩き続けます。
echo.
echo  【 見る 】ドライブ前面の LED が 点灯・点滅するか
echo  【 聴く 】スピンドルモーターの回転音がするか
echo  【 触る 】ドライブ本体に手を当てて振動があるか
echo.
echo  ※ フロッピーは入れなくてOKです。
echo.
pause
echo.
set "GWDIR="
if exist "%~dp0gw.exe" set "GWDIR=%~dp0."
if not defined GWDIR for /d %%D in ("%~dp0greaseweazle-*") do if exist "%%~fD\gw.exe" set "GWDIR=%%~fD"
if not defined GWDIR goto NOGW
cd /d "%GWDIR%"
for /L %%i in (1,1,8) do call :ROUND %%i
goto :DONE

:ROUND
echo   [%1/8] drive=0 1 2 a b を順に選択中...
gw.exe rpm --drive=0 >nul 2>&1
gw.exe rpm --drive=1 >nul 2>&1
gw.exe rpm --drive=2 >nul 2>&1
gw.exe rpm --drive=a >nul 2>&1
gw.exe rpm --drive=b >nul 2>&1
goto :eof

:DONE
echo.
echo ==========================================================
echo   結果の見かた
echo ==========================================================
echo.
echo  LEDが光った / 音がした / 振動した
echo     = 電源OK・ドライブ選択も届いている。
echo       残る原因は STEP / TRK00 信号 か ヘッド位置。
echo.
echo  まったく無反応だった
echo     = 電源が来ていない か、選択信号が届いていない。
echo       ACアダプタ・Molex・VCジャンパ・Straight設定を再確認。
echo.
pause
exit /b

:NOGW
echo.
echo  [NG] gw.exe が見つかりません。
echo       このフォルダに greaseweazle-*\gw.exe があるか確認してください。
echo       （ドライブが無反応なのではありません）
echo.
pause
