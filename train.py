import argparse
import glob
import os
import random

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchaudio
from sklearn.metrics import accuracy_score, confusion_matrix
from torch.utils.data import DataLoader, Dataset
from torchaudio import transforms as T

SR = 16000
N_MELS = 40
N_FFT = 400
HOP = 160
TARGET_FRAMES = 120  # 1.2 秒


class DigitDataset(Dataset):
	"""数字分类数据集。

	classes: 参与训练的类别列表，如 [0, 1]
	sessions: 录音 session 列表，如 ["s1"]
	train: True=训练集, False=验证集
	val_ratio: 每个类别末尾划为验证集的比例（仅当 train/val 共用 session 时生效）
	"""

	def __init__(self, root, classes, sessions, train=True,
				 val_ratio=0.2, target_frames=TARGET_FRAMES):
		self.train = train
		self.target_frames = target_frames
		self.label_map = {c: i for i, c in enumerate(classes)}
		self.items = []
	
		for label in classes:
			pattern = os.path.join(root, str(label), "*.wav")
			files = sorted(glob.glob(pattern))
			files = [
				p for p in files
				if len(os.path.basename(p).split("_")) >= 2
				and os.path.basename(p).split("_")[1] in sessions
			]
			if not files:
				continue

			n = len(files)
			n_val = max(1, int(n * val_ratio)) if val_ratio > 0 else 0

			if train:
				chosen = files[:n - n_val] if n_val > 0 else files
			else:
				chosen = files[n - n_val:]

			for p in chosen:
				self.items.append((p, self.label_map[label]))

		if not self.items:
			raise RuntimeError(
				f"没有找到数据，检查 root/classes/sessions/val_ratio"
			)

		self.mel = T.MelSpectrogram(
			sample_rate=SR,
			n_fft=N_FFT,
			hop_length=HOP,
			n_mels=N_MELS,
			power=2.0,
		)

	def __len__(self):
		return len(self.items)

	def _load(self, path):
		import soundfile as sf

		wav_np, sr = sf.read(path)
		wav = torch.from_numpy(wav_np).float()

		# soundfile 返回 (samples,) 或 (samples, channels)
		if wav.dim() == 1:
			wav = wav.unsqueeze(0)		  # -> (1, samples)
		else:
			wav = wav.transpose(0, 1)	   # -> (channels, samples)

		if wav.size(0) > 1:
			wav = wav.mean(dim=0, keepdim=True)

		if sr != SR:
			wav = torchaudio.functional.resample(wav, sr, SR)

		wav = wav.squeeze(0)
		peak = wav.abs().max()
		if peak > 1e-6:
			wav = wav * ((10 ** (-3 / 20)) / peak)

		# 简单能量裁剪，去掉首尾静音
		energy = wav.abs()
		if energy.numel() > 0:
			threshold = max(0.01, energy.max().item() * 0.1)
			idx = torch.where(energy > threshold)[0]
			if len(idx) > 0:
				wav = wav[idx[0]: idx[-1] + 1]

		mel = self.mel(wav)
		mel = torch.log(mel + 1e-6)
		mel = (mel - mel.mean()) / (mel.std() + 1e-5)

		t = mel.size(1)
		if t < self.target_frames:
			mel = F.pad(mel, (0, self.target_frames - t))
		elif t > self.target_frames:
			if self.train:
				start = random.randint(0, t - self.target_frames)
			else:
				start = (t - self.target_frames) // 2
			mel = mel[:, start:start + self.target_frames]

		return mel.unsqueeze(0).float()

	def __getitem__(self, idx):
		path, label = self.items[idx]
		return self._load(path), label


class DigitCNN(nn.Module):
	def __init__(self, n_classes=2):
		super().__init__()
		self.features = nn.Sequential(
			nn.Conv2d(1, 16, 3, padding=1),
			nn.BatchNorm2d(16),
			nn.ReLU(),
			nn.MaxPool2d(2),

			nn.Conv2d(16, 32, 3, padding=1),
			nn.BatchNorm2d(32),
			nn.ReLU(),
			nn.MaxPool2d(2),

			nn.Conv2d(32, 64, 3, padding=1),
			nn.BatchNorm2d(64),
			nn.ReLU(),
			nn.AdaptiveAvgPool2d((1, 1)),
		)
		self.classifier = nn.Sequential(
			nn.Flatten(),
			nn.Dropout(0.3),
			nn.Linear(64, n_classes),
		)

	def forward(self, x):
		return self.classifier(self.features(x))


def run_epoch(model, loader, criterion, optimizer, device, train):
	model.train() if train else model.eval()
	total_loss = 0.0
	all_preds = []
	all_labels = []

	with torch.set_grad_enabled(train):
		for x, y in loader:
			x, y = x.to(device), y.to(device)

			if train:
				optimizer.zero_grad()

			logits = model(x)
			loss = criterion(logits, y)

			if train:
				loss.backward()
				optimizer.step()

			total_loss += loss.item() * x.size(0)
			all_preds.extend(logits.argmax(1).cpu().tolist())
			all_labels.extend(y.cpu().tolist())

	acc = accuracy_score(all_labels, all_preds)
	avg_loss = total_loss / len(loader.dataset)
	return avg_loss, acc, all_labels, all_preds


def main():
	parser = argparse.ArgumentParser()
	parser.add_argument("--data", default="data/raw")
	parser.add_argument("--classes", nargs="+", type=int, default=[0, 1],
						help="参与训练的类别，如 0 1")
	parser.add_argument("--epochs", type=int, default=30)
	parser.add_argument("--batch", type=int, default=16)
	parser.add_argument("--lr", type=float, default=1e-3)
	parser.add_argument("--out", default="checkpoints/digit_cnn.pt")
	parser.add_argument("--sessions", nargs="+", default=["s1"],
						help="使用的 session 列表")
	parser.add_argument("--val_ratio", type=float, default=0.2,
						help="每个类别末尾划为验证集的比例")
	args = parser.parse_args()

	device = "cuda" if torch.cuda.is_available() else "cpu"
	print("设备:", device)
	print("类别:", args.classes, "sessions:", args.sessions,
		  "val_ratio:", args.val_ratio)

	train_ds = DigitDataset(
		args.data, args.classes, args.sessions,
		train=True, val_ratio=args.val_ratio,
	)
	val_ds = DigitDataset(
		args.data, args.classes, args.sessions,
		train=False, val_ratio=args.val_ratio,
	)

	print(f"训练样本数: {len(train_ds)}, 验证样本数: {len(val_ds)}")

	train_loader = DataLoader(train_ds, batch_size=args.batch, shuffle=True, num_workers=0)
	val_loader = DataLoader(val_ds, batch_size=args.batch, shuffle=False, num_workers=0)

	n_classes = len(args.classes)
	model = DigitCNN(n_classes=n_classes).to(device)
	criterion = nn.CrossEntropyLoss()
	optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)

	os.makedirs(os.path.dirname(args.out), exist_ok=True)
	best_acc = 0.0

	for epoch in range(1, args.epochs + 1):
		train_loss, train_acc, _, _ = run_epoch(
			model, train_loader, criterion, optimizer, device, train=True
		)
		val_loss, val_acc, y_true, y_pred = run_epoch(
			model, val_loader, criterion, optimizer, device, train=False
		)

		print(
			f"Epoch {epoch:02d} | "
			f"train loss {train_loss:.4f} acc {train_acc:.3f} | "
			f"val loss {val_loss:.4f} acc {val_acc:.3f}"
		)

		if val_acc >= best_acc:
			best_acc = val_acc
			torch.save({
				"model": model.state_dict(),
				"classes": args.classes,
			}, args.out)
			print(f"保存最佳模型 -> {args.out}")

	print(f"最佳验证准确率: {best_acc:.3f}")

	# 用最佳模型在验证集上打印混淆矩阵
	ckpt = torch.load(args.out, map_location=device)
	model.load_state_dict(ckpt["model"])
	_, val_acc, y_true, y_pred = run_epoch(
		model, val_loader, criterion, optimizer, device, train=False
	)
	print(f"最终验证准确率: {val_acc:.3f}")
	print("混淆矩阵 (行=真实, 列=预测, 类别顺序 =", args.classes, "):")
	print(confusion_matrix(y_true, y_pred))


if __name__ == "__main__":
	main()