import argparse

import numpy as np
import sounddevice as sd
import torch
import torch.nn.functional as F
from torchaudio import transforms as T

from train import DigitCNN, SR, N_MELS, N_FFT, HOP, TARGET_FRAMES

DUR = 1.2


def record():
	print("录音中...")
	audio = sd.rec(int(DUR * SR), samplerate=SR, channels=1, dtype="float32")
	sd.wait()
	return audio.squeeze()


def extract(wav):
	"""wav: numpy float32, shape (samples,) 或 (samples, 1)"""
	wav = np.asarray(wav).squeeze()
	wav = torch.from_numpy(wav).float()

	# 简单能量裁剪，去掉首尾静音
	energy = wav.abs()
	if energy.numel() > 0:
		threshold = max(0.01, energy.max().item() * 0.1)
		idx = torch.where(energy > threshold)[0]
		if len(idx) > 0:
			wav = wav[idx[0]: idx[-1] + 1]

	mel_transform = T.MelSpectrogram(
		sample_rate=SR,
		n_fft=N_FFT,
		hop_length=HOP,
		n_mels=N_MELS,
		power=2.0,
	)
	mel = mel_transform(wav)				 # [n_mels, T]
	mel = torch.log(mel + 1e-6)
	mel = (mel - mel.mean()) / (mel.std() + 1e-5)

	t = mel.size(1)
	if t < TARGET_FRAMES:
		mel = F.pad(mel, (0, TARGET_FRAMES - t))
	else:
		# 和训练时 val 一致：中心裁剪
		start = (t - TARGET_FRAMES) // 2
		mel = mel[:, start:start + TARGET_FRAMES]

	return mel.unsqueeze(0).unsqueeze(0)	 # [1, 1, n_mels, TARGET_FRAMES]


def main():
	parser = argparse.ArgumentParser()
	parser.add_argument("--model", default="checkpoints/digit_cnn.pt")
	args = parser.parse_args()

	device = "cuda" if torch.cuda.is_available() else "cpu"
	ckpt = torch.load(args.model, map_location=device, weights_only=False)
	classes = ckpt.get("classes", list(range(10)))
	print("加载模型:", args.model)
	print("类别:", classes)
	print("设备:", device)

	model = DigitCNN(n_classes=len(classes)).to(device)
	model.load_state_dict(ckpt["model"])
	model.eval()

	print("按回车识别一次，输入 q 退出")
	while True:
		cmd = input(">> ").strip().lower()
		if cmd in ("q", "quit", "exit"):
			break

		wav = record()
		x = extract(wav).to(device)

		with torch.no_grad():
			logits = model(x)
			prob = torch.softmax(logits, dim=1)[0]
			pred_idx = prob.argmax().item()
			pred_digit = classes[pred_idx]

		probs_str = "  ".join(
			f"{c}:{prob[i]:.3f}" for i, c in enumerate(classes)
		)
		print(f"预测：{pred_digit}，置信度：{prob[pred_idx]:.3f}")
		print(f"各类概率：{probs_str}")


if __name__ == "__main__":
	main()