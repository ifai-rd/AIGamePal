@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== 灵伴 SpiritPal 陪伴程序：安装依赖 ====
where py >nul 2>nul
if errorlevel 1 (
  echo 没找到 Python。请先安装 Python 3.12（https://www.python.org/downloads/ ，安装时勾选 Add to PATH）。
  pause & exit /b 1
)
if not exist .venv (
  py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo 有依赖装失败了。可以先把 config.toml 里 [tts] engine 改成 "sapi"，用 Windows 自带语音。
  pause & exit /b 1
)
echo.
echo ==== 检查环境 ====
python -m spiritpal --check
echo.
echo 装好了！双击 start.bat 启动。
pause
