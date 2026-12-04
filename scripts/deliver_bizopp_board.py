#!/usr/bin/env python3
"""Offline interactive B2B Business-Opportunity Pipeline & Action Board HTML generator."""
from __future__ import annotations

import html
import json
import pathlib
from typing import Any, Dict, List, Mapping

from bizopp_model import build_bizopp_model
from static_charts import embed_static_charts


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _chart_block(title: str, chart_type: str, spec: Dict[str, Any]) -> str:
    spec_json = html.escape(json.dumps(spec, ensure_ascii=False), quote=True)
    return (
        '<div class="chart-card">'
        f'<div class="panel-title">{_esc(title)}</div>'
        f'<div class="chart-canvas" data-chart="{_esc(chart_type)}" data-spec="{spec_json}"></div>'
        '</div>'
    )


def render_bizopp_board_html(payload: Mapping[str, Any]) -> str:
    """Render offline interactive B2B Opportunity Leads, L3 Forensics & CRM Follow-up Board HTML."""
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
    vendor_path = pathlib.Path(__file__).resolve().parents[1] / "assets" / "vendor" / "echarts.min.js"
    vendor_js = vendor_path.read_text(encoding="utf-8") if vendor_path.exists() else ""

    sent = model.get("sentiment") or {}
    charts: List[str] = []
    if sent:
        charts.append(
            _chart_block(
                "舆情情感分布（负面线索单列核验）",
                "pie",
                {"type": "pie", "donut": True, "data": [{"name": k, "value": v} for k, v in sent.items()]},
            )
        )
    counts_bar = [
        ("采购侧线索", float(len(model.get("procurement_leads") or []))),
        ("中标统计(非买方)", float(len(model.get("win_leads") or []))),
        ("扩张触点信号", float(len(model.get("expansion_signals") or []))),
        ("待跟进CRM动作", float(len(model.get("crm_actions") or []))),
    ]
    charts.append(
        _chart_block(
            "多维商机研判信号结构（项）",
            "bar",
            {"type": "bar", "orient": "h", "names": [x[0] for x in counts_bar][::-1], "values": [x[1] for x in counts_bar][::-1]},
        )
    )
    if not charts:
        qr = ds.get("quality_report") or {}
        cov = int(qr.get("coverage_pct") or 0)
        pop, tot = qr.get("populated_sections", 0), qr.get("total_sections", 0)
        charts.append(
            _chart_block(
                "商机信号证据覆盖度（线索分布非采购预算预测）",
                "gauge",
                {"type": "gauge", "value": cov, "max": 100, "level": f"覆盖 {cov}%（{pop}/{tot} 节）"},
            )
        )
    charts_html = f'<div class="chart-grid">{"".join(charts)}</div>'

    # Hygiene audit notice
    hygiene_html = ""
    if hygiene.get("summary_text"):
        hygiene_html = f'<div class="hygiene-bar"><strong>MCP 首步质检清洗：</strong>{_esc(hygiene.get("summary_text"))}</div>'

    # L3 Forensics KPI strip + resonance matrix + timeline + entry angles
    kpi_cards: List[str] = []
    if kpis:
        kpi_cards.append(f'<div class="kpi"><div class="kl">L3 信号共振状态</div><div class="kv">{_esc(kpis.get("resonance_level", "-"))}</div></div>')
        kpi_cards.append(f'<div class="kpi"><div class="kl">活跃时间线事件</div><div class="kv">{_esc(kpis.get("timeline_events", 0))} 条</div></div>')
        kpi_cards.append(f'<div class="kpi"><div class="kl">客观切入视角</div><div class="kv">{_esc(kpis.get("entry_angle_count", 0))} 项</div></div>')
        if deep_probe_enabled:
            kpi_cards.append(f'<div class="kpi"><div class="kl">L4 子公司穿透</div><div class="kv">{_esc(kpis.get("probed_subsidiaries", 0))} 家 / 拟建 {_esc(kpis.get("subsidiary_planned_hits", 0))} 条</div></div>')
    kpi_html = f'<div class="kpi-grid">{"".join(kpi_cards)}</div>' if kpi_cards else ""

    l3_sections: List[str] = []
    res_rows = list(forensics.get("resonance_matrix") or [])
    if res_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("signal_domain"))}</strong></td><td><span class="badge">{_esc(x.get("hit_status"))}</span></td>'
            f'<td>{_esc(x.get("evidence"))}</td><td>{_esc(x.get("boundary"))}</td></tr>'
            for x in res_rows
        )
        l3_sections.append(
            '<section class="card"><div class="panel-title">L3 多信号 Trigger Event 共振矩阵（严禁捏造成交概率）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>信号域</th><th>命中状态</th><th>清洗后事实证据</th><th>反幻觉边界</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    tl_rows = list(forensics.get("buying_window_timeline") or [])
    if tl_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("period"))}</strong></td><td><span class="badge">{_esc(x.get("domain"))}</span></td>'
            f'<td>{_esc(x.get("event"))}</td><td>{_esc(x.get("note"))}</td></tr>'
            for x in tl_rows
        )
        l3_sections.append(
            f'<section class="card"><div class="panel-title">活跃经营与采购窗口时间线（{len(tl_rows)} 条）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>时间</th><th>信号域</th><th>事件摘要</th><th>核验提示</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    ea_rows = list(forensics.get("entry_angles") or [])
    if ea_rows:
        tr = "".join(
            f'<tr><td><strong>{_esc(x.get("angle"))}</strong></td><td>{_esc(x.get("trigger_basis"))}</td>'
            f'<td>{_esc(x.get("suggested_action"))}</td><td>{_esc(x.get("non_fabrication_guard"))}</td></tr>'
            for x in ea_rows
        )
        l3_sections.append(
            f'<section class="card"><div class="panel-title">客观销售切入视角映射（{len(ea_rows)} 项）</div>'
            '<div style="overflow-x:auto;"><table><thead><tr><th>切入视角</th><th>事实依据</th><th>建议验证动作</th><th>合规防线</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div></section>'
        )

    # L4 Subsidiary probe section: STRICTLY hidden when deep_probe_enabled is False
    l4_html = ""
    if deep_probe_enabled and forensics:
        sub_probes = list(forensics.get("subsidiary_probes") or [])
        if sub_probes:
            sp_tr = "".join(
                f'<tr><td><strong>{_esc(x.get("name"))}</strong></td><td>{_esc(x.get("relation"))} ({_esc(x.get("ratio"))})</td>'
                f'<td>{_esc(x.get("bid_total"))}</td><td><strong>{_esc(x.get("planned_total"))}</strong></td>'
                f'<td><span class="badge">{_esc(x.get("hitech_status"))}</span></td><td>{_esc(x.get("latest_planned_project"))}</td></tr>'
                for x in sub_probes
            )
            l4_html = (
                f'<section class="card"><div class="panel-title">L4 重点子公司标讯、拟建项目与高新资质穿透（已探测 {len(sub_probes)} 家主体）</div>'
                '<div style="overflow-x:auto;"><table><thead><tr><th>穿透主体</th><th>股权关系</th><th>标讯数</th><th>拟建项目</th><th>高新资质</th><th>最新拟建项目线索</th></tr></thead>'
                f'<tbody>{sp_tr}</tbody></table></div></section>'
            )
        else:
            l4_html = (
                '<section class="card"><div class="panel-title">L4 重点子公司标讯、拟建项目与高新资质穿透</div>'
                f'<p style="font-size:12.5px;color:var(--muted);margin:0;">已执行跨标讯/资质 MCP 穿透（探测 {_esc(kpis.get("probed_subsidiaries", 0))} 家主体），暂未检出子公司标讯、拟建项目或高新资质命中。</p></section>'
            )

    crm = list(model.get("crm_actions") or [])
    init_rows = "".join(
        f'<tr><td><strong>{_esc(x.get("id"))}</strong></td><td><span class="badge">{_esc(x.get("track"))}</span></td>'
        f'<td>{_esc(x.get("clue"))}</td><td>{_esc(x.get("owner_action"))}</td>'
        f'<td><select class="crm-st"><option>待研判</option><option>已建档核验</option><option>商务触达中</option><option>暂缓跟进</option></select></td></tr>'
        for x in crm
    )
    crm_json = json.dumps({"subject": model.get("subject_name"), "crm": crm}, ensure_ascii=False).replace("</", "<\\/")

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(model.get('subject_name'))} · B2B商机研判与行动看板</title>
<style>
:root{{--bg:#f4f7fb;--card:#fff;--ink:#0f172a;--muted:#475569;--navy:#0b3768;--accent:#0284c7;--border:#dbe3ef;--amber-bg:#fef3c7;--amber-fg:#92400e;--badge:#e8f1fa;--badge-fg:#0b3768;}}
body.theme-dark{{--bg:#0b1220;--card:#111a2e;--ink:#e2e8f0;--muted:#94a3b8;--navy:#1e3a5f;--accent:#38bdf8;--border:#24324d;--amber-bg:#3b2d12;--amber-fg:#fcd34d;--badge:#1b2c48;--badge-fg:#93c5fd;}}
*{{box-sizing:border-box;}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;line-height:1.55;}}
.topbar{{background:var(--navy);color:#fff;padding:18px 28px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;}}
.topbar h1{{margin:0;font-size:20px;}} .topbar .sub{{font-size:12px;opacity:.85;margin-top:4px;}}
.actions{{display:flex;gap:8px;flex-wrap:wrap;}}
.btn{{border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.12);color:#fff;padding:6px 12px;border-radius:6px;cursor:pointer;font-size:12px;}}
.wrap{{max-width:1280px;margin:0 auto;padding:20px;display:flex;flex-direction:column;gap:16px;}}
.notice{{background:var(--amber-bg);color:var(--amber-fg);border-left:4px solid #d97706;padding:10px 14px;border-radius:8px;font-size:12.5px;}}
.hygiene-bar{{background:var(--card);border:1px solid var(--border);border-left:4px solid var(--accent);padding:10px 14px;border-radius:8px;font-size:12.5px;}}
.kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px;}}
.kpi{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:12px 14px;}}
.kl{{font-size:11.5px;color:var(--muted);}} .kv{{font-size:16px;font-weight:700;color:var(--navy);margin-top:4px;}}
body.theme-dark .kv{{color:var(--accent);}}
.card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px;}}
.panel-title{{font-weight:700;color:var(--navy);font-size:14px;margin-bottom:10px;border-bottom:2px solid var(--border);padding-bottom:6px;}}
body.theme-dark .panel-title{{color:var(--accent);}}
.chart-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(400px,1fr));gap:16px;}}
.chart-card{{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:14px;}}
.chart-canvas{{width:100%;height:290px;}}
table{{width:100%;border-collapse:collapse;font-size:12px;}} th{{background:var(--navy);color:#fff;text-align:left;padding:8px 10px;}}
td{{padding:8px 10px;border-bottom:1px solid var(--border);vertical-align:top;}}
select{{padding:4px 8px;border:1px solid var(--border);border-radius:6px;background:var(--card);color:var(--ink);font-size:12px;}}
.badge{{display:inline-block;padding:2px 8px;border-radius:999px;background:var(--badge);color:var(--badge-fg);font-size:11px;font-weight:600;}}
@media print{{.actions{{display:none !important;}}}}
</style>
</head>
<body>
<header class="topbar">
  <div>
    <h1>{_esc(model.get('subject_name'))} · B2B 商机信号与跟进工作台</h1>
    <div class="sub">定性：{_esc(model.get('verdict_level'))} ｜ 确认：{_esc(model.get('confirm_reason'))}</div>
  </div>
  <div class="actions">
    <button class="btn" id="btnTheme" type="button">切换暗夜/晴空</button>
    <button class="btn" id="btnCsv" type="button">导出 CRM 跟进表 CSV</button>
    <button class="btn" onclick="window.print()" type="button">打印 / 存PDF</button>
  </div>
</header>
<main class="wrap">
  <div class="notice"><strong>合规与边界声明：</strong>{_esc(model.get('banner_note'))} {_esc(model.get('methodology_note'))}</div>
  {hygiene_html}
  {kpi_html}
  {charts_html}
  {"".join(l3_sections)}
  {l4_html}
  <section class="card">
    <div class="panel-title">销售跟进动作清单（{len(crm)} 项）</div>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>编号</th><th>跟进轨道</th><th>公开线索</th><th>核验/建档动作</th><th>跟进状态</th></tr></thead>
        <tbody>{init_rows}</tbody>
      </table>
    </div>
  </section>
</main>
<script>
const BO_DATA = {crm_json};
document.getElementById('btnTheme').onclick=()=>document.body.classList.toggle('theme-dark');
document.getElementById('btnCsv').onclick=()=>{{
  const head=['编号','跟进轨道','公开线索','建议核验动作'];
  const lines=[head.join(',')].concat(BO_DATA.crm.map(x=>[x.id,x.track,x.clue,x.owner_action].map(v=>'"'+String(v??'').replace(/"/g,'""')+'"').join(',')));
  const blob=new Blob(['\\uFEFF'+lines.join('\\n')],{{type:'text/csv;charset=utf-8;'}});
  const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=(BO_DATA.subject||'目标企业')+'_B2B商机跟进CRM.csv'; a.click();
}};
</script>
<script>{vendor_js}</script>
<script>
(function(){{
  if(typeof echarts==='undefined'||typeof handaasChartOption!=='function') return;
  document.querySelectorAll('.chart-frame').forEach(function(frame){{
    var el=frame.querySelector('.chart-canvas'); if(!el) return;
    try{{var spec=JSON.parse(el.getAttribute('data-spec')||'{{}}');var opt=handaasChartOption(spec);if(!opt)return;var ch=echarts.init(el,null,{{renderer:'svg'}});ch.setOption(opt);frame.setAttribute('data-chart-state','interactive');var st=frame.querySelector('.chart-status');if(st)st.textContent='交互视图已就绪';}}catch(e){{}}
  }});
}})();
</script>
</body>
</html>"""
    return embed_static_charts(html_doc, vendor_path)
