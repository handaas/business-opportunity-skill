#!/usr/bin/env python3
"""B2B Business-Opportunity Leads, Dual-Track Credit Guard & CRM Action Model for business-opportunity-skill."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any, Dict, List, Mapping


_PRIORITY_LABELS = {
    "P0": "优先跟进",
    "P0 优先攻坚": "优先跟进",
    "P1": "重点跟进",
    "P1 重点跟进": "重点跟进",
    "P2": "常规跟进或暂缓",
    "P2 暂缓/风控前置": "暂缓，先核查信用风险",
    "P2 常规培育": "常规跟进",
}


def priority_label(tier: Any) -> str:
    """Display a follow-up instruction while retaining the stored priority code."""
    text = str(tier or "")
    return _PRIORITY_LABELS.get(text, text)


def _s(v: Any, default: str = "-") -> str:
    if v in (None, "", [], {}):
        return default
    t = " ".join(str(v).split())
    return t or default


def _int(v: Any, default: int = 0) -> int:
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return default


def _parse_sentiment_str(text: Any) -> Dict[str, int]:
    out: Dict[str, int] = {}
    s = str(text or "")
    for label, key in (("正面", "正面"), ("中立", "中立"), ("负面", "负面(独立核验)")):
        m = re.search(rf"{label}\s*[:：]?\s*(\d[\d,]*)", s)
        if m:
            out[key] = _int(m.group(1))
    return out


def _demo_bizopp_model(enterprise: str) -> Dict[str, Any]:
    name = f"{enterprise or '示例企业股份有限公司'}【样例演练】"
    return {
        "is_demo_sample": True,
        "subject_name": enterprise or "示例企业股份有限公司",
        "banner_note": "【样例演练（非实采数据）】当前处于离线演练模式，示例分别列示采购需求、历史中标和信用风险记录。",
        "confirmed": False,
        "confirm_reason": "离线演练模式（主体尚未实采确认）",
        "verdict_level": "样例演练 · 不构成成交/预算判断",
        "verdict_recommendation": "接入实时数据源并确认采购主体后再建档跟进",
        "methodology_note": (
            "1) 明确区分「母体/子公司拟建项目 + 买方主动招标」与「供应方历史中标统计」，绝不将中标业绩视作买方需求；"
            "2) 招聘/上云/融资仅反映组织活跃度与切入方向，不推算实际采购预算或成单概率；"
            "3) 分别核查当前存续及近12个月风险和此前历史记录。"
        ),
        "profile_kv": {
            "企业名称": name, "注册资本": "1亿元人民币", "员工规模": "500-999人",
            "融资轮次": "3 轮（C轮）", "在招岗位": "38 岗（均薪 18,500 元/月）", "有效域名": "6 个",
            "信用双轨结论": "当前清洁 · 仅存历史记录（近12月无新增实质风险）",
        },
        "planned_leads": [
            {"项目名称": "【样例演练】智能制造ERP二期与产线MES升级项目", "主体": enterprise or "示例企业", "立项时间": "2026-09-10", "区域": "广东省深圳市", "性质": "母公司拟建项目"},
            {"项目名称": "【样例演练】智能装配车间二期自动化产线技改项目", "主体": "示例智能华东制造有限公司", "立项时间": "2026-08-12", "区域": "苏州市", "性质": "子公司拟建项目"},
        ],
        "procurement_leads": [
            {"品类/标的": "【样例演练】企业级CRM与客服系统采购招标公告", "频次/状态": "2026-08-22｜280万元", "区域": "广东省深圳市", "性质": "买方公开招标"},
            {"品类/标的": "【样例演练】研发测试自动化仪器采购中标公示", "频次/状态": "2026-04-15｜150万元", "区域": "江苏省苏州市", "性质": "买方公开招标"},
        ],
        "win_leads": [
            {"标的": "【样例演练】省级数字政务平台中标项目", "数量": "2026-07-02｜520万元", "性质": "供应方历史中标（非买方需求）"},
        ],
        "expansion_signals": [
            {"维度": "经营与融资", "事实": "已完成 3 轮融资，纳入权威榜单 2 项（样例）", "限制": "仅反映历史资本运作，不代表当前可执行预算"},
            {"维度": "人才扩张", "事实": "当前在招 38 岗，均薪 18,500 元/月，聚焦算法/工业软件（样例）", "限制": "公开招聘数不等同 IT/设备采购立项"},
            {"维度": "云资产触点", "事实": "有效域名 6 个，云服务器 100-500 台，云消费 500W-1000W（样例）", "限制": "仅反映线上触点，需核验实际 IT 架构选型"},
        ],
        "sentiment": {"正面": 18, "中立": 9, "负面(独立核验)": 1},
        "risk_guard": {
            "verdict": "当前清洁 · 仅存历史记录（近12月无新增实质风险，历史风险已过窗口或已移出）",
            "cutoff_date": "2025-12-09",
            "current_count": 0,
            "historical_count": 2,
            "current_summary": "当前存续及近12个月内未检出新增实质风险",
            "historical_summary": "12个月前历史裁判文书 3 份；历史已移出经营异常 1 条（仅作背景参考）",
        },
        "crm_actions": [
            {"id": "OPP-01", "priority": "P0", "track": "母公司拟建项目", "clue": "【样例演练】智能制造ERP二期与产线MES升级项目（2026-09-10）", "owner_action": "联系信息中心与工程负责人，前置介入技术规格书与方案评估", "stage": "待研判"},
            {"id": "OPP-02", "priority": "P0", "track": "买方招标采购跟进", "clue": "【样例演练】企业级CRM与客服系统采购招标公告（280万元）", "owner_action": "核实供应商入库标准、续期扩容窗口及招标主体归属", "stage": "待研判"},
            {"id": "OPP-03", "priority": "P1", "track": "子公司近期项目跟进", "clue": "示例智能华东制造有限公司：拟建 2 条 / 标讯 12 条（产线技改）", "owner_action": "对接子公司技改项目组并同步向集团采购中心报备", "stage": "待研判"},
            {"id": "OPP-04", "priority": "P1", "track": "招聘和云服务投入", "clue": "在招 38 岗（算法/工业软件）+ 云消费 500W-1000W", "owner_action": "面向研发与 IT 负责人验证协作工具与多云安全运维痛点", "stage": "待研判"},
            {"id": "OPP-05", "priority": "P1", "track": "信用风险复核", "clue": "当前存续/近12月风险 0 项（历史已结 2 项），负面舆情 1 条", "owner_action": "确认无失信限高红线，例行复核负面舆情后推进正式建档", "stage": "待研判"},
        ],
    }


def build_bizopp_model(payload: Mapping[str, Any], *, dry_run: bool = False) -> Dict[str, Any]:
    """Extract evidence-bound B2B opportunity clues, dual-track credit guard & populated CRM plays."""
    subj = payload.get("subject") or {}
    core = payload.get("core_analysis") or {}
    verdict = payload.get("verdict") or {}
    canon = _s(subj.get("enterprise") or subj.get("match_raw"), "目标企业")
    confirmed = bool(subj.get("resolved"))

    # Support BOTH current canonical core keys (enterprise/bidding/operation/...) and legacy bo_* keys
    base = dict(core.get("enterprise") or core.get("bo_base") or {})
    bidding = dict(core.get("bidding") or core.get("bo_bidding") or {})
    op = dict(core.get("operation") or core.get("bo_operation") or {})
    rec = dict(core.get("recruitment") or core.get("bo_recruitment") or {})
    cloud = dict(core.get("cloudmigration") or core.get("bo_cloud") or {})
    news = dict(core.get("news") or core.get("bo_news") or {})
    bf = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    risk_dual = (
        payload.get("risk_dual_track")
        if isinstance(payload.get("risk_dual_track"), Mapping) and payload.get("risk_dual_track")
        else (bf.get("risk_dual_track") if isinstance(bf.get("risk_dual_track"), Mapping) else {})
    )

    has_live_data = any(bool(x) for x in (base, bidding, op, rec, cloud, news)) or bool(bf and not bf.get("dry_run"))
    if dry_run and not confirmed and not has_live_data:
        return _demo_bizopp_model(canon)

    metrics = {str(m.get("label") or ""): _s(m.get("value")) for m in (payload.get("metrics") or []) if isinstance(m, Mapping)}

    # 1. Planned projects (parent + subsidiaries)
    planned_leads: List[Dict[str, str]] = []
    for p in (bf.get("planned_projects_top") or [])[:12]:
        if not isinstance(p, Mapping):
            continue
        planned_leads.append({
            "项目名称": _s(p.get("title")),
            "主体": canon,
            "立项时间": _s(p.get("date")),
            "区域": _s(p.get("region")),
            "性质": "母公司拟建项目（买方前置需求）",
        })
    for sp in (bf.get("subsidiary_probes") or []):
        if not isinstance(sp, Mapping):
            continue
        sub_name = _s(sp.get("name"))
        for ps in (sp.get("planned_samples") or [])[:3]:
            if isinstance(ps, Mapping) and ps.get("title"):
                planned_leads.append({
                    "项目名称": _s(ps.get("title")),
                    "主体": sub_name,
                    "立项时间": _s(ps.get("date")),
                    "区域": _s(ps.get("region")),
                    "性质": "控股子公司拟建项目（买方前置需求）",
                })

    # 2. Buyer-side procurement leads (strictly separated from supplier wins)
    procurement_leads: List[Dict[str, Any]] = []
    for bb in (bf.get("buyer_bids_top") or [])[:15]:
        if not isinstance(bb, Mapping):
            continue
        amt = _s(bb.get("amount"))
        dt_s = _s(bb.get("date"))
        status_txt = f"{dt_s}｜{amt}" if amt != "-" else dt_s
        procurement_leads.append({
            "品类/标的": _s(bb.get("title")),
            "频次/状态": status_txt,
            "区域": _s(bb.get("region")),
            "性质": f"买方公开招标（{_s(bb.get('subjects'), '采购标段')}）",
        })
    for k, v in bidding.items():
        if "采购" in str(k) and _s(v) != "-":
            procurement_leads.append({"品类/标的": str(k), "频次/状态": _s(v)[:100], "区域": "-", "性质": "买方采购侧统计"})
    for p in (core.get("bo_purchase") or []):
        if isinstance(p, Mapping):
            procurement_leads.append({
                "品类/标的": _s(p.get("purchaseTitle") or p.get("products") or p.get("title")),
                "频次/状态": _s(p.get("endDate") or p.get("publishDate")),
                "区域": _s(p.get("region")),
                "性质": "企业自主直采线索",
            })

    # 3. Supplier-side historical wins (strictly separated!)
    win_leads: List[Dict[str, Any]] = []
    for sb in (bf.get("supplier_bids_top") or [])[:12]:
        if not isinstance(sb, Mapping):
            continue
        amt = _s(sb.get("amount"))
        dt_s = _s(sb.get("date"))
        win_leads.append({
            "标的": _s(sb.get("title")),
            "数量": f"{dt_s}｜{amt}" if amt != "-" else dt_s,
            "性质": f"供应方历史中标/候选（采购方：{_s(sb.get('buyer'))}；非买方需求）",
        })
    for k, v in bidding.items():
        if ("中标" in str(k) or "招投标记录总量" in str(k)) and _s(v) != "-":
            win_leads.append({
                "标的": str(k),
                "数量": _s(v)[:140],
                "性质": "供应方历史中标/投标统计（不代表买方需求）",
            })

    # 4. Expansion signals (Operation/Financing/Rankings, Recruitment, Cloud)
    expansion_signals: List[Dict[str, str]] = []
    op_snap = bf.get("operation_snapshot") if isinstance(bf.get("operation_snapshot"), Mapping) else {}
    rec_snap = bf.get("recruitment_snapshot") if isinstance(bf.get("recruitment_snapshot"), Mapping) else {}
    cl_snap = bf.get("cloud_snapshot") if isinstance(bf.get("cloud_snapshot"), Mapping) else {}

    if op_snap or op:
        bits: List[str] = []
        if op_snap.get("staff") not in (None, "", "-"):
            bits.append(f"人员规模 {op_snap['staff']}")
        if op_snap.get("turnover") not in (None, "", "-"):
            bits.append(f"营业额口径 {op_snap['turnover']}")
        if op_snap.get("financing_count"):
            bits.append(f"历史融资 {op_snap['financing_count']} 轮")
        if op_snap.get("rankings_count"):
            bits.append(f"入选权威榜单 {op_snap['rankings_count']} 项")
        if op_snap.get("trend_hits"):
            bits.append(f"经营趋势命中：{'、'.join(op_snap['trend_hits'][:4])}")
        fact = "；".join(bits) if bits else "｜".join(f"{k}:{str(v)[:40]}" for k, v in list(op.items())[:4])
        expansion_signals.append({
            "维度": "经营规模、融资与榜单",
            "事实": fact,
            "限制": "反映企业历史体量与行业位势，不直接等同当前可执行预算",
        })

    if rec_snap.get("current") is not None or rec:
        r_bits: List[str] = []
        if rec_snap.get("current") is not None:
            r_bits.append(f"当前在招 {rec_snap['current']} 岗")
        if rec_snap.get("avg_salary") not in (None, "", "-"):
            r_bits.append(f"平均薪酬 {rec_snap['avg_salary']}")
        if rec_snap.get("cities_count"):
            r_bits.append(f"覆盖 {rec_snap['cities_count']} 城")
        if rec_snap.get("business_keywords"):
            r_bits.append(f"重点业务方向：{'/'.join(rec_snap['business_keywords'][:4])}")
        if rec_snap.get("position_keywords"):
            r_bits.append(f"高频岗位：{'/'.join(rec_snap['position_keywords'][:3])}")
        fact = "；".join(r_bits) if r_bits else "｜".join(f"{k}:{str(v)[:40]}" for k, v in list(rec.items())[:4])
        expansion_signals.append({
            "维度": "人才招聘与组织扩张",
            "事实": fact,
            "限制": "招聘活跃反映业务线扩张方向，不等同 IT/设备立项采购",
        })

    if cl_snap.get("effective_domains") is not None or cloud:
        c_bits: List[str] = []
        if cl_snap.get("effective_domains") is not None:
            c_bits.append(f"有效域名 {cl_snap['effective_domains']} 个（子域名 {cl_snap.get('sub_domains', '-')} 个）")
        if cl_snap.get("server_interval") not in (None, "", "-"):
            c_bits.append(f"云服务器 {cl_snap['server_interval']}")
        if cl_snap.get("spend_scale") not in (None, "", "-"):
            c_bits.append(f"云消费规模 {cl_snap['spend_scale']}")
        if cl_snap.get("vendors"):
            c_bits.append(f"云服务商：{'/'.join(cl_snap['vendors'][:5])}")
        fact = "；".join(c_bits) if c_bits else "｜".join(f"{k}:{str(v)[:40]}" for k, v in list(cloud.items())[:4])
        expansion_signals.append({
            "维度": "云资产与数字基建",
            "事实": fact,
            "限制": "反映线上基础设施体量与多云架构复杂度，具体选型需与 IT 部门确认",
        })

    # 5. News sentiment counts
    sentiment: Dict[str, int] = {}
    if isinstance(bf.get("sentiment_counts"), Mapping) and bf["sentiment_counts"]:
        sentiment = {str(k): _int(v) for k, v in bf["sentiment_counts"].items()}
    elif isinstance(news.get("情感分布"), str):
        sentiment = _parse_sentiment_str(news["情感分布"])
    else:
        for k in ("正面舆情", "中立舆情", "负面舆情", "正面", "中立", "负面", "positive", "neutral", "negative"):
            if news.get(k) not in (None, "", "-"):
                lbl = "负面(独立核验)" if k in ("负面", "负面舆情", "negative") else ("正面" if k in ("正面", "正面舆情", "positive") else "中立")
                sentiment[lbl] = _int(news[k])

    # 6. Dual-track Risk Credit Guard summary
    cur_items = list(risk_dual.get("current_items") or []) if isinstance(risk_dual, Mapping) else []
    hist_items = list(risk_dual.get("historical_items") or []) if isinstance(risk_dual, Mapping) else []
    risk_guard = {
        "verdict": _s(risk_dual.get("verdict") if isinstance(risk_dual, Mapping) else "", "公开信用维度未见显著异常"),
        "cutoff_date": _s(risk_dual.get("cutoff_date") if isinstance(risk_dual, Mapping) else "", "-"),
        "current_count": len(cur_items),
        "historical_count": len(hist_items),
        "current_summary": (
            "；".join(str(x.get("label") or "") for x in cur_items[:4])
            if cur_items
            else "当前存续及近12个月内未检出新增实质风险（无失信/限高/新增执行/经营异常）"
        ),
        "historical_summary": (
            "；".join(str(x.get("label") or "") for x in hist_items[:4])
            if hist_items
            else "未检出12个月前历史风险记录"
        ),
    }

    # 7. Deterministically derive rich, concrete, evidence-backed CRM Sales Follow-Up Plays
    crm_actions: List[Dict[str, str]] = []
    idx = 1
    if not confirmed:
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P0",
            "track": "主体身份确认",
            "clue": "工商名称与统一信用代码尚未同时确认",
            "owner_action": "先核验企业唯一法人全称及母子公司签署主体后再正式建档",
            "stage": "待研判",
        })
        idx += 1

    # 7a. Parent planned projects (highest-value early buying window, distinct titles)
    seen_plan_titles: set[str] = set()
    plan_added = 0
    for p in (bf.get("planned_projects_top") or []):
        if plan_added >= 3:
            break
        if not isinstance(p, Mapping) or _s(p.get("title")) == "-":
            continue
        pt = _s(p.get("title"))
        if pt in seen_plan_titles:
            continue
        seen_plan_titles.add(pt)
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P0",
            "track": "母公司拟建项目",
            "clue": f"「{pt[:48]}」（立项：{_s(p.get('date'))}，{_s(p.get('region'))}）",
            "owner_action": "优先对接项目备案责任部门（基建/研发工程/信息中心），在正式招标前切入技术规格书与方案交流",
            "stage": "待研判",
        })
        idx += 1
        plan_added += 1

    # 7b. Active subsidiary planned projects & high-frequency bidding subsidiaries (FIXED keys: bid_total & planned_total!)
    for sp in (bf.get("subsidiary_probes") or [])[:5]:
        if not isinstance(sp, Mapping):
            continue
        sub_name = _s(sp.get("name") or sp.get("enterprise"))
        bid_n = _int(sp.get("bid_total") or sp.get("bid_count") or sp.get("bidding_total"))
        prop_n = _int(sp.get("planned_total") or sp.get("proposed_count") or sp.get("proposed_projects"))
        latest_p = _s(sp.get("latest_planned_project"))
        if sub_name != "-" and prop_n > 0:
            crm_actions.append({
                "id": f"OPP-{idx:02d}",
                "priority": "P0",
                "track": "活跃子公司拟建切入",
                "clue": f"{sub_name}：拟建 {prop_n} 条 / 标讯 {bid_n} 条" + (f"（最新：{latest_p[:42]}）" if latest_p != "-" else ""),
                "owner_action": "围绕子公司技改/扩产拟建项目发起前置技术拜访，同步核实集团采购中心管理权限",
                "stage": "待研判",
            })
            idx += 1
        elif sub_name != "-" and bid_n >= 10:
            crm_actions.append({
                "id": f"OPP-{idx:02d}",
                "priority": "P1",
                "track": "招采活跃的子公司",
                "clue": f"{sub_name}：公开标讯 {bid_n} 条（{_s(sp.get('hitech_status'))}）",
                "owner_action": "核查该子公司作为独立采购/交付实体的年度框架招标周期与供应商入库门槛",
                "stage": "待研判",
            })
            idx += 1

    # 7c. Buyer-side tender records (distinct titles)
    seen_bid_titles: set[str] = set()
    bid_added = 0
    for bb in (bf.get("buyer_bids_top") or []):
        if bid_added >= 3:
            break
        if not isinstance(bb, Mapping) or _s(bb.get("title")) == "-":
            continue
        bt = _s(bb.get("title"))
        if bt in seen_bid_titles:
            continue
        seen_bid_titles.add(bt)
        amt = _s(bb.get("amount"))
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P0",
            "track": "买方公开招标跟进",
            "clue": f"「{bt[:46]}」（{_s(bb.get('date'))}" + (f"，{amt}" if amt != "-" else "") + "）",
            "owner_action": "对接招标/采购部门复盘同类标段中标规格与续采周期，争取进入下一轮邀标短名单",
            "stage": "待研判",
        })
        idx += 1
        bid_added += 1

    # 7d. Hiring expansion play
    if rec_snap.get("current"):
        kws = "/".join(rec_snap.get("business_keywords") or rec_snap.get("position_keywords") or [])
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P1",
            "track": "扩招业务线精准触达",
            "clue": f"当前在招 {rec_snap['current']} 岗（均薪 {rec_snap.get('avg_salary', '-')}" + (f"，核心方向：{kws}" if kws else "") + "）",
            "owner_action": "针对扩招密集的研发/业务部门调研配套软件工具、测试设备或外包交付缺口",
            "stage": "待研判",
        })
        idx += 1

    # 7e. Cloud & digital infrastructure play
    if cl_snap.get("effective_domains"):
        vendors_s = "/".join((cl_snap.get("vendors") or [])[:4])
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P1",
            "track": "云与数字基建切入",
            "clue": f"有效域名 {cl_snap['effective_domains']} 个、服务器 {cl_snap.get('server_interval', '-')}、云消费 {cl_snap.get('spend_scale', '-')}" + (f"（{vendors_s}）" if vendors_s else ""),
            "owner_action": "面向 CIO/信息安全与基础架构团队切入多云治理、安全合规、可观测性或算力成本优化议题",
            "stage": "待研判",
        })
        idx += 1

    # 7f. Supplier win ecosystem / partner play (if strong supplier bid footprint)
    if len(bf.get("supplier_bids_top") or []) >= 3:
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P1",
            "track": "生态配套/联合投标",
            "clue": f"供方中标/候选活跃（采回 {len(bf.get('supplier_bids_top') or [])} 条代表性中标记录，非直客买方需求）",
            "owner_action": "评估作为其行业大项目上游核心零部件/软件子系统配套商或生态联合投标伙伴的合作空间",
            "stage": "待研判",
        })
        idx += 1

    # 7g. Anti-fake-opportunity Dual-Track Credit Gate play
    cur_high = [x for x in cur_items if isinstance(x, Mapping) and x.get("severity") == "high"]
    neg_v = next((v for k, v in sentiment.items() if "负" in k), 0)
    if cur_high:
        h_lbl = "；".join(str(x.get("label") or "") for x in cur_high[:2])
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P0",
            "track": "信用风险核验",
            "clue": f"近12月高关注项：{h_lbl}（另有 {len(hist_items)} 项历史记录仅作背景）",
            "owner_action": "正式报价与账期授信前须核验近期执行案件标的金额及履约结案进展，防范回款风险",
            "stage": "待研判",
        })
        idx += 1
    elif cur_items or neg_v > 0:
        crm_actions.append({
            "id": f"OPP-{idx:02d}",
            "priority": "P1",
            "track": "信用风险复核",
            "clue": f"无当前失信/限高红线（近12月一般涉诉公告 {len(cur_items)} 项，历史 {len(hist_items)} 项；负面舆情 {neg_v} 条）",
            "owner_action": "可按常规流程联系客户，签约前核实近期开庭的案由及相关负面报道原文",
            "stage": "待研判",
        })
        idx += 1

    # Assemble enriched profile_kv
    profile_kv: Dict[str, Any] = {}
    for k in ("企业名称", "统一社会信用代码", "法定代表人", "行业", "注册资本", "成立日期", "经营状态"):
        if base.get(k) not in (None, "", "-"):
            profile_kv[k] = base[k]
    if op_snap.get("staff") not in (None, "", "-"):
        profile_kv["人员规模"] = op_snap["staff"]
    if op_snap.get("rankings_count"):
        profile_kv["权威榜单"] = f"{op_snap['rankings_count']} 项"
    if rec_snap.get("current") is not None:
        profile_kv["当前在招岗位"] = f"{rec_snap['current']} 岗（均薪 {rec_snap.get('avg_salary', '-')}）"
    if cl_snap.get("effective_domains") is not None:
        profile_kv["云与域名触点"] = f"有效域名 {cl_snap['effective_domains']} 个｜云消费 {cl_snap.get('spend_scale', '-')}"
    profile_kv["信用双轨结论"] = risk_guard["verdict"]
    if not profile_kv:
        profile_kv = metrics or {"企业名称": canon}

    return {
        "is_demo_sample": False,
        "subject_name": canon,
        "banner_note": f"商机研判台账生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M')}；基于公开多域线索与当前/历史风险双轨核查整理，不虚构成单概率或未披露预算。",
        "confirmed": confirmed,
        "confirm_reason": _s(subj.get("resolve_reason")),
        "verdict_level": _s(verdict.get("level"), "线索观察"),
        "verdict_recommendation": _s(verdict.get("recommendation"), "进入人工核验"),
        "methodology_note": (
            "1) 母体/子公司拟建项目与买方公开招标严格独立于供应方历史中标统计，绝不将中标业绩误作买方采购需求；"
            "2) 招聘、云资产、融资与榜单用于交叉识别业务活跃窗口与切入点，不凭空推算采购预算或赢单率；"
            "3) 分别列示当前存续及近12个月新增的风险和此前历史记录，供签约前核查。"
        ),
        "profile_kv": profile_kv,
        "planned_leads": planned_leads,
        "procurement_leads": procurement_leads,
        "win_leads": win_leads,
        "expansion_signals": expansion_signals,
        "sentiment": sentiment,
        "risk_guard": risk_guard,
        "crm_actions": crm_actions,
    }
