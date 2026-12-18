#!/usr/bin/env python3
"""Cross-MCP deep subsidiary bidding, planned-project & hi-tech cert probe for business-opportunity-skill."""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import threading
import time
import pathlib
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence

from mcp_server_wrapper import local_stdio_env


_SERVER_MAP = {
    "bidding": ("BIDDING", "bidding-mcp-server"),
    "qualification": ("QUALIFICATION", "qualification-mcp-server"),
}


def _find_repo_root() -> Optional[pathlib.Path]:
    env_root = os.environ.get("HANDAAS_MCP_SERVER_ROOT")
    if env_root:
        p = pathlib.Path(env_root).expanduser()
        if p.exists():
            return p
    here = pathlib.Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "handaas-mcp-server"
        if cand.is_dir():
            return cand
    return None


def _get_connection(domain: str) -> Optional[Dict[str, str]]:
    prefix, server_dir = _SERVER_MAP[domain]
    url = os.environ.get(f"{prefix}_MCP_URL", "").strip()
    tok = os.environ.get(f"{prefix}_MCP_TOKEN", "").strip()
    if url:
        return {"mode": "remote", "url": url, "token": tok}
    repo_root = _find_repo_root()
    if repo_root:
        spath = repo_root / server_dir / "server" / "mcp_server.py"
        if spath.is_file():
            return {"mode": "local", "server_path": str(spath)}
    return None


def _sys_exec() -> str:
    py = os.environ.get("HANDAAS_MCP_PYTHON", "").strip()
    if py:
        return py
    repo_root = _find_repo_root()
    if repo_root:
        venv_py = repo_root / "mcp_env" / "bin" / "python"
        if venv_py.is_file():
            return str(venv_py)
    return sys.executable or "python3"


def _plain(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return _plain(obj.model_dump())
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_plain(v) for v in obj]
    return obj


def _extract_result(res: Any) -> Any:
    raw = _plain(res)
    if isinstance(raw, dict):
        sc = raw.get("structuredContent")
        if sc is not None:
            return sc
        for blk in raw.get("content") or []:
            if isinstance(blk, dict) and isinstance(blk.get("text"), str):
                txt = blk["text"].strip()
                try:
                    return json.loads(txt)
                except Exception:
                    return {"text": txt}
    return raw


def _as_result(raw: Any) -> Any:
    if isinstance(raw, dict) and isinstance(raw.get("result"), (dict, list)):
        return raw["result"]
    return raw


def _is_err(res: Any) -> bool:
    return isinstance(res, dict) and "_error" in res


def _text(v: Any, limit: int = 0) -> str:
    if v in (None, "", [], {}):
        return ""
    s = " ".join(str(v).split())
    return s[:limit] if limit and len(s) > limit else s


def _int_val(v: Any) -> Optional[int]:
    if v in (None, "", "-", "—", []) or isinstance(v, bool):
        return None
    try:
        return int(float(str(v).replace(",", "").strip()))
    except (ValueError, TypeError):
        return None


def _first_list(raw: Any) -> List[Dict[str, Any]]:
    obj = _as_result(raw)
    if isinstance(obj, list):
        return [x for x in obj if isinstance(x, dict)]
    if isinstance(obj, dict):
        for k in ("resultList", "items", "list", "rows", "records", "data"):
            v = obj.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def _total_of(raw: Any, fallback_len: int) -> int:
    obj = _as_result(raw)
    if isinstance(obj, dict):
        for k in ("total", "totalCount", "count"):
            iv = _int_val(obj.get(k))
            if iv is not None:
                return iv
    return fallback_len


DEFAULT_PRODUCT_QPS = 5.0

_TOOL_PRODUCT_IDS: Dict[str, tuple[str, ...]] = {
    "bid_bigdata_bidding_info": ("66bf124bf134a4c21b4fc2fa",),
    "bid_bigdata_planned_projects": ("66f3d8c064bd2be52d68a134",),
    "qualification_bigdata_hitech_enterprise_cert": ("669f8ec259dda752d9799950",),
}


def _resolve_product_qps(default: float = DEFAULT_PRODUCT_QPS) -> float:
    raw = os.environ.get("HANDAAS_PRODUCT_QPS")
    if raw is None or not str(raw).strip():
        return default
    try:
        val = float(str(raw).strip())
    except ValueError:
        return default
    if val != val or val == float("inf") or val == float("-inf"):
        return default
    return val


def _product_keys_for_tool(tool: str) -> tuple[str, ...]:
    return _TOOL_PRODUCT_IDS.get(tool) or (tool,)


class _AsyncProductRateLimiter:
    """相同 product_id 的异步频率限制器（默认 5 QPS，不同商品互不阻塞）。"""

    def __init__(self, qps: Optional[float] = None) -> None:
        self._fixed_qps = qps
        self._lock = threading.Lock()
        self._next_allowed: Dict[str, float] = {}

    def _qps(self) -> float:
        return _resolve_product_qps() if self._fixed_qps is None else self._fixed_qps

    def _reserve_wait(self, product_ids: Sequence[str]) -> float:
        qps = self._qps()
        keys = tuple(dict.fromkeys(pid for pid in product_ids if pid))
        if qps <= 0 or not keys:
            return 0.0
        interval = 1.0 / qps
        with self._lock:
            now = time.monotonic()
            if len(self._next_allowed) > 1024:
                self._next_allowed = {k: v for k, v in self._next_allowed.items() if v > now}
            scheduled = max([now, *(self._next_allowed.get(k, now) for k in keys)])
            next_slot = scheduled + interval
            for k in keys:
                self._next_allowed[k] = next_slot
            return max(0.0, scheduled - now)

    async def acquire(self, *product_ids: str) -> float:
        wait = self._reserve_wait(product_ids)
        if wait > 0:
            await asyncio.sleep(wait)
        return wait

    def reset(self, product_id: Optional[str] = None) -> None:
        with self._lock:
            if product_id is None:
                self._next_allowed.clear()
            else:
                self._next_allowed.pop(product_id, None)


_PRODUCT_RATE_LIMITER = _AsyncProductRateLimiter()


class _SiblingClient:
    """Persistent multi-server client scoped strictly to bidding and qualification."""

    def __init__(self, domains: Sequence[str]) -> None:
        self._domains = list(domains)
        self._sessions: Dict[str, Any] = {}
        self._domain_locks: Dict[str, asyncio.Lock] = {}
        self._tools: Dict[str, set[str]] = {}
        self._stack = contextlib.AsyncExitStack()

    async def __aenter__(self) -> "_SiblingClient":
        await self._stack.__aenter__()
        return self

    async def __aexit__(self, *exc: Any) -> None:
        try:
            await self._stack.__aexit__(*exc)
        except BaseException:
            pass
        self._sessions.clear()

    async def ensure(self, domain: str) -> Optional[Any]:
        if domain in self._sessions:
            return self._sessions[domain]
        lock = self._domain_locks.setdefault(domain, asyncio.Lock())
        async with lock:
            return await self._ensure_locked(domain)

    async def _ensure_locked(self, domain: str) -> Optional[Any]:
        if domain in self._sessions:
            return self._sessions[domain]
        conn = _get_connection(domain)
        if not conn:
            return None
        try:
            from mcp import ClientSession, StdioServerParameters
            if conn["mode"] == "remote":
                import httpx
                from mcp.client.streamable_http import streamable_http_client
                try:
                    from multi_mcp_client import _make_sse_safe_http_client
                except Exception:
                    _make_sse_safe_http_client = None

                headers: Dict[str, str] = {}
                tok = conn.get("token", "")
                if tok and "token=" not in conn["url"]:
                    headers["Authorization"] = f"Bearer {tok}"
                http_factory = _make_sse_safe_http_client or (lambda hm, **kw: hm.AsyncClient(**kw))
                hc = await self._stack.enter_async_context(
                    http_factory(httpx, headers=headers, timeout=httpx.Timeout(60, read=120), follow_redirects=True)
                )
                streams = await self._stack.enter_async_context(streamable_http_client(url=conn["url"], http_client=hc))
                r, w, *_ = streams
            else:
                from mcp.client.stdio import stdio_client

                spath = pathlib.Path(conn["server_path"])
                cwd = str(spath.resolve().parents[1])
                wrapper = str(pathlib.Path(__file__).resolve().parent / "mcp_server_wrapper.py")
                params = StdioServerParameters(command=_sys_exec(), args=[wrapper, str(spath)], env=local_stdio_env(), cwd=cwd)
                streams = await self._stack.enter_async_context(stdio_client(params))
                r, w, *_ = streams
            session = await self._stack.enter_async_context(ClientSession(r, w))
            await session.initialize()
            tlist = _plain(await session.list_tools())
            self._tools[domain] = {str(t.get("name")) for t in (tlist.get("tools") or []) if isinstance(t, dict) and t.get("name")}
            self._sessions[domain] = session
            return session
        except Exception:
            return None

    async def call(self, domain: str, tool: str, args: Dict[str, Any], *, timeout: int = 45) -> Any:
        sess = await self.ensure(domain)
        if sess is None:
            return {"_error": f"{domain} MCP 不可用"}
        if self._tools.get(domain) and tool not in self._tools[domain]:
            return {"_error": f"{domain}:{tool} 未注册"}
        try:
            await _PRODUCT_RATE_LIMITER.acquire(*_product_keys_for_tool(tool))
            res = await asyncio.wait_for(sess.call_tool(tool, args), timeout=timeout)
            return _extract_result(res)
        except Exception as exc:
            return {"_error": f"[{domain}:{tool}] {exc}"}


def select_subsidiaries(enterprise: str, investments: Sequence[Mapping[str, Any]], max_entities: int) -> List[Dict[str, str]]:
    """Select active top corporate subsidiaries for L4 bidding/planned/hitech penetration."""
    out: List[Dict[str, str]] = []
    seen: set[str] = {enterprise}
    for item in investments:
        if len(out) >= max_entities:
            break
        if not isinstance(item, Mapping):
            continue
        name = _text(item.get("name") or item.get("entName") or item.get("investEnterprise"))
        if not name or name == "-" or name in seen or "其他" in name:
            continue
        status_raw = item.get("operStatus") or item.get("status")
        status = _text(status_raw.get("value") if isinstance(status_raw, Mapping) else status_raw) or "-"
        if any(bad in status for bad in ("注销", "吊销", "清算")):
            continue
        ratio = _text(item.get("ratio") or item.get("fundedRatio") or item.get("investmentRatio")) or "-"
        seen.add(name)
        out.append({"name": name, "relation": "对外投资子公司", "ratio": ratio, "status": status})

    # Always include parent target if no subsidiaries found so planned projects & hi-tech cert still enrich L4
    if not out and enterprise and enterprise != "-":
        out.append({"name": enterprise, "relation": "目标本企", "ratio": "100%", "status": "主主体"})
    return out[:max_entities]


async def _probe_async(enterprise: str, investments: Sequence[Mapping[str, Any]], max_entities: int) -> Dict[str, Any]:
    errors: List[str] = []
    targets = select_subsidiaries(enterprise, investments, max_entities) if max_entities > 0 else []
    if not targets:
        return {"subsidiary_probes": [], "probed_count": 0, "errors": []}

    async with _SiblingClient(["bidding", "qualification"]) as cli:
        async def _one(t: Dict[str, str]) -> Dict[str, Any]:
            nm = t["name"]
            bid_res, plan_res, hi_res = await asyncio.gather(
                cli.call("bidding", "bid_bigdata_bidding_info", {"matchKeyword": nm, "keywordType": "name", "pageIndex": 1, "pageSize": 10}),
                cli.call("bidding", "bid_bigdata_planned_projects", {"matchKeyword": nm, "keywordType": "name", "pageIndex": 1, "pageSize": 10}),
                cli.call("qualification", "qualification_bigdata_hitech_enterprise_cert", {"matchKeyword": nm, "keywordType": "name", "pageIndex": 1, "pageSize": 10}),
            )
            if _is_err(bid_res) and _is_err(plan_res) and _is_err(hi_res):
                errors.append(f"{nm}: 关联标讯与资质查询失败")

            bid_rows = _first_list(bid_res) if not _is_err(bid_res) else []
            plan_rows = _first_list(plan_res) if not _is_err(plan_res) else []
            hi_rows = _first_list(hi_res) if not _is_err(hi_res) else []

            bid_total = _total_of(bid_res, len(bid_rows)) if not _is_err(bid_res) else 0
            plan_total = _total_of(plan_res, len(plan_rows)) if not _is_err(plan_res) else 0
            hi_total = _total_of(hi_res, len(hi_rows)) if not _is_err(hi_res) else 0

            latest_plan = "-"
            planned_samples: List[Dict[str, str]] = []
            for p_item in plan_rows[:3]:
                if not isinstance(p_item, Mapping):
                    continue
                p_title = _text(
                    p_item.get("ppTitle") or p_item.get("projectName") or p_item.get("title") or p_item.get("name"),
                    limit=72,
                )
                p_time = _text(p_item.get("ppApprovalTime") or p_item.get("ppPublishTime") or p_item.get("publishDate"), limit=16)
                reg_obj = p_item.get("ppRegion") if isinstance(p_item.get("ppRegion"), Mapping) else {}
                p_reg = _text(reg_obj.get("city") or reg_obj.get("province") or p_item.get("region"), limit=20)
                if p_title:
                    planned_samples.append({"title": p_title, "date": p_time or "-", "region": p_reg or "-"})
            if planned_samples:
                p0 = planned_samples[0]
                latest_plan = f"{p0['title']}（{p0['date']}）" if p0["date"] != "-" else p0["title"]
            hitech_label = f"命中高新资质({hi_total}条)" if hi_total > 0 else "未检出高新记录"

            signals: List[str] = []
            if plan_total > 0:
                signals.append(f"拟建项目({plan_total})")
            if bid_total > 0:
                signals.append(f"标讯({bid_total})")
            if hi_total > 0:
                signals.append("高新技术企业")
            return {
                "name": nm,
                "relation": t["relation"],
                "ratio": t["ratio"],
                "status": t["status"],
                "bid_total": bid_total,
                "planned_total": plan_total,
                "hitech_count": hi_total,
                "hitech_status": hitech_label,
                "latest_planned_project": latest_plan,
                "planned_samples": planned_samples,
                "signal_summary": "、".join(signals) or "暂无标讯/拟建/高新公开命中",
                "has_active_signal": bool(plan_total > 0 or bid_total > 0 or hi_total > 0),
            }

        results = await asyncio.gather(*(_one(t) for t in targets))

    results = sorted(results, key=lambda x: (-int(x["planned_total"]), -int(x["bid_total"]), x["name"]))
    return {
        "subsidiary_probes": results,
        "probed_count": len(results),
        "errors": errors[:10],
    }


def probe_subsidiaries_bizopp(
    enterprise: str,
    investments: Sequence[Mapping[str, Any]],
    *,
    max_entities: int = 10,
) -> Dict[str, Any]:
    """Synchronously probe top subsidiaries across bidding (bidding + planned projects) and qualification (hi-tech cert)."""
    if not enterprise or enterprise == "-":
        return {"subsidiary_probes": [], "probed_count": 0, "errors": []}
    try:
        return asyncio.run(_probe_async(enterprise, investments, max_entities=max_entities))
    except Exception as exc:
        return {"subsidiary_probes": [], "probed_count": 0, "errors": [f"子公司商机穿透异常: {exc}"]}
