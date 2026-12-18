#!/usr/bin/env python3
"""V3 Step 3 — Mode-Specific Deliverable Quality Gate for `business-opportunity-skill`.

Enforces the exact V3 mode-specific deliverable matrix:
  - `batch_leads`               : Word (`.docx`) + `data.json` ONLY
                                  (FAILS if ANY `.html`, `.xlsx`, `.md`, `.pdf`, `.pptx` exists!)
  - `enterprise` / `default`    : HTML看板 (`.html`) + Word (`.docx`) + Excel (`.xlsx`) + `data.json`
                                  (FAILS if ANY `.md`, `.pdf`, `.pptx` exists!)

Across all modes:
  - Word `.docx`: dark-navy cover + colored one-sentence 「数据洞察」 (`>= 3` items) + embedded 2x Retina
    charts (`docx_inline_images >= 1`, `docx_images >= 2`), styled tables (`>= 4`), ZERO raw `**` markers,
    ZERO retired-format references, ZERO `数据问题发现以及处理方式`, strictly `口径与边界` (`数据范围`/
    `参考依据`/`需要注意的点` non-empty) + `术语注释` at bottom.
  - HTML (on `enterprise` ONLY): `#v2-data-insights`, directly expanded `#v2-appendix` (NO `<details>`,
    ZERO `数据问题发现以及处理方式`), offline SVG, semantic highlights, valid JS (`node --check`).
  - Excel (on `enterprise` ONLY): `excel_sheets >= 5`, zero leaks.
"""
from __future__ import annotations

import argparse
from html import unescape
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from typing import Any, Dict, List, Mapping

from report_layout_flow import has_ordered_insight_copy

DELIVERABLE_MATRIX: Dict[str, Dict[str, bool]] = {
    "batch_leads": {"emit_html": False, "emit_docx": True, "emit_xlsx": False, "emit_md": False, "emit_pdf": False},
    "enterprise": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
    "single": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
    "default": {"emit_html": True, "emit_docx": True, "emit_xlsx": True, "emit_md": False, "emit_pdf": False},
}

_VISIBLE_MCP_RE = re.compile(r"(?:(?<![A-Za-z0-9_])MCP(?![A-Za-z0-9_])|[a-z]+(?:-[a-z]+)*-mcp-server)", re.I)

_VISIBLE_SKILL_META_RE = re.compile(
    r"(?:智能模式识别|当前自动启用|自动路由|识别依据：自动识别"
    r"|\b[a-z]+(?:-[a-z]+)+-skill\b|本\s*Skill|专项\s*Skill"
    r"|--max-pages|--deep-probe|--sweep-top|china-geo\.json|无外链\s*CDN|回归审查工具)",
    re.I,
)

_VISIBLE_TIER_LEAK_RE = re.compile(
    r"(?:(?:穿透|核验|核查|投资|股东|关联|风控|传导|取证)\s*[（(]L[1-4][)）]"
    r"|(?<![A-Za-z0-9/-])L[34](?![店层楼号铺室区座馆期门])(?=[\u4e00-\u9fff]{2}))"
)

_RAW_MD_BOLD_RE = re.compile(r"\*\*[^*\n]{1,60}\*\*")
_RETIRED_DOCX_REF_ALWAYS_RE = re.compile(r"(?:IM\s*速报|跟进速报|Markdown\s*速报|速报\s*MD|独立\s*PDF|A4\s*PDF|及\s*PDF|\b\.md\b|\b\.pdf\b)", re.I)
_RETIRED_DOCX_REF_BATCH_RE = re.compile(r"(?:交互看板|HTML\s*看板|\b\.html\b|\b\.xlsx\b|\bExcel\b)", re.I)

_INSIGHT_ITEM_RE = re.compile(r"^0?\d\s*[｜|]")

FORBIDDEN_LEGACY_FILES = ("report.html", "report.md")

FORBIDDEN_PHRASES = (
    "MCP 回数质检与清洗",
    "回数质检与清洗",
    "MCP回数质检与清洗",
    "不能据此推断总体",
    "明细含未完整采集的来源",
    "数据草稿（待AI语义审校）",
    "严禁将样本金额",
    "V2 旗舰",
    "旗舰出版级",
    "出版级",
    "作战驾驶舱",
    "按需模块直隐",
    "未选即直隐",
    "零空壳",
    "严禁甩锅",
    "草稿黄条",
    "宿主 AI",
    "跨源核验",
    "跨源穿透",
    "上游开放标记",
    "-公开数据源",
    "AI 潜在机会",
    "AI 机会排雷",
    "多因子智能研判",
    "客户心智占位",
    "商业落地抓手",
)


def _find_matches(rx: re.Pattern[str], text: str) -> List[str]:
    if not text:
        return []
    hits: List[str] = []
    for m in rx.finditer(text):
        s = max(0, m.start() - 10)
        e = min(len(text), m.end() + 12)
        frag = " ".join(text[s:e].split())
        if frag not in hits:
            hits.append(frag)
        if len(hits) >= 4:
            break
    return hits


def _find_visible_mcp_leaks(text: str) -> List[str]:
    if not text or "mcp" not in text.lower():
        return []
    return _find_matches(_VISIBLE_MCP_RE, text)


def _find_visible_skill_meta_leaks(text: str) -> List[str]:
    return _find_matches(_VISIBLE_SKILL_META_RE, text)


def _find_visible_tier_leaks(text: str) -> List[str]:
    return _find_matches(_VISIBLE_TIER_LEAK_RE, text)


def _strip_html_for_text(html_txt: str) -> str:
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", " ", html_txt, flags=re.S | re.I)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", " ", cleaned, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", cleaned)


def _resolve_mode_from_data(data: Mapping[str, Any]) -> str:
    ds = data.get("data_source") or {}
    core = data.get("core_analysis") or {}
    raw = str(ds.get("scenario_mode") or core.get("scenario_mode") or ds.get("mode") or "").strip().lower()
    if raw in ("batch_leads", "batch"):
        return "batch_leads"
    if isinstance(core.get("batch_leads"), Mapping) and core["batch_leads"].get("ranked_accounts"):
        return "batch_leads"
    return "enterprise"


def _check_html_js_syntax(html_txt: str, errors: List[str], checks: Dict[str, Any]) -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        checks["html_js_checked"] = False
        return
    scripts = re.findall(r"<script\b[^>]*>([\s\S]*?)</script>", html_txt, flags=re.I)
    checked = 0
    for idx, sc in enumerate(scripts):
        if not sc.strip():
            continue
        checked += 1
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
            tf.write(sc)
            tpath = pathlib.Path(tf.name)
        try:
            proc = subprocess.run([node_bin, "--check", str(tpath)], capture_output=True, text=True, timeout=15)
            if proc.returncode != 0:
                errors.append(f"HTML 看板第 {idx + 1} 段内嵌脚本存在 JS 语法错误：{(proc.stderr or '').strip()[:160]}")
        finally:
            tpath.unlink(missing_ok=True)
    checks["html_js_checked"] = True
    checks["html_script_blocks"] = checked


def _check_docx_caliber_attention(doc: Any) -> bool:
    """Return True if 需要注意的点 row is missing or empty/placeholder."""
    found = False
    for tb in doc.tables:
        for row in tb.rows:
            if len(row.cells) >= 2:
                k = (row.cells[0].text or "").strip()
                v = (row.cells[1].text or "").strip()
                if "需要注意的点" in k:
                    found = True
                    if not v or v in ("-", "—", "无", "暂无"):
                        return True
    return not found


def _check_cross_file_consistency(
    data: Dict[str, Any],
    *,
    docx_text: str,
    html_text: str,
    errors: List[str],
    checks: Dict[str, Any],
) -> None:
    ds = data.get("data_source") or {}
    is_dry = bool(ds.get("dry_run"))
    if not is_dry:
        if docx_text and "样例演练" in docx_text:
            errors.append("Word 专报残留演练占位文本（样例演练），与实采 data.json 不一致")
        if html_text and "样例演练" in html_text:
            errors.append("HTML 看板残留演练占位文本（样例演练），与实采 data.json 不一致")

    metrics = [m for m in (data.get("metrics") or []) if isinstance(m, dict)]
    checked = 0
    mismatches: List[str] = []
    if docx_text and metrics:
        docx_compact = docx_text.replace(",", "")
        for m in metrics:
            lbl = str(m.get("label") or "").strip()
            val = str(m.get("value") or "").strip()
            if not lbl or not val or val in ("-", "0", "0 条", "0 家"):
                continue
            checked += 1
            val_compact = val.replace(",", "")
            if val not in docx_text and val_compact not in docx_compact:
                m_num = re.search(r"\d+(?:\.\d+)?", val_compact)
                if not (m_num and m_num.group(0) in docx_compact):
                    mismatches.append(f"{lbl}={val}")
            if checked >= 3:
                break
    checks["cross_file_metrics_checked"] = checked
    if mismatches and checked > 0 and len(mismatches) == checked:
        errors.append(f"Word 专报与 data.json 核心指标不一致（疑似未重新生成）：{'、'.join(mismatches)}")


def _verify_data_insights_gate(
    *,
    html_path: pathlib.Path | None,
    docx_obj: Any | None,
    errors: List[str],
    checks: Dict[str, Any],
    data: dict,
) -> None:
    if html_path and html_path.is_file():
        raw = html_path.read_text(encoding="utf-8", errors="replace")
        vis = re.sub(r"<(?:style|script)\b[^>]*>[\s\S]*?</(?:style|script)>", "", raw, flags=re.I)
        p_di = vis.find('id="v2-data-insights"')
        has_old_exec = bool(re.search(r'<(?:section|div)\b[^>]*class="[^"]*\bexec-strip\b[^"]*"', vis, flags=re.I))
        items = re.findall(
            r'<div\s+class="v2-ins-item\s+tone-[^"]*"[^>]*>[\s\S]*?(?=<div\s+class="v2-ins-item\s+tone-|</div>\s*</section>)',
            vis,
            flags=re.I,
        )
        checks["data_insights_html_count"] = len(items)
        checks["redundant_exec_strip_removed"] = not has_old_exec
        if p_di < 0:
            errors.append("HTML 看板缺少「数据洞察」板块（#v2-data-insights）")
        if has_old_exec:
            errors.append("HTML 看板仍保留重复的旧 exec-strip 核心研判摘要条（应由「数据洞察」直接替代）")
        if not items:
            from data_insights_engine import INSIGHTS_INSUFFICIENT_NOTICE
            if INSIGHTS_INSUFFICIENT_NOTICE not in vis:
                errors.append("HTML 看板「数据洞察」缺少条目或证据不足说明")
        bad_logic = 0
        from data_insights_engine import highlight_insight_sentence_html

        low_hl = 0
        for it_html in items:
            m_s = re.search(r'<p\s+class="v2-ins-sent"[^>]*>([\s\S]*?)</p>', it_html, flags=re.I)
            if not m_s:
                bad_logic += 1
                continue
            inner = m_s.group(1)
            plain = re.sub(r"<[^>]+>", "", inner).strip()
            highlighted = highlight_insight_sentence_html(unescape(plain))
            minimum_highlights = min(2, highlighted.count('class="hl-'))
            if inner.count('class="hl-') < minimum_highlights:
                low_hl += 1
            if not has_ordered_insight_copy(plain, data):
                bad_logic += 1
        if bad_logic:
            errors.append(f"HTML 看板「数据洞察」有 {bad_logic} 条未按事实、判断的顺序展示数据包中的内容")
        if low_hl:
            errors.append(f"HTML 看板「数据洞察」有 {low_hl} 条核心关键词色彩高亮不足")

    if docx_obj is not None:
        para_texts = [p.text.strip() for p in docx_obj.paragraphs if p.text and p.text.strip()]
        insight_paras = [t for t in para_texts if _INSIGHT_ITEM_RE.match(t)]
        for tbl in docx_obj.tables:
            for row in tbl.rows:
                for cell in row.cells:
                    cps = [pp.text.strip() for pp in cell.paragraphs if pp.text and pp.text.strip()]
                    if cps and _INSIGHT_ITEM_RE.match(cps[0]):
                        insight_paras.append(" ".join(cps))
        has_di_heading = any(t.startswith("数据洞察") for t in para_texts)
        good_logic = 0
        for t in insight_paras:
            if has_ordered_insight_copy(t, data):
                good_logic += 1
        checks["data_insights_docx_count"] = len(insight_paras)
        from data_insights_engine import INSIGHTS_INSUFFICIENT_NOTICE

        has_sparse_notice = INSIGHTS_INSUFFICIENT_NOTICE in para_texts
        valid_items = bool(insight_paras) and good_logic == len(insight_paras)
        checks["data_insights_docx_ok"] = has_di_heading and (valid_items or (not insight_paras and has_sparse_notice))
        if not has_di_heading:
            errors.append("Word 专报缺少「数据洞察」板块")
        if not insight_paras and not has_sparse_notice:
            errors.append("Word 专报「数据洞察」缺少条目或证据不足说明")
        elif insight_paras and not valid_items:
            errors.append(f"Word 专报「数据洞察」按顺序展示事实和判断的条数不足（{good_logic}/{len(insight_paras)}）")


def verify_directory(out_dir: pathlib.Path, *, require_ai_insights: bool = False) -> Dict[str, Any]:
    out_dir = out_dir.expanduser().resolve()
    errors: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, Any] = {}

    for leg in FORBIDDEN_LEGACY_FILES:
        if (out_dir / leg).is_file():
            errors.append(f"存在已废除的历史模板文件：{leg}")

    retired_found: List[str] = []
    for pat, desc in (("*.md", "Markdown 速报/报告"), ("*.pdf", "独立 PDF"), ("*.pptx", "PPTX 演示文稿")):
        for stale in sorted(out_dir.glob(pat)):
            if stale.is_file():
                retired_found.append(stale.name)
                errors.append(f"存在 V3 已退役交付物文件（{desc}）：{stale.name}")

    data_json = out_dir / "data.json"
    html_files = sorted(p for p in out_dir.glob("*.html") if p.is_file() and p.name != "report.html")
    xlsx_files = sorted(p for p in out_dir.glob("*.xlsx") if p.is_file() and not p.name.startswith("~$"))
    docx_files = sorted(p for p in out_dir.glob("*.docx") if p.is_file() and not p.name.startswith("~$"))

    data: Dict[str, Any] = {}
    scenario_mode = "enterprise"
    if not data_json.is_file():
        errors.append("缺少 V3 必需交付物：data.json")
    else:
        data = json.loads(data_json.read_text(encoding="utf-8"))
        ds = data.get("data_source") or {}
        scenario_mode = _resolve_mode_from_data(data)
        checks["schema_version"] = data.get("schema_version") or "v3"
        checks["scenario_mode"] = scenario_mode
        checks["ai_insights_applied"] = bool(ds.get("ai_insights_applied"))
        rdt = data.get("risk_dual_track")
        checks["has_risk_dual_track"] = bool(isinstance(rdt, dict) and rdt.get("verdict"))
        if not checks["has_risk_dual_track"]:
            errors.append("data.json 缺少防伪商机信用双轨结构（risk_dual_track）")
        if require_ai_insights and not checks["ai_insights_applied"]:
            errors.append("未检测到深度研判注入（ai_insights_applied=false）")

    spec = DELIVERABLE_MATRIX.get(scenario_mode, DELIVERABLE_MATRIX["enterprise"])
    checks["expected_emit_html"] = spec["emit_html"]
    checks["expected_emit_docx"] = spec["emit_docx"]
    checks["expected_emit_xlsx"] = spec["emit_xlsx"]

    # Enforce mode-specific presence & absence
    if spec["emit_html"]:
        if not html_files:
            errors.append(f"场景 {scenario_mode} 缺少必需交付物：HTML 交互看板（.html）")
        elif len(html_files) > 1:
            errors.append(f"场景 {scenario_mode} 输出目录存在多个 .html 文件：{[p.name for p in html_files]}")
    else:
        for stale_h in html_files:
            retired_found.append(stale_h.name)
            errors.append(f"场景 {scenario_mode} 已退役 HTML 看板，严禁输出：{stale_h.name}")

    if spec["emit_xlsx"]:
        if not xlsx_files:
            errors.append(f"场景 {scenario_mode} 缺少必需交付物：Excel 台账（.xlsx）")
        elif len(xlsx_files) > 1:
            errors.append(f"场景 {scenario_mode} 输出目录存在多个 .xlsx 文件：{[p.name for p in xlsx_files]}")
    else:
        for stale_x in xlsx_files:
            retired_found.append(stale_x.name)
            errors.append(f"场景 {scenario_mode} 已退役 Excel 台账，严禁输出：{stale_x.name}")

    if spec["emit_docx"]:
        if not docx_files:
            errors.append("缺少 V3 必需交付物：Word 专报（.docx）")
        elif len(docx_files) > 1:
            errors.append(f"输出目录存在多个 .docx 文件（应仅保留 1 份）：{[p.name for p in docx_files]}")

    checks["retired_files_found"] = retired_found
    checks["retired_files_purged"] = len(retired_found) == 0

    if data:
        allowed_kinds = {"data_json"}
        if spec["emit_html"]:
            allowed_kinds.update({"board_html", "cockpit_html", "html"})
        if spec["emit_docx"]:
            allowed_kinds.add("docx")
        if spec["emit_xlsx"]:
            allowed_kinds.add("xlsx")
        bad_delivs = []
        for item in (data.get("deliverables") or []):
            if not isinstance(item, dict):
                continue
            k = str(item.get("kind") or "").lower()
            p_str = str(item.get("path") or "").lower()
            if (
                k not in allowed_kinds
                or p_str.endswith((".md", ".pdf", ".pptx"))
                or (not spec["emit_html"] and p_str.endswith(".html"))
                or (not spec["emit_xlsx"] and p_str.endswith(".xlsx"))
            ):
                bad_delivs.append(f"{k}:{pathlib.Path(p_str).name}")
        if bad_delivs:
            errors.append(f"data.json deliverables 仍登记当前模式已退役格式：{'、'.join(bad_delivs)}")

    cockpit_html = html_files[0] if (spec["emit_html"] and html_files) else None
    xlsx_file = xlsx_files[0] if (spec["emit_xlsx"] and xlsx_files) else None
    docx_file = docx_files[0] if docx_files else None

    files_found = {
        "data_json": str(data_json) if data_json.is_file() else None,
        "flagship_html": str(cockpit_html) if cockpit_html else None,
        "docx": str(docx_file) if docx_file else None,
        "xlsx": str(xlsx_file) if xlsx_file else None,
    }

    # Validate HTML (when emitted)
    vis_html = ""
    if cockpit_html and cockpit_html.is_file():
        txt = cockpit_html.read_text(encoding="utf-8")
        checks["html_svg_count"] = txt.count("<svg")
        checks["html_highlight_count"] = txt.count('class="hl-')
        empty_tbodies = re.findall(r"<tbody\b[^>]*>\s*</tbody>", txt, flags=re.I)
        checks["html_empty_tbody_count"] = len(empty_tbodies)
        if empty_tbodies:
            errors.append(f"HTML 看板存在 {len(empty_tbodies)} 个空 <tbody></tbody> 表格外壳")
        empty_attn = re.findall(r'<div class="bv-attn-grid">\s*</div>', txt, flags=re.I)
        checks["html_empty_attn_count"] = len(empty_attn)
        if empty_attn:
            errors.append("HTML 看板存在空的「需要注意的点」容器（bv-attn-grid 为空）")
        if checks["html_svg_count"] < 1:
            errors.append("HTML 看板未检测到离线内嵌静态 SVG 图表")
        if checks["html_highlight_count"] < 5:
            errors.append(f"HTML 看板结论性关键词语义高亮不足（{checks['html_highlight_count']}）")
        if '<details class="v2-appendix-details"' in txt:
            errors.append("HTML 看板底部附录仍使用折叠 <details>，应改为直接展开 #v2-appendix")
        if "数据问题发现以及处理方式" in txt:
            errors.append("HTML 看板残留已移出附录的「数据问题发现以及处理方式」")
        for marker, label in (
            ("v2-data-insights", "数据洞察板块"),
            ("bv-bento-caliber", "正式三段 Bento 口径组件"),
            ("v2-appendix-box", "默认直接展开的底部附录备注"),
            ('id="v2-appendix"', "底部附录锚点 #v2-appendix"),
            ("bv-gloss-item", "专业术语注释"),
            ("@media print", "原生 A4 打印排版样式"),
        ):
            if marker not in txt:
                errors.append(f"HTML 看板缺少 {label}（{marker}）")
        for req in ("口径与边界", "数据范围", "参考依据", "需要注意的点"):
            if req not in txt:
                errors.append(f"HTML 看板缺少正式口径项：{req}")
        for bad in FORBIDDEN_PHRASES:
            if bad in txt:
                errors.append(f"HTML 看板残留禁用旧文案：{bad}")
        vis_html = _strip_html_for_text(txt)
        mcp_leaks = _find_visible_mcp_leaks(vis_html)
        if mcp_leaks:
            errors.append(f"HTML 看板可见正文残留底层术语 MCP：{'；'.join(mcp_leaks)}")
        meta_leaks = _find_visible_skill_meta_leaks(vis_html)
        if meta_leaks:
            errors.append(f"HTML 看板可见正文残留 Skill 自述/工程元描述：{'；'.join(meta_leaks)}")
        tier_leaks = _find_visible_tier_leaks(vis_html)
        if tier_leaks:
            errors.append(f"HTML 看板可见正文残留内部层级标签：{'；'.join(tier_leaks)}")
        _check_html_js_syntax(txt, errors, checks)

    # Validate Excel (when emitted)
    if xlsx_file and xlsx_file.is_file():
        try:
            import openpyxl
            wb = openpyxl.load_workbook(xlsx_file)
            checks["excel_sheets"] = len(wb.sheetnames)
            checks["excel_sheetnames"] = list(wb.sheetnames)
            if len(wb.sheetnames) < 5:
                errors.append(f"Excel 工作表数量不足（当前 {len(wb.sheetnames)} 张，要求 ≥ 5 张）")
            x_parts = list(wb.sheetnames)
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    for cell in row:
                        if isinstance(cell, str):
                            x_parts.append(cell)
            x_joined = "\n".join(x_parts)
            mcp_leaks = _find_visible_mcp_leaks(x_joined)
            if mcp_leaks:
                errors.append(f"Excel 台账残留底层术语 MCP：{'；'.join(mcp_leaks)}")
            meta_leaks = _find_visible_skill_meta_leaks(x_joined)
            if meta_leaks:
                errors.append(f"Excel 台账残留 Skill 自述/工程元描述：{'；'.join(meta_leaks)}")
            tier_leaks = _find_visible_tier_leaks(x_joined)
            if tier_leaks:
                errors.append(f"Excel 台账残留内部层级标签：{'；'.join(tier_leaks)}")
            for bad in FORBIDDEN_PHRASES:
                if bad in x_joined:
                    errors.append(f"Excel 台账残留禁用文案：{bad}")
        except Exception as exc:
            errors.append(f"Excel 打开校验失败：{exc}")

    # Validate Word (.docx)
    doc_obj = None
    d_joined = ""
    if docx_file and docx_file.is_file():
        try:
            import docx
            doc_obj = docx.Document(str(docx_file))
            checks["docx_paragraphs"] = len(doc_obj.paragraphs)
            checks["docx_tables"] = len(doc_obj.tables)
            with zipfile.ZipFile(docx_file, "r") as zf:
                media_imgs = [
                    n for n in zf.namelist()
                    if n.startswith("word/media/")
                    and pathlib.Path(n).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".emf", ".wmf"}
                ]
            checks["docx_inline_images"] = len(doc_obj.inline_shapes)
            checks["docx_images"] = max(len(media_imgs), len(doc_obj.inline_shapes))
            if checks["docx_inline_images"] < 1:
                errors.append(f"Word 专报缺少嵌入式高清统计图表（docx_inline_images={checks['docx_inline_images']} < 1）")
            if checks["docx_images"] < 2:
                errors.append(f"Word 专报嵌入高清图表图片不足（docx_images={checks['docx_images']} < 2）")
            if checks["docx_tables"] < 4:
                errors.append(f"Word 专报表格数过少（{checks['docx_tables']} < 4）")

            d_parts = [p.text for p in doc_obj.paragraphs if p.text]
            for tb in doc_obj.tables:
                for row in tb.rows:
                    for c in row.cells:
                        if c.text:
                            d_parts.append(c.text)
            for s in doc_obj.sections:
                for p in list(s.header.paragraphs) + list(s.footer.paragraphs):
                    if p.text:
                        d_parts.append(p.text)
            d_joined = "\n".join(d_parts)

            for req in ("口径与边界", "数据范围", "参考依据", "需要注意的点", "术语注释"):
                if req not in d_joined:
                    errors.append(f"Word 专报缺少必需板块或口径项：{req}")
            empty_attn = _check_docx_caliber_attention(doc_obj)
            checks["docx_empty_attention"] = 1 if empty_attn else 0
            if empty_attn:
                errors.append("Word 专报「需要注意的点」为空或占位文本")
            if "数据问题发现以及处理方式" in d_joined:
                errors.append("Word 专报残留已移出附录的「数据问题发现以及处理方式」")
            if "核查项 ·" in d_joined:
                errors.append("Word 专报附录残留数据清洗核查明细行（核查项 ·）")

            raw_md = _RAW_MD_BOLD_RE.findall(d_joined)
            checks["docx_raw_md_bold_count"] = len(raw_md)
            if raw_md:
                errors.append(f"Word 专报残留未解析 Markdown 粗体符号 **：{'；'.join(raw_md[:3])}")

            retired_refs = _find_matches(_RETIRED_DOCX_REF_ALWAYS_RE, d_joined)
            if scenario_mode == "batch_leads":
                retired_refs.extend(_find_matches(_RETIRED_DOCX_REF_BATCH_RE, d_joined))
            if retired_refs:
                errors.append(f"Word 专报残留已退役交付物引用：{'；'.join(retired_refs[:4])}")

            mcp_leaks = _find_visible_mcp_leaks(d_joined)
            if mcp_leaks:
                errors.append(f"Word 专报残留底层术语 MCP：{'；'.join(mcp_leaks)}")
            meta_leaks = _find_visible_skill_meta_leaks(d_joined)
            if meta_leaks:
                errors.append(f"Word 专报残留 Skill 自述/工程元描述：{'；'.join(meta_leaks)}")
            tier_leaks = _find_visible_tier_leaks(d_joined)
            if tier_leaks:
                errors.append(f"Word 专报残留内部层级标签：{'；'.join(tier_leaks)}")
            for bad in FORBIDDEN_PHRASES:
                if bad in d_joined:
                    errors.append(f"Word 专报残留禁用文案：{bad}")
        except Exception as exc:
            errors.append(f"Word DOCX 校验失败：{exc}")

    _verify_data_insights_gate(html_path=cockpit_html, docx_obj=doc_obj, errors=errors, checks=checks, data=data)
    if data and (d_joined or vis_html):
        _check_cross_file_consistency(
            data,
            docx_text=d_joined,
            html_text=vis_html,
            errors=errors,
            checks=checks,
        )

    # Universal V3 30-point Word (.docx) + HTML JS hard-gate (cover, font, insights, appendices, zero leaks)
    _vg_scripts_dir = str(pathlib.Path(__file__).resolve().parent)
    if _vg_scripts_dir not in sys.path:
        sys.path.insert(0, _vg_scripts_dir)
    from report_layout_flow import enforce_v3_directory_quality
    enforce_v3_directory_quality(out_dir, checks, errors, files_map=files_found)

    return {
        "ok": len(errors) == 0,
        "dir": str(out_dir),
        "files": files_found,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle_dir", nargs="?", help="V3 deliverable output directory (positional)")
    parser.add_argument("--dir", dest="dir_flag", help="V3 deliverable output directory")
    parser.add_argument("--require-ai-insights", action="store_true")
    args = parser.parse_args()
    target = args.dir_flag or args.bundle_dir
    if not target:
        parser.error("请提供交付物目录路径（位置参数 <bundle_dir> 或 --dir <bundle_dir>）")
    res = verify_directory(pathlib.Path(target), require_ai_insights=args.require_ai_insights)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if not res["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
