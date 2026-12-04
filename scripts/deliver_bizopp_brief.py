#!/usr/bin/env python3
"""Short B2B Sales Brief Markdown card generator for business-opportunity-skill."""
from __future__ import annotations

from typing import Any, List, Mapping

from bizopp_model import build_bizopp_model

_CN_NUM = ["一", "二", "三", "四", "五", "六", "七", "八"]


def render_bizopp_brief_markdown(payload: Mapping[str, Any]) -> str:
    core = payload.get("core_analysis") or {}
    ds = payload.get("data_source") or {}
    model = core.get("bizopp_crm") or build_bizopp_model(
        payload, dry_run=bool(ds.get("dry_run"))
    )
    forensics = core.get("bizopp_forensics") if isinstance(core.get("bizopp_forensics"), Mapping) else {}
    ds_enabled = ds.get("enabled_modules") or {}
    deep_probe_enabled = bool(
        forensics.get("deep_probe_enabled")
        if "deep_probe_enabled" in forensics
        else ds_enabled.get("deep_probe_enabled", bool(forensics.get("subsidiary_probes")))
    )
    hygiene = ds.get("data_hygiene") if isinstance(ds.get("data_hygiene"), Mapping) else {}

    sec_idx = 0

    def _h(title: str) -> str:
        nonlocal sec_idx
        num = _CN_NUM[sec_idx] if sec_idx < len(_CN_NUM) else str(sec_idx + 1)
        sec_idx += 1
        return f"## {num}、{title}"

    lines: List[str] = [
        f"# B2B 商机线索速报 · {model.get('subject_name', '-')}",
        "",
        f"> **口径边界**：{model.get('methodology_note', '-')}",
    ]
    if hygiene.get("summary_text"):
        lines.append(f"> **MCP 首步数据质检**：{hygiene['summary_text']}")
    lines.extend([
        "",
        _h("主体与线索定性"),
        "",
        f"- **主体确认**：{model.get('confirm_reason', '-')}",
        f"- **当前定性**：{model.get('verdict_level', '-')}｜**建议**：{model.get('verdict_recommendation', '-')}",
    ])
    kpis = forensics.get("summary_kpis") if isinstance(forensics.get("summary_kpis"), Mapping) else {}
    if kpis.get("resonance_level"):
        lines.append(f"- **L3 多信号共振**：{kpis['resonance_level']}")

    lines.extend(["", _h("采购需求线索 vs 历史中标（分列不混同）"), ""])
    for p in (model.get("procurement_leads") or [])[:6]:
        lines.append(f"- **[买方线索]** {p['品类/标的']}（{p['频次/状态']}｜{p['性质']}）")
    for w in (model.get("win_leads") or [])[:5]:
        lines.append(f"- **[供方中标统计 · 非采购需求]** {w['标的']}：{w['数量']}")
    if not model.get("procurement_leads") and not model.get("win_leads"):
        lines.append("- 当前未返回招投标/直采线索。")

    lines.extend(["", _h("扩张信号与 Trigger Event 共振研判"), ""])
    for e in model.get("expansion_signals") or []:
        lines.append(f"- **{e['维度']}**：{e['事实']}（注：{e['限制']}）")
    for rm in (forensics.get("resonance_matrix") or []):
        lines.append(f"- **[共振 · {rm.get('signal_domain')}]** {rm.get('hit_status')} — {rm.get('evidence')}")
    for k, v in (model.get("sentiment") or {}).items():
        lines.append(f"- **舆情[{k}]**：{v} 条")

    entry_angles = list(forensics.get("entry_angles") or [])
    if entry_angles:
        lines.extend(["", _h("客观销售切入视角（绝不预测成交率）"), ""])
        for ea in entry_angles[:6]:
            lines.append(f"- **{ea.get('angle')}**：{ea.get('trigger_basis')} → {ea.get('suggested_action')}（防线：{ea.get('non_fabrication_guard')}）")

    # L4 section STRICTLY hidden when deep_probe_enabled is False
    if deep_probe_enabled and forensics:
        lines.extend(["", _h("重点子公司标讯、拟建项目与高新穿透（L4）"), ""])
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            for sp in sub_probes[:8]:
                lines.append(
                    f"- **{sp.get('name')}**（{sp.get('relation')} {sp.get('ratio')}）："
                    f"标讯 {sp.get('bid_total', 0)} 条｜拟建 {sp.get('planned_total', 0)} 条｜{sp.get('hitech_status', '-')}"
                    + (f"｜最新拟建：{sp.get('latest_planned_project')}" if sp.get("latest_planned_project") not in (None, "", "-") else "")
                )
        else:
            lines.append(f"- 已穿透 {kpis.get('probed_subsidiaries', 0)} 家重点主体，暂未检出子公司标讯、拟建项目或高新资质命中。")

    lines.extend(["", _h("销售跟进动作清单"), ""])
    for a in model.get("crm_actions") or []:
        lines.append(f"- `{a['id']}` **{a['track']}** — {a['clue']} → {a['owner_action']}")

    lines.extend(["", "---", "注：完整跟进台账与离线交互看板见同目录 `.xlsx` 与 `.html`。"])
    return "\n".join(lines).rstrip() + "\n"
