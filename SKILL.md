---
name: business-opportunity-skill
description: >-
  跨工商、经营、招投标、资讯舆情、上云消费与招聘六类公开数据的企业商机分析工具，聚合多维扩张与采购信号，严格区分甲方采购需求与乙方历史中标记录，按需核查重点子公司标讯、拟建项目与高新资质。
  输出交互式 HTML 商机看板（支持 A4 打印与 PDF 导出）、多工作表 Excel 跟进台账、Markdown 摘要速报与结构化 data.json。
  触发词：商机挖掘、企业商机、客户商机洞察、多信号共振、销售切入点、客户扩张信号、子公司商机。
---

# 企业多维商机洞察与信号识别（business-opportunity-skill）

聚合企业工商、经营融资、招投标、舆情资讯、上云技术栈与岗位招聘六类公开信号，客观梳理目标企业的扩张动向、采购释放与潜在合作切入视角。

## 1. 适用业务场景

- **大客户售前商机摸底**：将招投标采购、扩招岗位、融资动态、上云投入与正面/负面舆情放在同一时间线上交叉观察，识别多信号共振窗口。
- **采购需求与历史中标分列**：清晰区分目标企业作为甲方的真实采购需求与作为乙方的历史中标交付记录，避免将中标金额误读为采购预算。
- **集团子公司机会延伸**：按需核查核心控股子公司的招投标动态、拟建项目与高新技术企业资质，补充母体之外的项目线索。
- **团队跟进台账交付**：生成带优先级分类与跟进状态下拉菜单的 Excel 商机清单，便于销售与售前协同复核。

## 2. 支持的查询模式与命令参数示例

```bash
# 默认直连多域数据采集并一键生成全套交付物
python3 <SKILL_DIR>/scripts/collect_data.py \
  --enterprise "<企业全称>" \
  --max-pages 1 \
  --output-dir <输出目录> \
  --build

# 同步导出 A4 PDF
python3 <SKILL_DIR>/scripts/collect_data.py \
  --enterprise "<企业全称>" \
  --max-pages 3 \
  --output-dir <输出目录> \
  --build --pdf

# 关闭重点子公司标讯与高新资质核查（输出将自动省略对应章节与工作表）
python3 <SKILL_DIR>/scripts/collect_data.py \
  --enterprise "<企业全称>" \
  --no-deep-probe \
  --output-dir <输出目录> \
  --build

# 离线样例验证（不消耗接口额度）
python3 <SKILL_DIR>/scripts/collect_data.py \
  --enterprise "示例科技有限公司" \
  --dry-run \
  --output-dir <输出目录> \
  --build
```

已有 `data.json` 时可单独重编译与复检：

```bash
python3 <SKILL_DIR>/scripts/build_deliverables.py --input <输出目录>/data.json --output-dir <输出目录> [--pdf]
python3 <SKILL_DIR>/scripts/verify_gate.py --dir <输出目录>
```

## 3. 交付物清单及用途

| 文件名 | 用途 |
| --- | --- |
| `B2B商机信号交互看板_<主体>.html` | 离线交互式 HTML 看板，展示多信号共振矩阵、活跃时间线、采购与中标分列及 A4 打印排版 |
| `B2B商机线索与跟进CRM台账_<主体>.xlsx` | 5–6 工作表 Excel 台账（含 `商机线索与定性总览`、`采购需求vs历史中标分列`、`扩张信号(经营融资招聘云)`、`舆情情绪与切入视角`、`B2B商机跟进CRM台账`、`子公司标讯与高新核查`（启用时）） |
| `商机洞察速报_<主体>.md` / `B2B商机跟进速报_<主体>.md` | 适合团队同步的 Markdown 商机摘要 |
| `data.json` | 清洗后的多域结构化数据、共振分析结果与 `quality_report` |
| `B2B商机信号交互看板_<主体>.pdf` | 传入 `--pdf` 时由同一份 HTML 看板导出的 A4 PDF |

## 4. 数据口径与边界

- **证据边界**：所有信号均基于公开记录整理，不推算或编造成交概率、采购预算或赢单率；实际采购意向与立项节奏需通过商务拜访核实。
- **角色分列**：招标采购记录与历史中标记录分表展示，负面舆情独立列示以便同步评估合作风险。
- **数值与空值**：比例与金额保留公开登记原始精度；`-` 表示未披露，`0` 表示确认为零。

## 5. 运行依赖与配置说明

- **运行环境**：Python 3.10+、Node.js（预渲染离线 SVG 图表）；导出 PDF 需 Chromium 或 Playwright。执行 `pip install -r business-opportunity-skill/requirements.txt` 安装依赖。
- **服务配置**：本工具为多域融合分析，远程模式需配置相应域的服务地址（`ENTERPRISE_MCP_URL`、`ENTERPRISE_OPERATION_MCP_URL`、`BIDDING_MCP_URL`、`NEWS_MCP_URL`、`CLOUDMIGRATION_MCP_URL`、`RECRUITMENT_MCP_URL`）及对应专属 `*_MCP_TOKEN` 或本工具专属 `BUSINESS_OPPORTUNITY_MCP_TOKEN`；未配置远程地址时自动通过本地 stdio 连接同级 `handaas-mcp-server/` 下对应服务。
- **凭证安全**：令牌仅通过环境变量或受控客户端密钥设置注入，切勿提交到 Git 仓库、写入 URL 或打印到日志中。

详见 [交付物规范](references/deliverable-spec.md)、[多维指标矩阵](references/dimension-matrix.md) 与 [证据评分说明](references/evidence-scoring.md)。
