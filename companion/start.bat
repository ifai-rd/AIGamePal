@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo 还没安装依赖，先双击 setup.bat
  pause & exit /b 1
)
rem 用 python.exe 可以看到日志窗口；不想要黑窗口就把下面一行的 python 改成 pythonw
.venv\Scripts\python.exe -m spiritpal
