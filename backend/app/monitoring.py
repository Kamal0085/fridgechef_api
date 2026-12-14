"""In-process metrics + alert rules. Alerts are logged and shown on the Admin page."""
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable

from sqlalchemy import text

from . import config

log = logging.getLogger("fridgechef.monitoring")
START_TIME = time.time()

# (timestamp, value) events, kept for 24h
_events: dict[str, deque] = {k: deque(maxlen=50_000) for k in (
    "request_ms", "server_error", "ai_call", "ai_fallback", "ai_latency_s",
    "failed_login", "suggestion_served")}
_lock = threading.Lock()
sent_alerts: deque = deque(maxlen=50)   # shown on the admin page
_last_fired: dict[str, float] = {}


def record(kind: str, value: float = 1.0) -> None:
    with _lock:
        _events[kind].append((time.time(), value))


def _window(kind: str, seconds: int) -> list[float]:
    cutoff = time.time() - seconds
    with _lock:
        return [v for t, v in _events[kind] if t >= cutoff]


def reset() -> None:
    with _lock:
        for q in _events.values():
            q.clear()
    _last_fired.clear()
    sent_alerts.clear()


# ---------------- metrics ----------------
def avg_response_ms() -> float | None:
    vals = _window("request_ms", 300)
    return sum(vals) / len(vals) if len(vals) >= 5 else None


def server_errors_5m() -> float:
    return float(len(_window("server_error", 300)))


def ai_fallback_rate() -> float | None:
    calls = len(_window("ai_call", 600))
    if calls < 3:
        return None
    return 100.0 * len(_window("ai_fallback", 600)) / calls


def ai_avg_latency_s() -> float | None:
    vals = _window("ai_latency_s", 600)
    return sum(vals) / len(vals) if len(vals) >= 3 else None


def failed_logins_10m() -> float:
    return float(len(_window("failed_login", 600)))


def suggestions_24h() -> float | None:
    if time.time() - START_TIME < 24 * 3600:   # not meaningful until the app ran a full day
        return None
    return float(len(_window("suggestion_served", 24 * 3600)))


def db_up() -> float:
    from .db import engine
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return 1.0
    except Exception:
        return 0.0


@dataclass
class Rule:
    name: str
    category: str          # system / business / AI
    metric: Callable[[], float | None]
    op: str                # ">" or "<"
    threshold: float
    unit: str
    window: str
    reason: str            # one-sentence reason for the threshold


RULES = [
    Rule("API average response time", "system", avg_response_ms, ">", 2000, "ms", "5 min",
         "Users start leaving when a page takes more than about 2 seconds."),
    Rule("Server errors (HTTP 5xx)", "system", server_errors_5m, ">", 10, "", "5 min",
         "A few errors can be random, but more than 10 in 5 minutes means a real bug or outage."),
    Rule("Database up", "system", db_up, "<", 1, "", "now",
         "Without the database nothing in the app works, so any failure is critical."),
    Rule("Failed logins", "business", failed_logins_10m, ">", 5, "", "10 min",
         "More than 5 failed logins in 10 minutes looks like password guessing, not typos."),
    Rule("Recipe suggestions served", "business", suggestions_24h, "<", 1, "", "24 h",
         "Suggestions are the core feature, so a whole day with none means it is broken or unused."),
    Rule("AI fallback rate", "AI", ai_fallback_rate, ">", 30, "%", "10 min",
         "If more than 30% of AI answers fail checks, users mostly get the basic fallback instead of AI."),
    Rule("AI average response time", "AI", ai_avg_latency_s, ">", 8, "s", "10 min",
         "Gemini Flash normally answers in 1-3 s, so over 8 s means the service is degraded."),
]


def _fmt(v: float, unit: str) -> str:
    return f"{v:.0f}{unit}" if unit in ("ms", "%", "") else f"{v:.1f}{unit}"


def snapshot() -> list[dict]:
    out = []
    for r in RULES:
        v = r.metric()
        breached = v is not None and (v > r.threshold if r.op == ">" else v < r.threshold)
        out.append({"name": r.name, "category": r.category, "value": v, "threshold": r.threshold,
                    "op": r.op, "unit": r.unit, "window": r.window, "reason": r.reason,
                    "breached": breached})
    return out


def evaluate(now: float | None = None) -> list[str]:
    """Check every rule once; raise an alert for each breach (with cooldown)."""
    now = now or time.time()
    fired = []
    for m in snapshot():
        if not m["breached"]:
            continue
        if now - _last_fired.get(m["name"], 0) < config.ALERT_COOLDOWN_SECONDS:
            continue
        msg = (f"[ALERT] {m['name']} ({m['category']})\n"
               f"Value: {_fmt(m['value'], m['unit'])} | Threshold: {m['op']} "
               f"{_fmt(m['threshold'], m['unit'])} | Window: {m['window']}\n"
               f"Runbook: docs/RUNBOOK.md")
        _last_fired[m["name"]] = now
        sent_alerts.appendleft({"time": time.strftime("%H:%M:%S"), "message": msg})
        log.warning(msg)
        fired.append(msg)
    return fired


def start_background_monitor() -> None:
    def loop():
        while True:
            time.sleep(config.MONITOR_INTERVAL_SECONDS)
            try:
                evaluate()
            except Exception:
                log.exception("monitor loop error")
    threading.Thread(target=loop, daemon=True).start()
