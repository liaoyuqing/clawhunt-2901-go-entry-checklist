"""Interface stub for the S2-IAM dependency.

The checklist depends on an identity service that issues roles, resolves the data scope of a
token and answers authorization questions. That service is a separate order; until it exists
the checklist must still be executable end to end, so this module implements the same contract
over a small fictional dataset.

Contract, also written down in docs/iam-contract.md:

    resolve_scope(token)                     -> {account_id, org_id, site_id, role_code, permissions}
    authorize(token, action, target_org_id)  -> {allow, reason}
    list_accounts(**filters)                 -> [account records]
    verify_session(credential, used)         -> {ok, session, reused}
    sample_stride(rows, size)                -> [rows]

Swapping in the real service means replacing these five functions with HTTP calls and keeping
the return shapes. Nothing in the checklist or in the release gate knows which one is behind
the contract.

Two datasets exist: the clean one models a platform that is ready for trial, the dirty one
deliberately contains the defects the checklist is supposed to catch. The dirty dataset is the
negative control: if the checklist cannot go red on it, the checklist is not measuring anything.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

# Fictional data only: no real person, company, phone number or address appears here.
TENANTS = {
    "org-1001": {"name": "会员企业甲（虚构）", "site_id": "site-a1"},
    "org-1002": {"name": "会员企业乙（虚构）", "site_id": "site-a2"},
    "org-1003": {"name": "会员企业丙（虚构）", "site_id": "site-a3"},
}

ROLES = {
    "platform_admin": ["account:manage", "org:read", "org:write", "audit:read", "export:run"],
    "ops_engineer": ["org:read", "monitor:read", "config:read"],
    "sales_operator": ["org:read", "opportunity:read", "opportunity:write"],
    "service_desk": ["ticket:read", "ticket:write", "member:read_basic"],
    "member_user": ["profile:read_self", "event:signup", "knowledge:read"],
    "trainer": ["org:read", "training:write"],
}

ROLE_BY_POSITION = {
    "平台管理员": "platform_admin",
    "运维工程师": "ops_engineer",
    "招商业务员": "sales_operator",
    "服务台坐席": "service_desk",
    "培训专员": "trainer",
}

POSITIONS = ["运维工程师", "招商业务员", "服务台坐席", "培训专员", "招商业务员", "运维工程师"]


def _account(serial: int, position: str, org_id: str, **overrides: Any) -> dict[str, Any]:
    record = {
        "account_id": "acc-" + str(1000 + serial),
        "employee_no": "E" + str(10000 + serial),
        "position": position,
        "role_code": ROLE_BY_POSITION[position],
        "org_id": org_id,
        "site_id": TENANTS[org_id]["site_id"],
        "status": "active",
        "is_test": False,
        "mfa_enabled": True,
        "human_id": "person-" + str(5000 + serial),
        "created_at": "2026-11-" + str(10 + serial % 18).zfill(2),
        "registered_in_test_roster": False,
    }
    record.update(overrides)
    return record


@dataclass
class Dataset:
    accounts: list[dict[str, Any]] = field(default_factory=list)
    members: list[dict[str, Any]] = field(default_factory=list)
    freeze_list: set[str] = field(default_factory=set)
    scores: list[int] = field(default_factory=list)
    receipts: list[bool] = field(default_factory=list)


def build_dataset(dirty: bool = False) -> Dataset:
    """Build the fictional dataset. `dirty` injects exactly the defects the checklist targets."""
    accounts: list[dict[str, Any]] = []
    serial = 0
    for index in range(30):
        serial += 1
        accounts.append(_account(serial, POSITIONS[index % len(POSITIONS)], "org-1001"))

    # Exactly two platform administrators, as the rule requires.
    accounts.append(_account(91, "平台管理员", "org-1001"))
    accounts.append(_account(92, "平台管理员", "org-1001"))
    if dirty:
        accounts.append(_account(93, "平台管理员", "org-1001"))

    # Test accounts belong to the test roster; the dirty dataset forgets one.
    accounts.append(_account(94, "运维工程师", "org-1001", is_test=True,
                             registered_in_test_roster=True))
    accounts.append(_account(95, "招商业务员", "org-1001", is_test=True,
                             registered_in_test_roster=not dirty))

    freeze = {"E10006", "E10011"}
    if dirty:
        # E10006 is on the freeze list but its account is still active.
        pass
    else:
        for account in accounts:
            if account["employee_no"] in freeze:
                account["status"] = "frozen"
    if dirty:
        # Staff roles drift away from their positions: the defect the sample must catch.
        for account in accounts:
            if account["role_code"] != "platform_admin":
                account["role_code"] = "service_desk"
        # Systemic misconfiguration: MFA never rolled out, and shared logins left behind.
        for index, account in enumerate(accounts):
            if account["role_code"] != "platform_admin":
                account["mfa_enabled"] = False
            if index % 3 == 1:
                account["human_id"] = accounts[index - 1]["human_id"]

    members = [
        {"account_id": "acc-20" + str(i), "org_id": "org-100" + str(1 + i % 3),
         "verified": True if not (dirty and i == 4) else False, "role_code": "member_user",
         "contact_no": "member-000" + str(i)}
        for i in range(1, 7)
    ]

    scores = [92, 88, 86, 85, 84, 95, 81, 83, 90, 88, 89, 97, 88, 84, 91]
    receipts = [True] * 9 + [False]
    if dirty:
        scores = [92, 88, 76, 85, 64, 95, 81, 73, 90, 88, 79, 97, 68, 84, 71]
        receipts = [True, True, False, True, False, True, True, False, True, False]

    return Dataset(accounts=accounts, members=members, freeze_list=freeze,
                   scores=scores, receipts=receipts)


CLEAN = build_dataset(dirty=False)
DIRTY = build_dataset(dirty=True)


def _token(account: dict[str, Any]) -> str:
    return "tok-" + hashlib.sha256(account["account_id"].encode("utf-8")).hexdigest()[:12]


def resolve_scope(token: str, dataset: Dataset = CLEAN) -> dict[str, Any]:
    """Map a token onto the account and its data scope, or raise KeyError."""
    for account in dataset.accounts:
        if _token(account) == token:
            return {
                "account_id": account["account_id"],
                "org_id": account["org_id"],
                "site_id": account["site_id"],
                "role_code": account["role_code"],
                "permissions": list(ROLES[account["role_code"]]),
            }
    raise KeyError("unknown token")


def issue_token(account_id: str, dataset: Dataset = CLEAN) -> str:
    account = next(a for a in dataset.accounts if a["account_id"] == account_id)
    return _token(account)


def authorize(token: str, action: str, target_org_id: str,
              dataset: Dataset = CLEAN) -> dict[str, Any]:
    """Scope check: the permission must exist and the target must be inside the caller org."""
    scope = resolve_scope(token, dataset)
    if action not in ROLES[scope["role_code"]]:
        return {"allow": False, "reason": "permission_not_granted"}
    if target_org_id != scope["org_id"]:
        return {"allow": False, "reason": "out_of_scope"}
    return {"allow": True, "reason": "in_scope"}


def list_accounts(dataset: Dataset = CLEAN, **filters: Any) -> list[dict[str, Any]]:
    """Tiny filter: every keyword must equal the record value."""
    rows = dataset.accounts
    for key, value in filters.items():
        rows = [r for r in rows if r.get(key) == value]
    return list(rows)


def verify_session(credential: str, used: set[str] | None = None) -> dict[str, Any]:
    """A credential is single use; replaying it must be refused."""
    seen = used if used is not None else set()
    if credential in seen:
        return {"ok": False, "session": None, "reused": True}
    seen.add(credential)
    return {"ok": True, "session": "sess-" + credential[-6:], "reused": False}


def sample_stride(rows: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    """Deterministic sample: sort by creation date, then take evenly spaced rows.

    The stride is derived from the population, so the same population and the same size always
    yield the same rows. That is what makes a sample reproducible by a reviewer.
    """
    ordered = sorted(rows, key=lambda r: (r.get("created_at", ""), r["account_id"]))
    if not ordered:
        return []
    stride = max(1, len(ordered) // size)
    return [ordered[i] for i in range(0, len(ordered), stride)][:size]
