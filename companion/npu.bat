@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem 中文 Windows 默认按 GBK 读写文件，optimum 读模型的 config.json 会报错：统一用 UTF-8
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
echo ==== 英特尔 NPU 加速：安装组件、准备模型 ====
echo 只有英特尔 Core Ultra 处理器有 NPU（任务管理器 - 性能 里能看到“NPU”）。
echo 没有 NPU 也能装，只是开关不起作用。全程大约 10~30 分钟，大部分时间在下载和转换模型。
echo.
if not exist .venv\Scripts\python.exe (
  echo 还没装陪伴程序：先双击 setup.bat。
  pause & exit /b 1
)
call .venv\Scripts\activate.bat
if not defined PIP_INDEX_URL (
  for /f %%i in ('powershell -NoProfile -NonInteractive -InputFormat None -Command "$u=@('https://pypi.org/simple/','https://mirrors.cloud.tencent.com/pypi/simple/'); $best=$u[0]; $t=99; foreach($x in $u){ $s=[Diagnostics.Stopwatch]::StartNew(); try { Invoke-WebRequest ($x+'pip/') -UseBasicParsing -TimeoutSec 6 | Out-Null; if($s.Elapsed.TotalSeconds -lt $t){$t=$s.Elapsed.TotalSeconds; $best=$x} } catch {} }; $best"') do set "PIP_INDEX_URL=%%i"
)
echo 下载源：%PIP_INDEX_URL%
pip install -r requirements-npu.txt
if errorlevel 1 (
  echo.
  echo NPU 组件没装上，原来的功能不受影响。可以把这个窗口的内容截图发到 GitHub Issues。
  pause & exit /b 1
)
rem 转换模型要用 PyTorch 的 jit.trace，torch 2.16 起删掉了：太新就换成 2.15（语音合成照常能用）
python -c "import torch,sys; sys.exit(0 if hasattr(torch.jit,'trace') else 1)"
if errorlevel 1 (
  echo 现在的 PyTorch 太新，转换不了模型，换成 2.15 版…
  pip install "torch>=2.6,<2.16"
)
echo.
python -m spiritpal --npu-setup %1
echo.
echo 准备好的几项开关已经自动打开，下次启动陪伴程序就用上。
pause
