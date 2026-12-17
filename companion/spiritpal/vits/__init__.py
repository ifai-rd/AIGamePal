"""本地 VITS 中文语音模型（只做推理，CPU 跑）。

网络结构照 VITS 官方实现（jaywalnut310/vits，MIT 许可，见 LICENSE_VITS）精简而来，
只留合成要用的部分；文字转注音照 CjangCjengh/vits 的 chinese_cleaners。
训练好的模型放在 companion/my_voices/vits/ 里：一个 .pth 配一个同名 .json（训练时的 config）。
"""
from .synth import VitsVoice, find_models, model_config, slim_checkpoint  # noqa: F401
