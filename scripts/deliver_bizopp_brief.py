#!/usr/bin/env python3
"""Short B2B Sales Brief Markdown card generator for business-opportunity-skill (Single & Batch Leads)."""
from __future__ import annotations

from typing import Any, List, Mapping

from bizopp_model import build_bizopp_model, priority_label
from v2_visual_kit import (
    DOMAIN_GLOSSARY,
    _extract_caliber,
    _extract_hygiene_summary,
    highlight_conclusion_markdown,
    sanitize_scope_copy,
)

_CN_NUM = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]


def render_bizopp_brief_markdown(payload: Mapping[str, Any]) -> str:
    core = payload.get("core_analysis") or {}
    ds = payload.get("data_source") or {}
    model = core.get("bizopp_crm") or build_bizopp_model(
        payload, dry_run=bool(ds.get("dry_run"))
    )
    batch = core.get("batch_leads") if isinstance(core.get("batch_leads"), Mapping) else None
    cal = _extract_caliber(payload)
    hyg = _extract_hygiene_summary(payload)

    sec_idx = 0

    def _h(title: str) -> str:
        nonlocal sec_idx
        num = _CN_NUM[sec_idx] if sec_idx < len(_CN_NUM) else str(sec_idx + 1)
        sec_idx += 1
        return f"## {num}、{title}"

    if batch and batch.get("ranked_accounts"):
        ranked = list(batch.get("ranked_accounts") or [])
        planned_cat = list(batch.get("planned_catalog") or [])
        crm = list(batch.get("combined_crm_actions") or model.get("crm_actions") or [])
        lines: List[str] = [
            f"# 客户跟进顺序与信用核查摘要 · {sanitize_scope_copy(model.get('subject_name', '-'))}",
            "",
            f"> **核查总览**：{highlight_conclusion_markdown(hyg['summary_text'])}",
            "",
            _h("各企业评分与跟进安排"),
            "",
            "| 排序 | 目标企业 | 优先级 | 最终分（增长/信用） | 拟建项目 | 在招岗位 | 有效域名 | 信用核查结论 |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | --- |",
        ]
        for a in ranked:
            lines.append(
                f"| No.{a.get('rank')} | **{a.get('enterprise')}** | **{priority_label(a.get('priority_tier'))}** | "
                f"`{a.get('final_score')}` ({a.get('raw_score')}/{a.get('credit_adj')}) | "
                f"{a.get('planned_total', 0)} 条 | {a.get('current_jobs', 0):,} 岗 | {a.get('effective_domains', 0)} 个 | "
                f"{sanitize_scope_copy(a.get('credit_gate_status', '-'))} |"
            )

        lines.extend(["", _h("信用核查（当前存续及近12个月风险、历史记录）"), ""])
        for a in ranked:
            lines.append(
                f"- **{a.get('enterprise')}**：红线 `{a.get('severe_redline_count', 0)}` 项｜"
                f"当前/近12月风险 `{a.get('current_risk_count', 0)}` 项（近12月新增执行 `{a.get('current_enforcement_count', 0)}` 条）｜"
                f"12月前历史 `{a.get('historical_risk_count', 0)}` 项（历史执行 `{a.get('historical_enforcement_count', 0)}` 条，0扣分）→ {sanitize_scope_copy(a.get('credit_gate_action', '-'))}"
            )

        if planned_cat:
            lines.extend(["", _h("跨主体高优拟建项目招标前线索"), ""])
            for p in planned_cat[:8]:
                lines.append(f"- **[{p.get('short_name')} · {priority_label(p.get('priority_tier'))}]** {p.get('title')}（{p.get('date')}｜{p.get('region')}）")

        lines.extend(["", _h("客户跟进建议与 CRM 行动清单"), ""])
        for x in crm[:12]:
            lines.append(
                f"- `{x.get('id')}` **[{priority_label(x.get('priority', 'P1'))}] {x.get('track')}** — "
                f"{sanitize_scope_copy(x.get('clue'))} → {sanitize_scope_copy(x.get('owner_action'))}"
            )

        lines.extend([
            "",
            _h("口径与边界"),
            "",
            f"- **数据范围**：{highlight_conclusion_markdown(cal['data_scope'])}",
            f"- **参考依据**：{cal['reference_basis']}",
            f"- **需要注意的点**：{cal['attention_text']}",
            "",
            _h("数据问题发现以及处理方式"),
            "",
            f"- **核查总览**：{highlight_conclusion_markdown(hyg['summary_text'])}",
        ])
        for it in hyg["findings"]:
            lines.append(f"- **{it.get('问题类型', '-')}**：{sanitize_scope_copy(it.get('发现情况', '-'))} → 处理方式：{sanitize_scope_copy(it.get('处理方式', '-'))}")
        lines.extend(["", _h("指标口径与专业术语注释"), ""])
        for term, defn in DOMAIN_GLOSSARY:
            lines.append(f"- **{term}**：{defn}")
        lines.extend(["", "---", "注：完整交互看板、多工作表 Excel CRM 与 Word 报告见同目录 `.html`、`.pdf`、`.xlsx` 与 `.docx`。"])
        return "\n".join(lines).rstrip() + "\n"

    # Single-Account Mode
    forensics = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    risk_dual = payload.get("risk_dual_track") if isinstance(payload.get("risk_dual_track"), Mapping) else (forensics.get("risk_dual_track") or {})
    ds_enabled = ds.get("enabled_modules") or {}
    deep_probe_enabled = bool(
        forensics.get("deep_probe_enabled")
        if "deep_probe_enabled" in forensics
        else ds_enabled.get("deep_probe_enabled", bool(forensics.get("subsidiary_probes")))
    )
    kpis = forensics.get("summary_kpis") if isinstance(forensics.get("summary_kpis"), Mapping) else {}
    metrics = [m for m in (payload.get("metrics") or []) if isinstance(m, Mapping) and m.get("value") not in (None, "", "-")]

    lines = [
        f"# 商机线索与信用核查摘要 · {sanitize_scope_copy(model.get('subject_name', '-'))}",
        "",
        f"> **口径边界**：{sanitize_scope_copy(model.get('methodology_note', '-'))}",
        f"> **数据核查**：{highlight_conclusion_markdown(hyg['summary_text'])}",
        "",
        _h("主体定性与核心量化指标"),
        "",
        f"- **主体确认**：{sanitize_scope_copy(model.get('confirm_reason', '-'))}",
        f"- **当前定性**：{sanitize_scope_copy(model.get('verdict_level', '-'))}｜**建议**：{sanitize_scope_copy(model.get('verdict_recommendation', '-'))}",
    ]
    if kpis.get("resonance_level"):
        lines.append(f"- **经营活动线索**：{kpis['resonance_level']}")
    if metrics:
        lines.extend(["", "| 核心指标 | 数值 | 口径说明 |", "| --- | --- | --- |"])
        for m in metrics[:12]:
            lbl = str(m.get("label") or "-").replace("|", "\\|")
            val = str(m.get("value") or "-").replace("|", "\\|")
            hint = sanitize_scope_copy(m.get("hint") or "-").replace("|", "\\|")
            lines.append(f"| **{lbl}** | `{val}` | {hint} |")

    # Dual-Track Risk Credit Guard (Mandatory!)
    lines.extend(["", _h("信用核查（当前存续及近12个月风险、历史记录）"), ""])
    cur_r = list(risk_dual.get("current_items") or []) if isinstance(risk_dual, Mapping) else []
    hist_r = list(risk_dual.get("historical_items") or []) if isinstance(risk_dual, Mapping) else []
    lines.append(f"- **信用核查结论**：{sanitize_scope_copy(risk_dual.get('verdict', '公开信用维度未见显著异常'))}（窗口切分点：{risk_dual.get('cutoff_date', '-')}）")
    if cur_r:
        lines.append("- **当前存续 / 近12个月新增风险（优先核验）**：" + "；".join(sanitize_scope_copy(x.get("label", "")) for x in cur_r[:6]))
    else:
        lines.append("- **当前存续 / 近12个月新增风险（优先核验）**：当前存续及近12个月内未检出新增实质风险")
    if hist_r:
        lines.append("- **历史已结 / 12个月前风险（背景参考）**：" + "；".join(sanitize_scope_copy(x.get("label", "")) for x in hist_r[:6]))

    lines.extend(["", _h("拟建项目与买方招标 vs 供方中标（严格分列）"), ""])
    for pl in (model.get("planned_leads") or [])[:6]:
        lines.append(f"- **[买方拟建]** {pl['项目名称']}（主体：{pl['主体']}｜立项：{pl['立项时间']}｜{pl['区域']}）")
    for p in (model.get("procurement_leads") or [])[:5]:
        lines.append(f"- **[买方招标]** {p['品类/标的']}（{p['频次/状态']}｜{p['性质']}）")
    for w in (model.get("win_leads") or [])[:4]:
        lines.append(f"- **[供方中标 · 非买方需求]** {w['标的']}：{w['数量']}")

    lines.extend(["", _h("各类经营活动线索"), ""])
    for e in model.get("expansion_signals") or []:
        lines.append(f"- **{e['维度']}**：{sanitize_scope_copy(e['事实'])}（边界：{e['限制']}）")
    for rm in (forensics.get("resonance_matrix") or []):
        lines.append(f"- **[{rm.get('signal_domain')}]** {rm.get('hit_status')} — {sanitize_scope_copy(rm.get('evidence'))}")

    if deep_probe_enabled and forensics:
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            lines.extend(["", _h("重点子公司标讯、拟建项目与高新核查"), ""])
            for sp in sub_probes[:8]:
                lines.append(
                    f"- **{sp.get('name')}**（{sp.get('relation')} {sp.get('ratio')}）："
                    f"标讯 {sp.get('bid_total', 0)} 条｜拟建 {sp.get('planned_total', 0)} 条｜{sp.get('hitech_status', '-')}"
                    + (f"｜最新拟建：{sp.get('latest_planned_project')}" if sp.get("latest_planned_project") not in (None, "", "-") else "")
                )

    crm = list(model.get("crm_actions") or [])
    if crm:
        lines.extend(["", _h(f"销售跟进动作清单（{len(crm)} 项）"), ""])
        for a in crm:
            lines.append(f"- `{a['id']}` **[{priority_label(a.get('priority', 'P1'))}] {a['track']}** — {sanitize_scope_copy(a['clue'])} → {sanitize_scope_copy(a['owner_action'])}")

    lines.extend([
        "",
        _h("口径与边界"),
        "",
        f"- **数据范围**：{highlight_conclusion_markdown(cal['data_scope'])}",
        f"- **参考依据**：{cal['reference_basis']}",
        f"- **需要注意的点**：{cal['attention_text']}",
        "",
        _h("数据问题发现以及处理方式"),
        "",
        f"- **核查总览**：{highlight_conclusion_markdown(hyg['summary_text'])}",
    ])
    for it in hyg["findings"]:
        lines.append(f"- **{it.get('问题类型', '-')}**：{sanitize_scope_copy(it.get('发现情况', '-'))} → 处理方式：{sanitize_scope_copy(it.get('处理方式', '-'))}")
    lines.extend(["", _h("指标口径与专业术语注释"), ""])
    for term, defn in DOMAIN_GLOSSARY:
        lines.append(f"- **{term}**：{defn}")
    lines.extend(["", "---", "注：完整跟进台账、Word 报告与离线交互看板见同目录 `.xlsx`、`.docx`、`.html` 与 `.pdf`。"])
    return "\n".join(lines).rstrip() + "\n"
