"""`asr` 命令行入口：把录音、训练、推理、诊断等脚本统一到一条命令下。"""

import argparse
import runpy
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SCRIPTS = {
	"record": ("record.py", "录制数字语音样本"),
	"train": ("train.py", "训练识别模型"),
	"infer": ("infer.py", "实时麦克风推理"),
	"diag": ("diag.py", "诊断模型准确率与混淆矩阵"),
	"web": (None, "启动 Web 管理界面"),
}


def main() -> None:
	parser = argparse.ArgumentParser(prog="asr", description="个人中文数字语音识别工具")
	subparsers = parser.add_subparsers(dest="command", required=True)
	for name, (_, help_text) in SCRIPTS.items():
		subparsers.add_parser(name, help=help_text, add_help=False)
	args, rest = parser.parse_known_args()

	sys.path.insert(0, str(PROJECT_ROOT))

	if args.command == "web":
		from uvicorn import run

		run("webapp.main:app", host="127.0.0.1", port=8000, reload=True)
		return

	script = PROJECT_ROOT / SCRIPTS[args.command][0]
	sys.argv = [str(script), *rest]
	runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
	main()
