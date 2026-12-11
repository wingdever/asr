import torch
from torch.utils.data import DataLoader
from sklearn.metrics import confusion_matrix
from train import DigitDataset, DigitCNN

device = "cuda" if torch.cuda.is_available() else "cpu"
ckpt = torch.load("checkpoints/digit_cnn.pt", map_location=device, weights_only=False)
classes = ckpt["classes"]
print("classes:", classes)

model = DigitCNN(n_classes=len(classes)).to(device)
model.load_state_dict(ckpt["model"])
model.eval()

# 用 train=True + val_ratio=0.0 拿到全部数据做诊断
ds = DigitDataset("data/raw", classes, ["s1"], train=True, val_ratio=0.0)
print(f"样本数: {len(ds)}")
loader = DataLoader(ds, batch_size=16)

y_true, y_pred = [], []
with torch.no_grad():
    for x, y in loader:
        x = x.to(device)
        logits = model(x)
        y_pred.extend(logits.argmax(1).cpu().tolist())
        y_true.extend(y.tolist())

acc = sum(p == t for p, t in zip(y_pred, y_true)) / len(y_true)
print(f"训练数据准确率: {acc:.3f}")
print("混淆矩阵 (行=真实, 列=预测):")
print(confusion_matrix(y_true, y_pred))