@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo 还没安装依赖，先双击 setup.bat
  pause & exit /b 1
)
rem 打开灵伴设置页面。陪伴程序开着时也可以从托盘图标右键「设置…」打开。
.venv\Scripts\python.exe -m spiritpal --settings
