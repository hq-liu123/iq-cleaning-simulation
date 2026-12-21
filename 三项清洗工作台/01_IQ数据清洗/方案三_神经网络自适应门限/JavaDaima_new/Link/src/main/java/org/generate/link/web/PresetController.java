package org.generate.link.web;

import jakarta.validation.Valid;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.PresetRequest;
import org.generate.link.dto.PresetResponse;
import org.generate.link.dto.SettingsRequest;
import org.generate.link.dto.SettingsResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.error.ApiException;
import org.generate.link.experiment.LinkProfile;
import org.generate.link.experiment.LinkRegistry;
import org.generate.link.experiment.SimLimits;
import org.generate.link.repo.PresetStore;
import org.generate.link.repo.SettingsStore;
import org.generate.link.repo.StorageInfo;
import org.generate.link.service.ExperimentPaths;
import org.generate.link.service.PayloadPlanner;
import org.generate.link.service.PlanService;
import org.generate.link.service.SnrPlanner;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/** 预设与默认输出路径的本地持久化接口。 */
@RestController
@RequestMapping("/api")
public class PresetController {

    private final PresetStore presets;
    private final SettingsStore settings;
    private final PlanService planService;
    private final LinkRegistry registry;
    private final ExperimentPaths paths;
    private final StorageInfo storage;

    public PresetController(PresetStore presets, SettingsStore settings, PlanService planService,
                            LinkRegistry registry, ExperimentPaths paths, StorageInfo storage) {
        this.presets = presets;
        this.settings = settings;
        this.planService = planService;
        this.registry = registry;
        this.paths = paths;
        this.storage = storage;
    }

    @GetMapping("/presets")
    public List<PresetResponse> list(@RequestParam(required = false) String link) {
        return presets.list(link);
    }

    @PostMapping("/presets")
    @ResponseStatus(HttpStatus.CREATED)
    public PresetResponse create(@Valid @RequestBody PresetRequest request) {
        validate(request);
        return presets.create(request);
    }

    @PutMapping("/presets/{id}")
    public PresetResponse update(@PathVariable String id, @Valid @RequestBody PresetRequest request) {
        validate(request);
        return presets.update(id, request).orElseThrow(() -> new ApiException(
                HttpStatus.NOT_FOUND, "preset_not_found", "预设不存在：" + id));
    }

    @DeleteMapping("/presets/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(@PathVariable String id) {
        if (!presets.delete(id)) {
            throw new ApiException(HttpStatus.NOT_FOUND, "preset_not_found", "预设不存在：" + id);
        }
    }

    @GetMapping("/settings")
    public SettingsResponse getSettings() {
        String outputPath = settings.get("output.path").orElse(SimLimits.DEFAULT_OUTPUT_PATH);
        return new SettingsResponse(outputPath, SimLimits.DEFAULT_OUTPUT_PATH,
                storage.backend(), storage.location());
    }

    @PutMapping("/settings")
    public SettingsResponse updateSettings(@Valid @RequestBody SettingsRequest request) {
        String value = request.outputPath() == null || request.outputPath().isBlank()
                ? SimLimits.DEFAULT_OUTPUT_PATH
                : request.outputPath().trim().replace('\\', '/');
        paths.resolveOutput(value);
        settings.put("output.path", value);
        return getSettings();
    }

    private void validate(PresetRequest request) {
        SimulationRequest params = request.params();
        if (params == null) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_preset", "预设参数不能为空");
        }
        String link = PresetStore.normalizeLink(request.link());
        registry.get(link);
        PlanResponse plan = planService.plan(link, params.planRequest());
        if (!plan.valid()) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_preset",
                    "预设参数不可用：" + plan.message());
        }
        SnrPlanner.resolve(params);
        PayloadPlanner.manualOrNull(params, plan.payloadFields());
        String outputPath = request.outputPath() != null && !request.outputPath().isBlank()
                ? request.outputPath() : params.outputPath();
        paths.resolveOutput(outputPath);
    }
}
