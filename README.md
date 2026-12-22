# 企业商机分析与信用核查（`business-opportunity-skill`）

跨工商、经营融资与榜单、招投标与拟建项目、舆情资讯、上云数字资产、岗位招聘与信用风险核查七类公开数据的多域 B2B 商机分析工具，支持**单企业深度商机研判（输出 HTML看板 + Word + Excel + `data.json`）**与**多客户 P0/P1/P2 商机优先级量化排序（`batch_leads`，输出可编辑 Word + `data.json`）**。

## 核心能力

- **买方需求与供方中标严格分列**：多页采集母体拟建项目与标讯明细，自动隔离疑似第三方品牌词误召回噪声，清晰区分买方采购需求与供方历史中标。
- **客户信用核查**：接入企业涉诉、行政处罚、经营异常与限制高消费公开记录，严格切分「当前存续/近12个月新增风险」与「12个月前历史记录」，防伪防雷同时避免历史陈案误杀优质客户。
- **多客户商机优先级排序（`batch_leads`）**：按招采拟建(35%) × 人才扩张(25%) × 云资产(20%) × 融资及榜单(20%) 透明量化评分，叠加双轨信用修正输出 P0/P1/P2 优先级矩阵与定制销售切入剧本。
- **可执行 CRM 动作自动生成**：基于实采拟建项目、子公司技改、买方招标、扩招方向、多云架构与近期信用动态确定性生成具体销售跟进动作，杜绝空壳表格。

## 一句话安装

### 给智能体的一句话安装指引（旷湖 SKILL 平台）

将下方整段复制给你的 AI 智能体，仅替换最后一行的 Token 即可完成安装、配置并按需正式执行真实查询：

```text
请帮我安装并配置 business-opportunity-skill：
1. 阅读并遵循本 Skill 的 SKILL.md 与 README.md，仓库地址按网络环境二选一：
   国外环境：https://github.com/handaas/business-opportunity-skill
   国内环境：https://gitee.com/handaas/business-opportunity-skill
   按当前环境规范安装到实际包含 SKILL.md 的目录；保留已有配置，不默认全局注册。
2. 使用旷湖 SKILL 平台在线 MCP：按本 README「运行环境与接入说明」配置所需多域地址变量（ENTERPRISE_MCP_URL、ENTERPRISE_OPERATION_MCP_URL、ENTERPRISE_RISK_MCP_URL、BIDDING_MCP_URL、NEWS_MCP_URL、CLOUDMIGRATION_MCP_URL、RECRUITMENT_MCP_URL；平台返回地址优先）；不部署本地 MCP，不索要 INTEGRATOR_ID / SECRET_ID / SECRET_KEY。
3. 将下方提供的完整 BUSINESS_OPPORTUNITY_MCP_TOKEN 仅作为本 Skill 专属环境变量 BUSINESS_OPPORTUNITY_MCP_TOKEN 注入运行 Python 的进程（支持各域独立 Token 覆盖），不要配置或复用其他共享或跨 Skill 令牌变量；环境变量必须真正到达该进程，原样保留逗号等字符，不拆分、不解码、不放进 URL、不手动加 Bearer，不写入仓库、README、SKILL.md、示例配置、报告或终端历史，也不回显 Token 或原始鉴权错误。
4. 按本指引正式执行真实查询：使用 collect_data.py --build 按业务场景生成 离线交互 HTML 看板、Word 专报（.docx）、Excel 台账（.xlsx）、结构化 data.json，并通过 verify_gate.py 完成交付质量验收。安装依赖后在 Skill 目录运行 scripts/install_charts.py 校验离线 ECharts（隔离网络可用 --from-dir 指定本地资源目录），生成离线图表需要 Node.js，Word 高清图谱嵌入需本机可用 Chromium / Chrome / Edge。
5. 仅返回脱敏结果：安装目录、服务连接与工具元数据状态、真实查询数据范围与交付文件路径；缺少地址或 Token 时明确指出缺失项。

BUSINESS_OPPORTUNITY_MCP_TOKEN：<在此粘贴本人在旷湖 SKILL 平台获取的 business-opportunity-skill 专属完整 Token>
```

### 命令行手动安装与环境变量配置

```bash
python3 -m pip install -r business-opportunity-skill/requirements.txt
python3 business-opportunity-skill/scripts/install_charts.py

# （可选）配置远程多域在线 MCP 服务地址与专属令牌；未配置时自动连接本地 handaas-mcp-server
export ENTERPRISE_MCP_URL="https://mcp.handaas.com/enterprise/enterprise_bigdata"
export ENTERPRISE_OPERATION_MCP_URL="https://mcp.handaas.com/operation_insight/operation_insight_bigdata"
export ENTERPRISE_RISK_MCP_URL="https://mcp.handaas.com/enterprise_risk/enterprise_risk_insight"
export BIDDING_MCP_URL="https://mcp.handaas.com/bidding/bidding_bigdata"
export NEWS_MCP_URL="https://mcp.handaas.com/news/news_bigdata"
export CLOUDMIGRATION_MCP_URL="https://mcp.handaas.com/cloudmigration/cloudmigration_bigdata"
export RECRUITMENT_MCP_URL="https://mcp.handaas.com/recruiting/recruiting_bigdata"
export BUSINESS_OPPORTUNITY_MCP_TOKEN="<你的专属令牌>"
```

独立检出时从 Skill 根目录运行同一组命令，路径去掉前面的 `business-opportunity-skill/` 前缀即可。隔离网络可用 `python3 scripts/install_charts.py --from-dir <本地图表资源目录>` 校验并安装 ECharts 及许可证；图表生成和成品查看均支持离线。

> **令牌安全提示**：专属 `BUSINESS_OPPORTUNITY_MCP_TOKEN`（及按需配置的各域 `*_MCP_TOKEN`）由你妥善保管，仅通过受控环境变量或客户端密钥设置注入，**切勿提交到 Git 代码仓库、写入 URL、日志或对话记录中**；如发生泄露请立即轮换。

## 运行环境与接入说明

- **运行依赖**：Python 3.10+（核心依赖见 [requirements.txt](requirements.txt)）；Node.js（推荐当前 LTS，用于本地 ECharts 静态 SVG 预渲染及 HTML 内联脚本校验；查看已生成成品无需 Node.js）；Word 专报依赖 `python-docx` 与 `Pillow`（本地生成 A4 场景封面插图），2x 高清图表通过 Playwright Chromium 或本机 Chrome / Edge 确定性软件渲染；若尚未安装浏览器，可执行 `python3 -m playwright install chromium`。
- **多域远程在线接入（推荐）**：本融合 Skill 通过 `scripts/multi_mcp_client.py` 并行直连 7 个业务域 MCP 服务：工商与股权（`ENTERPRISE_MCP_URL`）、企业经营（`ENTERPRISE_OPERATION_MCP_URL`）、企业风险（`ENTERPRISE_RISK_MCP_URL`）、招投标（`BIDDING_MCP_URL`）、企业舆情（`NEWS_MCP_URL`）、上云资产（`CLOUDMIGRATION_MCP_URL`）、招聘用工（`RECRUITMENT_MCP_URL`）。统一通过 `BUSINESS_OPPORTUNITY_MCP_TOKEN` 提供专属令牌（也支持按域单独设置对应 `*_MCP_TOKEN` 覆盖），且客户端直接读取进程环境变量。
- **本地 STDIO 联调（可选）**：未配置对应域的远程 URL 时，通过 `scripts/mcp_server_wrapper.py` 自动拉起同级 `handaas-mcp-server` 下对应服务，网关凭据仅留在服务端 `.env` 中；可使用 `MultiMcpClient` 逐域检查 `list_tools` 元数据。
- **查询边界与质量口径**：传入 `--dry-run` 仅使用离线样例验证链路、不消耗接口额度；省略 `--dry-run` 且连接配置就绪时将发起真实业务查询。所有示例命令中的 `output/` 路径均为本机输出目录，不包含在远端 Git 仓库中；`data.json` 在 `data_source.quality_report` 中分列章节覆盖率（`section_coverage_pct`）、各范围明细覆盖（`detail_coverage`）与字段完整率（`field_completeness`），并在 `data_source.call_usage` 记录调用统计与 `BILLING_UNKNOWN` 保护状态；分页与断点环境变量支持 `HANDAAS_TAIL_PAGES`（0–10，调整满足条件时的尾页补采上限）、`HANDAAS_STRATIFIED_PAGES=1`（超百页大样本场景按位置分段抽样）、`HANDAAS_CHECKPOINT_BATCH`（同自然日同条件复用已校验分页断点，存放在本机 `output/.page-checkpoints/`）。
- **Word 跨平台版式与零截断门禁**：Word 专报采用场景化 A4 全出血封面、跨平台无衬线字体回退链（`微软雅黑` → `PingFang SC` / `Noto Sans CJK SC`，避免 macOS/Linux 字体变形）与分句完整性保护；每次构建由 `scripts/verify_gate.py` 自动核验文件组合、图文一致、括号闭合、无截断残尾与零内部工程术语泄露。

## 快速上手

### 1. 离线样例验通（不消耗接口额度）

```bash
# 单企业离线演练（HTML + Word + Excel + data.json）
python3 business-opportunity-skill/scripts/collect_data.py \
  --enterprise "示例智能制造有限公司" \
  --dry-run \
  --output-dir business-opportunity-skill/output/dry_single \
  --build

# 多客户商机排序离线演练（Word + data.json）
python3 business-opportunity-skill/scripts/collect_data.py \
  --mode batch_leads \
  --enterprises "示例机器人科技有限公司,示例人工智能股份有限公司,示例智能物联股份有限公司" \
  --dry-run \
  --output-dir business-opportunity-skill/output/dry_batch \
  --build
```

### 2. 单企业七域商机深挖（`enterprise`）

```bash
python3 business-opportunity-skill/scripts/collect_data.py \
  --enterprise "深圳市大疆创新科技有限公司" \
  --output-dir business-opportunity-skill/output/bizopp_dji \
  --build

python3 business-opportunity-skill/scripts/verify_gate.py business-opportunity-skill/output/bizopp_dji
```

### 3. 多客户商机排序与信用核查（`batch_leads`）

```bash
python3 business-opportunity-skill/scripts/collect_data.py \
  --mode batch_leads \
  --enterprises "深圳市大疆创新科技有限公司,科大讯飞股份有限公司,杭州海康威视数字技术股份有限公司" \
  --output-dir business-opportunity-skill/output/bizopp_batch_robotics_ai \
  --build

python3 business-opportunity-skill/scripts/verify_gate.py business-opportunity-skill/output/bizopp_batch_robotics_ai
```

## 按模式交付物清单

**HTML 阅读顺序**　单家企业先列公开拟建项目与本次查阅的采购公告，再按项目进展和资格要求组织跟进清单。累计司法披露与近期事项分开列明，避免将历史记录写成当前风险。批量客户排序沿用该场景的文件清单。

所有模式均不再产出独立 `.md` 或 `.pdf` 文件，且全部交付物均经 `verify_gate.py` 校验文件组合与报告内容验收（含模式文件矩阵、Word 报告封面/字体/洞察/两个附录/防泄露，及单企业 HTML 内联 JS `node --check` 语法校验）：

- **单企业模式（`enterprise`）**：
  - `B2B商机信号交互看板_<主体>.html`：离线交互式看板（4 幅内嵌 SVG 图表、场景摘要、关键数字和「数据洞察」、风险双轨卡片、CRM 筛选、浏览器 A4 打印及文末直接展开的两个附录）。
  - `商机分析与信用核查报告_<主体>.docx`：精装可编辑 Word 报告（独立 A4 报告封面、首页隐藏页眉页脚、配套封面插图、中文字体使用微软雅黑，语言设为 `zh-CN`、顶部简明「数据洞察」、4 幅 2x 高清图表、分列招采记录、业务线索、子公司和客户跟进 表格与文末两个附录「附录一：口径与边界」「附录二：指标口径与专业术语注释」）。
  - `B2B商机线索与跟进CRM台账_<主体>.xlsx`：5–6 工作表 Excel 台账（拟建与采招分列、扩张信号、双轨信用、下拉状态 CRM 台账与子公司核查）。
  - `data.json`：结构化多域数据、`data_insights`、`risk_dual_track` 与 `quality_report`。
- **多客户排序模式（`batch_leads`）**（仅输出 Word + `data.json`，不产出 `.html` / `.xlsx`）：
  - `多客户商机排序与信用核查报告_<组合>.docx`：精装可编辑 Word 报告（独立 A4 报告封面、全包 `微软雅黑` + `zh-CN` 字体锁定、顶部简明「数据洞察」、内存预渲染 4 幅 2x 高清图表、双轨信用核查、P0/P1/P2 优先级矩阵、拟建前置卡位清单、CRM 剧本与文末两个附录）。
  - `data.json`：结构化多域数据、`data_insights`、`risk_dual_track` 与 `quality_report`。

### 快速查看示例交付物

全部业务场景示例成品已整理在 [examples/README.md](examples/README.md)，点击下方链接可直接快速查看：

| 示例场景 | 模式 | 快速查看 |
| --- | --- | --- |
| 多客户 B2B 商机优先级排序与防伪信用剧本（科大讯飞 × 海康威视 × 大疆） | `batch_leads` | [Word](examples/bizopp_batch_robotics_ai/多客户商机排序与信用核查报告_科大讯飞_×_海康威视_×_大疆.docx) · [JSON](examples/bizopp_batch_robotics_ai/data.json) · [说明](examples/bizopp_batch_robotics_ai/README.md) |
| 深圳市大疆创新科技有限公司 企业商机线索报告 | `enterprise` | [HTML](examples/bizopp_dji/B2B商机信号交互看板_深圳市大疆创新科技有限公司.html) · [Word](examples/bizopp_dji/商机分析与信用核查报告_深圳市大疆创新科技有限公司.docx) · [Excel](examples/bizopp_dji/B2B商机线索与跟进CRM台账_深圳市大疆创新科技有限公司.xlsx) · [JSON](examples/bizopp_dji/data.json) · [说明](examples/bizopp_dji/README.md) |

## 目录结构与延伸阅读

```text
business-opportunity-skill/
├── README.md                      # 安装、配置与使用指南
├── PRODUCT_README.md              # 面向业务用户的产品介绍与场景说明
├── SKILL.md                       # 智能体使用契约、场景路由与写作规范
├── requirements.txt               # 本 Skill 独立运行依赖
├── agents/openai.yaml             # 智能体元数据定义
├── assets/config.example.json     # 脱敏示例配置
├── examples/                      # 业务场景示例交付物与说明（见 examples/README.md）
├── references/
│   ├── deliverable-spec.md        # 交付物规范与数据口径
│   ├── dimension-matrix.md        # 维度矩阵
│   └── evidence-scoring.md        # 证据评分模型
└── scripts/
    ├── collect_data.py            # 数据采集、清洗、建模与 data.json 生成
    ├── build_deliverables.py      # 按场景清单离线编译交付物
    ├── verify_gate.py             # 交付物结构、图文、零截断与防泄露门禁
    ├── install_charts.py          # 离线 ECharts 校验与安装
    ├── multi_mcp_client.py        # 多域 MCP 并行直连客户端
    └── mcp_server_wrapper.py      # 本地 STDIO 服务安全启动器
```

- [使用流程、意图路由与执行契约（SKILL.md）](SKILL.md)
- [产品介绍与业务场景说明（PRODUCT_README.md）](PRODUCT_README.md)
- [业务场景示例交付物总览（examples/README.md）](examples/README.md)
- [`business-opportunity-skill` 交付物规范与数据口径](references/deliverable-spec.md)
- [维度矩阵](references/dimension-matrix.md)
- [证据评分模型](references/evidence-scoring.md)
