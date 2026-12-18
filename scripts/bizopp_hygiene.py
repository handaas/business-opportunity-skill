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

    # 3. Bidding & planned project lists (procurement, win stats, bidding_list, planned_projects)
    bid = dict(out.get("bidding") or {}) if isinstance(out.get("bidding"), Mapping) else {}
    for field, ds, keys in (
        ("bidding_list", "招投标明细", ("biddingId", "id", "title", "publishDate", "publishTime")),
        ("planned_projects", "拟建项目明细", ("ppId", "ppTitle", "ppApprovalTime")),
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
                date_fields=("publishTime", "pubTime", "publishDate", "ppApprovalTime", "ppPublishTime"),
                amount_fields=("projectAmount", "amount", "winningAmount"),
                ratio_fields=("percent", "ratio"),
            )
            bid[field] = cleaned
            audits.append(aud)
    if isinstance(bid.get("bidding_list"), list):
        ent_name = str(((out.get("enterprise") or {}).get("base") or {}).get("企业名称") or (out.get("_meta") or {}).get("enterprise") or "")
        # Derive a short core token (e.g., 大疆 / 科大讯飞 / 海康威视) to spot third-party brand-mention inquiries
        core_tok = ent_name
        for suf in ("数字技术股份有限公司", "创新科技有限公司", "股份有限公司", "有限责任公司", "科技有限公司", "有限公司"):
            if core_tok.endswith(suf) and len(core_tok) > len(suf) + 1:
                core_tok = core_tok[: -len(suf)]
                break
        for pre in ("深圳市", "杭州市", "广州市", "上海市", "北京市", "合肥市", "杭州", "深圳"):
            if core_tok.startswith(pre) and len(core_tok) > len(pre) + 1:
                core_tok = core_tok[len(pre):]
                break

        def _is_third_party_brand_noise(rec: Mapping[str, Any]) -> bool:
            title = str(rec.get("title") or "").strip()
            if not title:
                return False
            # Asset disposal / third-party "XX关于...询价单" without enterprise core name in title
            if "资产转让公告" in title and (not core_tok or core_tok not in title):
                return True
            if "询价单" in title and "关于" in title and (not core_tok or core_tok not in title):
                return True
            if re.match(r"^[\u4e00-\u9fa5]{2,14}(?:山庄|酒店|学校|中学|小学|医院|局|委|厅|光伏|电厂|矿业)", title) and (not core_tok or core_tok not in title):
                return True
            return False

        buyer_clean: List[Any] = []
        noise_isolated = 0
        for b in bid["bidding_list"]:
            if not isinstance(b, Mapping):
                continue
            role = str(b.get("role") or "")
            if any(tag in role for tag in ("招标", "采购")):
                if _is_third_party_brand_noise(b):
                    noise_isolated += 1
                else:
                    buyer_clean.append(b)
        bid["buyer_bids"] = buyer_clean
        bid["buyer_noise_isolated"] = noise_isolated
        bid["supplier_bids"] = [
            b for b in bid["bidding_list"]
            if isinstance(b, Mapping) and any(tag in str(b.get("role") or "") for tag in ("中标", "候选", "供应"))
        ]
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

    # 5. Recruitment duplicate-window check + buyer noise quarantine note (non-mutating hygiene notes)
    rec = out.get("recruitment") if isinstance(out.get("recruitment"), Mapping) else {}
    extra_anomalies: List[Dict[str, str]] = []
    buyer_noise = int((out.get("bidding") or {}).get("buyer_noise_isolated") or 0) if isinstance(out.get("bidding"), Mapping) else 0
    if buyer_noise > 0:
        extra_anomalies.append({
            "dataset": "买方招标样本",
            "item": "第三方品牌词误召回",
            "issue": f"已拦截隔离 {buyer_noise} 条疑似第三方品牌词误召回的询价/资产转让公告，保障买方招标清单纯度",
        })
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
