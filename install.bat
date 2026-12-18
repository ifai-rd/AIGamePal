@echo off
chcp 65001 >nul
title 灵伴 SpiritPal 一键安装
rem 先给电脑体检，再一步一步装好（每一步都会先问你）。游戏装在别处：把游戏文件夹拖到这个文件上
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install\install.ps1" -GameDir "%~1"
