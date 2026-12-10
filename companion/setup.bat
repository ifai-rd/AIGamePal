@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== 灵伴 SpiritPal 陪伴程序：安装 ====
echo.

rem ---- 1. Python 3.12：没有就用 Windows 自带的 winget 装
where py >nul 2>nul
if errorlevel 1 (
  echo 没找到 Python，正在用 winget 自动安装 Python 3.12（约 30MB）……
  where winget >nul 2>nul
  if errorlevel 1 (
    echo 这台电脑没有 winget。请手动安装 Python 3.12：https://www.python.org/downloads/ （安装时勾选 Add python.exe to PATH）
    pause & exit /b 1
  )
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python 装好了。请关掉这个窗口，再双击一次 setup.bat（新装的 Python 要重新打开窗口才认得到）。
  pause & exit /b 0
)

rem ---- 2. 依赖
if not exist .venv (
  py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo 有依赖装失败了。国内网络可以先执行：setx PIP_INDEX_URL https://mirrors.cloud.tencent.com/pypi/simple
  echo 然后关掉窗口重新双击 setup.bat。实在不行，把 config.toml 里 [tts] engine 改成 "sapi"，用 Windows 自带语音。
  pause & exit /b 1
)

rem ---- 3. Ollama（本地大模型）：没有就问一下要不要自动装
where ollama >nul 2>nul
if errorlevel 1 (
  echo.
  echo 没找到 Ollama（跑本地大模型用的）。
  choice /c YN /m "现在用 winget 自动安装吗"
  if not errorlevel 2 (
    winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
    echo Ollama 装好后会在后台运行。请关掉这个窗口，再双击一次 setup.bat，继续下载模型。
    pause & exit /b 0
  )
) else (
  rem 默认模型没下载就问一下（约 3.4GB）
  ollama list 2>nul | findstr /i /c:"qwen3.5:4b" >nul
  if errorlevel 1 (
    echo.
    echo 还没有默认大模型 qwen3.5:4b（约 3.4GB，12GB 显存的显卡边玩边聊最稳）。
    choice /c YN /m "现在下载吗"
    if not errorlevel 2 ollama pull qwen3.5:4b
  )
)

echo.
echo ==== 检查环境 ====
python -m spiritpal --check
echo.
echo 装好了！双击 start.bat 启动；想换形象、声音、性格，双击 settings.bat。
pause
