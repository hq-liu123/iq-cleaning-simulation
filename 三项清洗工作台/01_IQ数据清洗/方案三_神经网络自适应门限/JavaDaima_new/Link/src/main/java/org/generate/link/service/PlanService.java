package org.generate.link.service;

import org.generate.link.dto.PlanRequest;
import org.generate.link.dto.PlanResponse;
import org.generate.link.experiment.LinkProfile;
import org.generate.link.experiment.LinkRegistry;
import org.springframework.stereotype.Service;

/** 规划入口：找到链路剖面后交给它换算块数与结构。 */
@Service
public class PlanService {

    private final LinkRegistry registry;

    public PlanService(LinkRegistry registry) {
        this.registry = registry;
    }

    public PlanResponse plan(String link, PlanRequest request) {
        LinkProfile profile = registry.get(link);
        if (request == null || request.sampleRate() == null || request.durationMs() == null) {
            return PlanResponse.invalid(link, "缺少采样率或时长");
        }
        return profile.plan(request);
    }
}
