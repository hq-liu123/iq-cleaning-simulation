# IQ 数据清洗与筛选仿真

## 三项清洗工作台 v1.0.0

[Windows x64 主包（约 380 MB）](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/iq-studio-v1.0.0/iq-studio-win-x64.zip) · [源码和操作说明](三项清洗工作台/README.md) · [仿真数据下载清单](三项清洗工作台/下载清单.md) · [完整发布页](https://github.com/hq-liu123/iq-cleaning-simulation/releases/tag/iq-studio-v1.0.0)

解压主包后打开「三项清洗工作台」并双击「启动清洗工作台.exe」。可单独清洗 IQ、提取文本字段及去除冗余，也可联合运行。在结果页查看清洗前后波形、试调门限并对比任务。

| 默认配置复测 | 规模 | 结果 |
| --- | ---: | --- |
| IQ 判决 | 3,000 块 | 逐块准确率 99.60% |
| 文本提取 | 50,000 条 | 整条准确率 97.50% |
| 增强去重 | 60,000 块 | 判决准确率 98.18% |

以上为固定仿真数据的复测结果。无有效真值时，软件只输出可核验的处理数量和明细。

## 早期 ACP 仿真

用对称平均循环周期图（ACP）分析复基带 IQ，在原始时间轴上标记纯噪声，独立导出保留的采样帧。

## 实验与结果

固定种子 20261128，采样率 250 MHz，每帧 16,384 点。测试集包含 100 帧普通调幅信号、100 帧预设高价值频段的调幅信号和 100 帧复高斯白噪声。信号帧的标称信噪比为 −5 dB，另用 500 帧独立纯噪声标定门限。两类信号各保留 100 帧，95 帧纯噪声被剔除，5 帧留待复核。本配置下最终得分均由功率谱峰值决定。

[实验报告（PDF）](结果/ACP_300帧_负5dB_20261128/IQ数据清洗与筛选仿真实验报告.pdf) · [循环谱算法说明](结果/ACP_300帧_负5dB_20261128/循环谱算法与本轮实验说明.txt) · [逐帧结果](结果/ACP_300帧_负5dB_20261128/frame_labels.csv)

![清洗前后对照](结果/ACP_300帧_负5dB_20261128/figures/04_清洗前后_原始时轴.png)

克隆后可用浏览器打开结果目录下的 `清洗结果浏览.html`，翻页查看全部 300 帧。目录中保存有合成输入、载频排序中间记录、205 份独立保留片段及索引。

## 本地复现

在仓库根目录打开 PowerShell，使用 Python 3.12（实验版本 3.12.14）运行以下命令。复现输出写入新的空目录。

```powershell
py -3.12 -m venv .venv
$pythonExe = '.\.venv\Scripts\python.exe'
& $pythonExe -m pip install -r requirements.txt
& $pythonExe run_plan.py --demo --snr-db -5 --frames-per-class 100 --calibration-frames 500 --seed 20261128 --config ACP仿真配置.json --output 复现结果
& $pythonExe inspect_spectra.py 复现结果 --frames 1 2 3 12
& $pythonExe 清洗结果可视化.py 复现结果
```

`demo_data.py` 生成带真值的 IQ。`循环谱算法.py` 用 NumPy 实现对称 ACP，方法参考 [CycloTorch 的 CSC_ACP](https://github.com/RikVaerenberg/CycloTorch/tree/6fdc5e2bfc912c252638cd24691d6239b3b083e1)。`frequency_features.py` 提取分数，`run_plan.py` 执行标定、分类和保存。普通与高价值频段是本轮仿真的预设条件。
