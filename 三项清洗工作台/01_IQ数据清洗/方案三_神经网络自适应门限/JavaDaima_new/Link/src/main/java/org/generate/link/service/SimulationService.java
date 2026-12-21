package org.generate.link.service;

import org.generate.link.dto.FileInfo;
import org.generate.link.dto.PayloadMode;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SimulationResponse;
import org.generate.link.error.ApiException;
import org.generate.link.experiment.LinkProfile;
import org.generate.link.experiment.LinkRegistry;
import org.generate.link.experiment.SimLimits;
import org.generate.link.mat.MatV5Writer;
import org.generate.link.util.AtomicFiles;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;

/**
 * 合成实验的公共编排：规划、种子、块分配、AWGN 与 MAT 输出。
 *
 * <p>各链路的波形由 {@link LinkProfile} 提供；这里只负责“同一套口径”：
 * 噪声功率恒为 1、整段一条连续噪声流、信号按 SNR 定标、逐块载荷/相位种子、
 * 批次目录与文件登记。</p>
 */
@Service
public class SimulationService {

    private static final long DOMAIN_FILE = 0x1001L;
    private static final long DOMAIN_ALLOC = 0x2002L;
    /** 整段环境噪声的种子域：一个文件一条连续噪声流，与块划分无关。 */
    static final long DOMAIN_NOISE = 0x3003L;
    /** 逐块载波初相的种子域，与载荷/噪声/分配域互不相关。 */
    private static final long DOMAIN_CARRIER = 0x50484153L;

    private final LinkRegistry registry;
    private final ExperimentPaths paths;

    public SimulationService(LinkRegistry registry, ExperimentPaths paths) {
        this.registry = registry;
        this.paths = paths;
    }

    public SimulationResponse simulate(String link, SimulationRequest request) {
        LinkProfile profile = registry.get(link);
        PlanResponse plan = profile.plan(request.planRequest());
        if (!plan.valid()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_plan", plan.message(),
                    Map.of("sampleRate", request.sampleRate(),
                            "durationMs", request.durationMs()));
        }

        List<Double> snrList = SnrPlanner.resolve(request);
        long needed = plan.totalSamples();
        long budget = sampleBudget();
        if (needed > budget) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "too_large",
                    "每个文件需要 " + needed + " 个采样点（约 " + megabytes(needed)
                            + " MB），超过按本机堆推算的 " + budget + " 个（约 " + megabytes(budget)
                            + " MB）；请缩短时长、减少块数，或调大 -Xmx 后重试",
                    Map.of("requestedSamplesPerFile", needed,
                            "heapBudgetSamples", budget,
                            "snrCount", snrList.size()));
        }

        Map<String, String> manual = PayloadPlanner.manualOrNull(request, plan.payloadFields());
        String payloadV = manual == null ? null : manual.get("payloadV");
        String payloadR = manual == null ? null : manual.get("payloadR");

        Path batchDir = paths.resolveOutput(request.outputPath()).resolve(BatchIds.next());
        try {
            Files.createDirectories(batchDir);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "output_path_failed",
                    "无法创建批次目录：" + batchDir);
        }

        int blockCount = plan.blocks();
        int samplesPerFile = Math.toIntExact(needed);
        int blockSamples = samplesPerFile / blockCount;

        List<FileInfo> files = new ArrayList<>(snrList.size());
        int totalSignalBlocks = 0;
        long totalBytes = 0;

        for (int index = 0; index < snrList.size(); index++) {
            double snrDb = snrList.get(index);
            long fileSeed = fileSeed(request.seed(), index);
            long allocSeed = allocSeed(fileSeed);
            BlockAllocator.Allocation allocation = BlockAllocator.allocate(blockCount, allocSeed);
            int[] labels = allocation.labels();
            String fileName = fileName(link, request, snrDb);

            // 渲染器与可选的调度标签文件必须来自同一份调度结果，因此一起取。
            LinkProfile.Artifacts artifacts = profile.artifacts(plan, request.options(), fileSeed, labels,
                    payloadV, payloadR, fileName);
            LinkProfile.Renderer renderer = artifacts.renderer();

            double[] real = new double[samplesPerFile];
            double[] imaginary = new double[samplesPerFile];

            // 信号按各链路自己的机制画进缓冲区；环境噪声在整段信号之后一次性叠加。
            // 噪声功率为 1，因此幅度取 √(10^(SNR/10)) 即可让信号段 SNR 等于设定值。
            double amplitude = Math.sqrt(Math.pow(10.0, snrDb / 10.0));
            for (int block = 0; block < blockCount; block++) {
                if (labels[block] != 1) {
                    continue;
                }
                int offset = block * blockSamples;
                renderer.render(real, imaginary, offset, block, amplitude);
                rotateCarrier(real, imaginary, offset, blockSamples,
                        SeedDeriver.derive(fileSeed, DOMAIN_CARRIER, block));
            }
            // 环境噪声是一条连续实现，铺满整个文件（含噪声块、块间隔与保护段），
            // 与块的划分无关；加法可交换，所以先画信号还是先铺噪声结果相同。
            addNoise(real, imaginary, new Random(SeedDeriver.derive(fileSeed, DOMAIN_NOISE, 0)));

            Path file = batchDir.resolve(fileName);
            try {
                writeMat(file, plan, blockSamples, snrDb, labels, real, imaginary);
            } catch (IOException e) {
                throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "mat_write_failed",
                        "写入 MAT 文件失败：" + fileName);
            }
            List<String> sidecars = new ArrayList<>(artifacts.sidecars().size());
            for (LinkProfile.Sidecar sidecar : artifacts.sidecars()) {
                Path target = sidecarPath(batchDir, fileName, sidecar.suffix());
                writeSidecar(target, sidecar.content());
                sidecars.add(target.getFileName().toString());
            }

            long bytes = size(file);
            int signalCount = allocation.signalCount();
            files.add(new FileInfo(
                    fileName,
                    file.toAbsolutePath().toString(),
                    bytes,
                    blockCount,
                    signalCount,
                    snrDb,
                    fileSeed,
                    labelsPreview(labels),
                    List.copyOf(sidecars)));

            totalSignalBlocks += signalCount;
            totalBytes += bytes;
        }

        int totalBlocks = blockCount * snrList.size();
        return new SimulationResponse(
                profile.name(),
                plan,
                batchDir.getFileName().toString(),
                batchDir.toString(),
                request.snrMode().name(),
                List.copyOf(snrList),
                manual == null ? PayloadMode.RANDOM.name() : PayloadMode.MANUAL.name(),
                payloadV,
                payloadR,
                payloadNote(manual),
                request.seed(),
                totalBlocks,
                totalSignalBlocks,
                totalBlocks - totalSignalBlocks,
                plan.totalSamples() * snrList.size(),
                totalBytes,
                files.size(),
                files,
                SimLimits.LABEL_CONVENTION,
                "每次生成写入唯一批次目录；文件先写同目录临时文件，成功后原子替换。");
    }

    private static void writeMat(Path file, PlanResponse plan, int blockSamples,
                                 double snrDb, int[] labels, double[] real, double[] imaginary) throws IOException {
        // 标签只有五类：采样率、每块信号周期（采样点/毫秒）、信噪比、逐块 0/1。
        try (MatV5Writer writer = new MatV5Writer(file)) {
            writer.writeDoubleScalar("fs", plan.sampleRate());
            writer.writeDoubleScalar("blockSamples", blockSamples);
            writer.writeDoubleScalar("blockMs", PlanResponse.ms(blockSamples, plan.sampleRate()));
            writer.writeDoubleScalar("snrDb", snrDb);
            writer.writeUint8Vector("labels", labels);
            writer.writeComplexDoubleColumn("iq", real, imaginary);
            writer.commit();
        }
    }

    /** 附带文件与 MAT 同目录、同主名：{@code xxx.mat} → {@code xxx + suffix}。 */
    private static Path sidecarPath(Path directory, String matFileName, String suffix) {
        int dot = matFileName.lastIndexOf('.');
        String stem = dot < 0 ? matFileName : matFileName.substring(0, dot);
        return directory.resolve(stem + suffix);
    }

    /**
     * 附带文件与 MAT 用同一套落盘细节：先写同目录临时文件，成功后原子替换。
     *
     * <p>写失败时抛错让整个请求失败，这样缺配对文件的结果不会被登记成成功；
     * 已有的有效输出也不会被半成品覆盖。</p>
     */
    private static void writeSidecar(Path target, byte[] content) {
        try {
            AtomicFiles.write(target, content);
        } catch (IOException e) {
            throw new ApiException(HttpStatus.INTERNAL_SERVER_ERROR, "sidecar_write_failed",
                    "写入调度标签失败：" + target.getFileName(), Map.of("file", target.toString()));
        }
    }

    /** 每个信号块乘一个由种子决定的载波初相：块间相位不同，功率不变（四个链路口径一致）。 */
    private static void rotateCarrier(double[] real, double[] imaginary, int offset, int length, long seed) {
        double phase = new Random(seed).nextDouble() * 2 * Math.PI;
        double cos = Math.cos(phase);
        double sin = Math.sin(phase);
        for (int i = offset; i < offset + length; i++) {
            double re = real[i];
            double im = imaginary[i];
            real[i] = re * cos - im * sin;
            imaginary[i] = re * sin + im * cos;
        }
    }

    /** 环境噪声：整段一条连续的圆对称复高斯流，实部/虚部各 N(0, NOISE_POWER/2)，因此 E[|n|²]=1。 */
    private static void addNoise(double[] real, double[] imaginary, Random random) {
        double scale = Math.sqrt(SimLimits.NOISE_POWER / 2.0);
        for (int i = 0; i < real.length; i++) {
            real[i] += random.nextGaussian() * scale;
            imaginary[i] += random.nextGaussian() * scale;
        }
    }

    static long fileSeed(long masterSeed, int index) {
        return SeedDeriver.derive(masterSeed, DOMAIN_FILE, index);
    }

    static long allocSeed(long fileSeed) {
        return SeedDeriver.derive(fileSeed, DOMAIN_ALLOC, 0);
    }

    private static String payloadNote(Map<String, String> manual) {
        String source = manual == null
                ? "随机载荷按每个信号块的块索引派生子种子并逐块重新生成"
                : "自定义数据在每个信号块中复用";
        return source + "；同一种子重跑结果一致，种子记录在文件名中。"
                + "位长随数据封装变化，切换封装后请重新填写。";
    }

    private static String labelsPreview(int[] labels) {
        StringBuilder builder = new StringBuilder(Math.min(40, labels.length));
        for (int i = 0; i < Math.min(40, labels.length); i++) {
            builder.append(labels[i]);
        }
        return builder.toString();
    }

    private static String fileName(String link, SimulationRequest request, double snrDb) {
        String mode = request.snrMode().name().toLowerCase(Locale.ROOT);
        String seedTag = Long.toString(request.seed()).replace('-', 'm');
        return String.format(Locale.ROOT, "%s_%s_snr%s_seed%s.mat", link, mode, snrTag(snrDb), seedTag);
    }

    private static String snrTag(double snrDb) {
        if (snrDb == 0.0) {
            return "0_00";
        }
        String magnitude = String.format(Locale.ROOT, "%.2f", Math.abs(snrDb)).replace('.', '_');
        return snrDb < 0 ? "m" + magnitude : "p" + magnitude;
    }

    private static long size(Path file) {
        try {
            return Files.size(file);
        } catch (IOException e) {
            return 0L;
        }
    }

    /** I/Q 各一个 double，一个采样点占 16 字节。 */
    private static final int BYTES_PER_SAMPLE = 16;

    /** 生成时 I/Q 两个数组最多占用堆的一半，另一半留给噪声、MAT 写入与框架。 */
    private static final double HEAP_SHARE = 0.5;

    /** 不写死采样点上限：按本机可用堆（-Xmx）推算单个文件能装下的采样点数。 */
    static long sampleBudget() {
        return (long) (Runtime.getRuntime().maxMemory() * HEAP_SHARE) / BYTES_PER_SAMPLE;
    }

    private static long megabytes(long samples) {
        return Math.max(1L, samples * BYTES_PER_SAMPLE / (1024L * 1024L));
    }
}
