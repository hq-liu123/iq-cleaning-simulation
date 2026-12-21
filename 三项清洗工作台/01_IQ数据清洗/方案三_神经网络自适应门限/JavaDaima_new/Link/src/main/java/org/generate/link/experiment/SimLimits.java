package org.generate.link.experiment;

/** 各链路共用的仿真口径：SNR 范围、噪声定义与标签口径。 */
public final class SimLimits {

    private SimLimits() {
    }

    /** SNR 范围与扫描上限。 */
    public static final double SNR_MIN_DB = -20.0;
    public static final double SNR_MAX_DB = 40.0;
    public static final double MIN_SNR_STEP_DB = 0.1;
    public static final int MAX_SCAN_POINTS = 21;

    /** 信道固定为 AWGN：噪声功率归一化为 1。 */
    public static final double NOISE_POWER = 1.0;
    public static final String CHANNEL_NOTE =
            "信道固定为 AWGN：复高斯噪声功率归一化为 1（E[|n|²]=1），按 SNR 反推信号功率 "
                    + "E[|s|²]=10^(SNR/10)；只在信号段写入波形，间隔与背景块只有噪声。";

    public static final String DEFAULT_OUTPUT_PATH = "data/iq";
    public static final int MAX_OUTPUT_PATH_LENGTH = 200;

    /**
     * MAT 文件里允许出现的全部标签，只有五类：
     * 采样率 fs、每块信号的时间周期 blockSamples/blockMs、信噪比 snrDb、
     * 逐块噪声标签 0 与逐块信号标签 1（同一数组 labels）。
     */
    public static final String LABEL_CONVENTION =
            "文件只含五类变量：fs（采样率，Hz）、blockSamples / blockMs（每块信号周期）、"
                    + "snrDb（信噪比，dB）、labels（逐块 uint8：0 = 仅噪声块，1 = 信号块）。";
}
