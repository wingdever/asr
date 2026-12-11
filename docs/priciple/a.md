```
flowchart TD
    A[语音信号处理基础] --> B[特征提取: MFCC / Log-Mel]
    B --> C[声学模型: 从HMM到CNN/RNN]
    C --> D[序列建模与CTC损失]
    D --> E[端到端ASR系统]
    
    A --> A1[采样/量化/分帧加窗]
    A --> A2[时域与频域分析]
    
    C --> C1[CNN: 捕捉局部频谱模式]
    C --> C2[RNN/LSTM: 捕捉时序依赖]
    
    D --> D1[解决输入输出长度不一致]
    D --> D2[无需强制对齐]
    
    E --> E1[声学模型+语言模型+解码]
    E --> E2[Conformer / Transformer]
```


MFCC的维度
CNN的卷积核
捕捉特征
过拟合
正则化
Dropout


连续数字识别
孤立数字识别
CTC论文
对齐问题

端到端序列建模：CTC损失 -> 交叉熵分类



## 语音信号处理
采样率 16kHz
量化
分帧加窗（汉明窗）
短时傅里叶变换（STFT）
## 特征提取：MFCC和Log-Mel
1. MFCC (梅尔频率倒谱系数)
模拟人耳对频率的非线性感知（梅尔刻度），将频谱转换为更紧凑的倒谱系数。
经典论文是 Davis & Mermelstein (1980)
2. Log-Mel 频谱图：
这是现代深度学习ASR更常用的特征，保留更多原始频谱信息
## 声学模型：从 HMM 到 CNN/RNN
传统方法 (GMM-HMM)：
理解隐马尔可夫模型（HMM） 如何对时序建模，
以及高斯混合模型（GMM） 如何描述状态输出概率。
经典教程是 Rabiner (1989) 的 HMM Tutorial
深度学习革命：
Hinton et al. (2012) 的论文证明了
深度神经网络（DNN）在声学建模上的显著优势，开启了DNN-HMM混合时代
CNN 与 RNN：
CNN擅长捕捉局部频谱模式（如你的数字发音的共振峰），RNN/LSTM擅长捕捉长时依赖。
Graves et al. (2005) 的论文是双向LSTM用于语音的经典之作
## 序列建模核心：CTC 损失函数
CTC (Connectionist Temporal Classification) 解决了
输入音频帧序列与输出标签序列长度不一致、且无需强制对齐的问题。
必读论文是 Graves et al. (2006) 的原始CTC论文
## 端到端 ASR 系统
当前主流方向，将声学模型、语言模型、发音词典融合在一个网络中。
Seq2Seq + Attention：用编码器-解码器架构直接映射音频到文本。
Conformer / Transformer：
当前最先进的架构，结合了卷积和自注意力的优势。
ESPnet 工具包是基于PyTorch的端到端ASR框架，非常适合进阶学习


# 导引
## 视频与课程
入门理论：Coursera《语音识别导论》（约翰霍普金斯大学）系统讲解声学模型、语言模型及解码算法。B站《ASR原理详解》系列（UP主“AI小屋”）涵盖MFCC提取、HMM-GMM模型等核心内容，有配套代码。
系统学习：Speech 101: Introduction to speech processing (Herman Kamper) 是一个自定进度的优质课程，从信号处理讲到现代ASR和HuBERT论文。
工具实战：Kaldi官方教程和ESPnet实战课程，适合掌握主流框架。
## 论文与书籍推荐
### 经典论文路线图
你可以直接参考 GitHub: awesome-speech-recognition-papers，它按时间线整理了从HMM到Transformer的经典论文。必读的几篇包括：
Rabiner (1989)：HMM Tutorial（理解传统模型基石）。
Hinton et al. (2012)：Deep Neural Networks for Acoustic Modeling（深度学习革命）。
Graves et al. (2006)：Connectionist Temporal Classification（CTC，必读）。
### 经典教材
《Speech and Language Processing》 (Jurafsky & Martin)：NLP与语音领域的权威教材，第16章专门讲ASR。
《Automatic Speech Recognition: A Deep Learning Approach》 (Dong Yu & Li Deng)：深入讲解深度学习在ASR中的应用。