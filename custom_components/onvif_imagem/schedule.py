"""Pure scheduling policy: persistent elapsed intervals, safe suggestions and retries."""
import math
from uuid import uuid4

INTERVALS = {"hourly": 3600, "daily": 86400, "weekly": 604800}
FREQUENCIES = ("disabled", *INTERVALS)
SCHEDULES = "schedules"


def suggested_value(bounds):
    """Suggest the rounded range midpoint, not a claimed factory default."""
    low, high = bounds["minimo"], bounds["maximo"]
    center = (low + high) / 2
    if float(low).is_integer() and float(high).is_integer():
        center = math.floor(center + 0.5)
    return min(high, max(low, center))


def build_rule(previous, frequency, targets, name):
    """Create a new revision only when a schedule's behavior changes."""
    if frequency == "disabled":
        return None
    if frequency not in INTERVALS or not targets:
        raise ValueError("A supported frequency and at least one target are required.")
    previous = previous or {}
    revision = (previous.get("revision")
                if previous.get("frequency") == frequency and previous.get("targets") == targets
                else None)
    return {"name": name, "frequency": frequency, "targets": dict(targets),
            "revision": revision or uuid4().hex}


def is_due(rule, record, now):
    """New schedules are due immediately; old schedules survive restarts."""
    if rule.get("frequency") not in INTERVALS:
        return False
    return (not record or record.get("revision") != rule.get("revision")
            or now >= record.get("next_due", 0))


def record_outcome(rule, previous, now, success):
    """Schedule the next check or a bounded exponential retry."""
    previous = previous if previous and previous.get("revision") == rule["revision"] else {}
    if success:
        return {"revision": rule["revision"], "next_due": now + INTERVALS[rule["frequency"]],
                "last_success": now, "failures": 0}
    failures = min(5, previous.get("failures", 0) + 1)
    return {"revision": rule["revision"], "next_due": now + min(3600, 300 * 2 ** (failures - 1)),
            "last_success": previous.get("last_success"), "failures": failures}
