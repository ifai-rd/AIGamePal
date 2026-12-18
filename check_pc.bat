@echo off
chcp 65001 >nul
title 灵伴 SpiritPal 电脑体检
rem 只看不改：显卡、内存、硬盘、网络、游戏和 mod 装没装好，结果存到 install-report.txt
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install\install.ps1" -CheckOnly -GameDir "%~1"
pause
