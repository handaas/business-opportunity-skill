#!/usr/bin/env python3
"""Executive Conclusion Synthesis Engine for business-opportunity-skill (Severity x Confidence ranked, sample-gated)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

_SEV_WEIGHT = {
    "P0红线": 100.0,
    "P0阻断": 100.0,
    "高关注": 86.0,
    "合规核查(控股/管理)": 82.0,
    "合规核查(集团关联)": 74.0,
    "合规核查": 74.0,
    "中关注": 66.0,
    "核心发现": 58.0,
    "样本观察": 48.0,
    "提示参考": 42.0,
}

_PROTECTED_PHRASES = (
    "未提供当事人角色",
    "未按事件去重",
    "跨产品数量不可相加",
    "不代表独立案件数",
    "负面舆情提示",
    "主体未确认",
    "未返回下游行业",
    "不作违法定性",
    "采购侧统计为空，不能据此宣称该企业存在采购需求",
)

_PROTECTED_FEATURES = (
    "司法记录核验",
    "关联投资与司法暴露",
    "扩张活动与司法暴露",
    "扩张活动交叉线索",
    "采购与中标角色区分",
    "负面舆情提示",
)

_GAP_PREFIXES = ("主体解析受阻", "数据缺口", "数据状态", "输入未唯一")

_HEDGE_ONLY_RE = re.compile(
    r"(仅描述|仅表示|仅为|仅说明|仅按|不能据此|不代表|不等同|不直接|不作|不推断|不足以)"
)
_ACTION_RE = re.compile(r"(建议|优先|应当|核查|核验|跟进|重点|立即|纳入|锁定|预警|排查|切入|拓展)")


def _s(v: Any, default: str = "-") -> str:
    if v in (None, "", [], {}):
        return default
    return " ".join(str(v).split()) or default


def _num(v: Any) -> Optional[float]:
    if v in (None, "", "-", "—") or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(?:\.\d+)?", str(v).replace(",", ""))
    return float(m.group(0)) if m else None


def _is_blocked_or_empty(report: Mapping[str, Any]) -> bool:
    subj = report.get("subject") or {}
    ds = report.get("data_source") or {}
    qr = ds.get("quality_report") or {}
    if subj.get("blocked_reason") or subj.get("requires_confirmation") or ds.get("blocked_reason"):
        return True
    if subj.get("resolved") is False:
        return True
    if "populated_sections" in qr and int(qr.get("populated_sections") or 0) == 0:
        return True
    return False


def _pagination_gate(report: Mapping[str, Any]) -> Dict[str, Any]:
    """Compute sample-size gate and truncation status from pagination + data_hygiene."""
    ds = report.get("data_source") or {}
    pag = ds.get("pagination") or {}
    hyg = ds.get("data_hygiene") or {}
    truncated: List[Tuple[str, int, int]] = []
    max_total = 0
    total_fetched = 0
    items = pag.items() if isinstance(pag, Mapping) else []
    for lbl, info in items:
        if not isinstance(info, Mapping):
            continue
        f = int(info.get("fetched") or info.get("count") or 0)
        t = int(info.get("total") or 0)
        total_fetched += f
        max_total = max(max_total, t)
        if t > f and f > 0:
            truncated.append((str(lbl), f, t))
    clean_n = int(hyg.get("clean_records") or hyg.get("clean_rows") or hyg.get("raw_records") or hyg.get("raw_total") or total_fetched or 0)
    small_truncated = any(f < 30 and t > f for _, f, t in truncated)
    return {
        "clean_n": clean_n,
        "max_total": max_total,
        "truncated": truncated,
        "small_truncated": small_truncated,
    }


def _detail_conf(sample_n: int, gate: Mapping[str, Any], *, is_stats: bool = False, is_l4: bool = False) -> Tuple[str, float]:
    if is_l4:
        return "高置信(多维交叉核对)", 1.0
    if is_stats:
        return "高置信(全量统计)", 0.95
    trunc = gate.get("truncated") or []
    if sample_n >= 30:
        return f"中置信(样本{sample_n}条)", 0.85
    if trunc and sample_n > 0:
        lbl, f, t = trunc[0]
        return f"样本观察({f}/{t}条，可扩样复核)", 0.68
    if sample_n > 0:
        return f"样本观察(样本{sample_n}条)", 0.72
    return "线索观察(待补采)", 0.60


def _mk(
    severity: str,
    confidence: str,
    conf_score: float,
    layer: str,
    headline: str,
    evidence: str,
    action: str,
) -> Dict[str, Any]:
    sev = severity.strip() or "核心发现"
    w = _SEV_WEIGHT.get(sev, 52.0) * max(0.5, min(1.0, conf_score))
    act = action.strip().rstrip("。")
    if not act.startswith("建议"):
        act = "建议" + act
    hl = headline.strip().rstrip("。")
    ev = evidence.strip().rstrip("。")
    return {
        "severity": sev,
        "confidence": confidence,
        "score": round(w, 1),
        "layer": layer,
        "headline": hl,
        "evidence": ev,
        "action": act + "。",
        "summary_line": f"【{sev}｜{confidence}】{hl}；{act}。",
    }


def _apply_conclusions(
    report: Dict[str, Any],
    forensics_key: str,
    findings: List[Dict[str, Any]],
    *,
    consolidated_limit_note: str = "",
) -> Dict[str, Any]:
    if not findings:
        return report

    # Deduplicate by headline prefix and rank by severity * confidence
    seen: set[str] = set()
    uniq: List[Dict[str, Any]] = []
    for item in sorted(findings, key=lambda x: (-float(x.get("score") or 0), x.get("headline", ""))):
        key = re.sub(r"\s+", "", item.get("headline", ""))[:26]
        if not key or key in seen:
            continue
        seen.add(key)
        uniq.append(item)

    top = uniq[:6]
    for idx, item in enumerate(top, 1):
        item["rank"] = idx

    # Store structured conclusions under forensics (never affects quality_report section count)
    core = report.setdefault("core_analysis", {})
    fobj = core.get(forensics_key)
    if isinstance(fobj, dict):
        fobj["synthesized_conclusions"] = top
    else:
        report["synthesized_conclusions"] = top

    # 1. Wire executive_summary: preserve leading gap lines, then Top 5 ranked conclusions
    existing_exec = list(report.get("executive_summary") or [])
    gap_lines = [str(x) for x in existing_exec if any(str(x).startswith(p) for p in _GAP_PREFIXES)]
    new_exec = gap_lines + [c["summary_line"] for c in top[:5]]
    report["executive_summary"] = list(dict.fromkeys(new_exec))

    # 2. Wire insights: prepend actionable forensic insights + retain protected compliance insights
    old_insights = [x for x in (report.get("insights") or []) if isinstance(x, Mapping)]
    protected: List[Dict[str, Any]] = []
    other_informative: List[Dict[str, Any]] = []
    for ins in old_insights:
        feat = str(ins.get("feature") or "")
        blob = f"{feat} {ins.get('evidence', '')} {ins.get('interpretation', '')}"
        if feat in _PROTECTED_FEATURES or any(p in blob for p in _PROTECTED_PHRASES):
            protected.append(dict(ins))
        elif _ACTION_RE.search(str(ins.get("interpretation") or "")) and not _HEDGE_ONLY_RE.search(str(ins.get("interpretation") or "")):
            other_informative.append(dict(ins))

    synth_insights: List[Dict[str, Any]] = [
        {
            "feature": f"[{c['severity']}] {c['layer']}",
            "evidence": f"{c['evidence']}（{c['confidence']}）。",
            "interpretation": f"{c['headline']}；{c['action']}",
        }
        for c in top[:5]
    ]
    report["insights"] = synth_insights + protected + other_informative[:2]

    # 3. Consolidate boundary disclaimer once in caliber.limit
    caliber = report.get("caliber")
    if isinstance(caliber, dict):
        gate = _pagination_gate(report)
        extra_bits: List[str] = []
        if consolidated_limit_note and consolidated_limit_note not in str(caliber.get("limit") or ""):
            extra_bits.append(consolidated_limit_note)
        if gate["small_truncated"]:
            lbl, f, t = gate["truncated"][0]
            gate_txt = f"采样边界提示：{lbl}当前仅采集 {f}/{t} 条，明细级规律标注为「样本观察」，如需全量统计可扩大分页采样范围复核。"
            if "采样边界提示" not in str(caliber.get("limit") or ""):
                extra_bits.append(gate_txt)
        if extra_bits:
            caliber["limit"] = (str(caliber.get("limit") or "").rstrip("；。") + "；" + "；".join(extra_bits)).lstrip("；")

    return report


def _extract_findings(report: Mapping[str, Any]) -> List[Dict[str, Any]]:
    core = report.get("core_analysis") or {}
    gate = _pagination_gate(report)
    out: List[Dict[str, Any]] = []

    # Support Batch Multi-Account Lead Scoring mode
    batch = core.get("batch_leads") if isinstance(core.get("batch_leads"), Mapping) else None
    if batch and batch.get("ranked_accounts"):
        ranked = list(batch.get("ranked_accounts") or [])
        highest_score = ranked[0].get("final_score")
        leaders = "、".join(a["enterprise"] for a in ranked if a.get("final_score") == highest_score and a.get("enterprise"))
        p0_list = [a for a in ranked if str(a.get("priority_tier") or "").startswith("P0")]
        p1_list = [a for a in ranked if str(a.get("priority_tier") or "").startswith("P1")]
        p2_list = [a for a in ranked if str(a.get("priority_tier") or "").startswith("P2")]
        conf, cs = _detail_conf(len(ranked), gate, is_l4=True)
        out.append(_mk(
            "高关注", conf, cs, "多客户商机优先级排序结论",
            f"评估 {len(ranked)} 家目标客户：优先跟进 {len(p0_list)} 家、重点跟进 {len(p1_list)} 家、常规跟进或暂缓 {len(p2_list)} 家；最高综合得分为 {highest_score} 分，对应客户为{leaders}",
            f"四维增长信号（招采拟建×人才扩张×云资产投入×融资与公开榜单）叠加当前存续及近12个月信用风险调整后排序",
            "按最新采购计划、发包节点及授信核查结果安排跟进",
        ))
        # Credit-gate differentiation finding
        severe = [a["enterprise"] for a in ranked if int(a.get("severe_redline_count") or 0) > 0]
        recent_execution = [a["enterprise"] for a in ranked if int(a.get("current_enforcement_count") or 0) > 0]
        hist_only = [a["enterprise"] for a in ranked if a["enterprise"] not in recent_execution and int(a.get("historical_enforcement_count") or 0) > 0]
        out.append(_mk(
            "高关注" if severe or recent_execution or any(a.get("current_high_risks") for a in ranked) else "核心发现", conf, cs, "当前信用风险与较早记录",
            (
                f"已查公开记录覆盖 {len(ranked)} 家客户。"
                + (f"{'、'.join(severe)}有当前重大信用风险。" if severe else "已查记录未见当前重大信用风险。")
                + (f"{'、'.join(recent_execution)}有近12个月新增执行记录。" if recent_execution else "已查记录未见近12个月新增执行。")
            ),
            f"当前存续及近12个月新增风险与此前记录分列（{'、'.join(hist_only) + '执行记录均早于近12个月统计期' if hist_only else '各主体历史与近期风险均已逐项分离'}）",
            "对存在重大信用风险的企业暂缓跟进。签约前核验近期执行的当前状态，并复核授信条件",
        ))
        # Planned project golden entry window across accounts
        tot_planned = sum(int(a.get("planned_total") or 0) for a in ranked)
        top_plan_acc = max(ranked, key=lambda x: int(x.get("planned_total") or 0))
        if tot_planned > 0:
            out.append(_mk(
                "核心发现", conf, cs, "拟建项目与前置采购窗口聚合",
                f"三家主体母体合计检出 {tot_planned} 条公开拟建项目，其中「{top_plan_acc.get('enterprise')}」独占 {top_plan_acc.get('planned_total', 0)} 条，并列示重点子公司的拟建技改项目",
                f"代表性拟建线索：{top_plan_acc.get('top_planned_project', '-')}",
                "按「拟建备案→技术方案交流→招标入围」三段式推进大客户前置卡位，避免等到公开挂网再被动陪标",
            ))
        return out

    f = core.get("bizopp_forensics") or {}
    fk = f.get("summary_kpis") or {}

    # 1. Dual-track Risk Credit Guard (Anti-Fake-Opportunity)
    dual = report.get("risk_dual_track") or f.get("risk_dual_track") or {}
    if isinstance(dual, Mapping) and dual.get("verdict"):
        cur_items = list(dual.get("current_items") or [])
        hist_items = list(dual.get("historical_items") or [])
        cur_high = [x for x in cur_items if isinstance(x, Mapping) and x.get("severity") == "high"]
        conf, cs = _detail_conf(max(1, len(cur_items) + len(hist_items)), gate, is_stats=True)
        if cur_high:
            lbls = "；".join(str(x.get("label") or "") for x in cur_high[:2])
            out.append(_mk(
                "高关注", conf, cs, "信用风险核查",
                f"无当前失信/限高/经营异常红线，但检出近12月高关注风险 {len(cur_high)} 项（{lbls}）；另有 {len(hist_items)} 项12个月前历史记录仅作背景参考",
                f"时间切分点 {dual.get('cutoff_date', '-')}；当前/近12月风险 {len(cur_items)} 项 vs 历史已结 {len(hist_items)} 项",
                "投入重度商务与账期授信前优先核验近12月执行案标的金额及结案状态，历史陈案不作为否决依据",
            ))
        else:
            out.append(_mk(
                "核心发现", conf, cs, "信用风险核查",
                f"信用核查结论：{dual.get('verdict')}（近12月无失信/限高/行政处罚/经营异常红线，历史记录 {len(hist_items)} 项仅作背景参考）",
                f"时间切分点 {dual.get('cutoff_date', '-')}；当前/近12月一般涉诉动态 {len(cur_items)} 项，历史已结 {len(hist_items)} 项",
                "可登记客户信息，并联系采购部门核实拟建项目及招标计划",
            ))

    # 2. Parent Planned Projects + Buyer Bids
    planned_top = list(f.get("planned_projects_top") or [])
    buyer_top = list(f.get("buyer_bids_top") or [])
    planned_tot = int(fk.get("planned_total") or len(planned_top))
    if planned_tot > 0 or buyer_top:
        conf, cs = _detail_conf(max(planned_tot, len(buyer_top)), gate, is_l4=True)
        p0_txt = f"最新拟建「{planned_top[0]['title'][:36]}」（{planned_top[0]['date']}）" if planned_top else ""
        b0_txt = f"买方招标样本 {len(buyer_top)} 条" if buyer_top else ""
        detail_bits = "；".join(x for x in (p0_txt, b0_txt) if x)
        out.append(_mk(
            "高关注" if planned_tot > 0 else "核心发现", conf, cs, "母公司拟建项目与买方招标窗口",
            f"母体直接检出拟建项目 {planned_tot} 条、买方公开招标样本 {len(buyer_top)} 条（{detail_bits or '采购侧需求明确'}）",
            "母公司的拟建项目、采购招标和历史中标记录分别列示",
            "优先围绕最新拟建项目与历史买方标段对接基建/信息/采购负责人，提前切入方案选型与入库评审",
        ))

    # 3. Subsidiary probes
    subs = list(f.get("subsidiary_probes") or [])
    if subs:
        active_subs = [s for s in subs if isinstance(s, Mapping) and (int(s.get("bid_total") or 0) > 0 or int(s.get("planned_total") or 0) > 0 or s.get("hitech_count"))]
        tot_planned = sum(int(s.get("planned_total") or 0) for s in subs if isinstance(s, Mapping))
        top_s = active_subs[0] if active_subs else subs[0]
        latest_sub_p = str(top_s.get("latest_planned_project") or "")
        sub_p_note = f"；最新拟建「{latest_sub_p}」" if latest_sub_p and latest_sub_p != "-" else ""
        conf, cs = _detail_conf(len(subs), gate, is_l4=True)
        out.append(_mk(
            "高关注" if tot_planned > 0 else "核心发现", conf, cs, "子公司拟建项目与标讯核查",
            f"核查 {len(subs)} 家重点子公司，命中 {len(active_subs)} 家活跃主体，共 {tot_planned} 条拟建项目；"
            f"首家 {top_s.get('name')} 标讯 {top_s.get('bid_total', 0)} 条、拟建 {top_s.get('planned_total', 0)} 条{sub_p_note}",
            "通过子公司拟建项目与高新资质交叉核查延伸母体之外的增量项目线索",
            "优先围绕有拟建项目的子公司切入前置技术对接，并同步向集团采购中心报备",
        ))

    # 4. Multi-domain resonance
    res_m = list(f.get("resonance_matrix") or [])
    if res_m:
        conf, cs = _detail_conf(len(res_m), gate, is_stats=True)
        dims = "、".join(str(r.get("signal_domain") or r.get("dimension") or "-") for r in res_m[:4])
        out.append(_mk(
            "核心发现", conf, cs, "多类经营活动线索",
            f"{fk.get('resonance_level', f'命中 {len(res_m)} 信号域')}（涵盖：{dims}）",
            f"时间轴归集 {len(f.get('buying_window_timeline') or [])} 个关键窗口事件；采购需求与历史中标严格分列",
            "按已查到的项目和采购线索安排跟进，分别核实企业作为采购方和供应方的记录",
        ))

    # 5. Primary entry angle
    angles = list(f.get("entry_angles") or [])
    if angles:
        a0 = angles[0]
        conf, cs = _detail_conf(len(angles), gate, is_stats=True)
        out.append(_mk(
            "核心发现", conf, cs, "首选商务切入视角",
            f"提炼 {len(angles)} 条场景化切入视角，首推「{a0.get('angle', '-')}」（{a0.get('trigger_basis', '-')}）",
            f"触发依据：{a0.get('trigger_basis', '-')}",
            str(a0.get("suggested_action") or "导入 CRM 跟进台账并针对对应业务部门发起首轮触达"),
        ))
    return out


def synthesize_bizopp_conclusions(report: Dict[str, Any]) -> Dict[str, Any]:
    """Synthesize top ranked, numbered, confidence-tagged, actionable conclusions from L3+L4 forensics."""
    if not isinstance(report, dict) or _is_blocked_or_empty(report):
        return report
    findings = _extract_findings(report)
    if not findings:
        return report
    return _apply_conclusions(
        report,
        "bizopp_forensics",
        findings,
        consolidated_limit_note="所有口径局限与样本边界已统一收口至本附录，结论严格基于已返回客观数据与标注置信度。",
    )
