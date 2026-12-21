package org.generate.link.web;

import jakarta.validation.Valid;
import org.generate.link.dto.ConfigResponse;
import org.generate.link.dto.Option;
import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.dto.SimulationRequest;
import org.generate.link.dto.SimulationResponse;
import org.generate.link.experiment.LinkRegistry;
import org.generate.link.repo.StorageInfo;
import org.generate.link.service.PlanService;
import org.generate.link.service.SimulationService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/** 链路清单、固定结构与规划、合成实验入口。 */
@RestController
@RequestMapping("/api")
public class ExperimentController {

    private final LinkRegistry registry;
    private final PlanService planService;
    private final SimulationService simulationService;
    private final StorageInfo storage;

    public ExperimentController(LinkRegistry registry, PlanService planService,
                                SimulationService simulationService, StorageInfo storage) {
        this.registry = registry;
        this.planService = planService;
        this.simulationService = simulationService;
        this.storage = storage;
    }

    @GetMapping("/links")
    public List<Option> links() {
        return registry.options();
    }

    @GetMapping("/{link}/config")
    public ConfigResponse config(@PathVariable String link) {
        return registry.get(link).config(storage);
    }

    @PostMapping("/{link}/plan")
    public PlanResponse plan(@PathVariable String link, @Valid @RequestBody PlanRequest request) {
        return planService.plan(link, request);
    }

    @PostMapping("/{link}/simulate")
    public SimulationResponse simulate(@PathVariable String link,
                                       @Valid @RequestBody SimulationRequest request) {
        return simulationService.simulate(link, request);
    }
}
