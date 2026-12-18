#!/usr/bin/env python3
"""Multi-Account B2B Opportunity Priority Scoring & Credit-Gated Sales Playbook Engine (--mode batch_leads)."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
import runpy
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from bizopp_conclusions import synthesize_bizopp_conclusions
from bizopp_model import priority_label, build_bizopp_model
from common import aggregate_report_call_usage
from compose_direct import PRODUCTS, SERVERS, build_direct_payload


repair_fusion_caliber = runpy.run_path(str(Path(__file__).with_name("fusion_evidence.py")))["repair_fusion_caliber"]


def _s(v: Any, default: str = "-") -> str:
    if v in (None, "", [], {}):
        return default
    return " ".join(str(v).split()) or default


def _int(v: Any, default: int = 0) -> int:
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return default


def _float(v: Any, default: float = 0.0) -> float:
    try:
        m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
        return float(m.group(0)) if m else default
    except (TypeError, ValueError):
        return default


def parse_enterprises_arg(raw: str) -> List[str]:
    if not raw:
        return []
    parts = [p.strip() for p in re.split(r"[,，;；\n]+", raw) if p.strip()]
    seen: set[str] = set()
    out: List[str] = []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def _short_name(name: str) -> str:
    s = name.strip()
    for suffix in (
        "数字技术股份有限公司",
        "创新科技有限公司",
        "股份有限公司",
        "有限责任公司",
        "科技有限公司",
        "有限公司",
    ):
        if s.endswith(suffix) and len(s) > len(suffix) + 1:
            s = s[: -len(suffix)]
            break
    for prefix in ("深圳市", "杭州市", "广州市", "上海市", "北京市", "合肥市", "杭州", "深圳", "广州"):
        if s.startswith(prefix) and len(s) > len(prefix) + 1:
            s = s[len(prefix):]
            break
    return s or name[:8]


def _score_single_account(report: Mapping[str, Any]) -> Dict[str, Any]:
    """Score one enterprise across 4 live growth signals gated by Current vs Historical risk credit health."""
    subj = report.get("subject") or {}
    core = report.get("core_analysis") or {}
    ds = report.get("data_source") or {}
    bf = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    kpis = bf.get("summary_kpis") if isinstance(bf.get("summary_kpis"), Mapping) else {}
    rec = bf.get("recruitment_snapshot") if isinstance(bf.get("recruitment_snapshot"), Mapping) else {}
    cloud = bf.get("cloud_snapshot") if isinstance(bf.get("cloud_snapshot"), Mapping) else {}
    op = bf.get("operation_snapshot") if isinstance(bf.get("operation_snapshot"), Mapping) else {}
    sent = bf.get("sentiment_counts") if isinstance(bf.get("sentiment_counts"), Mapping) else {}
    dual = (
        report.get("risk_dual_track")
        if isinstance(report.get("risk_dual_track"), Mapping) and report.get("risk_dual_track")
        else (bf.get("risk_dual_track") if isinstance(bf.get("risk_dual_track"), Mapping) else {})
    )
    ent_name = _s(subj.get("enterprise") or subj.get("match_raw"), "目标企业")
    model = core.get("bizopp_crm") or build_bizopp_model(report, dry_run=bool(ds.get("dry_run")))

    planned_top = list(bf.get("planned_projects_top") or [])
    buyer_bids = list(bf.get("buyer_bids_top") or [])
    supplier_bids = list(bf.get("supplier_bids_top") or [])
    sub_probes = list(bf.get("subsidiary_probes") or [])
    pag = ds.get("pagination") if isinstance(ds.get("pagination"), Mapping) else {}

    planned_total = _int(kpis.get("planned_total") or len(planned_top))
    recent_planned_cnt = sum(
        1 for p in planned_top
        if str(p.get("date") or "")[:4] in ("2026", "2025")
    )
    buyer_bid_cnt = _int(kpis.get("buyer_bid_count") or len(buyer_bids))
    sub_planned_hits = _int(kpis.get("subsidiary_planned_hits"))
    bid_pag = pag.get("招投标标讯明细") if isinstance(pag.get("招投标标讯明细"), Mapping) else {}
    bid_total = _int(bid_pag.get("upstream_total")) or _int(
        next((m.get("value") for m in (report.get("metrics") or []) if isinstance(m, Mapping) and m.get("label") == "标讯记录总量"), 0)
    )
    bid_fetched = _int(bid_pag.get("rows_scanned")) or (len(buyer_bids) + len(supplier_bids))

    # --- Dimension 1: Bidding & Planned Projects (max 35) ---
    if planned_total >= 50:
        d1_plan = 16
    elif planned_total >= 10:
        d1_plan = 14
    elif planned_total >= 5:
        d1_plan = 12
    elif planned_total >= 2:
        d1_plan = 9
    elif planned_total >= 1:
        d1_plan = 6
    else:
        d1_plan = 0
    if recent_planned_cnt >= 2:
        d1_plan = min(17, d1_plan + 1)

    d1_buyer = min(7, buyer_bid_cnt * 2) if buyer_bid_cnt > 0 else 0
    d1_sub = 5 if sub_planned_hits >= 3 else (3 if sub_planned_hits >= 1 else (2 if any(_int(s.get("bid_total")) >= 10 for s in sub_probes) else 0))
    d1_scale = 6 if bid_total >= 500 else (5 if bid_total >= 200 else (3 if bid_total >= 50 else (1 if bid_total > 0 else 0)))
    score_bidding = min(35, d1_plan + d1_buyer + d1_sub + d1_scale)

    # --- Dimension 2: Hiring Expansion (max 25) ---
    cur_jobs = _int(rec.get("current"))
    avg_sal = _float(rec.get("avg_salary"))
    cities_cnt = _int(rec.get("cities_count"))
    trend_hits = list(op.get("trend_hits") or [])
    if cur_jobs >= 1500:
        d2_jobs = 14
    elif cur_jobs >= 500:
        d2_jobs = 12
    elif cur_jobs >= 200:
        d2_jobs = 10
    elif cur_jobs >= 50:
        d2_jobs = 7
    elif cur_jobs > 0:
        d2_jobs = 4
    else:
        d2_jobs = 0
    d2_sal = 3 if avg_sal >= 20000 else (2 if avg_sal >= 12000 else (1 if avg_sal > 0 else 0))
    d2_city = 3 if cities_cnt >= 100 else (2 if cities_cnt >= 20 else (1 if cities_cnt > 0 else 0))
    d2_trend = min(5, len(trend_hits))
    score_hiring = min(25, d2_jobs + d2_sal + d2_city + d2_trend)

    # --- Dimension 3: Cloud & Digital Footprint (max 20) ---
    eff_domains = _int(cloud.get("effective_domains"))
    sub_domains = _int(cloud.get("sub_domains"))
    spend_s = str(cloud.get("spend_scale") or "")
    srv_s = str(cloud.get("server_interval") or "")
    vendors = list(cloud.get("vendors") or [])
    if eff_domains >= 250:
        d3_dom = 8
    elif eff_domains >= 100:
        d3_dom = 7
    elif eff_domains >= 30:
        d3_dom = 5
    elif eff_domains > 0:
        d3_dom = 3
    else:
        d3_dom = 0
    d3_spend = 5 if "5000W" in spend_s or "1亿" in spend_s else (4 if "1000W" in spend_s else (3 if "500W" in spend_s else (2 if spend_s not in ("", "-") else 0)))
    d3_srv = 3 if "1000台" in srv_s else (2 if "500" in srv_s or "100" in srv_s else (1 if srv_s not in ("", "-") else 0))
    d3_vendor = 4 if len(vendors) >= 5 else (3 if len(vendors) >= 3 else (2 if len(vendors) >= 1 else 0))
    score_cloud = min(20, d3_dom + d3_spend + d3_srv + d3_vendor)

    # --- Dimension 4: Capital Strength, Rankings & Market Momentum (max 20) ---
    staff_s = str(op.get("staff") or "")
    turn_s = str(op.get("turnover") or "")
    fin_cnt = _int(op.get("financing_count"))
    rank_cnt = _int(op.get("rankings_count"))
    pos_n = _int(sent.get("正面"))
    neu_n = _int(sent.get("中立"))
    neg_n = _int(sent.get("负面(独立核验)"))
    news_tot = pos_n + neu_n + neg_n
    neg_ratio = (neg_n / news_tot * 100.0) if news_tot > 0 else 0.0

    d4_scale = (4 if "10000" in staff_s else (3 if "1000" in staff_s else (2 if staff_s not in ("", "-") else 0)))
    d4_scale += (3 if "10亿" in turn_s or "100亿" in turn_s else (2 if "1亿" in turn_s else (1 if turn_s not in ("", "-") else 0)))
    d4_rank = 6 if rank_cnt >= 15 else (5 if rank_cnt >= 10 else (4 if rank_cnt >= 5 else (2 if rank_cnt >= 1 else 0)))
    d4_fin = 4 if fin_cnt >= 10 else (3 if fin_cnt >= 5 else (2 if fin_cnt >= 2 else (1 if fin_cnt >= 1 else 0)))
    d4_news = 3 if (news_tot >= 500 and neg_ratio < 10.0) else (2 if (news_tot >= 100 and neg_ratio < 15.0) else (1 if news_tot > 0 else 0))
    score_capital = min(20, d4_scale + d4_rank + d4_fin + d4_news)

    raw_score = score_bidding + score_hiring + score_cloud + score_capital

    # --- Dual-Track Credit Gate (Anti-Fake-Opportunity Guard) ---
    cur_items = list(dual.get("current_items") or []) if isinstance(dual, Mapping) else []
    hist_items = list(dual.get("historical_items") or []) if isinstance(dual, Mapping) else []
    dims = dual.get("dimensions") if isinstance(dual, Mapping) and isinstance(dual.get("dimensions"), Mapping) else {}
    enf_dim = dims.get("enforcement") if isinstance(dims.get("enforcement"), Mapping) else {}
    enf_cur = _int(enf_dim.get("current"))
    enf_hist = _int(enf_dim.get("historical"))
    cur_cats = [str(x.get("category") or "") for x in cur_items if isinstance(x, Mapping)]
    severe_redlines = [
        x for x in cur_items
        if isinstance(x, Mapping)
        and any(k in str(x.get("category") or "") for k in ("失信", "限制高消费", "严重违法", "经营异常", "破产", "欠税"))
    ]
    cur_high = [x for x in cur_items if isinstance(x, Mapping) and x.get("severity") == "high"]

    if severe_redlines:
        credit_adj = -40
        credit_gate_status = "存在重大信用风险，建议暂缓"
        credit_gate_label = f"重大信用风险（扣 {abs(credit_adj)} 分）"
        credit_gate_action = "暂停常规商务投入，先由法务与风控核验失信/限高/异常解除证明"
    elif enf_cur > 0 or cur_high:
        credit_adj = -6
        credit_gate_status = "审慎通畅（核验近12月执行案）"
        credit_gate_label = f"近12月执行核验（扣 {abs(credit_adj)} 分）"
        enf_dt = _s(enf_dim.get("latest_current"), "近期")
        credit_gate_action = (
            f"签约或授信前核验近12个月执行记录（最新 {enf_dt}）的当前状态。较早记录不计入本次扣分。"
            if enf_cur > 0 else "签约或授信前核验已查到的高关注信用事项及当前状态。"
        )
    elif cur_items:
        credit_adj = -1 if len(cur_items) >= 3 else 0
        credit_gate_status = "信用通畅（近12月无失信/限高/新增执行）"
        credit_gate_label = "信用通畅（0 重大扣分）" if credit_adj == 0 else f"信用通畅（微调 {credit_adj} 分）"
        credit_gate_action = (
            f"已查记录未见近12个月新增执行或当前重大信用风险。{enf_hist} 条较早执行记录单列。"
            "可安排业务沟通，签约前复核信用状态及授信条件。"
        )
    else:
        credit_adj = 0
        credit_gate_status = "当前和历史公开记录中均未发现信用异常"
        credit_gate_label = "信用清洁（0 扣分）"
        credit_gate_action = "已查公开信用记录未见异常，可按评分安排客户跟进"

    final_score = max(0, min(100, raw_score + credit_adj))
    if severe_redlines:
        priority_tier = "P2 暂缓/风控前置"
    elif final_score >= 82:
        priority_tier = "P0 优先攻坚"
    elif final_score >= 70:
        priority_tier = "P1 重点跟进"
    else:
        priority_tier = "P2 常规培育"

    # Build tailored sales pitch hook
    top_plan_title = _s(planned_top[0].get("title")) if planned_top else "-"
    top_plan_date = _s(planned_top[0].get("date")) if planned_top else "-"
    sub_top_plan = next((s for s in sub_probes if _int(s.get("planned_total")) > 0), None)
    biz_kws = list(rec.get("business_keywords") or [])
    pos_kws = list(rec.get("position_keywords") or [])

    hook_parts: List[str] = []
    if top_plan_title != "-":
        hook_parts.append(f"以「{top_plan_title[:28]}」（{top_plan_date}）等 {planned_total} 条优先核实拟建项目的立项进度")
    if sub_top_plan:
        hook_parts.append(f"联动子公司 {sub_top_plan.get('name')} 产线技改/拟建（{sub_top_plan.get('planned_total')} 条）")
    if cur_jobs >= 500:
        kw_s = "/".join((biz_kws or pos_kws)[:3])
        hook_parts.append(f"切入 {cur_jobs} 岗扩招业务线" + (f"（{kw_s}）" if kw_s else ""))
    elif cur_jobs > 0 and avg_sal >= 20000:
        kw_s = "/".join((biz_kws or pos_kws)[:3])
        hook_parts.append(f"切入高薪研发团队（{cur_jobs} 岗/均薪 {rec.get('avg_salary', '-')}，{kw_s}）")
    if eff_domains >= 100:
        hook_parts.append(f"匹配 {eff_domains} 域名与 {cloud.get('spend_scale', '-')} 多云基建治理")
    primary_hook = "；".join(hook_parts[:3]) or "围绕历史招采与组织扩张线索开展首轮拜访核验"

    return {
        "enterprise": ent_name,
        "short_name": _short_name(ent_name),
        "confirmed": bool(subj.get("resolved")),
        "priority_tier": priority_tier,
        "raw_score": raw_score,
        "credit_adj": credit_adj,
        "final_score": final_score,
        "sub_scores": {
            "bidding_planned": score_bidding,
            "hiring_expansion": score_hiring,
            "cloud_digital": score_cloud,
            "capital_momentum": score_capital,
        },
        "planned_total": planned_total,
        "recent_planned_count": recent_planned_cnt,
        "buyer_bid_count": buyer_bid_cnt,
        "bid_total": bid_total,
        "bid_fetched": bid_fetched,
        "sub_planned_hits": sub_planned_hits,
        "probed_subsidiaries": len(sub_probes),
        "current_jobs": cur_jobs,
        "avg_salary": _s(rec.get("avg_salary")),
        "cities_count": cities_cnt,
        "hiring_keywords": "/".join((biz_kws or pos_kws)[:4]) or "-",
        "effective_domains": eff_domains,
        "sub_domains": sub_domains,
        "cloud_spend": _s(cloud.get("spend_scale")),
        "cloud_servers": _s(cloud.get("server_interval")),
        "cloud_vendors": "、".join(vendors[:5]) or "-",
        "staff_scale": _s(op.get("staff")),
        "turnover": _s(op.get("turnover")),
        "financing_count": fin_cnt,
        "rankings_count": rank_cnt,
        "trend_hits_count": len(trend_hits),
        "news_positive": pos_n,
        "news_negative": neg_n,
        "news_neg_ratio_pct": round(neg_ratio, 1),
        "current_risk_count": len(cur_items),
        "current_high_risks": len(cur_high),
        "current_enforcement_count": enf_cur,
        "historical_enforcement_count": enf_hist,
        "historical_risk_count": len(hist_items),
        "severe_redline_count": len(severe_redlines),
        "credit_gate_status": credit_gate_status,
        "credit_gate_label": credit_gate_label,
        "credit_gate_action": credit_gate_action,
        "risk_dual_track": dict(dual) if isinstance(dual, Mapping) else {},
        "top_planned_project": f"{top_plan_title}（{top_plan_date}）" if top_plan_title != "-" else "-",
        "planned_projects_sample": planned_top[:6],
        "buyer_bids_sample": buyer_bids[:5],
        "subsidiary_probes_sample": sub_probes[:5],
        "primary_hook": primary_hook,
        "crm_actions": list(model.get("crm_actions") or [])[:4],
    }


def _demo_batch_accounts(enterprises: Sequence[str]) -> List[Dict[str, Any]]:
    names = list(enterprises) if enterprises else ["示例机器人科技有限公司", "示例人工智能股份有限公司", "示例智能物联股份有限公司"]
    profiles = [
        {
            "planned_total": 42, "recent_planned_count": 6, "buyer_bid_count": 4, "bid_total": 620, "bid_fetched": 250,
            "sub_planned_hits": 2, "probed_subsidiaries": 5, "current_jobs": 1650, "avg_salary": "21500.00 元/月",
            "cities_count": 120, "hiring_keywords": "大模型/算法/工程", "effective_domains": 260, "sub_domains": 540,
            "cloud_spend": "5000W以上", "cloud_servers": "1000台以上", "cloud_vendors": "阿里云、腾讯云、华为云",
            "staff_scale": "10000人以上", "turnover": "10亿以上", "financing_count": 12, "rankings_count": 9,
            "trend_hits_count": 4, "news_positive": 1800, "news_negative": 120, "news_neg_ratio_pct": 4.2,
            "sub_scores": {"bidding_planned": 32, "hiring_expansion": 24, "cloud_digital": 19, "capital_momentum": 18},
            "raw_score": 93, "credit_adj": -6, "final_score": 87, "priority_tier": "P0 优先攻坚",
            "current_risk_count": 3, "current_high_risks": 1, "current_enforcement_count": 1,
            "historical_enforcement_count": 1, "historical_risk_count": 3, "severe_redline_count": 0,
            "credit_gate_status": "审慎通畅（核验近12月执行案）", "credit_gate_label": "近12月执行核验（扣 6 分）",
            "credit_gate_action": "【样例演练】无失信限高；签约前核验近12月执行案结案状态，历史执行不扣分",
            "top_planned_project": "【样例演练】具身智能与大模型算力中心二期项目（2026-08-18）",
            "primary_hook": "【样例演练】以 42 条拟建项目与 1650 岗研发扩招为抓手，切入算力与研发工程协作工具",
        },
        {
            "planned_total": 8, "recent_planned_count": 3, "buyer_bid_count": 5, "bid_total": 275, "bid_fetched": 250,
            "sub_planned_hits": 4, "probed_subsidiaries": 5, "current_jobs": 320, "avg_salary": "24800.00 元/月",
            "cities_count": 32, "hiring_keywords": "嵌入式/算法/智能制造", "effective_domains": 116, "sub_domains": 231,
            "cloud_spend": "5000W以上", "cloud_servers": "1000台以上", "cloud_vendors": "AWS、阿里云、腾讯云",
            "staff_scale": "10000人以上", "turnover": "1亿-5亿", "financing_count": 6, "rankings_count": 17,
            "trend_hits_count": 5, "news_positive": 1212, "news_negative": 198, "news_neg_ratio_pct": 8.1,
            "sub_scores": {"bidding_planned": 29, "hiring_expansion": 20, "cloud_digital": 18, "capital_momentum": 17},
            "raw_score": 84, "credit_adj": -1, "final_score": 83, "priority_tier": "P0 优先攻坚",
            "current_risk_count": 2, "current_high_risks": 0, "current_enforcement_count": 0,
            "historical_enforcement_count": 2, "historical_risk_count": 4, "severe_redline_count": 0,
            "credit_gate_status": "信用通畅（近12月无失信/限高/新增执行）", "credit_gate_label": "信用通畅（微调 -1 分）",
            "credit_gate_action": "【样例演练】已查记录未见近12个月新增执行或当前重大信用风险。签约前复核信用状态及授信条件。",
            "top_planned_project": "【样例演练】智能制造产线升级及总部研发环境提升项目（2026-09-01）",
            "primary_hook": "【样例演练】围绕母体与子公司技改拟建项目切入产线数字化与高薪研发基建",
        },
        {
            "planned_total": 2, "recent_planned_count": 1, "buyer_bid_count": 2, "bid_total": 850, "bid_fetched": 250,
            "sub_planned_hits": 0, "probed_subsidiaries": 5, "current_jobs": 1400, "avg_salary": "14500.00 元/月",
            "cities_count": 260, "hiring_keywords": "技术支持/业务/售前", "effective_domains": 120, "sub_domains": 280,
            "cloud_spend": "5000W以上", "cloud_servers": "1000台以上", "cloud_vendors": "阿里云、华为云",
            "staff_scale": "10000人以上", "turnover": "10亿以上", "financing_count": 5, "rankings_count": 15,
            "trend_hits_count": 3, "news_positive": 1500, "news_negative": 110, "news_neg_ratio_pct": 3.8,
            "sub_scores": {"bidding_planned": 20, "hiring_expansion": 22, "cloud_digital": 17, "capital_momentum": 19},
            "raw_score": 78, "credit_adj": 0, "final_score": 78, "priority_tier": "P1 重点跟进",
            "current_risk_count": 1, "current_high_risks": 0, "current_enforcement_count": 0,
            "historical_enforcement_count": 2, "historical_risk_count": 3, "severe_redline_count": 0,
            "credit_gate_status": "信用通畅（近12月无失信/限高/新增执行）", "credit_gate_label": "信用通畅（0 重大扣分）",
            "credit_gate_action": "【样例演练】当前信用清洁，2014 年历史执行已过窗口仅作背景参考",
            "top_planned_project": "【样例演练】面向物联感知的自主可控算力平台构建项目（2026-05-12）",
            "primary_hook": "【样例演练】以物联算力平台与全国 260 城售前交付网络为切入点推进联合方案",
        },
    ]
    out: List[Dict[str, Any]] = []
    for idx, nm in enumerate(names):
        p = dict(profiles[idx % len(profiles)])
        p["enterprise"] = nm
        p["short_name"] = _short_name(nm)
        p["confirmed"] = False
        p["planned_projects_sample"] = [{"title": p["top_planned_project"], "date": "2026-08-18", "region": "示例省市", "content": "样例演练拟建线索"}]
        p["buyer_bids_sample"] = []
        p["subsidiary_probes_sample"] = []
        p["risk_dual_track"] = {
            "cutoff_date": "2025-12-09",
            "verdict": p["credit_gate_status"],
            "current_count": p["current_risk_count"],
            "historical_count": p["historical_risk_count"],
            "current_items": ([{"category": "被执行人（近12月）", "count": 1, "severity": "high", "label": f"【样例演练】{nm} 近12月新增被执行 1 条"}] if p["current_enforcement_count"] else []),
            "historical_items": [{"category": "历史被执行人", "count": p["historical_enforcement_count"], "label": f"【样例演练】{nm} 12个月前历史记录 {p['historical_enforcement_count']} 条（背景参考）"}],
        }
        p["crm_actions"] = [
            {
                "id": f"ACC-{idx + 1:02d}-1",
                "priority": p["priority_tier"].split()[0],
                "track": f"{_short_name(nm)} · 核心切入",
                "clue": p["top_planned_project"],
                "owner_action": p["primary_hook"],
                "stage": "待研判",
            },
            {
                "id": f"ACC-{idx + 1:02d}-2",
                "priority": "P1",
                "track": f"{_short_name(nm)} · 信用双轨核验",
                "clue": p["credit_gate_status"],
                "owner_action": p["credit_gate_action"],
                "stage": "待研判",
            },
        ]
        out.append(p)
    return out


def build_batch_leads_payload(
    enterprises: Sequence[str],
    keyword_type: str = "name",
    *,
    dry_run: bool = False,
    skills_root: str = "",
    max_pages: Optional[int] = None,
    deep_probe: bool = True,
    probe_top: int = 5,
) -> Dict[str, Any]:
    """Collect live multi-domain signals for multiple enterprises and build a credit-gated P0/P1/P2 sales playbook."""
    ent_list = [e.strip() for e in enterprises if e and e.strip()]
    if len(ent_list) < 2:
        raise ValueError("多客户商机排序模式（--mode batch_leads / --enterprises）至少需要提供 2 家企业名称。")

    per_account_reports: List[Dict[str, Any]] = []
    scored_accounts: List[Dict[str, Any]] = []

    if dry_run:
        scored_accounts = _demo_batch_accounts(ent_list)
    else:
        for ent in ent_list:
            rep = build_direct_payload(
                ent,
                keyword_type,
                dry_run=False,
                skills_root=skills_root,
                max_pages=max_pages,
                deep_probe=deep_probe,
                probe_top=min(max(0, int(probe_top)), 5),
            )
            per_account_reports.append(rep)
            scored_accounts.append(_score_single_account(rep))

    # Rank strictly by final_score DESC, then raw_score DESC, then planned_total DESC
    scored_accounts.sort(
        key=lambda x: (-int(x["final_score"]), -int(x["raw_score"]), -int(x["planned_total"]), x["enterprise"])
    )
    for rank_i, acc in enumerate(scored_accounts, 1):
        acc["rank"] = rank_i

    # Build combined CRM actions across all accounts
    combined_crm: List[Dict[str, str]] = []
    crm_idx = 1
    for acc in scored_accounts:
        tier_code = str(acc["priority_tier"]).split()[0]
        sname = acc["short_name"]
        # Play 1: Primary opportunity play
        combined_crm.append({
            "id": f"PLAY-{crm_idx:02d}",
            "account": acc["enterprise"],
            "priority": tier_code,
            "track": f"{sname} · {priority_label(acc['priority_tier'])}",
            "clue": f"综合 {acc['final_score']} 分｜拟建 {acc['planned_total']} 条｜在招 {acc['current_jobs']} 岗｜域名 {acc['effective_domains']} 个",
            "owner_action": acc["primary_hook"],
            "stage": "待研判",
        })
        crm_idx += 1
        # Play 2: Top planned project or buyer bid follow-up
        if acc.get("top_planned_project") not in (None, "", "-"):
            combined_crm.append({
                "id": f"PLAY-{crm_idx:02d}",
                "account": acc["enterprise"],
                "priority": tier_code,
                "track": f"{sname} · 拟建项目招标准备",
                "clue": str(acc["top_planned_project"])[:64],
                "owner_action": f"围绕「{sname}」最新备案拟建项目联系工程/研发/信息部门，在正式招标前切入方案规格书交流",
                "stage": "待研判",
            })
            crm_idx += 1
        # Play 3: Credit-gate verification action
        combined_crm.append({
            "id": f"PLAY-{crm_idx:02d}",
            "account": acc["enterprise"],
            "priority": "P0" if acc["current_high_risks"] > 0 or acc["severe_redline_count"] > 0 else "P1",
            "track": f"{sname} · 信用风险核验",
            "clue": f"{acc['credit_gate_status']}（当前/近12月 {acc['current_risk_count']} 项 vs 历史 {acc['historical_risk_count']} 项）",
            "owner_action": acc["credit_gate_action"],
            "stage": "待研判",
        })
        crm_idx += 1

    # Aggregate Dual-Track Risk summary across all accounts
    agg_cur_items: List[Dict[str, Any]] = []
    agg_hist_items: List[Dict[str, Any]] = []
    cutoff_dt = "2025-12-09"
    for acc in scored_accounts:
        d = acc.get("risk_dual_track") or {}
        if d.get("cutoff_date"):
            cutoff_dt = str(d["cutoff_date"])
        sn = acc["short_name"]
        for it in (d.get("current_items") or []):
            if isinstance(it, Mapping):
                agg_cur_items.append({
                    "category": f"{sn} · {it.get('category', '近12月风险')}",
                    "count": _int(it.get("count")),
                    "severity": str(it.get("severity") or "medium"),
                    "label": str(it.get("label") or ""),
                })
        for it in (d.get("historical_items") or []):
            if isinstance(it, Mapping):
                agg_hist_items.append({
                    "category": f"{sn} · {it.get('category', '历史风险')}",
                    "count": _int(it.get("count")),
                    "label": str(it.get("label") or ""),
                })

    has_any_severe = any(a["severe_redline_count"] > 0 for a in scored_accounts)
    has_any_recent_enf = any(a["current_enforcement_count"] > 0 for a in scored_accounts)
    if has_any_severe:
        agg_risk_verdict = "部分客户存在重大信用风险，建议暂缓跟进"
    elif has_any_recent_enf:
        clean_names = [a["short_name"] for a in scored_accounts if a["current_enforcement_count"] == 0]
        watch_names = [a["short_name"] for a in scored_accounts if a["current_enforcement_count"] > 0]
        agg_risk_verdict = (
            f"已查记录中各企业均未见失信、限高｜{'、'.join(clean_names) + '近12个月未见新增执行；' if clean_names else ''}"
            f"{'、'.join(watch_names)}存在近12个月新增执行记录，签约前核验当前状态；较早记录不计入本次扣分"
        )
    else:
        agg_risk_verdict = "已查记录中各企业未见近12个月失信、限高或新增执行；历史记录单列"

    agg_risk_dual = {
        "cutoff_date": cutoff_dt,
        "months": 12,
        "verdict": agg_risk_verdict,
        "current_count": len(agg_cur_items),
        "historical_count": len(agg_hist_items),
        "current_items": agg_cur_items,
        "historical_items": agg_hist_items,
        "dimensions": {
            acc["short_name"]: {
                "total": acc["current_risk_count"] + acc["historical_risk_count"],
                "current": acc["current_risk_count"],
                "historical": acc["historical_risk_count"],
                "current_enforcement": acc["current_enforcement_count"],
                "historical_enforcement": acc["historical_enforcement_count"],
            }
            for acc in scored_accounts
        },
    }

    # Aggregate hygiene & pagination from live per-account reports
    raw_tot = 0
    clean_tot = 0
    dedup_tot = 0
    anom_tot = 0
    anomalies_all: List[Dict[str, str]] = []
    agg_pagination: Dict[str, Any] = {}
    for rep in per_account_reports:
        ds_r = rep.get("data_source") or {}
        hyg_r = ds_r.get("data_hygiene") or {}
        raw_tot += _int(hyg_r.get("raw_records"))
        clean_tot += _int(hyg_r.get("clean_records"))
        dedup_tot += _int(hyg_r.get("dedup_removed"))
        anom_tot += _int(hyg_r.get("anomaly_count"))
        for a in (hyg_r.get("anomalies") or [])[:4]:
            if isinstance(a, Mapping):
                anomalies_all.append(dict(a))
        sn = _short_name(str((rep.get("subject") or {}).get("enterprise") or ""))
        for pk, pv in (ds_r.get("pagination") or {}).items():
            if isinstance(pv, Mapping):
                agg_pagination[f"{sn}·{pk}"] = dict(pv)

    if dry_run:
        raw_tot, clean_tot, dedup_tot, anom_tot = 180, 176, 4, 2

    hygiene_summary = {
        "raw_records": raw_tot,
        "dedup_removed": dedup_tot,
        "clean_records": clean_tot,
        "anomaly_count": anom_tot,
        "anomalies": anomalies_all[:12],
        "summary_text": (
            f"共核查 {len(scored_accounts)} 家目标企业多域原始明细 {raw_tot} 条，清洗后有效 {clean_tot} 条"
            + (f"，去重剔除 {dedup_tot} 条" if dedup_tot else "")
            + (f"，校准/标注口径异常 {anom_tot} 处" if anom_tot else "")
            + "。"
        ),
    }

    # Build top-level summary metrics
    p0_cnt = sum(1 for a in scored_accounts if str(a["priority_tier"]).startswith("P0"))
    p1_cnt = sum(1 for a in scored_accounts if str(a["priority_tier"]).startswith("P1"))
    p2_cnt = sum(1 for a in scored_accounts if str(a["priority_tier"]).startswith("P2"))
    tot_planned = sum(int(a["planned_total"]) for a in scored_accounts)
    tot_jobs = sum(int(a["current_jobs"]) for a in scored_accounts)
    tot_domains = sum(int(a["effective_domains"]) for a in scored_accounts)
    tot_bids_fetched = sum(int(a["bid_fetched"]) for a in scored_accounts)
    highest_score = scored_accounts[0]["final_score"]
    leaders = [a["enterprise"] for a in scored_accounts if a["final_score"] == highest_score]
    leader_value = f"{'、'.join(leaders)}（{highest_score} 分）"
    leader_hint = "根据最新采购计划、发包节点及授信核查结果安排跟进"

    subject_label = " × ".join(a["short_name"] for a in scored_accounts[:4])
    if len(scored_accounts) > 4:
        subject_label += f" 等{len(scored_accounts)}家"

    metrics = [
        {"label": "参评目标客户数", "value": f"{len(scored_accounts)} 家", "hint": f"优先跟进 {p0_cnt} 家，重点跟进 {p1_cnt} 家，常规跟进或暂缓 {p2_cnt} 家"},
        {"label": "综合得分最高的客户", "value": leader_value, "hint": leader_hint},
        {"label": "合计母公司拟建项目", "value": f"{tot_planned} 条", "hint": "各企业已备案或拟建项目合计"},
        {"label": "合计在招活跃岗位", "value": f"{tot_jobs:,} 岗", "hint": "反映目标客户群整体组织与研发扩张热度"},
        {"label": "合计有效云域名", "value": f"{tot_domains} 个", "hint": "反映客户群线上与多云数字化基础设施体量"},
        {"label": "多页实采标讯样本", "value": f"{tot_bids_fetched} 条", "hint": "已按买方招标与供方中标严格分离口径"},
        {"label": "因重大信用风险暂缓的客户", "value": f"{sum(1 for a in scored_accounts if a['severe_redline_count'] > 0)} 家", "hint": "失信/限高/在列经营异常等按重大信用风险规则统计"},
        {"label": "近12月新增执行主体", "value": f"{sum(1 for a in scored_accounts if a['current_enforcement_count'] > 0)} 家", "hint": "仅对近12月新增执行作信用微调，12月前历史案不扣分"},
    ]

    # Collect consolidated planned project catalog across all accounts
    all_planned_catalog: List[Dict[str, str]] = []
    for acc in scored_accounts:
        for p in acc.get("planned_projects_sample") or []:
            if isinstance(p, Mapping) and _s(p.get("title")) != "-":
                all_planned_catalog.append({
                    "enterprise": acc["enterprise"],
                    "short_name": acc["short_name"],
                    "priority_tier": acc["priority_tier"],
                    "title": _s(p.get("title")),
                    "date": _s(p.get("date")),
                    "region": _s(p.get("region")),
                })

    # Scoring formula specification
    scoring_rules = [
        {"dimension": "招采与拟建需求信号", "weight": "35分", "basis": "母公司拟建项目总量及近2年立项（17分）+ 买方招标样本（7分）+ 子公司拟建/标讯（5分）+ 公开标讯活跃规模（6分）"},
        {"dimension": "组织与人才扩张信号", "weight": "25分", "basis": "当前在招岗位体量（14分）+ 薪酬水平（3分）+ 招聘覆盖城市广度（3分）+ 经营扩张趋势命中（5分）"},
        {"dimension": "云资产与数字化投入信号", "weight": "20分", "basis": "有效域名规模（8分）+ 云消费区间（5分）+ 云服务器体量（3分）+ 多云/CDN架构复杂度（4分）"},
        {"dimension": "资本实力与市场势能信号", "weight": "20分", "basis": "人员与营收体量（7分）+ 权威榜单上榜数（6分）+ 融资轮次（4分）+ 舆情体量与正向度（3分）"},
        {"dimension": "信用风险核查及评分调整", "weight": "扣分或暂缓跟进", "basis": "当前重大信用风险扣40分并暂缓跟进；近12个月新增执行记录扣6分，签约前核验当前状态；较早记录单列"},
    ]

    batch_leads_data = {
        "mode": "batch_leads",
        "dry_run": dry_run,
        "account_count": len(scored_accounts),
        "p0_count": p0_cnt,
        "p1_count": p1_cnt,
        "p2_count": p2_cnt,
        "ranked_accounts": scored_accounts,
        "scoring_rules": scoring_rules,
        "planned_catalog": all_planned_catalog[:24],
        "combined_crm_actions": combined_crm,
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }

    # Build compatible bizopp_crm summary so all renderers work seamlessly
    bizopp_crm = {
        "is_demo_sample": dry_run,
        "is_batch_mode": True,
        "subject_name": f"多客户商机优先级对标（{subject_label}）",
        "banner_note": (
            f"多客户商机优先级排序与信用风险台账生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}；"
            "评分以公开记录为依据。四项经营指标分别计分，再按当前存续和近12个月风险调整；历史记录单列。"
        ),
        "confirmed": not dry_run and all(a["confirmed"] for a in scored_accounts),
        "confirm_reason": f"已完成 {sum(1 for a in scored_accounts if a['confirmed'])}/{len(scored_accounts)} 家企业工商全称与统一信用代码核验",
        "verdict_level": f"优先跟进 {p0_cnt} 家，重点跟进 {p1_cnt} 家，常规跟进或暂缓 {p2_cnt} 家",
        "verdict_recommendation": f"综合得分最高的客户为{leader_value}。{leader_hint}。",
        "methodology_note": (
            "1) 以「招采拟建(35%) × 人才扩张(25%) × 云资产(20%) × 融资与公开榜单(20%)」对多客户开展公开事实量化对标；"
            "2) 当前重大信用风险会降低跟进优先级，近12个月新增执行记录参与扣分，较早记录仅供参考；"
            "3) 所有评分与跟进建议服务于销售资源优先级分配，具体采购预算与立项节奏仍需商务拜访核实。"
        ),
        "profile_kv": {
            f"No.{a['rank']} {a['short_name']}": (
                f"{priority_label(a['priority_tier'])}｜综合 {a['final_score']} 分（增长 {a['raw_score']} / 信用 {a['credit_adj']}）｜"
                f"拟建 {a['planned_total']} 条｜在招 {a['current_jobs']} 岗｜域名 {a['effective_domains']} 个｜{a['credit_gate_status']}"
            )
            for a in scored_accounts
        },
        "planned_leads": [
            {
                "项目名称": p["title"],
                "主体": p["enterprise"],
                "立项时间": p["date"],
                "区域": p["region"],
                "性质": f"{priority_label(p['priority_tier'])} · 买方拟建项目",
            }
            for p in all_planned_catalog[:18]
        ],
        "procurement_leads": [
            {
                "品类/标的": f"[{a['short_name']}] {a['top_planned_project']}",
                "频次/状态": f"拟建 {a['planned_total']} 条｜买方招标样本 {a['buyer_bid_count']} 条",
                "区域": "-",
                "性质": f"{priority_label(a['priority_tier'])} 买方前置需求",
            }
            for a in scored_accounts
        ],
        "win_leads": [
            {
                "标的": f"{a['enterprise']} 公开标讯与供方中标体量",
                "数量": f"总标讯 {a['bid_total']} 条（本次多页实采 {a['bid_fetched']} 条）",
                "性质": "含供方中标/交付生态体量（已与买方采购需求分列）",
            }
            for a in scored_accounts
        ],
        "expansion_signals": [
            {
                "维度": f"{a['short_name']} 四维信号快照",
                "事实": f"拟建 {a['planned_total']} 条｜在招 {a['current_jobs']} 岗（{a['hiring_keywords']}）｜域名 {a['effective_domains']} 个（{a['cloud_spend']}）｜榜单 {a['rankings_count']} 项",
                "限制": a["credit_gate_action"],
            }
            for a in scored_accounts
        ],
        "sentiment": {
            "正面": sum(int(a["news_positive"]) for a in scored_accounts),
            "负面(独立核验)": sum(int(a["news_negative"]) for a in scored_accounts),
        },
        "risk_guard": {
            "verdict": agg_risk_verdict,
            "cutoff_date": cutoff_dt,
            "current_count": len(agg_cur_items),
            "historical_count": len(agg_hist_items),
            "current_summary": "；".join(f"{a['short_name']}：{a['credit_gate_status']}" for a in scored_accounts),
            "historical_summary": "；".join(
                f"{a['short_name']} 历史记录 {a['historical_risk_count']} 项（历史执行 {a['historical_enforcement_count']} 条，0扣分）"
                for a in scored_accounts
            ),
        },
        "crm_actions": combined_crm,
    }

    abstract = (
        f"本报告对「{'、'.join(a['enterprise'] for a in scored_accounts)}」共 {len(scored_accounts)} 家目标企业开展多维商机优先级量化对标与信用风险评估。"
        f"综合得分最高的客户为{leader_value}；"
        f"各企业分别列示当前存续及近12个月风险与历史记录，作为安排客户跟进和签约前核查的参考。"
    )

    sections = [
        {"key": "batch_priority_matrix", "title": "各企业评分与跟进安排", "kind": "table"},
        {"key": "batch_signal_comparison", "title": "四维增长信号横向对标", "kind": "table"},
        {"key": "batch_risk_credit_gate", "title": "信用风险核查", "kind": "table"},
        {"key": "batch_planned_catalog", "title": "跨主体拟建项目招标前清单", "kind": "table"},
    ]

    report: Dict[str, Any] = {
        "report_type": "business_opportunity_batch_leads",
        "title": f"多客户商机排序与信用核查报告（{subject_label}）",
        "banner": "多客户商机排序与信用核查报告",
        "subject": {
            "enterprise": f"多客户商机对标_{subject_label}",
            "enterprises": [a["enterprise"] for a in scored_accounts],
            "match_raw": ",".join(ent_list),
            "keywordType": keyword_type,
            "resolved": not dry_run and all(a["confirmed"] for a in scored_accounts),
            "resolve_reason": bizopp_crm["confirm_reason"],
            "mode": "batch_leads",
        },
        "abstract": abstract,
        "summary": abstract,
        "executive_summary": [abstract],
        "verdict": {
            "level": bizopp_crm["verdict_level"],
            "recommendation": bizopp_crm["verdict_recommendation"],
            "summary": abstract,
            "blockers": [a["enterprise"] for a in scored_accounts if a["severe_redline_count"] > 0],
            "key_concerns": [
                f"{a['short_name']}：{a['credit_gate_status']}"
                for a in scored_accounts
                if a["current_high_risks"] > 0 or a["severe_redline_count"] > 0
            ],
            "specialty_average": round(sum(a["final_score"] for a in scored_accounts) / len(scored_accounts), 1),
        },
        "risk_dual_track": agg_risk_dual,
        "metrics": metrics,
        "caliber": {
            "match_target": "、".join(a["enterprise"] for a in scored_accounts),
            "match_type": "多客户 B2B 商机量化优先级排序与信用风险评估",
            "data_scope": (
                f"横向覆盖 {len(scored_accounts)} 家目标企业 × 7 大公开信号与风险域；"
                f"多页采集招投标明细合计 {tot_bids_fetched} 条、拟建项目合计 {tot_planned} 条、全部权威榜单与近期信用风险及历史记录；"
                f"生成时间 {dt.datetime.now().astimezone().isoformat(timespec='seconds')}"
            ),
            "products": PRODUCTS,
            "limit": (
                "多客户评分采用透明固定权重（招采拟建35分、人才扩张25分、云资产20分、融资与公开榜单20分），"
                "当前重大信用风险及近12个月新增执行记录影响信用评分与跟进安排，较早记录单列；"
                "综合分值用于指导大客户销售优先级排序，不代表采购预算金额或必然成单率。"
            ),
        },
        "core_analysis": {
            "batch_leads": batch_leads_data,
            "bizopp_crm": bizopp_crm,
            "batch_priority_matrix": [
                {
                    "排名": a["rank"],
                    "目标企业": a["enterprise"],
                    "优先级": priority_label(a["priority_tier"]),
                    "综合得分": a["final_score"],
                    "原始增长分": a["raw_score"],
                    "信用评分调整": a["credit_adj"],
                    "信用风险核查结果": a["credit_gate_status"],
                    "重点跟进建议": a["primary_hook"],
                }
                for a in scored_accounts
            ],
            "batch_signal_comparison": [
                {
                    "目标企业": a["short_name"],
                    "招采拟建(35)": a["sub_scores"]["bidding_planned"],
                    "人才扩张(25)": a["sub_scores"]["hiring_expansion"],
                    "云资产(20)": a["sub_scores"]["cloud_digital"],
                    "融资与公开榜单(20)": a["sub_scores"]["capital_momentum"],
                    "母体拟建": a["planned_total"],
                    "在招岗位": a["current_jobs"],
                    "有效域名": a["effective_domains"],
                    "权威榜单": a["rankings_count"],
                }
                for a in scored_accounts
            ],
            "batch_risk_credit_gate": [
                {
                    "目标企业": a["enterprise"],
                    "当前/近12月风险项": a["current_risk_count"],
                    "近12月新增执行": a["current_enforcement_count"],
                    "12月前历史风险项": a["historical_risk_count"],
                    "历史执行(0扣分)": a["historical_enforcement_count"],
                    "信用修正": a["credit_adj"],
                    "核验动作": a["credit_gate_action"],
                }
                for a in scored_accounts
            ],
            "batch_planned_catalog": all_planned_catalog[:20],
            "sections": sections,
        },
        "representative_records": [
            {"维度": m["label"], "关键记录": f"{m['value']}（{m['hint']}）"} for m in metrics[:8]
        ],
        "insights": [
            {
                "feature": f"[{priority_label(a['priority_tier'])}] {a['short_name']} 商机研判",
                "evidence": f"综合 {a['final_score']} 分（增长 {a['raw_score']} + 信用 {a['credit_adj']}）；拟建 {a['planned_total']} 条、在招 {a['current_jobs']} 岗、有效域名 {a['effective_domains']} 个、权威榜单 {a['rankings_count']} 项。",
                "interpretation": f"建议切入路径：{a['primary_hook']}；信用管控：{a['credit_gate_action']}。",
            }
            for a in scored_accounts
        ],
        "data_source": {
            "mcp_server": f"{len(SERVERS)} MCP",
            "mcp_servers": SERVERS,
            "mode": "batch_leads_dry_run" if dry_run else "batch_leads_live_mcp",
            "dry_run": dry_run,
            "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "quality_report": {
                "total_sections": len(sections),
                "populated_sections": len(sections),
                "empty_sections": 0,
                "coverage_pct": 100,
            },
            "data_hygiene": hygiene_summary,
            "pagination": agg_pagination,
            "enabled_modules": {
                "deep_probe_enabled": bool(deep_probe),
                "risk_dual_track_enabled": True,
                "batch_leads_mode": True,
            },
            "products": [{"name": p} for p in PRODUCTS],
        },
    }
    if not dry_run:
        report["data_source"]["call_usage"] = aggregate_report_call_usage(per_account_reports)
        if any((row.get("data_source") or {}).get("billing_status") == "unconfirmed" for row in per_account_reports):
            report["data_source"]["billing_status"] = "unconfirmed"
            report["caliber"]["limit"] += "部分查询的计费状态待确认，已保留取得的记录。"
    result = synthesize_bizopp_conclusions(report)
    repair_fusion_caliber(result)
    return result
