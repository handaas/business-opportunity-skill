#!/usr/bin/env python3
"""First-step MCP data hygiene (dedup, normalization, anomaly flags) for business-opportunity-skill."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any, Dict, List, Mapping, Sequence, Tuple

_SENTINELS = {"", "-", "—", "--", "null", "none", "n/a", "暂无", "无", "未知"}


def norm_key(val: Any) -> str:
    if val in (None, ""):
        return ""
    s = str(val).strip().replace("（", "(").replace("）", ")").replace("　", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return "" if s.casefold() in _SENTINELS else s.casefold()


def normalize_date_str(val: Any) -> Tuple[str, OptionalAnomaly]:
    """Normalize Unix timestamps (ms/s) or date strings to YYYY-MM-DD; flag out-of-range years."""
    if val in (None, "", "-"):
        return "", None
    now_year = dt.datetime.now().year
    s = str(val).strip()
    if s.casefold() in _SENTINELS:
        return "", None
    if re.fullmatch(r"-?\d{10,13}", s):
        try:
            iv = int(s)
            ts = iv / 1000.0 if abs(iv) >= 10**11 else float(iv)
            d = dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date()
            if d.year < 1949 or d.year > now_year + 5:
                return d.isoformat(), f"时间戳年份越界({val}->{d.isoformat()})"
            return d.isoformat(), None
        except (ValueError, OSError, OverflowError):
            return s, f"时间戳异常({val})"
    m = re.search(r"(\d{4})[-/.年](\d{1,2})(?:[-/.月](\d{1,2}))?", s)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        da = int(m.group(3)) if m.group(3) else 1
        if y < 1949 or y > now_year + 5:
            return s, f"日期年份异常({s})"
        if 1 <= mo <= 12 and 1 <= da <= 31:
            return f"{y:04d}-{mo:02d}-{da:02d}" if m.group(3) else f"{y:04d}-{mo:02d}", None
    return s, None


OptionalAnomaly = str | None


def _clean_list(
    rows: Any,
    *,
    dataset: str,
    key_fields: Sequence[str],
    date_fields: Sequence[str] = (),
    amount_fields: Sequence[str] = (),
    ratio_fields: Sequence[str] = (),
) -> Tuple[List[Any], Dict[str, Any]]:
    if not isinstance(rows, list):
        return [], {"dataset": dataset, "raw_count": 0, "dedup_removed": 0, "clean_count": 0, "anomaly_count": 0, "anomalies": []}

    raw_count = 0
    dedup_removed = 0
    seen: set[Tuple[str, ...]] = set()
    cleaned: List[Any] = []
    anomalies: List[Dict[str, str]] = []

    for row in rows:
        if not isinstance(row, Mapping):
            continue
        raw_count += 1
        sig = tuple(norm_key(row.get(k)) for k in key_fields)
        if any(sig):
            if sig in seen:
                dedup_removed += 1
                continue
            seen.add(sig)

        item_label = next((str(row.get(k))[:36] for k in key_fields if row.get(k) not in (None, "")), "-")
        out_row = dict(row)

        for dk in date_fields:
            if dk in out_row and out_row[dk] not in (None, "", "-"):
                norm_d, err = normalize_date_str(out_row[dk])
                if norm_d:
                    out_row[dk] = norm_d
                if err:
                    anomalies.append({"dataset": dataset, "item": item_label, "issue": err})

        for ak in amount_fields:
            av = out_row.get(ak)
            if av not in (None, "", "-"):
                s = str(av).strip()
                if s.casefold() in _SENTINELS:
                    out_row[ak] = None
                    continue
                m = re.search(r"-?\d+(?:\.\d+)?", s.replace(",", ""))
                if m:
                    num = float(m.group(0))
                    if num < 0:
                        anomalies.append({"dataset": dataset, "item": item_label, "issue": f"金额为负({av})"})

        # Check ratio bounds WITHOUT mutating upstream exact precision
        for rk in ratio_fields:
            rv = out_row.get(rk)
            if rv not in (None, "", "-"):
                m = re.search(r"-?\d+(?:\.\d+)?", str(rv))
                if m:
                    num = float(m.group(0))
                    if num < 0 or (num > 100 and "%" in str(rv)):
                        anomalies.append({"dataset": dataset, "item": item_label, "issue": f"比例越界({rv})"})

        cleaned.append(out_row)

    audit = {
        "dataset": dataset,
        "raw_count": raw_count,
        "dedup_removed": dedup_removed,
        "clean_count": len(cleaned),
        "anomaly_count": len(anomalies),
        "anomalies": anomalies[:8],
    }
    return cleaned, audit


def clean_bizopp_data(data: Mapping[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Run first-step MCP data hygiene across all collected domains before aggregation/forensics."""
    out = dict(data)
    audits: List[Dict[str, Any]] = []

    # 1. Enterprise lists (holders, investments, persons)
    ent = dict(out.get("enterprise") or {}) if isinstance(out.get("enterprise"), Mapping) else {}
    for field, ds, keys, ratios in (
        ("holders", "股东明细", ("name", "holderName"), ("ratio", "holdRatio", "percent")),
        ("investments", "对外投资明细", ("name", "entName", "investEnterprise"), ("ratio", "fundedRatio", "investmentRatio")),
        ("persons", "主要人员明细", ("name", "position"), ()),
    ):
        if isinstance(ent.get(field), list):
            cleaned, aud = _clean_list(
                ent[field], dataset=ds, key_fields=keys,
                date_fields=("foundTime", "esDate"), amount_fields=("regCapital", "amount"), ratio_fields=ratios,
            )
            ent[field] = cleaned
            audits.append(aud)
    if ent:
        out["enterprise"] = ent

    # 2. Operation lists (financing_list, rankings)
    op = dict(out.get("operation") or {}) if isinstance(out.get("operation"), Mapping) else {}
    if isinstance(op.get("financing_list"), list):
        cleaned, aud = _clean_list(
            op["financing_list"], dataset="融资记录",
            key_fields=("financingTime", "financingSeries", "financingAmount"),
            date_fields=("financingTime",), amount_fields=("financingAmount",),
        )
        op["financing_list"] = cleaned
        audits.append(aud)
    if isinstance(op.get("rankings"), list):
        cleaned, aud = _clean_list(
            op["rankings"], dataset="企业上榜记录",
            key_fields=("rankingListName", "rankingListYear", "rankingListInstitution"),
        )
        op["rankings"] = cleaned
        audits.append(aud)
    if op:
        out["operation"] = op

    # 3. Bidding lists (procurement, win stats, bidding_list)
    bid = dict(out.get("bidding") or {}) if isinstance(out.get("bidding"), Mapping) else {}
    for field, ds, keys in (
        ("bidding_list", "招投标明细", ("biddingId", "id", "title", "publishTime")),
        ("procurement_products", "采购品类统计", ("subjectMatter", "name")),
        ("procurement_areas", "采购区域统计", ("area", "region")),
        ("win_subjects", "中标标的统计", ("subjectMatter", "name")),
        ("win_areas", "中标区域统计", ("area", "region")),
        ("win_amounts", "中标金额分布", ("range",)),
        ("win_trends", "中标年度趋势", ("year",)),
    ):
        if isinstance(bid.get(field), list):
            cleaned, aud = _clean_list(
                bid[field], dataset=ds, key_fields=keys,
                date_fields=("publishTime", "pubTime", "publishDate"),
                amount_fields=("projectAmount", "amount", "winningAmount"),
                ratio_fields=("percent", "ratio"),
            )
            bid[field] = cleaned
            audits.append(aud)
    if bid:
        out["bidding"] = bid

    # 4. News sentiment trend
    news = dict(out.get("news") or {}) if isinstance(out.get("news"), Mapping) else {}
    if isinstance(news.get("sentiment_trend"), list):
        cleaned, aud = _clean_list(news["sentiment_trend"], dataset="舆情月度趋势", key_fields=("month",))
        news["sentiment_trend"] = cleaned
        audits.append(aud)
    if news:
        out["news"] = news

    # 5. Recruitment duplicate-window check (non-mutating hygiene note)
    rec = out.get("recruitment") if isinstance(out.get("recruitment"), Mapping) else {}
    extra_anomalies: List[Dict[str, str]] = []
    if rec:
        c_val, l3_val = rec.get("current"), rec.get("last_3m")
        if c_val is not None and l3_val is not None and str(c_val) == str(l3_val):
            extra_anomalies.append({
                "dataset": "招聘公开线索",
                "item": "current/last_3m",
                "issue": f"当前招聘与近三月招聘同值({c_val})，两窗口不可区分已拦截重复计数",
            })

    summary = summarize_hygiene(audits, extra_anomalies=extra_anomalies)
    return out, summary


def summarize_hygiene(
    audits: Sequence[Mapping[str, Any]],
    *,
    extra_anomalies: Sequence[Mapping[str, str]] = (),
) -> Dict[str, Any]:
    raw_total = sum(int(a.get("raw_count") or 0) for a in audits)
    dedup_total = sum(int(a.get("dedup_removed") or 0) for a in audits)
    clean_total = sum(int(a.get("clean_count") or 0) for a in audits)
    anoms: List[Dict[str, str]] = []
    for a in audits:
        anoms.extend(a.get("anomalies") or [])
    anoms.extend(dict(x) for x in extra_anomalies)

    parts = [f"核查商机多域原始明细 {raw_total} 条，清洗后有效 {clean_total} 条"]
    if dedup_total:
        parts.append(f"去重剔除 {dedup_total} 条")
    if anoms:
        parts.append(f"标注口径/时间/金额异常 {len(anoms)} 处")
    return {
        "raw_records": raw_total,
        "dedup_removed": dedup_total,
        "clean_records": clean_total,
        "anomaly_count": len(anoms),
        "anomalies": anoms[:12],
        "datasets": [dict(a) for a in audits],
        "summary_text": "；".join(parts) + "。",
    }
