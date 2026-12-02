"""Deterministic evaluation of checklist probes.

Every checklist item carries a check object of the shape {"checker": name, "params": {...}}.
A transport supplies the raw observation for that item; this module turns the raw observation
into a verdict plus a human readable measured value. Nothing here reads a pre-computed verdict:
a verdict can only come from comparing a raw value against the threshold written in the item.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Callable


class ProbeError(RuntimeError):
    """Raised when a raw observation cannot be evaluated."""


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def resolve_day(value: str | None) -> dt.date:
    """Judgment day defaults to today; a fixed day makes a run reproducible."""
    return dt.date.fromisoformat(value) if value else dt.date.today()


Result = dict[str, Any]
Checker = Callable[[dict[str, Any], dict[str, Any], dt.date], Result]

CHECKERS: dict[str, Checker] = {}


def checker(name: str) -> Callable[[Checker], Checker]:
    def register(fn: Checker) -> Checker:
        CHECKERS[name] = fn
        return fn
    return register


def _result(verdict: str, measured: str, **detail: Any) -> Result:
    return {"verdict": verdict, "measured": measured, "detail": detail}


def _verdict(ok: bool) -> str:
    return "pass" if ok else "fail"


@checker("pair_compare")
def pair_compare(raw, params, day):
    """Two environments must differ on every listed instance identifier."""
    keys = params["keys"]
    left = raw["left"]
    right = raw["right"]
    same = [k for k in keys if left.get(k) == right.get(k)]
    parts = []
    for key in keys:
        parts.append(key + " 试运行=" + str(left.get(key)) + " 生产=" + str(right.get(key)))
    measured = "；".join(parts)
    return _result(_verdict(not same), measured, identical=same, compared=len(keys))


@checker("status_in")
def status_in(raw, params, day):
    """A single request must land inside the accepted status set."""
    expect = params["expect"]
    status = raw["status"]
    allowed = "/".join(str(s) for s in expect)
    measured = params["path"] + " 返回 " + str(status) + "（期望 " + allowed + "）"
    return _result(_verdict(status in expect), measured, status=status)


@checker("tls_chain")
def tls_chain(raw, params, day):
    """Every redirect hop must already be HTTPS, and the chain must stay short."""
    hops = raw["hops"]
    plain = [h for h in hops if h["scheme"] != "https"]
    redirects = len(hops) - 1
    limit = params["max_hops"]
    final = hops[-1]
    too_long = redirects > limit
    measured = ("共 " + str(len(hops)) + " 跳，明文跳数 " + str(len(plain))
                + "，末跳 " + str(final["status"]) + "，跳数上限 " + str(limit))
    ok = (not plain) and final["status"] == 200 and (not too_long)
    return _result(_verdict(ok), measured, plain_hops=len(plain), redirects=redirects)


@checker("min_cert_days")
def min_cert_days(raw, params, day):
    """Certificate lifetime is measured from the judgment day, never from wall clock today."""
    text = raw["not_after"]
    not_after = dt.date.fromisoformat(text)
    days = (not_after - day).days
    floor = params["min_days"]
    measured = (raw["domain"] + " 到期 " + text + "，判定日 " + day.isoformat()
                + "，剩余 " + str(days) + " 天（下限 " + str(floor) + " 天）")
    return _result(_verdict(days >= floor), measured, days=days)


@checker("env_audit")
def env_audit(raw, params, day):
    """Missing, empty and default-looking values all count as defects."""
    buckets = params["keys"]
    counts = {b: len(raw.get(b, [])) for b in buckets}
    total = sum(counts.values())
    measured = "，".join(b + " " + str(counts[b]) + " 个" for b in buckets)
    measured += "；基准键 " + str(raw.get("total_keys", "?")) + " 个"
    return _result(_verdict(total == 0), measured, counts=counts)


@checker("ports_closed")
def ports_closed(raw, params, day):
    """A data store port must not answer from the public side."""
    ports = raw["ports"]
    open_ports = [p for p, v in ports.items() if v.get("reachable")]
    parts = []
    for port, value in ports.items():
        parts.append(port + " 端口 " + ("可连接" if value.get("reachable") else "不可连接"))
    measured = "；".join(parts)
    return _result(_verdict(not open_ports), measured, open_ports=open_ports)


@checker("sample_defect_zero")
def sample_defect_zero(raw, params, day):
    """A sample passes only when every sampled row is clean."""
    want = params["sample_size"]
    defects = raw.get("defects", [])
    seen = raw.get("sample_size", want)
    measured = "抽样 " + str(seen) + " 条，缺陷 " + str(len(defects)) + " 条（上限 0）"
    detail = {"sample_size": seen, "defects": defects[:5]}
    if defects:
        detail["first_defect"] = defects[0]
    return _result(_verdict(not defects), measured, **detail)


@checker("metrics_zero")
def metrics_zero(raw, params, day):
    """Several independent counts must all be zero."""
    wanted = params["metrics"]
    values = {m: raw["metrics"][m] for m in wanted}
    total = sum(values.values())
    measured = "，".join(m + " " + str(v) for m, v in values.items()) + "（每项上限 0）"
    return _result(_verdict(total == 0), measured, values=values)


OPS = {
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
    "<": lambda a, b: a < b,
    ">": lambda a, b: a > b,
}


@checker("metric_compare")
def metric_compare(raw, params, day):
    """One metric against one threshold, operator given by the item itself."""
    value = raw["value"]
    op = params["op"]
    limit = params["value"]
    ok = OPS[op](value, limit)
    measured = params["metric"] + " 实测 " + str(value) + "，判定 " + op + " " + str(limit)
    return _result(_verdict(ok), measured, value=value, op=op, limit=limit)


@checker("scenario_pass")
def scenario_pass(raw, params, day):
    """Every assertion of one business scenario must hold."""
    assertions = raw["assertions"]
    failed = [a for a in assertions if not a["ok"]]
    measured = (raw["scenario"] + " 断言 " + str(len(assertions))
                + " 条，失败 " + str(len(failed)) + " 条")
    detail = {"assertions": assertions}
    if failed:
        detail["first_failed"] = failed[0]
    return _result(_verdict(not failed), measured, **detail)


@checker("rate_at_least")
def rate_at_least(raw, params, day):
    """A ratio against a lower bound, always reported with its denominator."""
    rate = raw["rate"]
    floor = params["min"]
    ok = rate >= floor
    matched = raw.get("matched", "?")
    total = raw.get("total", "?")
    measured = (params["metric"] + " 实测 " + format(rate, ".0%")
                + "（" + str(matched) + "/" + str(total) + "），下限 " + format(floor, ".0%"))
    return _result(_verdict(ok), measured, rate=rate)


def evaluate_item(item: dict[str, Any], raw: dict[str, Any], day: dt.date) -> Result:
    check = item.get("check")
    if not check:
        raise ProbeError(item["id"] + " 没有可执行判定器，必须人工取证")
    name = check["checker"]
    if name not in CHECKERS:
        raise ProbeError(item["id"] + " 判定器未实现：" + name)
    result = CHECKERS[name](raw, check.get("params", {}), day)
    result["item_id"] = item["id"]
    result["checker"] = name
    return result


def evaluate_all(config: dict[str, Any], fixture: dict[str, Any], day: dt.date) -> list[Result]:
    """Evaluate every item that can be measured, in config order."""
    results: list[Result] = []
    raw_all = fixture.get("items", {})
    for item in config["items"]:
        if "check" not in item:
            continue
        if item["id"] not in raw_all:
            raise ProbeError("缺少原始观测：" + item["id"])
        results.append(evaluate_item(item, raw_all[item["id"]], day))
    return results
