"""Transport backed by the S2-IAM interface stub.

This transport answers the account and training items from the fictional dataset the stub
serves, so the checklist can be executed before the identity service exists. It is a real
computation over real (fictional) rows, not a replay: change the dataset and the verdicts
change with it. tests/test_stub_transport.py uses that property as the negative control.

Items outside the account and training domain raise UnsupportedChecker, which the caller
reports as an error instead of silently treating the item as passed.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stubs"))

import iam_stub  # noqa: E402

from transports import UnsupportedChecker  # noqa: E402


class StubTransport:
    """Computes account and training items from the stub dataset."""

    name = "stub"

    def __init__(self, dataset: "iam_stub.Dataset | None" = None) -> None:
        self.dataset = dataset if dataset is not None else iam_stub.CLEAN

    def observe(self, item_id: str, checker: str, params: dict[str, Any]) -> dict[str, Any]:
        handler = getattr(self, "_" + item_id.replace("-", "_").lower(), None)
        if handler is None:
            raise UnsupportedChecker(item_id + " 不在接口桩的职责范围内，需要真实数据源")
        return handler(params)

    def _acc_01(self, params):
        people = [a for a in self.dataset.accounts if a["role_code"] != "member_user"]
        sample = iam_stub.sample_stride(people, params["sample_size"])
        defects = [{"account_id": a["account_id"], "why": "岗位与角色不对应"}
                   for a in sample
                   if iam_stub.ROLE_BY_POSITION.get(a["position"]) != a["role_code"]]
        return {"sample_size": len(sample), "defects": defects}

    def _acc_02(self, params):
        sample = iam_stub.sample_stride(self.dataset.members, params["sample_size"])
        defects = [{"account_id": m["account_id"], "why": "未认证或所属企业无效"}
                   for m in sample
                   if not m["verified"] or m["org_id"] not in iam_stub.TENANTS]
        return {"sample_size": len(sample), "defects": defects}

    def _acc_03(self, params):
        active = [a for a in self.dataset.accounts
                  if a["role_code"] == "platform_admin" and a["status"] == "active"]
        return {"value": len(active)}

    def _acc_04(self, params):
        unregistered = [a for a in self.dataset.accounts
                        if a["is_test"] and not a["registered_in_test_roster"]]
        disabled_but_active = [a for a in self.dataset.accounts
                               if a["employee_no"] in self.dataset.freeze_list
                               and a["status"] == "active"]
        return {"metrics": {"unregistered_test_accounts": len(unregistered),
                            "disabled_but_active": len(disabled_but_active)}}

    def _acc_05(self, params):
        # The probe account must hold org:read, otherwise a denial would prove nothing
        # about the scope check; ACC-05 exists to test the scope, not the permission list.
        caller = next(a for a in self.dataset.accounts if a["role_code"] == "platform_admin")
        other_org = next(t for t in iam_stub.TENANTS if t != caller["org_id"])
        token = iam_stub.issue_token(caller["account_id"], self.dataset)
        cross = iam_stub.authorize(token, "org:read", other_org, self.dataset)
        same = iam_stub.authorize(token, "org:read", caller["org_id"], self.dataset)
        assertions = [
            {"name": "跨企业读取被拒绝", "expect": False, "actual": cross["allow"],
             "ok": cross["allow"] is False, "reason": cross["reason"]},
            {"name": "同企业读取被允许", "expect": True, "actual": same["allow"],
             "ok": same["allow"] is True, "reason": same["reason"]},
        ]
        return {"scenario": "cross_tenant_denied", "assertions": assertions}

    def _acc_06(self, params):
        mismatch = [a for a in self.dataset.accounts
                    if (a["employee_no"] in self.dataset.freeze_list)
                    != (a["status"] == "frozen")]
        return {"value": len(mismatch)}

    def _acc_07(self, params):
        people = [a for a in self.dataset.accounts if a["role_code"] != "member_user"]
        sample = iam_stub.sample_stride(people, params["sample_size"])
        defects = [{"account_id": a["account_id"], "why": "未开启双因素"}
                   for a in sample if not a["mfa_enabled"]]
        return {"sample_size": len(sample), "defects": defects}

    def _acc_08(self, params):
        sample = iam_stub.sample_stride(self.dataset.accounts, params["sample_size"])
        counts: dict[str, int] = {}
        for account in self.dataset.accounts:
            counts[account["human_id"]] = counts.get(account["human_id"], 0) + 1
        defects = [{"account_id": a["account_id"], "why": "同一自然人持有多个账号"}
                   for a in sample if counts[a["human_id"]] > 1]
        return {"sample_size": len(sample), "defects": defects}

    def _train_02(self, params):
        scores = self.dataset.scores
        passed = [s for s in scores if s >= 80]
        return {"rate": len(passed) / len(scores), "matched": len(passed), "total": len(scores)}

    def _train_04(self, params):
        receipts = self.dataset.receipts
        return {"rate": sum(receipts) / len(receipts), "matched": sum(receipts),
                "total": len(receipts)}
