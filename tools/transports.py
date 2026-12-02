"""Raw-observation transports.

A transport answers one question per item: what did the environment actually show?

FixtureTransport replays a captured observation file, so the whole checklist pipeline can be
tested offline and the fixture example stays reproducible.

HttpTransport probes a real trial environment over HTTPS plus raw socket checks. Only the
network-level checkers are wired here. The data-level checkers need a read-only database
account and are served by the SQL adapter described in README.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import json
import socket
import ssl
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class TransportError(RuntimeError):
    """Raised when a transport cannot produce an observation."""


class UnsupportedChecker(TransportError):
    """The transport has no adapter for this checker; the item needs a data source."""


class FixtureTransport:
    """Replays observations captured from a run, keyed by item id.

    Replay exists for demonstration and regression, never as live proof. Two guards keep it
    from being mistaken for one: the observation file must declare when it was captured, and a
    replay older than `max_age_days` relative to the judgment day is refused outright. The
    audit run that uses this transport is additionally stamped `demo_only` by the caller, so
    its verdict is filed as a demonstration and cannot stand in for a release authorization.
    """

    name = "fixture"

    def __init__(self, path: str | Path, judgment_day: "dt.date | None" = None,
                 max_age_days: int = 7) -> None:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        self.meta: dict[str, Any] = payload.get("meta", {})
        self._items: dict[str, Any] = payload.get("items", {})
        self.captured_at = _as_date(self.meta.get("captured_at"))
        if self.captured_at is None:
            raise TransportError("观测文件没有采集时间，重放通道不接受来源不明的观测")
        if judgment_day is not None:
            age = abs((judgment_day - self.captured_at).days)
            if age > max_age_days:
                raise TransportError(
                    "观测采集于 " + self.captured_at.isoformat() + "，距判定日 "
                    + judgment_day.isoformat() + " 已 " + str(age) + " 天，超过 "
                    + str(max_age_days) + " 天上限，重放值不得用于判定")

    def observe(self, item_id: str, checker: str, params: dict[str, Any]) -> dict[str, Any]:
        if item_id not in self._items:
            raise TransportError("观测文件没有 " + item_id + " 的记录")
        return self._items[item_id]


def _as_date(value: Any) -> "dt.date | None":
    """Parse the captured_at stamp; the date part is what the staleness check needs."""
    if not value:
        return None
    text = str(value).strip()
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Turns a redirect into an HTTPError so the hop can be recorded instead of followed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HttpTransport:
    """Probes a real environment over HTTPS plus raw socket checks.

    Opt in only: it is never selected by default and needs an explicit --base-url.

    Hard limits, enforced here rather than left to the caller:
      - the scheme must be https, so a plaintext probe cannot leak anything;
      - credentials must not be embedded in the URL;
      - only anonymous GET requests are sent, with no cookie, no authorization header
        and no request body, so the probe carries no member data and no secret;
      - only status codes, hop URLs and certificate dates are kept, never responses.

    Items that need business data are refused with UnsupportedChecker and served by a
    read-only data adapter instead of being pulled over the network.
    """

    name = "http"

    def __init__(self, base_url: str, timeout: float = 8.0) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("HTTP 观测通道只接受 https 地址，明文探测未实现")
        if "@" in base_url.split("//", 1)[-1].split("/", 1)[0]:
            raise ValueError("地址里不能带账号口令，观测通道不接受凭据")
        host = _host_of(base_url)
        if not host:
            raise ValueError("地址缺少主机名")
        _refuse_internal_host(host)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _open(self, url: str, follow: bool):
        _resolve_public(_host_of(url))
        handlers = [] if follow else [_NoRedirect()]
        opener = urllib.request.build_opener(*handlers)
        try:
            resp = opener.open(url, timeout=self.timeout)
            return resp.status, resp.url
        except urllib.error.HTTPError as exc:
            return exc.code, exc.url

    def _chain(self, path: str, follow: bool) -> tuple[int, list[dict[str, Any]]]:
        hops: list[dict[str, Any]] = []
        url = self.base_url + path
        for _ in range(8):
            status, final = self._open(url, follow)
            hops.append({"scheme": final.split(":", 1)[0], "status": status, "url": final})
            if follow or status not in (301, 302, 303, 307, 308):
                return status, hops
            break
        return hops[-1]["status"], hops

    def observe(self, item_id: str, checker: str, params: dict[str, Any]) -> dict[str, Any]:
        if checker == "status_in":
            status, _ = self._open(self.base_url + params["path"], False)
            return {"status": status}
        if checker == "tls_chain":
            status, hops = self._chain(params.get("start", "/"), True)
            if not hops:
                hops = [{"scheme": "https", "status": status, "url": self.base_url}]
            return {"hops": hops}
        if checker == "min_cert_days":
            return {"domain": self.base_url, "not_after": _peer_cert_not_after(self.base_url)}
        if checker == "ports_closed":
            host = _host_of(self.base_url)
            ports = {p: {"reachable": _tcp_open(host, int(p), self.timeout)} for p in params["ports"]}
            return {"ports": ports}
        raise UnsupportedChecker(checker + " 需要数据源适配器，不能只靠 HTTP 观测")


def _host_of(base_url: str) -> str:
    return base_url.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0]


_INTERNAL_SUFFIXES = (".internal", ".local", ".localdomain", ".home.arpa", ".intranet", ".lan")


def _ip_of(host: str):
    """Return the parsed address when the host is an IP literal, otherwise None."""
    try:
        return ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None


def _refuse_internal_host(host: str) -> None:
    """Reject loopback, private, link local, reserved and internal names up front.

    A probe that can be pointed at an internal address is a server side request forgery
    gadget, so the target is validated before any socket is opened instead of after.
    """
    name = host.strip().lower()
    if not name:
        raise ValueError("地址缺少主机名")
    if "." not in name:
        raise ValueError("观测目标必须是有域名的公网主机，单标签主机一律拒绝：" + name)
    if name.endswith(_INTERNAL_SUFFIXES):
        raise ValueError("观测目标不能是内部域名：" + name)
    address = _ip_of(name)
    if address is not None:
        if (address.is_private or address.is_loopback or address.is_link_local
                or address.is_reserved or address.is_multicast or address.is_unspecified):
            raise ValueError("观测目标不能是内网或保留地址：" + name)


def _resolve_public(host: str) -> None:
    """Resolve the host and refuse it when any answer lands in a non public range.

    Best effort only: it catches a name that points inside, it does not defeat a rebinding
    attacker between this check and the connection.
    """
    _refuse_internal_host(host)
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise TransportError("无法解析观测目标：" + host + "（" + str(exc) + "）")
    for info in infos:
        address = _ip_of(info[4][0])
        if address is None:
            continue
        if (address.is_private or address.is_loopback or address.is_link_local
                or address.is_reserved or address.is_unspecified):
            raise ValueError("观测目标解析到内网地址，已拒绝：" + host)


def _tcp_open(host: str, port: int, timeout: float) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def _peer_cert_not_after(base_url: str) -> str:
    """Read the leaf certificate expiry date as an ISO date string."""
    from cryptography import x509

    host = _host_of(base_url)
    context = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=8) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            der = tls.getpeercert(binary_form=True)
    cert = x509.load_der_x509_certificate(der)
    return cert.not_valid_after_utc.date().isoformat()
