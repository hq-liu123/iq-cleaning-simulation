package org.generate.link.service;

import org.generate.link.dto.SnrMode;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.error.ApiException;
import org.springframework.http.HttpStatus;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.generate.link.experiment.SimLimits.MAX_SCAN_POINTS;
import static org.generate.link.experiment.SimLimits.MIN_SNR_STEP_DB;
import static org.generate.link.experiment.SimLimits.SNR_MAX_DB;
import static org.generate.link.experiment.SimLimits.SNR_MIN_DB;

/** 把单值或起止步长转换成确定的 SNR 列表，每个值生成一个独立 MAT 文件。 */
public final class SnrPlanner {

    private SnrPlanner() {
    }

    public static List<Double> resolve(SimulationRequest request) {
        if (request.snrMode() == SnrMode.FIXED) {
            if (request.snrDb() == null) {
                throw new ApiException(HttpStatus.BAD_REQUEST, "missing_snr", "单值模式必须提供 snrDb");
            }
            double value = round2(request.snrDb());
            checkRange(value);
            return List.of(value);
        }

        if (request.snrStart() == null || request.snrStop() == null || request.snrStep() == null) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "missing_sweep",
                    "扫描模式必须提供 snrStart、snrStop、snrStep");
        }
        double start = request.snrStart();
        double stop = request.snrStop();
        double step = request.snrStep();
        if (start > stop) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_sweep", "SNR 起始值不能大于终止值");
        }
        if (step < MIN_SNR_STEP_DB) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_sweep",
                    "SNR 步长不能小于 " + MIN_SNR_STEP_DB + " dB");
        }
        checkRange(start);
        checkRange(stop);

        long count = (long) Math.floor((stop - start) / step + 1e-9) + 1;
        if (count > MAX_SCAN_POINTS) {
            Map<String, Object> details = new LinkedHashMap<>();
            details.put("points", count);
            details.put("limit", MAX_SCAN_POINTS);
            throw new ApiException(HttpStatus.BAD_REQUEST, "too_many_snr_points",
                    "SNR 扫描点过多：预计 " + count + " 个，最多 " + MAX_SCAN_POINTS + " 个", details);
        }

        List<Double> values = new ArrayList<>((int) count);
        for (int i = 0; i < count; i++) {
            double value = round2(start + i * step);
            if (value > stop + 1e-9) {
                break;
            }
            checkRange(value);
            values.add(value);
        }
        if (values.isEmpty()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_sweep", "SNR 扫描没有产生任何值");
        }
        return values;
    }

    private static void checkRange(double value) {
        if (value < SNR_MIN_DB || value > SNR_MAX_DB) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "snr_out_of_range",
                    "SNR 必须在 " + SNR_MIN_DB + "–" + SNR_MAX_DB + " dB 之间（当前 " + value + "）");
        }
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }
}
