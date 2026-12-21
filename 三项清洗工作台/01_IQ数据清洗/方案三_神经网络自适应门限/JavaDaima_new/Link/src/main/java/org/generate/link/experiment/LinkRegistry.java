package org.generate.link.experiment;

import org.generate.link.dto.Option;
import org.generate.link.error.ApiException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;

import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 按 code 查找链路剖面；新增链路只要注册一个 {@link LinkProfile} Bean。 */
@Component
public class LinkRegistry {

    private final Map<String, LinkProfile> profiles = new LinkedHashMap<>();

    public LinkRegistry(List<LinkProfile> links) {
        links.stream()
                .sorted(Comparator.comparingInt(LinkProfile::order).thenComparing(LinkProfile::code))
                .forEach(link -> profiles.put(link.code(), link));
    }

    public LinkProfile get(String code) {
        LinkProfile profile = profiles.get(code);
        if (profile == null) {
            throw new ApiException(HttpStatus.NOT_FOUND, "unknown_link", "未知链路：" + code);
        }
        return profile;
    }

    /** 导航用的链路清单。 */
    public List<Option> options() {
        return profiles.values().stream()
                .map(profile -> new Option(profile.code(), profile.name(), profile.experimentName()))
                .toList();
    }
}
