#!/usr/bin/env python3
"""Generate 5-Sheet B2B Business-Opportunity & Action CRM Excel Workbook (.xlsx)."""
from __future__ import annotations

import math
import pathlib
import unicodedata
from typing import Any, Mapping, Sequence

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from bizopp_model import build_bizopp_model


_NAVY_FILL = PatternFill("solid", fgColor="FF0B3768")
_WHITE_FILL = PatternFill("solid", fgColor="FFFFFFFF")
_ZEBRA_FILL = PatternFill("solid", fgColor="FFF8FBFF")
_AMBER_FILL = PatternFill("solid", fgColor="FFFEF3C7")

_HEADER_FONT = Font(name="PingFang SC", size=10, bold=True, color="FFFFFFFF")
_TITLE_FONT = Font(name="PingFang SC", size=13, bold=True, color="FF0B3768")
_SEC_FONT = Font(name="PingFang SC", size=11, bold=True, color="FF0B3768")
_BODY_FONT = Font(name="PingFang SC", size=10, color="FF1E293B")
_BOLD_FONT = Font(name="PingFang SC", size=10, bold=True, color="FF0F172A")
_MUTED_FONT = Font(name="PingFang SC", size=9, color="FF64748B")

_THIN = Side(style="thin", color="FFCBD5E1")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)


def _vw(text: str) -> float:
    return sum(2.05 if unicodedata.east_asian_width(ch) in ("W", "F") else 1.0 for ch in text)


def _lines(text: str, width: float) -> int:
    if not text:
        return 1
    usable = max(8.0, width - 2.5)
    return max(1, sum(max(1, math.ceil((_vw(ln) * 1.08) / usable)) for ln in str(text).split("\n")))


def _banner(ws, max_col: int, title: str, subtitle: str) -> int:
    ws.views.sheetView[0].showGridLines = True
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = _TITLE_FONT
    c1.alignment = Alignment(vertical="center")
    c2 = ws.cell(2, 1, subtitle)
    c2.font = _MUTED_FONT
    c2.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 24
    return 4


def _table(ws, start_row: int, headers: Sequence[str], rows: Sequence[Sequence[Any]], widths: Sequence[float], *, wrap_cols: set[int] | None = None, center_cols: set[int] | None = None) -> int:
    wrap_cols = wrap_cols or set()
    center_cols = center_cols or set()
    ws.row_dimensions[start_row].height = 26
    for idx, (h, w) in enumerate(zip(headers, widths), start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w
        c = ws.cell(start_row, idx, h)
        c.fill = _NAVY_FILL
        c.font = _HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = _BORDER
    if not rows:
        ws.merge_cells(start_row=start_row + 1, start_column=1, end_row=start_row + 1, end_column=len(headers))
        c = ws.cell(start_row + 1, 1, "当前维度未返回公开线索（请勿据此推定需求不存在或存在隐藏预算）。")
        c.fill = _ZEBRA_FILL
        c.font = _MUTED_FONT
        for idx in range(1, len(headers) + 1):
            ws.cell(start_row + 1, idx).border = _BORDER
        ws.row_dimensions[start_row + 1].height = 24
        return start_row + 3
    cur = start_row + 1
    for r_i, row in enumerate(rows):
        zebra = r_i % 2 == 1
        max_ln = 1
        for c_i, val in enumerate(row, start=1):
            cell = ws.cell(cur, c_i, val if val not in (None, "") else "-")
            cell.fill = _ZEBRA_FILL if zebra else _WHITE_FILL
            cell.font = _BOLD_FONT if c_i == 1 else _BODY_FONT
            horiz = "center" if c_i in center_cols else ("right" if isinstance(val, (int, float)) else "left")
            cell.alignment = Alignment(horizontal=horiz, vertical="top" if c_i in wrap_cols else "center", wrap_text=(c_i in wrap_cols))
            cell.border = _BORDER
            if c_i in wrap_cols:
                max_ln = max(max_ln, _lines(str(cell.value), widths[c_i - 1]))
        ws.row_dimensions[cur].height = max(22, min(110, max_ln * 15 + 8))
        cur += 1
    return cur + 1


def build_bizopp_workbook(payload: Mapping[str, Any], output_path: str | pathlib.Path) -> pathlib.Path:
    """Write B2B Opportunity Leads, L3 Forensics & CRM Follow-up Workbook (.xlsx)."""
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
    kpis = forensics.get("summary_kpis") if isinstance(forensics.get("summary_kpis"), Mapping) else {}

    wb = openpyxl.Workbook()

    ws1 = wb.active
    ws1.title = "商机线索与定性总览"
    r = _banner(ws1, 4, f"{model['subject_name']} · B2B 商机线索研判总览", model["banner_note"])
    ws1.cell(r, 1, "一、主体确认与商机口径边界").font = _SEC_FONT
    r += 1
    ov_rows = [
        ["主体确认状态", model.get("confirm_reason"), "核心定性", model.get("verdict_level")],
        ["建议跟进动作", model.get("verdict_recommendation"), "严格规范", model.get("methodology_note")],
    ]
    if kpis.get("resonance_level"):
        ov_rows.append([
            "L3 信号共振结论",
            str(kpis.get("resonance_level")),
            "时间线事件 / 切入视角",
            f"活跃事件 {kpis.get('timeline_events', 0)} 条 ｜ 切入视角 {kpis.get('entry_angle_count', 0)} 项",
        ])
    if deep_probe_enabled and forensics:
        ov_rows.append([
            "L4 重点子公司穿透",
            f"已穿透 {kpis.get('probed_subsidiaries', len(forensics.get('subsidiary_probes') or []))} 家重点主体",
            "子公司拟建项目命中",
            f"{kpis.get('subsidiary_planned_hits', 0)} 条（详见 L4 子公司穿透 Sheet）",
        ])
    if hygiene.get("summary_text"):
        ov_rows.append([
            "MCP 首步数据质检",
            str(hygiene.get("summary_text")),
            "质检审计统计",
            f"原始 {hygiene.get('raw_records', 0)} 条 / 去重 {hygiene.get('dedup_removed', 0)} 条 / 有效 {hygiene.get('clean_records', 0)} 条 / 异常 {hygiene.get('anomaly_count', 0)} 处",
        ])
    r = _table(ws1, r, ["项目", "结果", "项目", "说明"], ov_rows, [22, 34, 22, 60], wrap_cols={2, 4})
    ws1.cell(r, 1, "二、企业工商与规模快照").font = _SEC_FONT
    r += 1
    p_rows = [[k, v] for k, v in (model.get("profile_kv") or {}).items()]
    _table(ws1, r, ["公开指标/字段", "数值"], p_rows, [28, 56], wrap_cols={2})
    ws1.freeze_panes = "A5"

    ws2 = wb.create_sheet("采购需求vs历史中标分列")
    r = _banner(ws2, 4, f"{model['subject_name']} · 买方采购需求线索 vs 供应方历史中标（严格分离）", "切勿把企业对外投标/中标纪录当作采购需求信号！")
    ws2.cell(r, 1, "一、买方主动采购与直采线索").font = _SEC_FONT
    r += 1
    pr_rows = [[x.get("品类/标的"), x.get("频次/状态"), x.get("区域"), x.get("性质")] for x in (model.get("procurement_leads") or [])]
    r = _table(ws2, r, ["采购品类/项目标题", "频次/截止", "区域", "线索性质"], pr_rows, [38, 18, 18, 28], wrap_cols={1, 4})
    ws2.cell(r, 1, "二、供应方历史中标统计（非买方采购）").font = _SEC_FONT
    r += 1
    w_rows = [[x.get("标的"), x.get("数量"), x.get("性质")] for x in (model.get("win_leads") or [])]
    _table(ws2, r, ["中标统计指标", "数值", "口径警示"], w_rows, [32, 18, 46], wrap_cols={3}, center_cols={2})
    ws2.freeze_panes = "A5"

    ws3 = wb.create_sheet("扩张信号(经营融资招聘云)")
    r = _banner(ws3, 4, f"{model['subject_name']} · 多域扩张、Trigger Event 共振矩阵与活跃时间线", "均属客观活动线索，绝不推算实际采购预算或成单概率。")
    ws3.cell(r, 1, "一、多域扩张与数字触点").font = _SEC_FONT
    r += 1
    e_rows = [[x.get("维度"), x.get("事实"), x.get("限制")] for x in (model.get("expansion_signals") or [])]
    r = _table(ws3, r, ["信号域", "公开事实摘要", "核验边界"], e_rows, [22, 54, 42], wrap_cols={2, 3})
    if forensics.get("resonance_matrix"):
        ws3.cell(r, 1, "二、L3 多信号 Trigger Event 共振矩阵").font = _SEC_FONT
        r += 1
        rm_rows = [[x.get("signal_domain"), x.get("hit_status"), x.get("evidence"), x.get("boundary")] for x in (forensics.get("resonance_matrix") or [])]
        r = _table(ws3, r, ["信号域", "命中状态", "清洗后事实证据", "反幻觉口径边界"], rm_rows, [24, 18, 48, 40], wrap_cols={3, 4}, center_cols={2})
    if forensics.get("buying_window_timeline"):
        ws3.cell(r, 1, "三、活跃经营与采购窗口时间线").font = _SEC_FONT
        r += 1
        tl_rows = [[x.get("period"), x.get("domain"), x.get("event"), x.get("note")] for x in (forensics.get("buying_window_timeline") or [])]
        _table(ws3, r, ["时间", "信号域", "事件摘要", "核验提示"], tl_rows, [16, 16, 54, 34], wrap_cols={3, 4}, center_cols={1, 2})
    ws3.freeze_panes = "A5"

    ws4 = wb.create_sheet("舆情情绪与切入视角")
    r = _banner(ws4, 4, f"{model['subject_name']} · 舆情分布与客观销售切入视角映射", "负面舆情独立呈列；切入视角基于已核验信号映射，不捏造赢单率。")
    ws4.cell(r, 1, "一、舆情情绪分布（独立核验）").font = _SEC_FONT
    r += 1
    s_rows = [[k, v, "须人工复核正文及司法涉诉后再授信" if "负" in k else "公开分类计数"] for k, v in (model.get("sentiment") or {}).items()]
    r = _table(ws4, r, ["舆情情感分类", "统计计数", "风控建议"], s_rows, [24, 18, 54], wrap_cols={3}, center_cols={2})
    if forensics.get("entry_angles"):
        ws4.cell(r, 1, "二、客观销售切入视角映射（L3）").font = _SEC_FONT
        r += 1
        ea_rows = [[x.get("angle"), x.get("trigger_basis"), x.get("suggested_action"), x.get("non_fabrication_guard")] for x in (forensics.get("entry_angles") or [])]
        _table(ws4, r, ["切入视角", "触发证据", "建议验证动作", "合规防线"], ea_rows, [24, 34, 42, 32], wrap_cols={2, 3, 4})
    ws4.freeze_panes = "A5"

    ws5 = wb.create_sheet("B2B商机跟进CRM台账")
    r = _banner(ws5, 7, f"{model['subject_name']} · 销售跟进动作与 CRM 状态台账", "可在 E 列切换跟进状态。")
    crm_rows = [[x.get("id"), x.get("track"), x.get("clue"), x.get("owner_action"), x.get("stage"), "", ""] for x in (model.get("crm_actions") or [])]
    _table(ws5, r, ["编号", "跟进轨道", "公开线索摘要", "建议验证动作", "跟进状态", "对接销售", "阶段反馈"], crm_rows, [12, 22, 30, 38, 16, 16, 26], wrap_cols={3, 4, 7}, center_cols={1, 5})
    if crm_rows:
        dv = DataValidation(type="list", formula1='"待研判,已建档核验,商务触达中,暂缓跟进,无效线索"', allow_blank=True)
        ws5.add_data_validation(dv)
        dv.add(f"E5:E{4 + len(crm_rows)}")
    ws5.freeze_panes = "A5"

    # L4 sheet strictly omitted when deep_probe_enabled is False (Zero Empty Shell)
    if deep_probe_enabled and forensics:
        ws6 = wb.create_sheet("子公司标讯与高新穿透(L4)")
        r = _banner(
            ws6, 7,
            f"{model['subject_name']} · 重点子公司标讯、拟建项目与高新资质跨 MCP 穿透（L4）",
            "跨 bidding-mcp-server 与 qualification-mcp-server 穿透结果，拟建公示不等同已正式发标。",
        )
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            sp_rows = [
                [
                    x.get("name"), x.get("relation"), x.get("ratio"),
                    x.get("bid_total"), x.get("planned_total"),
                    x.get("hitech_status"), x.get("latest_planned_project"),
                ]
                for x in sub_probes
            ]
            _table(
                ws6, r,
                ["穿透主体", "关系", "持股比例", "标讯数", "拟建项目数", "高新资质核验", "最新拟建项目线索"],
                sp_rows,
                [30, 16, 14, 12, 14, 20, 40],
                wrap_cols={1, 7},
                center_cols={2, 3, 4, 5},
            )
        else:
            ws6.cell(r, 1, f"已执行 L4 跨 MCP 子公司穿透（探测 {kpis.get('probed_subsidiaries', 0)} 家主体），暂未检出标讯/拟建项目或高新资质命中。").font = _MUTED_FONT
        ws6.freeze_panes = "A5"

    out = pathlib.Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(out))
    return out
