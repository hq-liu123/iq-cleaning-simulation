# 用于筛选的民用合成 IQ 数据

MenSAD 有 516 段（主集 420，独立开集测试 96），均为 20 ms。Java-Starlink 有 712 个经方案一清洗和生成标签核验的独立信号块。两批数据的采样与信噪比口径不同，请分别使用。

MenSAD 使用对应 dataset.json 的 split 列，独立开集样本仅用于测试。Java-Starlink 使用 train.csv、validation.csv 和 test.csv，并按主种子划分。两组均为仿真波形。

## 下载 IQ 文件

下列 ZIP 相互独立，解压到本目录即可与这里的清单对齐。MAT 内 iq 是复数采样。下载清单.json 列出字节数和 SHA-256。

| 数据包 | MAT 数 |
|---|---:|
| [mensad-dev-01.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-01.zip) | 6 |
| [mensad-dev-02.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-02.zip) | 5 |
| [mensad-dev-03.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-03.zip) | 6 |
| [mensad-dev-04.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-04.zip) | 5 |
| [mensad-dev-05.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-05.zip) | 5 |
| [mensad-dev-06.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-06.zip) | 5 |
| [mensad-dev-07.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-07.zip) | 5 |
| [mensad-dev-08.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-08.zip) | 331 |
| [mensad-dev-09.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-09.zip) | 26 |
| [mensad-dev-10.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-10.zip) | 10 |
| [mensad-dev-11.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-11.zip) | 5 |
| [mensad-dev-12.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-12.zip) | 5 |
| [mensad-dev-13.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-13.zip) | 5 |
| [mensad-dev-14.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-dev-14.zip) | 1 |
| [mensad-unseen-01.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/mensad-unseen-01.zip) | 96 |
| [java-starlink-train-01.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-01.zip) | 41 |
| [java-starlink-train-02.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-02.zip) | 41 |
| [java-starlink-train-03.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-03.zip) | 41 |
| [java-starlink-train-04.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-04.zip) | 41 |
| [java-starlink-train-05.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-05.zip) | 41 |
| [java-starlink-train-06.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-06.zip) | 41 |
| [java-starlink-train-07.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-07.zip) | 41 |
| [java-starlink-train-08.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-08.zip) | 41 |
| [java-starlink-train-09.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-09.zip) | 41 |
| [java-starlink-train-10.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-10.zip) | 41 |
| [java-starlink-train-11.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-11.zip) | 41 |
| [java-starlink-train-12.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-train-12.zip) | 36 |
| [java-starlink-validation-01.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-validation-01.zip) | 41 |
| [java-starlink-validation-02.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-validation-02.zip) | 41 |
| [java-starlink-validation-03.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-validation-03.zip) | 21 |
| [java-starlink-test-01.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-test-01.zip) | 41 |
| [java-starlink-test-02.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-test-02.zip) | 41 |
| [java-starlink-test-03.zip](https://github.com/hq-liu123/iq-cleaning-simulation/releases/download/screening-civil-iq-20261208/java-starlink-test-03.zip) | 40 |
