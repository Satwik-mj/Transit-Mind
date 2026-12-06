FRESH, STALE, UNAVAILABLE = "FRESH", "STALE", "UNAVAILABLE"

def state_for_age(age_s: float | None) -> str:
    if age_s is None or age_s > 300:
        return UNAVAILABLE
    if age_s >= 60:
        return STALE
    return FRESH


def confidence_for_age(base: float, age_s: float | None) -> float:
    state = state_for_age(age_s)
    if state == FRESH:
        return base
    if state == STALE:
        return min(base, 0.6)
    return min(base, 0.25)
