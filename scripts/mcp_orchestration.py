#!/usr/bin/env python3
"""Business-opportunity MCP orchestration: tool plan + multi-source collection + normalization.

Selects high-value tools across 6 MCP servers, tuned for sales lead evaluation:

  enterprise     : base_info / holders / investments / key persons
  operation      : business-scale / financing / company-trends / rankings
  bidding        : procurement_stats / bid_win_stats / bidding_info
  news           : news_stats (sentiment distribution / trend)
  cloudmigration : cloud_assets (cloud assets / domains / spending)
  recruitment    : trend / employer-profile (expansion signals)

Two collection modes:
  * live  — connect to the 6 MCP servers via MultiMcpClient (richest data)
  * cache — read pre-existing atomic report JSONs (reports_探迹/) for dry-run

Both normalize into the SAME unified structure consumed by cross_analysis.
"""

from __future__ import annotations

import asyncio
import copy
import json
import pathlib
from typing import Any, Dict, List, Mapping, Optional

from common import adaptive_tail_pages, billing_unconfirmed, collect_detail_pages
from multi_mcp_client import MultiMcpClient, MultiMcpError
import risk_time_split as _rts

# Live detail interfaces traversed against their upstream total. Only tools
# whose input schema accepts pageIndex/pageSize AND that return a detail
# resultList+total are listed here; stats/summary, profile, fuzzy-resolution
# and single-shot interfaces stay one call.
#   key (from build_mcp_calls) -> safe interface label
PAGED_DETAIL_TOOLS: Dict[str, str] = {
    "bid_info": "招投标标讯明细",
    "bid_planned": "拟建项目明细",
    "op_rankings": "企业上榜榜单明细",
}

# Upstream pageSize caps strictly enforced before requesting any paged tool.
UPSTREAM_PAGE_SIZE_CAPS: Dict[str, int] = {
    "operation_insight_enterprise_rankings": 10,
    "operation_insight_similar_projects": 10,
    "bid_bigdata_bidding_info": 50,
    "bid_bigdata_planned_projects": 50,
}


def _clamp_page_size(tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(args)
    cap = UPSTREAM_PAGE_SIZE_CAPS.get(tool)
    if cap is not None and "pageSize" in out:
        try:
            out["pageSize"] = max(1, min(int(out["pageSize"]), cap))
        except (TypeError, ValueError):
            out["pageSize"] = cap
    return out

# Detail-list interfaces that return resultList+total but whose tool input
# schema accepts only ``keyword`` (no pageIndex/pageSize). They stay a single
# call; when upstream total exceeds the rows returned we disclose the gap so
# consumers know the collection cannot be completed.
SCHEMA_LIMITED_DETAIL: Dict[str, str] = {
    "ent_invest": "对外投资明细",
    "ent_person": "主要人员明细",
}

# The first detail page also discovers the upstream total.
DEFAULT_DETAIL_MAX_PAGES = 5


def _canonical_request_key(domain: str, tool: str, arguments: Mapping[str, Any]) -> str:
    """Canonical identity for a paid request so identical calls are never repaid."""
    return json.dumps(
        [domain, tool, dict(arguments)], sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )

# --------------------------------------------------------------------------- #
# Generic extractors
# --------------------------------------------------------------------------- #


def _is_api_error(value: Any) -> bool:
    """Return True only for an explicit protocol/tool/upstream error envelope."""
    markers = (
        "接口调用失败",
        "查询失败",
        "状态码：4",
        "状态码：5",
        "error executing tool",
        "unknown tool",
        "validation error",
        "signature",
        "credential",
        "unauthorized",
        "forbidden",
    )
    if value is None:
        return False
    if isinstance(value, str):
        return any(m in value.lower() for m in markers)
    if isinstance(value, dict):
        if (
            value.get("_error")
            or value.get("isError") is True
            or value.get("is_error") is True
        ):
            return True
        code = value.get("code")
        if code not in (None, 0, "0", 200, "200"):
            return True
        # A text-only tool response can itself be an error envelope.  Do not
        # recursively scan normal business fields/URLs for words such as
        # "error" or "signature".
        if set(value).issubset({"text", "message", "code"}):
            return _is_api_error(value.get("text") or value.get("message"))
        if "error" in value and isinstance(value.get("error"), (str, dict)):
            return True
    return False


def _first_list(value: Any) -> List[Any]:
    if _is_api_error(value):
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in (
            "resultList",
            "list",
            "items",
            "data",
            "holderList",
            "stockHolderList",
            "fpFinancingList",
            "tpQualificationList",
            "punishmentList",
            "anomalyList",
            "tmTypeList",
            "tmStatusList",
            "winbidStatList",
            "winbidAreaStat",
            "tenderStatList",
            "sentimentLabelList",
        ):
            if isinstance(value.get(key), list):
                return value[key]
    return []


def _tool_errors(raw: Mapping[str, Any]) -> Dict[str, str]:
    errors: Dict[str, str] = {}
    for key, value in raw.items():
        if str(key).startswith("_"):
            continue
        pending = billing_unconfirmed(value)
        if pending:
            errors[str(key)] = pending["_error"]
        elif _is_api_error(value):
            errors[str(key)] = "工具调用失败"
    return errors


def _safe_total(value: Any) -> Optional[int]:
    if isinstance(value, dict):
        if _is_api_error(value):
            return None
        t = value.get("total")
        try:
            return int(t) if t is not None else None
        except (TypeError, ValueError):
            return None
    return None


def _text(value: Any, limit: int = 0) -> str:
    if value is None:
        return ""
    t = (
        json.dumps(value, ensure_ascii=False)
        if isinstance(value, (dict, list))
        else str(value)
    )
    t = " ".join(t.split())
    return (t[: limit - 1].rstrip() + "…") if (limit and len(t) > limit) else t


def _int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float(value: Any) -> Optional[float]:
    try:
        return float(str(value).replace(",", "").replace("万", "").replace("亿", ""))
    except (TypeError, ValueError):
        return None


def _amount(value: Any) -> str:
    """Parse a HandaaS amount field into readable text.

    Accepts: {"coinType":"人民币","value":2e9} | 20000 | "100万" | "人民币 100万"
    """
    if value in (None, "", "-"):
        return "-"
    if isinstance(value, dict):
        val = value.get("value")
        coin = value.get("coinType") or value.get("currency") or ""
        if val is None:
            return "-"
        try:
            fv = float(val)
        except (TypeError, ValueError):
            return f"{coin} {val}".strip()
        if fv >= 1e8:
            return f"{coin} {fv / 1e8:.2f}亿".strip()
        if fv >= 1e4:
            return f"{coin} {fv / 1e4:.0f}万".strip()
        return f"{coin} {fv:.0f}".strip()
    return str(value)


def _industry_text(value: Any) -> str:
    """Flatten a nested industry dict into '一级/二级/三级' text."""
    if not isinstance(value, dict):
        return str(value) if value else "-"
    parts = []
    for k in ("firstIndustry", "secondIndustry", "thirdIndustry", "fourthIndustry"):
        v = value.get(k)
        if v and str(v) not in parts:
            parts.append(str(v))
    return " / ".join(parts) if parts else "-"


def _amount_num(value: Any) -> Optional[float]:
    """Extract the numeric value from a HandaaS amount field."""
    if isinstance(value, dict):
        return _float(value.get("value"))
    return _float(value)


def _kv_addr(value: Any) -> str:
    """Extract address string from a nested addressValue dict."""
    if isinstance(value, dict):
        return str(value.get("value") or value.get("address") or "-")
    return str(value) if value else ""


# --------------------------------------------------------------------------- #
# Live collection: MCP tool plan
# --------------------------------------------------------------------------- #
def build_mcp_calls(
    enterprise: str, keyword_type: str
) -> List[tuple[str, str, str, Dict[str, Any]]]:
    """Return [(key, domain, tool, args), ...] for all business-opportunity tools."""
    ent_kw: Dict[str, Any] = {"keyword": enterprise}
    mk_kw: Dict[str, Any] = {"matchKeyword": enterprise, "keywordType": keyword_type}
    return [
        # --- enterprise (工商) ---
        ("ent_base", "enterprise", "enterprise_get_enterprise_base_info", ent_kw),
        ("ent_holder", "enterprise", "enterprise_get_enterprise_holder_info", ent_kw),
        ("ent_invest", "enterprise", "enterprise_get_enterprise_invest_info", ent_kw),
        (
            "ent_person",
            "enterprise",
            "enterprise_get_enterprise_main_person_info",
            ent_kw,
        ),
        # --- operation (经营) ---
        ("op_scale", "operation", "operation_insight_business_scale", mk_kw),
        ("op_financing", "operation", "operation_insight_financing_info", mk_kw),
        ("op_trends", "operation", "operation_insight_company_trends", mk_kw),
        (
            "op_rankings",
            "operation",
            "operation_insight_enterprise_rankings",
            _clamp_page_size("operation_insight_enterprise_rankings", {**mk_kw, "pageSize": 10}),
        ),
        # --- bidding (招投标 + 拟建项目) ---
        ("bid_procurement", "bidding", "bid_bigdata_procurement_stats", mk_kw),
        ("bid_win_stats", "bidding", "bid_bigdata_bid_win_stats", mk_kw),
        (
            "bid_info",
            "bidding",
            "bid_bigdata_bidding_info",
            _clamp_page_size("bid_bigdata_bidding_info", {**mk_kw, "pageSize": 50}),
        ),
        (
            "bid_planned",
            "bidding",
            "bid_bigdata_planned_projects",
            _clamp_page_size("bid_bigdata_planned_projects", {**mk_kw, "pageSize": 50}),
        ),
        # --- news (舆情) ---
        ("news_stats", "news", "news_bigdata_news_stats", mk_kw),
        # --- cloudmigration (上云) ---
        ("cloud_assets", "cloudmigration", "cloudmigration_cloud_assets", mk_kw),
        # --- recruitment (招聘) ---
        ("rec_profile", "recruitment", "recruitment_employer_profile", mk_kw),
        # --- risk (防伪商机信用双轨排查：当前/近12月 vs 历史已结) ---
        ("risk_litigation", "risk", "risk_insight_litigation_risk_profile", mk_kw),
        ("risk_penalties", "risk", "risk_insight_penalties", mk_kw),
        ("risk_anomalies", "risk", "risk_insight_business_anomalies", mk_kw),
        ("risk_restrictions", "risk", "risk_insight_consumption_restrictions", mk_kw),
    ]


_ENTERPRISE_SUFFIXES = (
    "公司",
    "集团",
    "有限",
    "院",
    "厂",
    "中心",
    "事务所",
    "合作社",
    "合伙",
)


def is_full_name(raw: str) -> bool:
    return any(s in (raw or "") for s in _ENTERPRISE_SUFFIXES)


async def resolve_enterprise(client: MultiMcpClient, keyword: str, *, call: Any = None) -> Dict[str, Any]:
    """Resolve a keyword to a canonical enterprise name via enterprise MCP fuzzy search."""
    keyword = (keyword or "").strip()
    if not keyword:
        return {"keyword": "", "enterprise": "", "resolved": False}
    if is_full_name(keyword):
        return {
            "keyword": keyword,
            "enterprise": keyword,
            "resolved": True,
            "reason": "视为企业全称",
        }
    fuzzy = await (call or client.call)(
        "enterprise",
        "enterprise_get_keyword_search",
        {"matchKeyword": keyword, "pageSize": 5},
    )
    pending = billing_unconfirmed(fuzzy)
    if pending:
        raise ValueError(pending["_error"])
    candidates = [
        str(rec.get("name") or "").strip()
        for rec in _first_list(fuzzy)
        if isinstance(rec, dict) and str(rec.get("name") or "").strip()
    ]
    exact = next((name for name in candidates if name == keyword), None)
    if exact:
        return {
            "keyword": keyword,
            "enterprise": exact,
            "resolved": True,
            "reason": "精确名称命中",
        }
    if len(candidates) == 1:
        return {
            "keyword": keyword,
            "enterprise": candidates[0],
            "resolved": True,
            "reason": "唯一候选补全",
        }
    reason = (
        "模糊查询存在多个候选，未自动确认主体"
        if candidates
        else "模糊查询未命中，停止后续查询"
    )
    return {
        "keyword": keyword,
        "enterprise": keyword,
        "resolved": False,
        "reason": reason,
        "candidates": candidates,
    }


async def _collect_live(
    enterprise: str, keyword_type: str, *, detail_max_pages: Optional[int] = None
) -> Dict[str, Any]:
    """Connect to 6 MCP servers, resolve name, fan out all tool calls with
    bounded total-driven pagination for detail-list interfaces.

    An explicit detail_max_pages is a hard per-interface cap. Without it,
    the default budget can grow within the configured limit for a stable tail.
    """
    budget = detail_max_pages if detail_max_pages is not None else DEFAULT_DETAIL_MAX_PAGES
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("detail_max_pages 必须为正整数或 None")
    tail_pages = adaptive_tail_pages() if detail_max_pages is None else 0
    loop = asyncio.get_running_loop()
    async with MultiMcpClient() as client:

        # Client-scoped request reuse: identical domain+tool+params within this
        # task share ONE in-flight awaitable (failures included) and are never
        # repaid. Lives and dies with this client/task; no persistent cache.
        inflight: Dict[str, asyncio.Future] = {}
        executed = 0
        reused = 0

        async def _call_once(domain: str, tool: str, arguments: Dict[str, Any]) -> Any:
            nonlocal executed, reused
            key = _canonical_request_key(domain, tool, arguments)
            existing = inflight.get(key)
            if existing is not None:
                reused += 1
                return copy.deepcopy(await asyncio.shield(existing))
            task = asyncio.ensure_future(client.call(domain, tool, arguments))
            inflight[key] = task
            executed += 1
            return copy.deepcopy(await task)
        if keyword_type == "name":
            resolved = await resolve_enterprise(client, enterprise, call=_call_once)
        else:
            resolved = {"keyword": enterprise, "enterprise": enterprise,
                        "resolved": bool(enterprise.strip()), "reason": "使用显式企业标识"}
        if not resolved.get("resolved"):
            candidates = "；".join(resolved.get("candidates") or [])
            detail = f"候选企业：{candidates}。" if candidates else "请核对企业查询工具状态与输入。"
            raise ValueError("企业主体未唯一确认，已停止后续付费查询；请确认企业全称或明确企业标识。" + detail)
        canon = resolved["enterprise"] or enterprise
        calls = build_mcp_calls(canon, keyword_type)
        paged = [c for c in calls if c[0] in PAGED_DETAIL_TOOLS]
        plain = [c for c in calls if c[0] not in PAGED_DETAIL_TOOLS]

        needed: List[str] = []
        for _k, domain, _t, _a in calls:
            if domain not in needed:
                needed.append(domain)
        await client.warmup(needed)

        async def _one(key: str, domain: str, tool: str, args: Dict[str, Any]) -> tuple[str, Any]:
            return key, await _call_once(domain, tool, args)

        raw: Dict[str, Any] = {}
        tasks = [asyncio.ensure_future(_one(k, d, t, a)) for k, d, t, a in plain]
        for coro in asyncio.as_completed(tasks):
            try:
                key, value = await coro
                raw[key] = value
            except Exception as exc:  # last-resort isolation, mirrors call_many
                raw[f"_task_error_{len(raw)}"] = {"_error": str(exc)}

        pagination_payloads: Dict[str, Any] = {}
        for key, domain, tool, args in paged:
            label = PAGED_DETAIL_TOOLS[key]

            def _sync_call(_tool: str, _arguments: Dict[str, Any]) -> Any:
                future = asyncio.run_coroutine_threadsafe(
                    _call_once(domain, _tool, _arguments), loop
                )
                return future.result()

            collected = await asyncio.to_thread(
                collect_detail_pages,
                _sync_call, tool, args,
                get_rows=_first_list,
                get_total=lambda payload: payload.get("total") if isinstance(payload, dict) else None,
                is_error=_is_api_error,
                max_pages=budget,
                tail_pages=tail_pages,
            )
            raw[key] = collected
            pagination_payloads[label] = collected
        schema_limited: Dict[str, str] = {}
        for key, label in SCHEMA_LIMITED_DETAIL.items():
            payload = raw.get(key)
            total = _safe_total(payload)
            rows = _first_list(payload)
            if total is not None and total > len(rows):
                schema_limited[label] = (
                    f"{label}工具参数不含分页（仅 keyword），上游 total={total}、"
                    f"实际取得 {len(rows)} 条，其余 {total - len(rows)} 条无法遍历，采集不完整。"
                )
    raw["_resolved"] = resolved
    if pagination_payloads:
        raw["_pagination_payloads"] = pagination_payloads
    if schema_limited:
        raw["_schema_limited"] = schema_limited
    raw["_detail_max_pages"] = detail_max_pages
    raw["_call_usage"] = {
        "executed_requests": executed,
        "reused_requests": reused,
        "scope": "current_task_client_lifecycle",
    }
    return normalize_mcp(raw)


# --------------------------------------------------------------------------- #
# Cache collection: read pre-existing atomic report JSONs (dry-run)
# --------------------------------------------------------------------------- #
def _metric_value(report: Mapping[str, Any], label: str) -> Optional[str]:
    for m in report.get("metrics", []):
        if isinstance(m, dict) and label in str(m.get("label", "")):
            return str(m.get("value", ""))
    return None


def _metric_int(report: Mapping[str, Any], label: str) -> Optional[int]:
    v = _metric_value(report, label)
    return _int(v.replace(",", "").replace("万", "").replace("%", "")) if v else None


def _build_dry_run_fixture(enterprise: str) -> Dict[str, Any]:
    """Self-contained dry-run fixture for cold-start smoke tests when no reports_探迹/ cache exists."""
    name = str(enterprise or "示例商机科技股份有限公司").strip() or "示例商机科技股份有限公司"
    resolved_meta = {
        "keyword": name,
        "enterprise": name,
        "resolved": True,
        "reason": "离线演练样例（dry-run）",
    }
    base = {
        "企业名称": name,
        "统一社会信用代码": "91440300MA5DRYBIZ1",
        "法定代表人": "张示例",
        "企业类型": "股份有限公司（上市）",
        "行业": "制造业/专用设备制造业/智能装备制造",
        "注册资本": "人民币 5.00亿",
        "实缴资本": "人民币 5.00亿",
        "资本实缴率": "100.0%",
        "成立日期": "2014-05-12",
        "经营状态": "存续",
        "注册地址": "广东省深圳市南山区高新技术产业园",
        "经营范围": "智能感知设备、工业物联网平台与数字化制造系统研发、生产及销售。",
    }
    holders = [
        {"name": "示例产业控股集团有限公司", "ratio": "42.50%", "amount": "2.125亿元"},
        {"name": "深创智造股权投资基金（有限合伙）", "ratio": "15.80%", "amount": "7900万元"},
    ]
    investments = [
        {"name": f"{name[:6]}智能制造（苏州）有限公司", "ratio": "100%", "regCapital": "8000万元"},
        {"name": f"{name[:6]}数字云科技有限公司", "ratio": "80%", "regCapital": "3000万元"},
    ]
    operation = {
        "scale": {"staff": "1000-4999人", "turnover": "10亿以上"},
        "financing_count": 3,
        "financing_list": [
            {"financingSeries": "C轮", "financingTime": "2025-04-18", "financingAmount": "4.5亿元", "investorList": ["某产业资本"]},
            {"financingSeries": "B轮", "financingTime": "2023-06-10", "financingAmount": "1.8亿元", "investorList": ["智造创新基金"]},
            {"financingSeries": "A轮", "financingTime": "2021-03-22", "financingAmount": "6000万元", "investorList": ["启航创投"]},
        ],
        "trends": {
            "isStaffExpandIn6Month": 1,
            "isDiffAreaWinBidIn12Month": 1,
            "qualificationIn12MonthList": ["国家高新技术企业", "专精特新小巨人"],
        },
        "rankings": [
            {"rankingListName": "2025年中国智能制造百强榜（样例）", "rankingListYear": 2025, "rankingListLevel": "国家级", "rank": 38},
        ],
    }
    bidding = {
        "procurement_products": [
            {"name": "工业云平台与算力服务", "count": 14},
            {"name": "MES与质量追溯系统", "count": 9},
            {"name": "自动化视觉检测设备", "count": 7},
        ],
        "procurement_areas": [{"area": "广东省", "count": 18}, {"area": "江苏省", "count": 12}],
        "win_subjects": [{"name": "智能监测与自动化产线", "count": 46}],
        "win_areas": [{"area": "广东省", "count": 20}, {"area": "江苏省", "count": 14}, {"area": "浙江省", "count": 12}],
        "win_amounts": [
            {"range": "100万~500万", "count": 22, "percent": 47.8},
            {"range": "500万及以上", "count": 8, "percent": 17.4},
        ],
        "win_trends": [{"year": "2024", "count": 19}, {"year": "2025", "count": 27}],
        "bidding_list": [
            {"biddingId": "DRY-BIZ-1", "title": "华南智能制造基地MES及工业云采购招标公告（样例）", "role": "招标人", "publishTime": "2026-10-12"},
            {"biddingId": "DRY-BIZ-2", "title": "华东新能源视觉检测设备中标公告（样例）", "role": "中标人", "publishTime": "2026-09-20"},
        ],
        "bidding_total": 76,
        "buyer_bids": [{"biddingId": "DRY-BIZ-1", "title": "华南智能制造基地MES及工业云采购招标公告（样例）", "role": "招标人", "publishTime": "2026-10-12"}],
        "supplier_bids": [{"biddingId": "DRY-BIZ-2", "title": "华东新能源视觉检测设备中标公告（样例）", "role": "中标人", "publishTime": "2026-09-20"}],
        "planned_projects": [
            {"projectName": "二期智能装备数字化产线扩建项目（样例）", "region": "广东省深圳市", "publishTime": "2026-08-18"},
        ],
        "planned_total": 3,
    }
    news = {
        "sentiment": {"positive": 142, "neutral": 96, "negative": 4, "unknown": 2},
        "sentiment_trend": [{"month": "2026-08", "positive": 24, "negative": 1}, {"month": "2026-09", "positive": 28, "negative": 0}],
    }
    cloudmigration = {
        "effective_domain_num": 16,
        "sub_domain_num": 38,
        "cloud_server_num": "50-100台",
        "cloud_level": "高消费潜力",
        "cloud_servers": ["阿里云", "腾讯云"],
        "has_cdn": 1,
        "has_idc": 1,
        "has_cloud_storage": 1,
        "has_overseas": 0,
        "cdn_servers": ["阿里云CDN"],
    }
    recruitment = {
        "current": 92,
        "last_3m": 78,
        "last_3m_no": 64,
        "avg_salary": 15200.0,
        "welfare": ["五险一金", "年终奖", "股票期权", "带薪年假"],
        "position_keywords": ["工业软件架构师", "MES实施顾问", "视觉算法工程师", "大客户销售"],
        "business_keywords": ["智能制造", "工业互联网", "视觉质检"],
        "cities_count": 5,
        "cities_sample": ["深圳", "苏州", "上海", "武汉", "成都"],
    }
    risk_dual = _rts.analyze_risk_bundle_dual(
        litigation_profile={"sxbzxTotal": 0, "bzxTotal": 0, "cpwsTotal": 3, "caKaitingTotal": 1},
        penalties=[],
        anomalies=[],
        consumption_restrictions=[],
    )
    risk = {
        "litigation_profile": {"sxbzxTotal": 0, "bzxTotal": 0, "cpwsTotal": 3, "caKaitingTotal": 1},
        "penalties": [],
        "penalties_total": 0,
        "anomalies": [],
        "anomalies_total": 0,
        "consumption_restrictions": [],
        "restrictions_total": 0,
        "risk_dual_track": risk_dual,
    }
    return _wrap(
        resolved_meta,
        {},
        "cache",
        enterprise=name,
        base=base,
        holders=holders,
        investments=investments,
        persons=[],
        operation=operation,
        bidding=bidding,
        news=news,
        cloudmigration=cloudmigration,
        recruitment=recruitment,
        risk=risk,
        risk_dual_track=risk_dual,
    )


def _collect_cache(skills_root: str, enterprise: str) -> Dict[str, Any]:
    """Load atomic report JSONs from reports_探迹/ or build a clean self-contained dry-run fixture."""
    root = pathlib.Path(skills_root)
    reports_dir = root / "reports_探迹"
    if not reports_dir.exists():
        return _build_dry_run_fixture(enterprise)
    reports: Dict[str, Any] = {}
    for p in sorted(reports_dir.glob("*.json")):
        try:
            reports[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    if not reports:
        return _build_dry_run_fixture(enterprise)
    return normalize_reports(reports, enterprise)


# --------------------------------------------------------------------------- #
# Normalization — both modes produce THIS structure
# --------------------------------------------------------------------------- #
def normalize_mcp(raw: Mapping[str, Any]) -> Dict[str, Any]:
    """Normalize live MCP results into the unified cross-analysis structure."""
    resolved = raw.get("_resolved") or {}
    errors = _tool_errors(raw)
    pending_sources = sorted(
        str(key) for key, value in raw.items()
        if not str(key).startswith("_") and billing_unconfirmed(value)
    )

    # --- enterprise ---
    base_raw = raw.get("ent_base") or {}
    bi = base_raw.get("base_info") if isinstance(base_raw, dict) else {}
    if not isinstance(bi, dict):
        bi = {}
    base = {
        "企业名称": bi.get("name") or "-",
        "统一社会信用代码": bi.get("socialCreditCode") or bi.get("orgCode") or "-",
        "法定代表人": bi.get("legalRepresentative") or "-",
        "企业类型": bi.get("enterpriseType") or "-",
        "行业": _industry_text(bi.get("industry")),
        "注册资本": _amount(bi.get("regCapital")),
        "实缴资本": _amount(bi.get("realCapital") or bi.get("payAmountCount")),
        "成立日期": str(bi.get("foundTime") or "-"),
        "经营状态": bi.get("operStatus") or "-",
        "注册地址": bi.get("address") or _kv_addr(bi.get("addressValue")) or "-",
        "经营范围": _text(bi.get("business") or bi.get("businessScope"), limit=400)
        or "-",
    }
    # 实缴率：若实缴与注册资本都可量化则计算
    reg_v = _amount_num(bi.get("regCapital"))
    paid_v = _amount_num(bi.get("realCapital") or bi.get("payAmountCount"))
    if reg_v and paid_v is not None and reg_v > 0:
        base["资本实缴率"] = f"{paid_v / reg_v * 100:.1f}%"
    holders = _first_list(raw.get("ent_holder"))
    investments = _first_list(raw.get("ent_invest"))
    persons = _first_list(raw.get("ent_person"))

    # --- operation ---
    os_ = raw.get("op_scale") or {}
    of = raw.get("op_financing") or {}
    ot = raw.get("op_trends") or {}
    operation = {
        "scale": {
            "staff": os_.get("enterpriseScale") if isinstance(os_, dict) else None,
            "turnover": os_.get("annualTurnover") if isinstance(os_, dict) else None,
        },
        "financing_count": _int(of.get("fpFinancingCount"))
        if isinstance(of, dict)
        else None,
        "financing_list": _first_list(of.get("fpFinancingList"))
        if isinstance(of, dict)
        else [],
        "trends": ot if isinstance(ot, dict) else {},
        "rankings": _first_list(raw.get("op_rankings")),
    }

    # --- bidding (招投标 + 拟建项目，严格解耦采购统计与标讯明细) ---
    bp = raw.get("bid_procurement") or {}
    bw = raw.get("bid_win_stats") or {}
    bi_list = _first_list(raw.get("bid_info"))
    pl_list = _first_list(raw.get("bid_planned"))
    procurement = {} if (isinstance(bp, dict) and bp.get("text") == "查询数据为空") else (bp if isinstance(bp, dict) else {})
    bidding_list = [
        b
        for b in bi_list
        if isinstance(b, dict) and b.get("text") != "查询数据为空"
    ]
    planned_projects = [
        p
        for p in pl_list
        if isinstance(p, dict) and p.get("text") != "查询数据为空"
    ]
    buyer_bids = [
        b for b in bidding_list
        if any(tag in str(b.get("role") or "") for tag in ("招标", "采购"))
    ]
    supplier_bids = [
        b for b in bidding_list
        if any(tag in str(b.get("role") or "") for tag in ("中标", "候选", "供应"))
    ]
    # 中标统计
    win_stats = bw if isinstance(bw, dict) and bw.get("text") != "查询数据为空" else {}

    bidding = {
        "procurement_products": _first_list(
            procurement.get("purchasingProductStatList")
        ),
        "procurement_areas": _first_list(procurement.get("purchasingAreaStatList")),
        "win_subjects": _first_list(win_stats.get("winbidStatList")),
        "win_areas": _first_list(win_stats.get("winbidAreaStat")),
        "win_amounts": _first_list(win_stats.get("winbidAmountStatList")),
        "win_trends": _first_list(win_stats.get("winbidTrend")),
        "bidding_list": bidding_list,
        "bidding_total": _safe_total(raw.get("bid_info")) or len(bidding_list),
        "buyer_bids": buyer_bids,
        "supplier_bids": supplier_bids,
        "planned_projects": planned_projects,
        "planned_total": _safe_total(raw.get("bid_planned")) or len(planned_projects),
    }

    # --- news (舆情) ---
    ns = raw.get("news_stats") or {}
    if isinstance(ns, dict) and ns.get("text") == "查询数据为空":
        sentiment = {}
        sentiment_trend = []
    else:
        sentiment = ns.get("newsSentimentStats") if isinstance(ns, dict) else {}
        sentiment_trend = (
            _first_list(ns.get("newsSentimentTrend")) if isinstance(ns, dict) else []
        )

    news = {
        "sentiment": sentiment if isinstance(sentiment, dict) else {},
        "sentiment_trend": sentiment_trend,
    }

    # --- cloudmigration (上云) ---
    ca = raw.get("cloud_assets") or {}
    if isinstance(ca, dict) and ca.get("text") == "查询数据为空":
        cloud_assets = {}
    else:
        cloud_assets = ca if isinstance(ca, dict) else {}

    cloudmigration = {
        "effective_domain_num": _int(cloud_assets.get("effectiveSubDomainNum")),
        "sub_domain_num": _int(cloud_assets.get("subDomainNum")),
        "cloud_server_num": cloud_assets.get("cloudServerNumInterval"),
        "cloud_level": cloud_assets.get("cloudConsumptionScale"),
        "cloud_servers": _first_list(cloud_assets.get("cloudServerList")),
        "has_cdn": cloud_assets.get("hasCdn"),
        "has_idc": cloud_assets.get("hasIDC"),
        "has_cloud_storage": cloud_assets.get("hasCloudStorage"),
        "has_overseas": cloud_assets.get("hasOverseasCloudService"),
        "cdn_servers": _first_list(cloud_assets.get("cdnServerList")),
    }

    # --- recruitment ---
    rp = raw.get("rec_profile") or {}
    if isinstance(rp, dict) and rp.get("text") == "查询数据为空":
        rp = {}
    rec_cities = _first_list(rp.get("recruitingCities")) if isinstance(rp, dict) else []
    trunc_fields = rp.get("truncatedFields") if isinstance(rp, dict) and isinstance(rp.get("truncatedFields"), dict) else {}
    cities_total = _int((trunc_fields.get("recruitingCities") or {}).get("total")) if isinstance(trunc_fields.get("recruitingCities"), dict) else None
    recruitment = {
        "current": _int(rp.get("recruitingCurrentCount"))
        if isinstance(rp, dict)
        else None,
        "last_3m": _int(rp.get("recruitingLastThreeMonthCount"))
        if isinstance(rp, dict)
        else None,
        "last_3m_no": _int(rp.get("recruitingLastThreeMonthNo"))
        if isinstance(rp, dict)
        else None,
        "avg_salary": rp.get("recruitingAvgWorkingSalary")
        if isinstance(rp, dict)
        else None,
        "welfare": _first_list(rp.get("recruitingWelfareList") or rp.get("welfareList") or rp.get("benefitList"))
        if isinstance(rp, dict)
        else [],
        "position_keywords": _first_list(rp.get("recruitingPositionKeyWords")) if isinstance(rp, dict) else [],
        "business_keywords": _first_list(rp.get("recruitingBusinessKeyWords")) if isinstance(rp, dict) else [],
        "cities_count": cities_total or len(rec_cities),
        "cities_sample": rec_cities[:12],
    }

    # --- risk (防伪商机信用双轨核查) ---
    def _clean_risk_obj(v: Any) -> Any:
        if _is_api_error(v):
            return {}
        if isinstance(v, dict) and v.get("text") == "查询数据为空":
            return {}
        return v if isinstance(v, (dict, list)) else {}

    r_lit = _clean_risk_obj(raw.get("risk_litigation"))
    r_pen = _clean_risk_obj(raw.get("risk_penalties"))
    r_anom = _clean_risk_obj(raw.get("risk_anomalies"))
    r_cr = _clean_risk_obj(raw.get("risk_restrictions"))
    risk_dual = {}
    risk = {}
    if any((r_lit, r_pen, r_anom, r_cr)):
        risk_dual = _rts.analyze_risk_bundle_dual(
            litigation_profile=r_lit if isinstance(r_lit, dict) else None,
            penalties=r_pen,
            anomalies=r_anom,
            consumption_restrictions=r_cr,
        )
        risk = {
            "litigation_profile": r_lit if isinstance(r_lit, dict) else {},
            "penalties": _first_list(r_pen),
            "penalties_total": _safe_total(r_pen) or len(_first_list(r_pen)),
            "anomalies": _first_list(r_anom),
            "anomalies_total": _safe_total(r_anom) or len(_first_list(r_anom)),
            "consumption_restrictions": _first_list(r_cr),
            "restrictions_total": _safe_total(r_cr) or len(_first_list(r_cr)),
            "risk_dual_track": risk_dual,
        }

    return _wrap(
        resolved,
        errors,
        "live",
        enterprise=resolved.get("enterprise", ""),
        base=base,
        holders=holders,
        investments=investments,
        persons=persons,
        operation=operation,
        bidding=bidding,
        news=news,
        cloudmigration=cloudmigration,
        recruitment=recruitment,
        risk=risk,
        risk_dual_track=risk_dual,
        pagination_payloads=raw.get("_pagination_payloads") or {},
        schema_limited=raw.get("_schema_limited") or {},
        detail_max_pages=raw.get("_detail_max_pages"),
        billing_unconfirmed_sources=pending_sources,
        call_usage=raw.get("_call_usage") or {},
    )


def normalize_reports(
    reports: Mapping[str, Any], enterprise: str, *, resolved: bool = True
) -> Dict[str, Any]:
    """Normalize cached atomic report JSONs into the unified structure (dry-run)."""
    er = reports.get("enterprise-report", {}) if isinstance(reports, dict) else {}
    opr = (
        reports.get("enterprise-operation-report", {})
        if isinstance(reports, dict)
        else {}
    )
    br = reports.get("bidding-report", {}) if isinstance(reports, dict) else {}
    nr = reports.get("news-report", {}) if isinstance(reports, dict) else {}
    cr = reports.get("cloudmigration-report", {}) if isinstance(reports, dict) else {}
    recr = reports.get("recruitment-report", {}) if isinstance(reports, dict) else {}

    def _ca(report: Mapping[str, Any]) -> Mapping[str, Any]:
        return report.get("core_analysis", {}) if isinstance(report, dict) else {}

    # enterprise
    ec = _ca(er)
    base = (
        _kv_to_dict(ec.get("enterprise_base"))
        if isinstance(ec.get("enterprise_base"), list)
        else (ec.get("enterprise_base") or {})
    )
    # 补充 metrics 里的资本充实性字段
    for mlabel, bkey in [
        ("资本实缴率", "资本实缴率"),
        ("注册资本", "注册资本"),
        ("实缴资本", "实缴资本"),
    ]:
        mv = _metric_value(er, mlabel)
        if mv and not base.get(bkey):
            base[bkey] = mv
    holders = ec.get("holders") or []
    investments = ec.get("investments") or []
    persons = ec.get("key_persons") or []

    # operation
    opc = _ca(opr)
    operation = {
        "scale": _kv_to_dict(opc.get("business_scale")),
        "financing_count": _metric_int(opr, "融资次数"),
        "financing_list": opc.get("financing_info") or [],
        "trends": _kv_to_dict(opc.get("company_trends")),
        "rankings": opc.get("enterprise_rankings") or [],
    }

    # bidding (缓存模式尝试从 bidding-report 读取)
    bc = _ca(br)
    bidding = {
        "procurement_products": bc.get("procurement_products") or [],
        "procurement_areas": bc.get("procurement_areas") or [],
        "win_subjects": bc.get("win_subjects") or [],
        "win_areas": bc.get("win_areas") or [],
        "win_amounts": bc.get("win_amounts") or [],
        "win_trends": bc.get("win_trends") or [],
        "bidding_list": bc.get("bidding_list") or [],
        "bidding_total": _metric_int(br, "招投标参与数"),
    }

    # news (缓存模式尝试从 news-report 读取)
    nc = _ca(nr)
    news = {
        "sentiment": _kv_to_dict(nc.get("sentiment_stats")),
        "sentiment_trend": nc.get("sentiment_trend") or [],
    }

    # cloudmigration (缓存模式尝试从 cloudmigration-report 读取)
    cc = _ca(cr)
    cloudmigration = {
        "effective_domain_num": _metric_int(cr, "有效域名数"),
        "sub_domain_num": _metric_int(cr, "子域名数"),
        "cloud_server_num": _pick(cc, "云用量", "cloudServerNumInterval"),
        "cloud_level": _pick(cc, "上云资产等级", "cloudConsumptionScale"),
        "cloud_servers": cc.get("cloud_servers") or [],
        "has_cdn": _pick(cc, "是否有CDN", "hasCdn"),
        "has_idc": _pick(cc, "是否有IDC", "hasIDC"),
        "has_cloud_storage": _pick(cc, "是否有云存储", "hasCloudStorage"),
        "has_overseas": _pick(cc, "是否有海外云服务", "hasOverseasCloudService"),
        "cdn_servers": cc.get("cdn_servers") or [],
    }

    # recruitment
    recc = _ca(recr)
    recruitment = {
        "current": _metric_int(recr, "当前招聘人数"),
        "last_3m": _metric_int(recr, "近三月招聘人数"),
        "avg_salary": _metric_value(recr, "平均薪酬"),
        "welfare": recc.get("benefit_tags") or [],
    }

    resolved_meta = {
        "keyword": enterprise,
        "enterprise": enterprise,
        "resolved": resolved,
        "reason": "缓存报告（dry-run）" if not resolved else "已有报告",
    }
    return _wrap(
        resolved_meta,
        {},
        "cache",
        enterprise=enterprise,
        base=base,
        holders=holders,
        investments=investments,
        persons=persons,
        operation=operation,
        bidding=bidding,
        news=news,
        cloudmigration=cloudmigration,
        recruitment=recruitment,
    )


def _kv_to_dict(value: Any) -> Dict[str, Any]:
    """Convert a [{字段/名称, 内容/值}] KV list (report style) to a plain dict."""
    out: Dict[str, Any] = {}
    if isinstance(value, list):
        for row in value:
            if isinstance(row, dict):
                k = (
                    row.get("字段")
                    or row.get("名称")
                    or row.get("指标")
                    or row.get("维度")
                    or ""
                )
                v = (
                    row.get("内容")
                    or row.get("值")
                    or row.get("数量")
                    or row.get("占比")
                    or row.get("值/说明")
                    or ""
                )
                if k:
                    out[str(k)] = v
    elif isinstance(value, dict):
        out = dict(value)
    return out


def _pick(d: Any, *keys: str) -> Any:
    """Tolerant field extractor."""
    if not isinstance(d, dict):
        return None
    for k in keys:
        v = d.get(k)
        if v not in (None, "", "-", []):
            return v
    return None


def _wrap(
    resolved: Mapping[str, Any], errors: Mapping[str, Any], source: str, **domain: Any
) -> Dict[str, Any]:
    enterprise = domain.pop("enterprise", resolved.get("enterprise", ""))
    pagination_payloads = domain.pop("pagination_payloads", {})
    schema_limited = domain.pop("schema_limited", {})
    detail_max_pages = domain.pop("detail_max_pages", None)
    call_usage = domain.pop("call_usage", {})
    pending_sources = domain.pop("billing_unconfirmed_sources", [])
    return {
        "_meta": {
            "enterprise": enterprise,
            "resolved": dict(resolved),
            "source": source,  # "live" | "cache"
            "errors": dict(errors),
            "pagination_payloads": dict(pagination_payloads),
            "schema_limited": dict(schema_limited),
            "detail_max_pages": detail_max_pages,
            "call_usage": dict(call_usage),
            **({"billing_unconfirmed_sources": list(pending_sources)} if pending_sources else {}),
        },
        "enterprise": {
            "base": domain.get("base", {}),
            "holders": domain.get("holders", []),
            "investments": domain.get("investments", []),
            "persons": domain.get("persons", []),
        },
        "operation": domain.get("operation", {}),
        "bidding": domain.get("bidding", {}),
        "news": domain.get("news", {}),
        "cloudmigration": domain.get("cloudmigration", {}),
        "recruitment": domain.get("recruitment", {}),
        "risk": domain.get("risk", {}),
        "risk_dual_track": domain.get("risk_dual_track", {}),
    }


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #
def collect_direct(
    enterprise: str, keyword_type: str, *, dry_run: bool, skills_root: str,
    detail_max_pages: Optional[int] = None,
) -> Dict[str, Any]:
    """Collect multi-source data: live MCP (default) or cached reports (dry-run).

    An explicit detail_max_pages caps each paginated interface in live mode.
    An omitted cap allows extra pages when the source can be covered within the configured budget.
    """
    if dry_run:
        return _collect_cache(skills_root, enterprise)
    try:
        return asyncio.run(_collect_live(enterprise, keyword_type, detail_max_pages=detail_max_pages))
    except MultiMcpError as exc:
        # No MCP connection available — gracefully degrade to cached reports.
        print(
            f"⚠️  MCP 连接不可用 ({exc})，回退到缓存报告模式",
            file=__import__("sys").stderr,
        )
        return _collect_cache(skills_root, enterprise)
