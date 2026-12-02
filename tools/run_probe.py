"""Command line entry point for the trial entry checklist.

Two jobs:

  run_probe.py --item ENV-04            observe one item and print its verdict
  run_probe.py audit ...                run the whole checklist and write the audit log

Add --prefer-probe to ignore the manual verdicts in the records file and let the
observations decide; that is how the negative stub dataset is demonstrated.

Exit codes: 0 all measured items pass, 1 at least one measured item fails,
2 usage or configuration error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import probe_engine  # noqa: E402
import release_rule  # noqa: E402
from transports import FixtureTransport, HttpTransport, TransportError, UnsupportedChecker  # noqa: E402


def _transport(args, day=None):
    if args.transport == "fixture":
        return FixtureTransport(args.observations, judgment_day=day)
    if args.transport == "stub":
        from stub_transport import StubTransport

        import iam_stub

        dataset = iam_stub.DIRTY if args.stub_dataset == "dirty" else iam_stub.CLEAN
        return StubTransport(dataset)
    if not args.base_url:
        raise SystemExit("--transport http 需要 --base-url")
    return HttpTransport(args.base_url)


def cmd_item(args) -> int:
    cfg = probe_engine.load_json(args.checklist)
    item = next((i for i in cfg["items"] if i["id"] == args.item), None)
    if item is None:
        print("没有这一项：" + args.item)
        return 2
    if "check" not in item:
        print(item["id"] + " 需要人工取证，判定方式：" + item["method"])
        return 2
    day = probe_engine.resolve_day(args.day)
    transport = _transport(args, day)
    try:
        raw = transport.observe(item["id"], item["check"]["checker"], item["check"].get("params", {}))
    except UnsupportedChecker as exc:
        print(str(exc))
        return 2
    except TransportError as exc:
        print("观测失败：" + str(exc))
        return 2
    result = probe_engine.evaluate_item(item, raw, day)
    payload = {
        "item": item["id"],
        "checker": result["checker"],
        "verdict": result["verdict"],
        "measured": result["measured"],
        "threshold": item["threshold"],
        "judgment_day": day.isoformat(),
        "observed": raw,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if result["verdict"] == "pass" else 1


def cmd_audit(args) -> int:
    cfg = probe_engine.load_json(args.checklist)
    records = probe_engine.load_json(args.records)
    day = probe_engine.resolve_day(args.day)
    release_day = probe_engine.resolve_day(args.release_day) if args.release_day else day

    if args.prefer_probe:
        for entry in records.get("items", {}).values():
            entry["verdict"] = ""

    probes = {}
    if args.transport == "stub":
        transport = _transport(args, day)
        for item in cfg["items"]:
            if "check" not in item:
                continue
            try:
                raw = transport.observe(item["id"], item["check"]["checker"], item["check"].get("params", {}))
                probes[item["id"]] = probe_engine.evaluate_item(item, raw, day)
            except UnsupportedChecker:
                continue
            except TransportError as exc:
                probes[item["id"]] = {"verdict": "fail", "measured": "观测失败：" + str(exc)}
    elif args.observations:
        try:
            transport = FixtureTransport(args.observations, judgment_day=day)
        except TransportError as exc:
            print("观测不可用：" + str(exc))
            return 2
        for item in cfg["items"]:
            if "check" not in item:
                continue
            try:
                raw = transport.observe(item["id"], item["check"]["checker"], item["check"].get("params", {}))
                probes[item["id"]] = probe_engine.evaluate_item(item, raw, day)
            except TransportError as exc:
                probes[item["id"]] = {"verdict": "fail", "measured": "观测失败：" + str(exc)}

    run_root = Path(args.root).resolve()
    decision = release_rule.decide(cfg["items"], records.get("items", {}), probes,
                                  run_root, release_day, cfg["meta"]["release_rule"])

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"meta": {"doc_id": cfg["meta"]["doc_id"], "judgment_day": day.isoformat(),
                        "transport": args.transport,
                        "demo_only": args.transport == "fixture"},
               "decision": decision}
    (out_dir / "audit.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "audit.md").write_text(release_rule.render_markdown(decision) + "\n", encoding="utf-8")

    c = decision["counts"]
    head = ("检查项 " + str(c["total"]) + " 项：必须 " + str(c["must_total"]) + " 项"
            + "（通过 " + str(c["must_pass"]) + "，不通过 " + str(c["must_fail"]) + "）"
            + "，建议 " + str(c["should_total"]) + " 项"
            + "（通过 " + str(c["should_pass"]) + "，不通过 " + str(c["should_fail"])
            + "，阈值 " + str(c["should_threshold"]) + "）"
            + "，未判定 " + str(c["pending"]) + " 项")
    print(head)
    if args.transport == "fixture":
        print("注意：本次观测来自重放文件，判定结果仅作演示，不能作为放行依据；正式判定须用 --transport http 或数据源适配器。")
    for group, bucket in decision["groups"].items():
        line = ("  " + group + " 共 " + str(bucket["total"]) + " 项，通过 " + str(bucket["pass"])
                + "，不通过 " + str(bucket["fail"]) + "，未判定 " + str(bucket["pending"]))
        print(line)
    print("放行：" + ("是" if decision["releasable"] else "否"))
    for blocker in decision["blockers"]:
        print("  阻断：" + blocker)
    print("审计日志：" + str(out_dir / "audit.json") + "，" + str(out_dir / "audit.md"))
    return 0 if decision["releasable"] else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_probe.py", description="试运行准入检查表判定工具")
    parser.add_argument("mode", nargs="?", default="item", choices=["item", "audit"])
    parser.add_argument("--checklist", default="config/checklist.json")
    parser.add_argument("--item", default="")
    parser.add_argument("--transport", default="fixture", choices=["fixture", "http", "stub"])
    parser.add_argument("--stub-dataset", default="clean", choices=["clean", "dirty"])
    parser.add_argument("--observations", default="fixtures/demo-observations.json")
    parser.add_argument("--base-url", default="")
    parser.add_argument("--day", default="")
    parser.add_argument("--release-day", default="")
    parser.add_argument("--records", default="demo/records.json")
    parser.add_argument("--prefer-probe", action="store_true",
                        help="忽略填写记录里的人工结论，只用品判定，用于演示负向数据集")
    parser.add_argument("--root", default=".")
    parser.add_argument("--out", default="build")
    args = parser.parse_args(argv)

    if args.mode == "audit":
        return cmd_audit(args)
    if not args.item:
        parser.error("--item 不能为空")
    return cmd_item(args)


if __name__ == "__main__":
    raise SystemExit(main())
