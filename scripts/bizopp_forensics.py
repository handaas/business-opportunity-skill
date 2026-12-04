#!/usr/bin/env python3
"""L3 Trigger-Event resonance, buying-window timeline & entry-angle forensics + L4 subsidiary probe for business-opportunity-skill."""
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
                "hitech_status": "命中高新资质(1条)",
                "latest_planned_project": "【样例演练】智能装配车间二期自动化产线技改项目",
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
                "hitech_status": "命中高新资质(1条)",
                "latest_planned_project": "【样例演练】工业数据中台与边缘网关部署项目",
                "signal_summary": "拟建项目(1)、标讯(5)、高新技术企业",
                "has_active_signal": True,
            },
        ]
        if deep_probe_enabled
        else []
    )
    return {
        "dry_run": True,
        "deep_probe_enabled": bool(deep_probe_enabled),
        "summary_kpis": {
            "active_signal_domains": 4,
            "resonance_level": "多域共振（4/4 信号域命中）",
            "timeline_events": 4,
            "entry_angle_count": 3,
            "probed_subsidiaries": len(sub_probes),
            "subsidiary_planned_hits": sum(int(x["planned_total"]) for x in sub_probes),
        },
        "resonance_matrix": [
            {
                "signal_domain": "招投标 / 拟建采购信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】公开采购侧品类 2 项 + 历史标讯活动记录，采购与中标口径分列",
                "boundary": "仅体现历史公开标讯行为，不代表当前预算已获批",
            },
            {
                "signal_domain": "人才招聘扩张信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】在招岗位 38 个，研发与数字化相关岗位保持活跃",
                "boundary": "招聘窗口不等于 IT/设备立项采购，且双窗口同值已去重拦截",
            },
            {
                "signal_domain": "云资产与数字触点信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】有效域名 6 个，存在公有云与 CDN 资产部署痕迹",
                "boundary": "反映线上业务触点与运维基建，不代表迁移意向或预算",
            },
            {
                "signal_domain": "资本运作与市场舆情信号",
                "hit_status": "已命中（样例）",
                "evidence": "【样例演练】历史融资 C 轮 + 正面 18 / 中立 9 / 负面 1 条（独立核验）",
                "boundary": "历史融资不等于当前可用现金流；负面舆情须人工复核正文",
            },
        ],
        "buying_window_timeline": [
            {"period": "2026-09", "domain": "采购/拟建", "event": f"【样例演练】{enterprise} 智能制造ERP二期公开招标线索", "note": "建议核验当前评标/验收进度"},
            {"period": "2026-07", "domain": "人才扩张", "event": "【样例演练】持续释放数字化/算法与产线工程师岗位", "note": "提示业务团队扩张窗口"},
            {"period": "2026-05", "domain": "资本运作", "event": "【样例演练】完成新一轮产业战略融资并入选专精特新榜单", "note": "仅作发展阶段背景参考"},
            {"period": "2026-03", "domain": "舆情监测", "event": "【样例演练】月度舆情出现 1 条需独立复核的负面线索", "note": "前置核验风险边界"},
        ],
        "entry_angles": [
            {
                "angle": "采购侧品类精准对口切入",
                "trigger_basis": "【样例演练】命中买方采购侧线索（CRM/ERP）",
                "suggested_action": "围绕同类历史采购标段，向信息中心/采购部核实续期升级或二期建设窗口",
                "non_fabrication_guard": "不预估预算金额、不预测成交概率",
            },
            {
                "angle": "子公司技改与高新研发配套切入",
                "trigger_basis": "【样例演练】重点子公司出现拟建产线与高新资质线索",
                "suggested_action": "分清集团集采与子公司自主采购权限，优先核验拟建项目审批阶段",
                "non_fabrication_guard": "拟建公示不等同正式招标，须确认立项进展",
            },
            {
                "angle": "风险前置校验后的合规触达",
                "trigger_basis": "【样例演练】负面舆情非零，且司法/信用风险未在本 Skill 全面查询",
                "suggested_action": "正式商务报价前联动企业风险排查，确认回款与履约安全边界",
                "non_fabrication_guard": "严禁用正面扩张信号抵消风险核验",
            },
        ],
        "subsidiary_probes": sub_probes,
        "probe_errors": [],
        "methodology": "【样例演练】L3 构建多信号 Trigger Event 共振矩阵、活跃窗口时间线与客观切入视角映射；L4 跨标讯/资质 MCP 穿透重点子公司拟建项目与高新资质（绝不捏造成交概率）。",
    }


def build_bizopp_forensics(
    enterprise: str,
    data: Mapping[str, Any],
    *,
    probe_result: Optional[Mapping[str, Any]] = None,
    deep_probe_enabled: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Compute L3 Trigger Event resonance + timeline + entry angles, and attach L4 subsidiary probes."""
    if dry_run:
        return _build_dry_run_forensics(enterprise, deep_probe_enabled=deep_probe_enabled)

    bidding = data.get("bidding") if isinstance(data.get("bidding"), Mapping) else {}
    rec = data.get("recruitment") if isinstance(data.get("recruitment"), Mapping) else {}
    cloud = data.get("cloudmigration") if isinstance(data.get("cloudmigration"), Mapping) else {}
    op = data.get("operation") if isinstance(data.get("operation"), Mapping) else {}
    news = data.get("news") if isinstance(data.get("news"), Mapping) else {}

    proc_products = list(bidding.get("procurement_products") or [])
    proc_areas = list(bidding.get("procurement_areas") or [])
    win_subjects = list(bidding.get("win_subjects") or [])
    bidding_list = list(bidding.get("bidding_list") or [])
    bid_total = _int(bidding.get("bidding_total")) or len(bidding_list)

    cur_rec = _int(rec.get("current"))
    last3_rec = _int(rec.get("last_3m"))
    domains = _int(cloud.get("effective_domain_num"))
    cloud_servers = list(cloud.get("cloud_servers") or [])
    fin_list = list(op.get("financing_list") or [])
    rankings = list(op.get("rankings") or [])
    trends = op.get("trends") if isinstance(op.get("trends"), Mapping) else {}
    trend_hits = [k for k, v in trends.items() if str(k).startswith("is") and str(v) == "1"]
    sentiment = news.get("sentiment") if isinstance(news.get("sentiment"), Mapping) else {}
    neg_cnt = _int(sentiment.get("negative")) or 0
    pos_cnt = _int(sentiment.get("positive")) or 0
    sent_trend = list(news.get("sentiment_trend") or [])

    # 1. Multi-signal Trigger Event 共振矩阵 (4 independent domains)
    bid_hit = bool(proc_products or proc_areas or bid_total > 0 or win_subjects)
    rec_hit = bool((cur_rec is not None and cur_rec > 0) or (last3_rec is not None and last3_rec > 0))
    cloud_hit = bool((domains is not None and domains > 0) or cloud_servers or cloud.get("cloud_server_num"))
    cap_hit = bool(fin_list or rankings or trend_hits or pos_cnt > 0 or neg_cnt > 0)

    resonance_matrix: List[Dict[str, str]] = [
        {
            "signal_domain": "招投标 / 拟建采购信号",
            "hit_status": "买方+标讯命中" if (proc_products or proc_areas) else ("仅历史标讯/中标" if bid_hit else "未命中"),
            "evidence": (
                f"采购品类 {len(proc_products)} 项、采购区域 {len(proc_areas)} 项、标讯总量 {bid_total} 条、中标标的 {len(win_subjects)} 项"
                if bid_hit
                else "未返回公开招投标或采购侧统计记录"
            ),
            "boundary": "采购侧与供应方中标严格分列；历史记录不等于当前获批预算",
        },
        {
            "signal_domain": "人才招聘扩张信号",
            "hit_status": "已命中" if rec_hit else "未命中",
            "evidence": (
                f"当前在招 {cur_rec if cur_rec is not None else '-'} 个（近三月 {last3_rec if last3_rec is not None else '-'} 个"
                + ("，两窗口同值不可区分" if cur_rec is not None and last3_rec is not None and cur_rec == last3_rec else "")
                + "）"
                if rec_hit
                else "公开渠道未返回活跃招聘数"
            ),
            "boundary": "仅反映公开用工需求，不等同设备/软件采购立项",
        },
        {
            "signal_domain": "云资产与数字触点信号",
            "hit_status": "已命中" if cloud_hit else "未命中",
            "evidence": (
                f"有效域名 {domains if domains is not None else '-'} 个、云服务器区间 {_s(cloud.get('cloud_server_num'))}、云厂商记录 {len(cloud_servers)} 条"
                if cloud_hit
                else "未返回云资产与域名部署记录"
            ),
            "boundary": "云资产属于线上运维触点，不直接推算云迁移预算或意愿",
        },
        {
            "signal_domain": "资本运作与市场舆情信号",
            "hit_status": "已命中（含负面提示）" if (cap_hit and neg_cnt > 0) else ("已命中" if cap_hit else "未命中"),
            "evidence": (
                f"融资记录 {len(fin_list)} 条、上榜 {len(rankings)} 项、经营趋势命中 {len(trend_hits)} 项；舆情正面 {pos_cnt} / 负面 {neg_cnt} 条"
                if cap_hit
                else "未返回融资、榜单或舆情记录"
            ),
            "boundary": "历史融资与榜单仅作背景；负面舆情单列核验、不予正向平滑",
        },
    ]

    active_domains = sum(1 for flag in (bid_hit, rec_hit, cloud_hit, cap_hit) if flag)
    if active_domains >= 3:
        res_level = f"多域共振（{active_domains}/4 信号域命中）"
    elif active_domains == 2:
        res_level = f"双域共振（{active_domains}/4 信号域命中）"
    elif active_domains == 1:
        res_level = "单域弱信号（1/4 信号域命中）"
    else:
        res_level = "暂无公开共振信号（0/4）"

    # 2. Active Buying Window Timeline (sorted desc by period)
    timeline: List[Dict[str, str]] = []
    for b in bidding_list[:8]:
        if not isinstance(b, Mapping):
            continue
        p = _date_prefix(b.get("publishTime") or b.get("pubTime") or b.get("publishDate"))
        title = _s(b.get("title") or b.get("projectName") or b.get("biddingTitle"))
        btype = _s(b.get("biddingType") or b.get("noticeType") or "标讯动态")
        if title != "-":
            timeline.append({"period": p or "日期未披露", "domain": "招投标", "event": f"[{btype}] {title[:70]}", "note": "需核实企业为采购方或中标方"})
    for f in fin_list[:5]:
        if not isinstance(f, Mapping):
            continue
        p = _date_prefix(f.get("financingTime"))
        timeline.append({
            "period": p or "日期未披露",
            "domain": "资本融资",
            "event": f"{_s(f.get('financingSeries'))} {_s(f.get('financingAmount'))}".strip(),
            "note": "历史融资事件，仅作资金背景参考",
        })
    for rk in rankings[:4]:
        if not isinstance(rk, Mapping):
            continue
        p = _date_prefix(rk.get("rankingListYear"))
        timeline.append({
            "period": p or "年份未披露",
            "domain": "权威榜单",
            "event": _s(rk.get("rankingListName")),
            "note": _s(rk.get("rankingListInstitution")),
        })
    for st in sent_trend[:4]:
        if not isinstance(st, Mapping):
            continue
        stats = st.get("stats") if isinstance(st.get("stats"), Mapping) else {}
        neg_m = _int(stats.get("negative")) or 0
        if neg_m > 0:
            timeline.append({
                "period": _s(st.get("month")),
                "domain": "负面舆情",
                "event": f"单月负面舆情 {neg_m} 条（正面 {_int(stats.get('positive')) or 0} 条）",
                "note": "须人工核验正文相关性",
            })
    timeline.sort(key=lambda x: x["period"], reverse=True)
    timeline = timeline[:12]

    # 3. Objective Sales-Entry Angle Mapping (never fabricate win probability)
    entry_angles: List[Dict[str, str]] = []
    if proc_products or proc_areas:
        top_p = "、".join(_s(x.get("subjectMatter") or x.get("name")) for x in proc_products[:3] if isinstance(x, Mapping)) or "公开采购品类"
        entry_angles.append({
            "angle": "采购侧历史品类对口切入",
            "trigger_basis": f"公开采购统计命中 {len(proc_products)} 类标的（如 {top_p}）",
            "suggested_action": "联系采购部或对应业务条线，核实年度续采、扩容或二期招标计划",
            "non_fabrication_guard": "严禁将历史统计直接等同于当前已获批预算或成单率",
        })
    elif win_subjects or bid_total > 0:
        entry_angles.append({
            "angle": "生态配套 / 联合投标切入（非买方采购）",
            "trigger_basis": f"仅见供应方中标/标讯记录（总量 {bid_total} 条），采购侧统计为空",
            "suggested_action": "评估作为其上游分包/软硬件配套商切入，切勿按直客采购需求误判",
            "non_fabrication_guard": "中标业绩不代表买方采购意向",
        })
    if rec_hit or trend_hits:
        entry_angles.append({
            "angle": "组织扩张与业务条线场景触达",
            "trigger_basis": f"经营趋势命中 {len(trend_hits)} 项，公开在招岗位 {cur_rec if cur_rec is not None else '-'} 个",
            "suggested_action": "围绕新增业务线/区域分支调研配套工具与交付痛点",
            "non_fabrication_guard": "扩张线索仅指明触达切入点，不推导具体采购规模",
        })
    if cloud_hit:
        entry_angles.append({
            "angle": "技术架构与数字基建交流切入",
            "trigger_basis": f"观测到有效域名 {domains if domains is not None else '-'} 个与云部署痕迹",
            "suggested_action": "面向 IT/信息部门沟通安全合规、稳定性或云成本优化场景",
            "non_fabrication_guard": "不据此推定存在云迁移立项或预算",
        })
    if neg_cnt > 0:
        entry_angles.append({
            "angle": "信用与负面舆情前置核验",
            "trigger_basis": f"舆情统计含负面 {neg_cnt} 条，且司法诉讼风险未在本 Skill 全面查询",
            "suggested_action": "在投入商务资源或账期授信前，先复核负面正文与风控尽调结果",
            "non_fabrication_guard": "负面信号不可被扩张信号抵消",
        })

    # 4. L4 Subsidiary probes (only attached when deep_probe_enabled)
    sub_probes = list((probe_result or {}).get("subsidiary_probes") or []) if deep_probe_enabled else []
    probe_errors = list((probe_result or {}).get("errors") or []) if deep_probe_enabled else []
    planned_hits = sum(int(x.get("planned_total") or 0) for x in sub_probes)
    if deep_probe_enabled and planned_hits > 0:
        entry_angles.insert(0, {
            "angle": "子公司拟建项目前置跟进（L4穿透）",
            "trigger_basis": f"L4 穿透 {len(sub_probes)} 家重点主体，检出 {planned_hits} 条拟建项目线索",
            "suggested_action": "核实拟建项目审批进度与集团/子公司招采决策分工，尽早建立技术对接",
            "non_fabrication_guard": "拟建项目不等同已发标，须人工确认立项状态与落地周期",
        })

    return {
        "dry_run": False,
        "deep_probe_enabled": bool(deep_probe_enabled),
        "summary_kpis": {
            "active_signal_domains": active_domains,
            "resonance_level": res_level,
            "timeline_events": len(timeline),
            "entry_angle_count": len(entry_angles),
            "probed_subsidiaries": len(sub_probes),
            "subsidiary_planned_hits": planned_hits,
        },
        "resonance_matrix": resonance_matrix,
        "buying_window_timeline": timeline,
        "entry_angles": entry_angles,
        "subsidiary_probes": sub_probes,
        "probe_errors": probe_errors,
        "methodology": "L3 基于清洗后多域原始记录构建 Trigger Event 共振矩阵、活跃时间线与客观切入映射（绝不捏造成交概率/预算）；L4 开启时穿透重点子公司标讯、拟建项目与高新资质。",
    }
