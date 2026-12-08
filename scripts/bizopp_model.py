#!/usr/bin/env python3
"""B2B Business-Opportunity Leads & Expansion Signals model for business-opportunity-skill."""
from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Mapping


def _s(v: Any, default: str = "-") -> str:
    if v in (None, "", [], {}):
        return default
    t = " ".join(str(v).split())
    return t or default


def _demo_bizopp_model(enterprise: str) -> Dict[str, Any]:
    name = f"{enterprise or '示例企业股份有限公司'}【样例演练】"
    return {
        "is_demo_sample": True,
        "subject_name": enterprise or "示例企业股份有限公司",
        "banner_note": "【样例演练（非实采数据）】当前处于离线 --dry-run 且无缓存报告，演示 B2B 商机研判台账结构；禁止混淆采购需求与历史中标。",
        "confirmed": False,
        "confirm_reason": "离线 --dry-run 演练模式（主体尚未实采确认）",
        "verdict_level": "样例演练 · 不构成成交/预算判断",
        "verdict_recommendation": "接入实时数据源并确认采购主体后再建档跟进",
        "methodology_note": (
            "1) 明确区分“采购方主动采购线索（procurement/purchase）”与“供应方历史中标统计（bid_win）”，绝不将中标业绩视作买方需求；"
            "2) 招聘/上云/融资仅反映组织活动信号，不推算实际采购预算或成单概率；"
            "3) 负面舆情独立呈现，不予平滑或掩盖。"
        ),
        "profile_kv": {
            "企业名称": name, "注册资本": "1亿元人民币", "员工规模": "500-999人",
            "融资轮次": "C轮", "在招岗位": "38 个", "有效域名": "6 个",
        },
        "procurement_leads": [
            {"品类/标的": "企业级CRM与客服系统采购（样例）", "频次/状态": "3 次", "区域": "广东省", "性质": "买方采购侧线索"},
            {"品类/标的": "智能制造ERP二期招标（样例）", "频次/状态": "1 次", "区域": "江苏省", "性质": "买方采购侧线索"},
        ],
        "win_leads": [
            {"标的": "省级数字政务平台中标项目（样例）", "数量": 4, "性质": "供应方历史中标（非买方需求）"},
        ],
        "expansion_signals": [
            {"维度": "经营与融资", "事实": "已完成多轮融资，纳入专精特新/榜单线索（样例）", "限制": "仅反映历史资本运作，不代表当前可执行预算"},
            {"维度": "人才扩张", "事实": "当前在招 38 岗（样例）", "限制": "公开招聘数不等同 IT/设备采购立项"},
            {"维度": "云资产触点", "事实": "有效域名 6 个，云服务器区间披露（样例）", "限制": "仅反映线上触点，需核验实际 IT 架构选型"},
        ],
        "sentiment": {"正面": 18, "中立": 9, "负面(独立核验)": 1},
        "crm_actions": [
            {"id": "OPP-01", "track": "采购需求核实", "clue": "历史ERP/CRM采购线索（样例）", "owner_action": "核实近一年招标主体是否为本法人或子公司", "stage": "待研判"},
            {"id": "OPP-02", "track": "扩张触点切入", "clue": "研发/数字岗位招聘与多域名部署（样例）", "owner_action": "定位 CIO/采购负责人，验证真实痛点而非假设预算", "stage": "待研判"},
            {"id": "OPP-03", "track": "信用前置避坑", "clue": "负面舆情 1 条（样例）", "owner_action": "先行检索涉诉与负面正文再决定商务授信条款", "stage": "待研判"},
        ],
    }


def build_bizopp_model(payload: Mapping[str, Any], *, dry_run: bool = False) -> Dict[str, Any]:
    """Extract evidence-bound B2B opportunity clues while separating buyer procurement from supplier wins."""
    subj = payload.get("subject") or {}
    core = payload.get("core_analysis") or {}
    verdict = payload.get("verdict") or {}
    canon = _s(subj.get("enterprise") or subj.get("match_raw"), "目标企业")
    confirmed = bool(subj.get("resolved"))
    has_live_data = any(bool(core.get(k)) for k in ("bo_base", "bo_bidding", "bo_operation", "bo_recruitment", "bo_cloud", "bo_news", "bo_potential", "bo_purchase"))
    if dry_run and not confirmed and not has_live_data:
        return _demo_bizopp_model(canon)

    metrics = {str(m.get("label") or ""): _s(m.get("value")) for m in (payload.get("metrics") or []) if isinstance(m, Mapping)}
    base = dict(core.get("bo_base") or {})
    bidding = dict(core.get("bo_bidding") or {})
    op = dict(core.get("bo_operation") or {})
    rec = dict(core.get("bo_recruitment") or {})
    cloud = dict(core.get("bo_cloud") or {})
    news = dict(core.get("bo_news") or {})

    procurement_leads: List[Dict[str, Any]] = []
    for k, v in bidding.items():
        if "采购" in str(k):
            procurement_leads.append({"品类/标的": str(k), "频次/状态": _s(v), "区域": "-", "性质": "买方采购侧线索"})
    for p in (core.get("bo_purchase") or []):
        if isinstance(p, Mapping):
            procurement_leads.append({
                "品类/标的": _s(p.get("purchaseTitle") or p.get("products") or p.get("title")),
                "频次/状态": _s(p.get("endDate") or p.get("publishDate")),
                "区域": _s(p.get("region")),
                "性质": "企业自主直采线索",
            })

    win_leads: List[Dict[str, Any]] = []
    for k, v in bidding.items():
        if "中标" in str(k) or "标讯" in str(k):
            win_leads.append({"标的": str(k), "数量": _s(v), "性质": "供应方历史中标/投标统计（不代表买方需求）"})

    expansion_signals: List[Dict[str, str]] = []
    if op:
        expansion_signals.append({"维度": "经营与融资", "事实": "｜".join(f"{k}:{v}" for k, v in list(op.items())[:4]), "限制": "仅历史经营/融资事实，不代表采购预算"})
    if rec:
        expansion_signals.append({"维度": "招聘公开动态", "事实": "｜".join(f"{k}:{v}" for k, v in list(rec.items())[:4]), "限制": "招聘窗口不等于实际立项需求"})
    if cloud:
        expansion_signals.append({"维度": "云与域名资产", "事实": "｜".join(f"{k}:{v}" for k, v in list(cloud.items())[:4]), "限制": "仅技术触点，不证明数字化采购意向"})

    sentiment: Dict[str, int] = {}
    for k in ("正面舆情", "中立舆情", "负面舆情", "正面", "中立", "负面"):
        if news.get(k) not in (None, "", "-"):
            try:
                sentiment[f"{k}(独立核验)" if "负" in k else k] = int(str(news[k]).replace(",", ""))
            except (TypeError, ValueError):
                pass

    crm_actions: List[Dict[str, str]] = []
    idx = 1
    if not confirmed:
        crm_actions.append({"id": f"OPP-{idx:02d}", "track": "主体身份确认", "clue": "工商名称与统一信用代码尚未同时确认", "owner_action": "先核验企业唯一法人全称及母子公司关系", "stage": "待研判"})
        idx += 1
    for pl in procurement_leads[:8]:
        title_p = _s(pl.get("品类/标的"))
        stat_p = _s(pl.get("频次/状态"))
        reg_p = _s(pl.get("区域"))
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "track": "买方采购/拟建跟进",
            "clue": f"{title_p}（{stat_p}" + (f"，{reg_p}" if reg_p != "-" else "") + "）",
            "owner_action": "对接招标/基建/设备采购部门，核实标段规格书与供应商入库门槛",
            "stage": "待研判",
        })
        idx += 1
    if not procurement_leads:
        for wl in win_leads[:3]:
            crm_actions.append({
                "id": f"OPP-{idx:02d}",
                "track": "生态配套/分包协作",
                "clue": f"{_s(wl.get('标的'))}：{_s(wl.get('数量'))}（供应方历史中标统计，非直接买方需求）",
                "owner_action": "评估作为其上游配套分包商或联合投标伙伴的切入可能",
                "stage": "待研判",
            })
            idx += 1
    # Expand active subsidiary procurement / proposed project leads from forensics if available
    bf = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    for sp in (bf.get("subsidiary_probes") or [])[:8]:
        if not isinstance(sp, Mapping):
            continue
        sub_name = _s(sp.get("name") or sp.get("enterprise"))
        bid_n = int(sp.get("bid_count") or sp.get("bidding_total") or 0)
        prop_n = int(sp.get("proposed_count") or sp.get("proposed_projects") or 0)
        if sub_name != "-" and (bid_n > 0 or prop_n > 0):
            crm_actions.append({
                "id": f"OPP-{idx:02d}",
                "track": "活跃子公司前置切入",
                "clue": f"{sub_name}：公开标讯 {bid_n} 条 / 拟建项目 {prop_n} 条",
                "owner_action": "优先围绕拟建项目与高频招采子公司开展前置技术交流，同步报备集团采购中心",
                "stage": "待研判",
            })
            idx += 1
    for es in expansion_signals:
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "track": f"扩张信号核查·{es.get('维度', '-')}",
            "clue": str(es.get("事实") or "-")[:90],
            "owner_action": "结合对应业务线动态核实近期预算与采购立项节奏",
            "stage": "待研判",
        })
        idx += 1
    if any("负" in k and v > 0 for k, v in sentiment.items()):
        crm_actions.append({"id": f"OPP-{idx:02d}", "track": "舆情与信用复核", "clue": "存在非零负面舆情计数", "owner_action": "调取负面舆情原文及司法风险后评估合作与账期边界", "stage": "待研判"})

    return {
        "is_demo_sample": False,
        "subject_name": canon,
        "banner_note": f"商机研判台账生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}；仅基于公开线索梳理，绝不生成未证实成单概率或预算。",
        "confirmed": confirmed,
        "confirm_reason": _s(subj.get("resolve_reason")),
        "verdict_level": _s(verdict.get("level"), "线索观察"),
        "verdict_recommendation": _s(verdict.get("recommendation"), "进入人工核验"),
        "methodology_note": (
            "1) 采购需求线索与供应方中标统计严格分列，中标不等于买方采购；"
            "2) 绝不凭招聘、域名、融资推算采购预算或赢单率；"
            "3) 本次商机扫描未纳入司法与合规专项尽调，商机建档前请协同风控排查。"
        ),
        "profile_kv": base or metrics or {"企业名称": canon},
        "procurement_leads": procurement_leads,
        "win_leads": win_leads,
        "expansion_signals": expansion_signals,
        "sentiment": sentiment,
        "crm_actions": crm_actions,
    }
