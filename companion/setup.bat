@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== 灵伴 SpiritPal 陪伴程序：安装依赖 ====
where py >nul 2>nul
if errorlevel 1 (
  echo 没找到 Python 3.12。
  where winget >nul 2>nul
  if errorlevel 1 goto :nopython
  choice /c YN /m "要我用 Windows 自带的 winget 自动安装 Python 3.12 吗（约 30MB）"
  if errorlevel 2 goto :nopython
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  if errorlevel 1 goto :nopython
  echo.
  echo Python 装好了。请关掉这个窗口，再双击一次 setup.bat 继续。
  pause & exit /b 0
)
if not exist .venv (
  py -3.12 -m venv .venv 2>nul || py -3.11 -m venv .venv 2>nul || py -3 -m venv .venv
)
call .venv\Scripts\activate.bat

rem 挑下载快的源：国内网络 PyPI 官方经常超时，腾讯云镜像快很多。玩家自己设了 PIP_INDEX_URL 就用他的。
if not defined PIP_INDEX_URL (
  for /f %%i in ('powershell -NoProfile -NonInteractive -InputFormat None -Command "$u=@('https://pypi.org/simple/','https://mirrors.cloud.tencent.com/pypi/simple/'); $best=$u[0]; $t=99; foreach($x in $u){ $s=[Diagnostics.Stopwatch]::StartNew(); try { Invoke-WebRequest ($x+'pip/') -UseBasicParsing -TimeoutSec 6 | Out-Null; if($s.Elapsed.TotalSeconds -lt $t){$t=$s.Elapsed.TotalSeconds; $best=$x} } catch {} }; $best"') do set "PIP_INDEX_URL=%%i"
)
echo 下载源：%PIP_INDEX_URL%
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo 有依赖装失败了。可以先把 config.toml 里 [tts] engine 改成 "sapi"，用 Windows 自带语音。
  if not defined SPIRITPAL_NO_PAUSE pause
  exit /b 1
)
rem 要下载的大模型：一键安装（install.bat）按显卡挑好了放在 SPIRITPAL_MODEL 里；none = 省显卡模式，不下载
if not defined SPIRITPAL_MODEL set "SPIRITPAL_MODEL=qwen3.5:4b"
if /i "%SPIRITPAL_MODEL%"=="none" goto :check
rem 有 Ollama 但还没下载默认大模型：问一下要不要下（Ollama 的模型仓库国内能直接连）
where ollama >nul 2>nul
if not errorlevel 1 (
  ollama list 2>nul | findstr /i /c:"%SPIRITPAL_MODEL%" >nul
  if errorlevel 1 (
    echo.
    echo 还没有大模型 %SPIRITPAL_MODEL%（4b 约 3.4GB，12GB 显存的显卡边玩边聊最稳）。
    choice /c YN /m "现在下载吗"
    if not errorlevel 2 ollama pull %SPIRITPAL_MODEL%
  )
)
echo.
:check
echo ==== 检查环境 ====
python -m spiritpal --check
echo.
echo 装好了！双击 start.bat 启动；想换形象、声音、性格，双击 settings.bat。
if not defined SPIRITPAL_NO_PAUSE pause
exit /b 0

:nopython
echo 请先手动安装 Python 3.12：https://www.python.org/downloads/
echo 国内打不开就用镜像：https://registry.npmmirror.com/binary.html?path=python/3.12.10/ 下载 python-3.12.10-amd64.exe
echo 安装时一定要勾选 Add python.exe to PATH，装完再双击 setup.bat。
pause & exit /b 1
