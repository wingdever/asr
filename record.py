import argparse
import os
import time
import sounddevice as sd
import soundfile as sf

SR = 16000
DUR = 1.2


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, choices=[str(i) for i in range(10)])
    parser.add_argument("--count", type=int, default=30)
    parser.add_argument("--session", default="s1")
    parser.add_argument("--out", default="data/raw")
    args = parser.parse_args()

    out_dir = os.path.join(args.out, args.label)
    os.makedirs(out_dir, exist_ok=True)

    print(f"录制数字 {args.label}，共 {args.count} 条，每条 {DUR}s")
    for i in range(1, args.count + 1):
        input(f"[{i}/{args.count}] 按回车开始录制...")
        for c in range(3, 0, -1):
            print(c)
            time.sleep(0.5)
        print("录音中...")
        audio = sd.rec(int(DUR * SR), samplerate=SR, channels=1, dtype="float32")
        sd.wait()

        path = os.path.join(out_dir, f"{args.label}_{args.session}_{i:03d}.wav")
        sf.write(path, audio, SR)
        print("保存:", path)

    print("完成")


if __name__ == "__main__":
    main()