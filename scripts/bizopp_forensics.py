#!/usr/bin/env python3
"""Trigger-Event resonance, buying-window timeline, credit-gate & subsidiary forensics for business-opportunity-skill."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional


def _s(v: Any, default: str = "-") -> str:
    if v in (None, "", [], {}):
        return default
    return " ".join(str(v).split()) or default


def _int(v: Any) -> Optional[int]:
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return None


def _date_prefix(v: Any) -> str:
    s = _s(v, "")
    m = re.search(r"(\d{4}-\d{2}-\d{2}|\d{4}-\d{2}|\d{4})", s)
    return m.group(1) if m else ""


def _region_text(reg: Any) -> str:
    if isinstance(reg, Mapping):
        parts = [str(reg.get(k) or "").strip() for k in ("province", "city", "district") if reg.get(k)]
        uniq: List[str] = []
        for p in parts:
            if p not in uniq:
                uniq.append(p)
        return "".join(uniq) or "-"
    return _s(reg)


def _format_amount_wan(v: Any) -> str:
    if v in (None, "", "-", 0, "0"):
        return "-"
    try:
        fv = float(str(v).replace(",", ""))
        if fv <= 0:
            return "-"
        if fv >= 10000:
            return f"{fv / 10000:.2f}亿元"
        return f"{fv:.2f}万元" if fv != int(fv) else f"{int(fv)}万元"
    except (TypeError, ValueError):
        return _s(v)


def _build_dry_run_forensics(enterprise: str, *, deep_probe_enabled: bool) -> Dict[str, Any]:
    sub_probes = (
        [
            {
                "name": "示例智能华东制造有限公司",
                "relation": "对外投资子公司",
                "ratio": "100%",
                "status": "存续",
                "bid_total": 12,
                "planned_total": 2,
                "hitech_count": 1,
                "hitech_status": "命中高新资质(1条)",
                "latest_planned_project": "【样例演练】智能装配车间二期自动化产线技改项目（2026-08-12）",
                "planned_samples": [
                    {"title": "【样例演练】智能装配车间二期自动化产线技改项目", "date": "2026-08-12", "region": "苏州市"},
                ],
                "signal_summary": "拟建项目(2)、标讯(12)、高新技术企业",
                "has_active_signal": True,
            },
            {
                "name": "示例数字科技研发中心有限公司",
                "relation": "对外投资子公司",
                "ratio": "65%",
                "status": "存续",
                "bid_total": 5,
                "planned_total": 1,
                "hitech_count": 1,
                "hitech_status": "命中高新资质(1条)",
                "latest_planned_project": "【样例演练】工业数据中台与边缘网关部署项目（2026-06-20）",
                "planned_samples": [
                    {"title": "【样例演练】工业数据中台与边缘网关部署项目", "date": "2026-06-20", "region": "深圳市"},
                ],
                "signal_summary": "拟建项目(1)、标讯(5)、高新技术企业",
                "has_active_signal": True,
            },
        ]
        if deep_probe_enabled
        else []
    )
    risk_dual = {
        "cutoff_date": "2025-12-09",
        "months": 12,
        "verdict": "近12个月未见新增重大风险，历史记录单列",
        "current_count": 0,
        "historical_count": 2,
        "current_items": [],
        "historical_items": [
            {"category": "历史裁判文书", "count": 3, "latest_date": "2023-08-15", "label": "【样例演练】12个月前历史裁判文书 3 份（历史最新 2023-08-15）"},
            {"category": "历史经营异常（已移出）", "count": 1, "latest_date": "2022-05-10", "label": "【样例演练】历史已移出经营异常 1 条（已修复移出）"},
        ],
        "dimensions": {
            "enforcement": {"total": 0, "current": 0, "historical": 0},
            "judgments": {"total": 3, "current": 0, "historical": 3},
            "anomalies": {"total": 1, "current": 0, "historical": 1},
        },
    }
    return {
        "dry_run": True,
        "deep_probe_enabled": bool(deep_probe_enabled),
        "summary_kpis": {
            "active_signal_domains": 4,
            "resonance_level": "四类经营活动均有公开记录",
            "planned_total": 2,
            "buyer_bid_count": 2,
            "supplier_bid_count": 4,
            "timeline_events": 5,
            "entry_angle_count": 4,
            "probed_subsidiaries": len(sub_probes),
            "subsidiary_planned_hits": sum(int(x["planned_total"]) for x in sub_probes),
            "current_risk_count": 0,
            "historical_risk_count": 2,
            "risk_gate_status": risk_dual["verdict"],
        },
        "planned_projects_top": [
            {"title": "【样例演练】智能制造ERP二期与产线MES升级项目", "date": "2026-09-10", "region": "广东省深圳市", "content": "新建产线数字化协同与质量追溯平台"},
            {"title": "【样例演练】华南研发总部绿色节能改造项目", "date": "2026-05-18", "region": "广东省深圳市", "content": "办公与实验室算力机房能效升级"},
        ],
        "buyer_bids_top": [
            {"title": "【样例演练】企业级CRM与客服系统采购招标公告", "date": "2026-08-22", "amount": "280万元", "region": "广东省深圳市", "subjects": "CRM与客服系统", "role": "招标"},
            {"title": "【样例演练】研发测试自动化仪器采购中标公示", "date": "2026-04-15", "amount": "150万元", "region": "江苏省苏州市", "subjects": "测试仪器", "role": "招标"},
        ],
        "supplier_bids_top": [
            {"title": "【样例演练】省级数字政务平台中标项目", "date": "2026-07-02", "amount": "520万元", "region": "广东省", "subjects": "数字政务平台", "role": "中标"},
        ],
        "win_trends": [
            {"year": "2023", "count": 2},
            {"year": "2024", "count": 5},
            {"year": "2025", "count": 8},
            {"year": "2026", "count": 11},
        ],
        "sentiment_counts": {"正面": 18, "中立": 9, "负面(独立核验)": 1},
        "recruitment_snapshot": {
            "current": 38, "last_3m": 38, "avg_salary": "18500.00 元/月",
            "business_keywords": ["算法", "工业软件", "智能制造"],
            "position_keywords": ["研发工程师", "产品经理"],
            "cities_count": 6,
        },
        "cloud_snapshot": {
            "effective_domains": 6, "sub_domains": 18, "server_interval": "100-500台",
            "spend_scale": "500W-1000W", "vendors": ["阿里云", "腾讯云"], "cdn_vendors": ["阿里云"], "has_cdn": "是",
        },
        "operation_snapshot": {
            "staff": "500-999人", "turnover": "1亿-5亿", "financing_count": 3,
            "rankings_count": 2, "rankings_total": 2, "trend_hits": ["近6月人员扩张", "近12月跨区域中标"],
        },
        "risk_dual_track": risk_dual,
        "resonance_matrix": [
            {
                "signal_domain": "招投标 / 拟建采购信号",
                "hit_status": "买方拟建+招标命中（样例）",
                "evidence": "【样例演练】母公司拟建项目 2 条、买方招标样本 2 条、历史中标 4 条（采购与中标严格分列）",
                "boundary": "拟建与历史招采仅体现公开活动，不代表当前预算已最终放款",
            },
            {
                "signal_domain": "人才招聘扩张信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】在招岗位 38 个，平均薪酬 18,500 元/月，聚焦算法/工业软件方向",
                "boundary": "招聘窗口不等于 IT/设备立项采购，且双窗口同值已去重拦截",
            },
            {
                "signal_domain": "云资产与数字触点信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】有效域名 6 个，云服务器 100-500 台，云消费 500W-1000W",
                "boundary": "反映线上业务触点与运维基建，不代表迁移意向或预算",
            },
            {
                "signal_domain": "资本运作与市场舆情信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】历史融资 3 轮 + 正面 18 / 中立 9 / 负面 1 条（独立核验）",
                "boundary": "历史融资不等于当前可用现金流；负面舆情须人工复核正文",
            },
        ],
        "buying_window_timeline": [
            {"period": "2026-09-10", "domain": "拟建项目", "event": f"【样例演练】{enterprise} 智能制造ERP二期与产线MES升级项目", "note": "备案立项阶段，最适合前置技术对接"},
            {"period": "2026-08-22", "domain": "买方招标", "event": "【样例演练】企业级CRM与客服系统采购招标公告", "note": "买方主动采购记录"},
            {"period": "2026-08-12", "domain": "子公司拟建", "event": "【样例演练】示例智能华东制造：智能装配车间二期自动化产线技改项目", "note": "子公司自主扩产线索"},
            {"period": "2026-07-02", "domain": "人才扩张", "event": "【样例演练】持续释放算法与工业软件工程师岗位（38 岗）", "note": "提示业务团队扩张窗口"},
            {"period": "2026-05-18", "domain": "拟建项目", "event": "【样例演练】华南研发总部绿色节能改造项目", "note": "基建与机房改造线索"},
        ],
        "entry_angles": [
            {
                "angle": "母公司拟建项目招标前技术沟通",
                "trigger_basis": "【样例演练】母体命中 2 条 2026 年拟建项目（智能制造ERP二期等）",
                "suggested_action": "围绕备案项目提前联系信息中心/基建工程部，介入技术规格书与方案选型",
                "non_fabrication_guard": "拟建备案不等同已正式发标，须确认立项落地节奏",
            },
            {
                "angle": "买方招标品类精准对口切入",
                "trigger_basis": "【样例演练】命中买方招标样本 2 条（CRM/测试仪器）",
                "suggested_action": "向采购部核实供应商入库标准、年度框架续签及二期扩容窗口",
                "non_fabrication_guard": "不预估预算金额、不预测成交概率",
            },
            {
                "angle": "子公司技改与高新研发配套切入",
                "trigger_basis": "【样例演练】重点子公司出现 3 条拟建产线与高新资质线索",
                "suggested_action": "分清集团集采与子公司自主采购权限，优先核验拟建项目审批阶段",
                "non_fabrication_guard": "拟建公示不等同正式招标，须确认立项进展",
            },
            {
                "angle": "信用风险核验",
                "trigger_basis": "【样例演练】当前存续/近12月新增风险 0 项，仅存 2 项历史已结记录",
                "suggested_action": "当前无失信/限高红线，可正常推进商务建档；仅需例行复核负面舆情",
                "non_fabrication_guard": "严禁用正面扩张信号抵消信用核验",
            },
        ],
        "subsidiary_probes": sub_probes,
        "probe_errors": [],
        "methodology": "【样例演练】构建商机线索对照、活跃窗口时间线、信用风险核查与客观切入视角映射，并核查重点子公司拟建项目与高新资质（不推算成交概率）。",
    }


def build_bizopp_forensics(
    enterprise: str,
    data: Mapping[str, Any],
    *,
    probe_result: Optional[Mapping[str, Any]] = None,
    deep_probe_enabled: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Compute trigger-event resonance, timeline, credit-gate, entry angles, and subsidiary probes."""
    if dry_run:
        return _build_dry_run_forensics(enterprise, deep_probe_enabled=deep_probe_enabled)

    bidding = data.get("bidding") if isinstance(data.get("bidding"), Mapping) else {}
    rec = data.get("recruitment") if isinstance(data.get("recruitment"), Mapping) else {}
    cloud = data.get("cloudmigration") if isinstance(data.get("cloudmigration"), Mapping) else {}
    op = data.get("operation") if isinstance(data.get("operation"), Mapping) else {}
    news = data.get("news") if isinstance(data.get("news"), Mapping) else {}
    risk = data.get("risk")
    risk_dual = data.get("risk_dual_track") or (risk.get("risk_dual_track") if isinstance(risk, Mapping) else None)
    risk_dual = risk_dual if isinstance(risk_dual, Mapping) else {}

    proc_products = list(bidding.get("procurement_products") or [])
    proc_areas = list(bidding.get("procurement_areas") or [])
    win_subjects = list(bidding.get("win_subjects") or [])
    win_trends_raw = list(bidding.get("win_trends") or [])
    bidding_list = list(bidding.get("bidding_list") or [])
    buyer_bids = list(bidding.get("buyer_bids") or [
        b for b in bidding_list
        if isinstance(b, Mapping) and any(t in str(b.get("role") or "") for t in ("招标", "采购"))
    ])
    supplier_bids = list(bidding.get("supplier_bids") or [
        b for b in bidding_list
        if isinstance(b, Mapping) and any(t in str(b.get("role") or "") for t in ("中标", "候选", "供应"))
    ])
    planned_projects = list(bidding.get("planned_projects") or [])
    bid_total = _int(bidding.get("bidding_total")) or len(bidding_list)
    planned_total = _int(bidding.get("planned_total")) or len(planned_projects)

    cur_rec = _int(rec.get("current"))
    last3_rec = _int(rec.get("last_3m"))
    avg_salary_raw = rec.get("avg_salary")
    try:
        avg_salary_str = f"{float(str(avg_salary_raw).replace(',', '')):.2f} 元/月" if avg_salary_raw not in (None, "", "-") else "-"
    except (TypeError, ValueError):
        avg_salary_str = _s(avg_salary_raw)
    biz_kws = [str(x) for x in (rec.get("business_keywords") or []) if x][:8]
    pos_kws = [str(x) for x in (rec.get("position_keywords") or []) if x][:8]
    cities_cnt = _int(rec.get("cities_count")) or 0

    domains = _int(cloud.get("effective_domain_num"))
    sub_domains = _int(cloud.get("sub_domain_num"))
    cloud_servers = [str(x) for x in (cloud.get("cloud_servers") or []) if x]
    cdn_servers = [str(x) for x in (cloud.get("cdn_servers") or []) if x]
    fin_list = list(op.get("financing_list") or [])
    rankings = list(op.get("rankings") or [])
    scale = op.get("scale") if isinstance(op.get("scale"), Mapping) else {}
    trends = op.get("trends") if isinstance(op.get("trends"), Mapping) else {}
    _tmap = {
        "isStaffExpandIn3Month": "近3月人员扩张",
        "isStaffExpandIn6Month": "近6月人员扩张",
        "isStaffExpandIn12Month": "近12月人员扩张",
        "isExpandNewCityIn3Month": "近3月新增城市",
        "isExpandNewCityIn6Month": "近6月新增城市",
        "isExpandNewCityIn12Month": "近12月新增城市",
        "isFoundSubsidiaryIn3Month": "近3月新增子公司",
        "isFoundSubsidiaryIn6Month": "近6月新增子公司",
        "isFoundSubsidiaryIn12Month": "近12月新增子公司",
        "isDiffAreaWinBidIn3Month": "近3月跨区域中标",
        "isDiffAreaWinBidIn6Month": "近6月跨区域中标",
        "isDiffAreaWinBidIn12Month": "近12月跨区域中标",
    }
    trend_hits = [_tmap.get(str(k), str(k)) for k, v in trends.items() if str(k).startswith("is") and str(v) == "1"]

    sentiment = news.get("sentiment") if isinstance(news.get("sentiment"), Mapping) else {}
    neg_cnt = _int(sentiment.get("negative")) or 0
    pos_cnt = _int(sentiment.get("positive")) or 0
    neu_cnt = _int(sentiment.get("neutral")) or 0
    sent_trend = list(news.get("sentiment_trend") or [])
    sentiment_counts: Dict[str, int] = {}
    if pos_cnt or neu_cnt or neg_cnt:
        sentiment_counts = {"正面": pos_cnt, "中立": neu_cnt, "负面(独立核验)": neg_cnt}

    # Structured top records for downstream boards / Excel / Word
    planned_projects_top: List[Dict[str, str]] = []
    for p in planned_projects:
        if not isinstance(p, Mapping):
            continue
        title = _s(p.get("ppTitle") or p.get("projectName") or p.get("title") or p.get("name"))
        if title == "-":
            continue
        planned_projects_top.append({
            "title": title,
            "date": _date_prefix(p.get("ppApprovalTime") or p.get("ppPublishTime")) or "-",
            "region": _region_text(p.get("ppRegion") or p.get("region")),
            "content": _s(p.get("ppContent"), "-")[:140],
        })
    planned_projects_top.sort(key=lambda x: x["date"], reverse=True)

    buyer_bids_top: List[Dict[str, str]] = []
    for b in buyer_bids:
        if not isinstance(b, Mapping):
            continue
        title = _s(b.get("title") or b.get("projectName") or b.get("biddingTitle"))
        if title == "-":
            continue
        subs = b.get("subjectMatterList") if isinstance(b.get("subjectMatterList"), list) else []
        buyer_bids_top.append({
            "title": title,
            "date": _date_prefix(b.get("publishDate") or b.get("publishTime") or b.get("pubTime")) or "-",
            "amount": _format_amount_wan(b.get("projectAmount") or b.get("amount")),
            "region": _region_text(b.get("projectRegion") or b.get("region")),
            "subjects": "、".join(str(x) for x in subs[:4]) or "-",
            "role": _s(b.get("role"), "招标"),
            "info_type": _s(b.get("infoType"), "-"),
        })
    buyer_bids_top.sort(key=lambda x: x["date"], reverse=True)

    supplier_bids_top: List[Dict[str, str]] = []
    for b in supplier_bids:
        if not isinstance(b, Mapping):
            continue
        title = _s(b.get("title") or b.get("projectName") or b.get("biddingTitle"))
        if title == "-":
            continue
        subs = b.get("subjectMatterList") if isinstance(b.get("subjectMatterList"), list) else []
        buyers = b.get("purchasingBidderList") if isinstance(b.get("purchasingBidderList"), list) else []
        buyer_name = _s(buyers[0].get("name")) if buyers and isinstance(buyers[0], Mapping) else "-"
        supplier_bids_top.append({
            "title": title,
            "date": _date_prefix(b.get("publishDate") or b.get("publishTime") or b.get("pubTime")) or "-",
            "amount": _format_amount_wan(b.get("projectAmount") or b.get("amount")),
            "region": _region_text(b.get("projectRegion") or b.get("region")),
            "subjects": "、".join(str(x) for x in subs[:4]) or "-",
            "buyer": buyer_name,
            "role": _s(b.get("role"), "中标"),
        })
    supplier_bids_top.sort(key=lambda x: x["date"], reverse=True)

    # Annual trend (prefer win_trends, fallback to bidding_list year distribution)
    win_trends: List[Dict[str, Any]] = []
    for wt in win_trends_raw:
        if isinstance(wt, Mapping) and wt.get("year") and _int(wt.get("count")) is not None:
            win_trends.append({"year": str(wt["year"]), "count": int(_int(wt["count"]) or 0)})
    if not win_trends and bidding_list:
        by_y: Dict[str, int] = {}
        for b in bidding_list:
            if isinstance(b, Mapping):
                yr = _date_prefix(b.get("publishDate") or b.get("publishTime"))[:4]
                if yr.isdigit():
                    by_y[yr] = by_y.get(yr, 0) + 1
        win_trends = [{"year": y, "count": c} for y, c in sorted(by_y.items())]
    else:
        win_trends.sort(key=lambda x: x["year"])
    win_trends = win_trends[-8:]

    # 1. Multi-signal Trigger Event 共振矩阵 (4 independent growth domains)
    has_buyer_demand = bool(planned_total > 0 or buyer_bids_top or proc_products or proc_areas)
    bid_hit = bool(has_buyer_demand or bid_total > 0 or win_subjects)
    rec_hit = bool((cur_rec is not None and cur_rec > 0) or (last3_rec is not None and last3_rec > 0))
    cloud_hit = bool((domains is not None and domains > 0) or cloud_servers or cloud.get("cloud_server_num"))
    cap_hit = bool(fin_list or rankings or trend_hits or pos_cnt > 0 or neg_cnt > 0)

    if planned_total > 0 and (buyer_bids_top or proc_products):
        bid_status = "买方拟建+招标双命中"
    elif planned_total > 0:
        bid_status = "买方拟建+标讯命中"
    elif buyer_bids_top or proc_products or proc_areas:
        bid_status = "买方招标+标讯命中"
    elif bid_hit:
        bid_status = "仅供应方标讯/中标"
    else:
        bid_status = "未命中"

    resonance_matrix: List[Dict[str, str]] = [
        {
            "signal_domain": "招投标 / 拟建采购信号",
            "hit_status": bid_status,
            "evidence": (
                f"拟建项目 {planned_total} 条、买方招标样本 {len(buyer_bids_top)} 条、采购品类统计 {len(proc_products)} 项、"
                f"标讯总量 {bid_total} 条（本次采回 {len(bidding_list)} 条，含供方中标/候选 {len(supplier_bids_top)} 条）"
                if bid_hit
                else "未返回公开招投标、拟建项目或采购侧统计记录"
            ),
            "boundary": "母体拟建与买方招标属采购侧线索；供方中标业绩严格分列，不混淆为买方采购预算",
        },
        {
            "signal_domain": "人才招聘扩张信号",
            "hit_status": "已命中" if rec_hit else "未命中",
            "evidence": (
                f"当前在招 {cur_rec if cur_rec is not None else '-'} 岗"
                + (f"，均薪 {avg_salary_str}" if avg_salary_str != "-" else "")
                + (f"，覆盖 {cities_cnt} 城" if cities_cnt > 0 else "")
                + (f"，核心方向：{'/'.join(biz_kws[:3])}" if biz_kws else "")
                + ("（当前与近三月同值，不重复计数）" if cur_rec is not None and last3_rec is not None and cur_rec == last3_rec else "")
                if rec_hit
                else "公开渠道未返回活跃招聘数"
            ),
            "boundary": "反映组织与研发投入活跃度，用于定位切入业务条线，不等同直接采购立项",
        },
        {
            "signal_domain": "云资产与数字触点信号",
            "hit_status": "已命中" if cloud_hit else "未命中",
            "evidence": (
                f"有效域名 {domains if domains is not None else '-'} 个（子域名 {sub_domains if sub_domains is not None else '-'} 个）、"
                f"云服务器 {_s(cloud.get('cloud_server_num'))}、云消费规模 {_s(cloud.get('cloud_level'))}、"
                f"云厂商 {len(cloud_servers)} 家（{'/'.join(cloud_servers[:4]) if cloud_servers else '-'}）"
                if cloud_hit
                else "未返回云资产与域名部署记录"
            ),
            "boundary": "云资产反映 IT 基建规模与多云架构复杂度，具体云/安全采购需与信息部门核实",
        },
        {
            "signal_domain": "资本运作与市场舆情信号",
            "hit_status": "已命中（含负面提示）" if (cap_hit and neg_cnt > 0) else ("已命中" if cap_hit else "未命中"),
            "evidence": (
                f"融资记录 {len(fin_list)} 条、权威榜单 {len(rankings)} 项、经营趋势命中 {len(trend_hits)} 项；"
                f"舆情正面 {pos_cnt} / 中立 {neu_cnt} / 负面 {neg_cnt} 条"
                if cap_hit
                else "未返回融资、榜单或舆情记录"
            ),
            "boundary": "历史融资与榜单体现行业位势；负面舆情单列核验、不予正向平滑",
        },
    ]

    active_domains = sum(1 for flag in (bid_hit, rec_hit, cloud_hit, cap_hit) if flag)
    if active_domains >= 3:
        res_level = f"四类经营活动中有 {active_domains} 类查到公开记录"
    elif active_domains == 2:
        res_level = f"四类经营活动中有 {active_domains} 类查到公开记录"
    elif active_domains == 1:
        res_level = "单域弱信号（1/4 信号域命中）"
    else:
        res_level = "四类经营活动均未查到公开记录"

    # L4 Subsidiary probes (only attached when deep_probe_enabled)
    sub_probes = list((probe_result or {}).get("subsidiary_probes") or []) if deep_probe_enabled else []
    probe_errors = list((probe_result or {}).get("errors") or []) if deep_probe_enabled else []
    sub_planned_hits = sum(int(x.get("planned_total") or 0) for x in sub_probes)

    # 2. Active Buying Window Timeline (sorted desc by period, led by real 2025-2026 events!)
    timeline: List[Dict[str, str]] = []
    for p in planned_projects_top[:6]:
        timeline.append({
            "period": p["date"] if p["date"] != "-" else "日期未披露",
            "domain": "母体拟建",
            "event": f"{p['title'][:72]}" + (f"（{p['region']}）" if p["region"] != "-" else ""),
            "note": "买方备案/拟建阶段，可在招标前核实技术要求",
        })
    for sp in sub_probes:
        if not isinstance(sp, Mapping):
            continue
        for ps in (sp.get("planned_samples") or [])[:2]:
            if isinstance(ps, Mapping) and ps.get("title"):
                timeline.append({
                    "period": _date_prefix(ps.get("date")) or "日期未披露",
                    "domain": "子公司拟建",
                    "event": f"{_s(sp.get('name'))}：{str(ps['title'])[:60]}",
                    "note": "控股子公司拟扩产或技改项目",
                })
    for b in buyer_bids_top[:5]:
        timeline.append({
            "period": b["date"] if b["date"] != "-" else "日期未披露",
            "domain": "买方招标",
            "event": f"[{b['role']}] {b['title'][:66]}" + (f"（{b['amount']}）" if b["amount"] != "-" else ""),
            "note": "目标企业作为采购方公开发标记录",
        })
    for b in supplier_bids_top[:4]:
        timeline.append({
            "period": b["date"] if b["date"] != "-" else "日期未披露",
            "domain": "供方中标",
            "event": f"[{b['role']}] {b['title'][:64]}" + (f"（{b['amount']}）" if b["amount"] != "-" else ""),
            "note": "供应方对外交付记录（非直接买方需求，可看生态配套机会）",
        })
    for f in fin_list[:3]:
        if isinstance(f, Mapping):
            timeline.append({
                "period": _date_prefix(f.get("financingTime")) or "日期未披露",
                "domain": "资本融资",
                "event": f"{_s(f.get('financingSeries'))} {_s(f.get('financingAmount'))}".strip(),
                "note": "历史融资事件，作资金实力背景参考",
            })
    for rk in rankings[:3]:
        if isinstance(rk, Mapping):
            timeline.append({
                "period": _date_prefix(rk.get("rankingListYear")) or "年份未披露",
                "domain": "权威榜单",
                "event": _s(rk.get("rankingListName")),
                "note": _s(rk.get("rankingListInstitution")),
            })
    for st in sent_trend[:3]:
        if isinstance(st, Mapping):
            stats = st.get("stats") if isinstance(st.get("stats"), Mapping) else {}
            neg_m = _int(stats.get("negative")) or 0
            if neg_m > 0:
                timeline.append({
                    "period": _s(st.get("month")),
                    "domain": "舆情监测",
                    "event": f"单月负面舆情 {neg_m} 条（正面 {_int(stats.get('positive')) or 0} 条）",
                    "note": "建议人工核验正文相关性",
                })
    timeline.sort(key=lambda x: x["period"] if re.match(r"^\d{4}", x["period"]) else "0000", reverse=True)
    timeline = timeline[:15]

    # 3. Objective Sales-Entry Angle Mapping (grounded in real signals + dual-track risk guard)
    entry_angles: List[Dict[str, str]] = []
    if planned_projects_top:
        p0 = planned_projects_top[0]
        entry_angles.append({
            "angle": "母公司拟建项目招标前技术沟通",
            "trigger_basis": f"母体命中 {planned_total} 条拟建项目，最新为「{p0['title'][:40]}」（{p0['date']}）",
            "suggested_action": "围绕拟建备案项目对接基建/信息/研发工程负责人，前置参与方案选型与技术规范沟通",
            "non_fabrication_guard": "拟建备案不等同正式发标，须核实审批进度与发包节点",
        })
    if deep_probe_enabled and sub_planned_hits > 0:
        top_sub = next((x for x in sub_probes if int(x.get("planned_total") or 0) > 0), sub_probes[0])
        entry_angles.append({
            "angle": "子公司技改与拟建项目跟进",
            "trigger_basis": f"核查 {len(sub_probes)} 家子公司检出 {sub_planned_hits} 条拟建项目（首家 {top_sub.get('name')} 拟建 {top_sub.get('planned_total', 0)} 条：{top_sub.get('latest_planned_project', '-')}）",
            "suggested_action": "明确集团集采与子公司自主招采边界，针对技改产线/园区项目率先建立技术联系",
            "non_fabrication_guard": "拟建项目不等同已发标，须人工确认立项落地周期",
        })
    if buyer_bids_top or proc_products or proc_areas:
        b_basis = (
            f"采回买方招标样本 {len(buyer_bids_top)} 条（如「{buyer_bids_top[0]['title'][:36]}」）"
            if buyer_bids_top
            else f"公开采购统计命中 {len(proc_products)} 类标的"
        )
        entry_angles.append({
            "angle": "买方招采品类精准对口切入",
            "trigger_basis": b_basis,
            "suggested_action": "对接采购中心核验同类标段的年度框架续采计划、技术标准与合格供应商入库路径",
            "non_fabrication_guard": "不将历史中标金额等同于未来预算，不虚构成交率",
        })
    elif win_subjects or supplier_bids_top or bid_total > 0:
        entry_angles.append({
            "angle": "生态配套 / 联合投标切入（非直客采购）",
            "trigger_basis": f"公开标讯总量 {bid_total} 条以供应方中标/交付为主（中标标的 {len(win_subjects)} 类）",
            "suggested_action": "评估作为其上游软硬件配套商或区域交付分包伙伴切入，切勿误判为直客采购需求",
            "non_fabrication_guard": "供方中标业绩不代表买方采购意向",
        })
    if rec_hit or trend_hits:
        kw_hint = f"，聚焦 {'/'.join(biz_kws[:3])}" if biz_kws else ""
        entry_angles.append({
            "angle": "人才扩招与业务条线场景触达",
            "trigger_basis": f"当前在招 {cur_rec if cur_rec is not None else '-'} 岗{kw_hint}；经营趋势命中 {len(trend_hits)} 项",
            "suggested_action": "围绕扩招核心部门（研发/交付/售前）调研配套工具、算力或协作效率痛点",
            "non_fabrication_guard": "招聘扩张仅指明业务活跃方向，不推导具体采购预算",
        })
    if cloud_hit:
        entry_angles.append({
            "angle": "多云架构与数字基建优化交流",
            "trigger_basis": f"有效域名 {domains if domains is not None else '-'} 个、服务器 {_s(cloud.get('cloud_server_num'))}、云消费 {_s(cloud.get('cloud_level'))}",
            "suggested_action": "面向 IT/安全与运维团队探讨多云治理、安全合规、稳定性或 FinOps 降本方案",
            "non_fabrication_guard": "不据此推定存在云厂商替换立项或确定预算",
        })

    # Dual-track Risk Credit Guard angle (Anti-Fake-Opportunity)
    cur_risks = list(risk_dual.get("current_items") or [])
    hist_risks = list(risk_dual.get("historical_items") or [])
    cur_high = [x for x in cur_risks if isinstance(x, Mapping) and x.get("severity") == "high"]
    if cur_high:
        lbls = "；".join(str(x.get("label") or "") for x in cur_high[:2])
        entry_angles.append({
            "angle": "信用风险核验（优先核查近12月执行/高危项）",
            "trigger_basis": f"当前/近12月检出高关注风险 {len(cur_high)} 项（{lbls}）；另有 {len(hist_risks)} 项12个月前历史记录作背景参考",
            "suggested_action": "商务报价与账期授信前须先核实近期执行案结案状态与标的金额，确认回款安全边界后再投入重度售前资源",
            "non_fabrication_guard": "绝不用扩张信号掩盖近期存续风险；同时不将已结历史陈案误判为当前违约",
        })
    elif risk_dual.get("verdict") and (cur_risks or neg_cnt > 0):
        entry_angles.append({
            "angle": "信用风险核验（当前无失信/限高红线）",
            "trigger_basis": f"当前/近12月无失信/限高/行政处罚/经营异常红线（一般涉诉公告 {len(cur_risks)} 项，历史记录 {len(hist_risks)} 项）；负面舆情 {neg_cnt} 条",
            "suggested_action": "信用底线整体可控，可正常推进商务接洽；签约前例行复核近期开庭/负面舆情正文即可",
            "non_fabrication_guard": "公开风险排查基于截至生成日数据，大额授信仍须结合财报与合同担保",
        })
    elif risk_dual.get("verdict"):
        entry_angles.append({
            "angle": "信用风险核验（当前和历史公开记录中均未发现信用异常）",
            "trigger_basis": "当前存续/近12月及历史风险维度均未检出失信、限高、行政处罚或经营异常记录",
            "suggested_action": "已查公开信用记录未见异常，可按项目情况安排初次联系",
            "non_fabrication_guard": "公开记录清洁不替代正式签约前的常规资信审批",
        })

    return {
        "dry_run": False,
        "deep_probe_enabled": bool(deep_probe_enabled),
        "summary_kpis": {
            "active_signal_domains": active_domains,
            "resonance_level": res_level,
            "planned_total": planned_total,
            "buyer_bid_count": len(buyer_bids_top),
            "supplier_bid_count": len(supplier_bids_top),
            "timeline_events": len(timeline),
            "entry_angle_count": len(entry_angles),
            "probed_subsidiaries": len(sub_probes),
            "subsidiary_planned_hits": sub_planned_hits,
            "current_risk_count": len(cur_risks),
            "historical_risk_count": len(hist_risks),
            "risk_gate_status": str(risk_dual.get("verdict") or "未返回风险数据"),
        },
        "planned_projects_top": planned_projects_top[:20],
        "buyer_bids_top": buyer_bids_top[:20],
        "supplier_bids_top": supplier_bids_top[:20],
        "win_trends": win_trends,
        "sentiment_counts": sentiment_counts,
        "recruitment_snapshot": {
            "current": cur_rec,
            "last_3m": last3_rec,
            "avg_salary": avg_salary_str,
            "business_keywords": biz_kws,
            "position_keywords": pos_kws,
            "cities_count": cities_cnt,
        },
        "cloud_snapshot": {
            "effective_domains": domains,
            "sub_domains": sub_domains,
            "server_interval": _s(cloud.get("cloud_server_num")),
            "spend_scale": _s(cloud.get("cloud_level")),
            "vendors": cloud_servers[:12],
            "cdn_vendors": cdn_servers[:8],
            "has_cdn": "是" if str(cloud.get("has_cdn")) == "1" else ("否" if str(cloud.get("has_cdn")) == "0" else "未知"),
        },
        "operation_snapshot": {
            "staff": _s(scale.get("staff")),
            "turnover": _s(scale.get("turnover")),
            "financing_count": _int(op.get("financing_count")) or len(fin_list),
            "rankings_count": len(rankings),
            "rankings_total": len(rankings),
            "trend_hits": trend_hits,
        },
        "risk_dual_track": dict(risk_dual),
        "resonance_matrix": resonance_matrix,
        "buying_window_timeline": timeline,
        "entry_angles": entry_angles,
        "subsidiary_probes": sub_probes,
        "probe_errors": probe_errors,
        "methodology": "依据公开记录分别列示拟建、招标和中标线索，信用风险按时间分列。涉及子公司时，同步核查招标公告、拟建项目及高新技术企业资质。",
    }
