# 企业多维商机洞察与信号识别（business-opportunity-skill）

跨工商、经营、招投标、资讯舆情、上云消费与招聘六类公开数据的多域商机分析工具，帮助 B2B 销售与售前团队梳理目标企业的扩张与采购信号，输出交互式 HTML 看板、多工作表 Excel 跟进台账、Markdown 摘要速报与结构化 `data.json`。

## 一句话安装

```bash
pip install -r business-opportunity-skill/requirements.txt
# （可选）配置远程多域服务地址与专属令牌；未配置时自动连接本地 handaas-mcp-server
export ENTERPRISE_MCP_URL="https://mcp.handaas.com/enterprise/enterprise_bigdata"
export ENTERPRISE_OPERATION_MCP_URL="https://mcp.handaas.com/enterprise_operation/operation_bigdata"
export BIDDING_MCP_URL="https://mcp.handaas.com/bidding/bidding_bigdata"
export NEWS_MCP_URL="https://mcp.handaas.com/news/news_bigdata"
export CLOUDMIGRATION_MCP_URL="https://mcp.handaas.com/cloudmigration/cloudmigration_bigdata"
export RECRUITMENT_MCP_URL="https://mcp.handaas.com/recruitment/recruitment_bigdata"
export BUSINESS_OPPORTUNITY_MCP_TOKEN="<你的专属令牌>"
# 若各域使用独立令牌，也可分别设置 ENTERPRISE_MCP_TOKEN 等对应环境变量
```

> **令牌安全提示**：专属 `BUSINESS_OPPORTUNITY_MCP_TOKEN` 及各域 `*_MCP_TOKEN` 由你妥善保管，仅通过受控环境变量或客户端密钥设置注入，**切勿提交到 Git 代码仓库、写入 URL、日志或对话记录中**；如发生泄露请立即轮换。

## 快速上手

### 1. 离线样例验通（不消耗接口额度）

`--dry-run` 仅使用内置示例数据验证全套输出，不调用真实数据接口：

```bash
python3 business-opportunity-skill/scripts/collect_data.py \
  --enterprise "示例科技有限公司" \
  --dry-run \
  --output-dir business-opportunity-skill/output/dry_demo \
  --build
```

### 2. 真实企业多域商机分析（含可选 PDF）

```bash
python3 business-opportunity-skill/scripts/collect_data.py \
  --enterprise "<企业全称>" \
  --max-pages 1 \
  --output-dir business-opportunity-skill/output/case1 \
  --build --pdf

# 基于已有 data.json 重编译并执行质量复检
python3 business-opportunity-skill/scripts/build_deliverables.py \
  --input business-opportunity-skill/output/case1/data.json \
  --output-dir business-opportunity-skill/output/case1 \
  --pdf

python3 business-opportunity-skill/scripts/verify_gate.py --dir business-opportunity-skill/output/case1
```

## 交付物清单

| 文件 | 用途 |
| --- | --- |
| `B2B商机信号交互看板_<主体>.html` | 离线交互式商机看板（内嵌 SVG 图表，支持浏览器 A4 打印） |
| `B2B商机线索与跟进CRM台账_<主体>.xlsx` | 5–6 工作表 Excel 台账（采购/中标分列、扩张信号、切入视角与跟进表） |
| `商机洞察速报_<主体>.md` / `B2B商机跟进速报_<主体>.md` | 精简 Markdown 摘要速报 |
| `data.json` | 清洗后的结构化多域数据与 `quality_report` |
| `B2B商机信号交互看板_<主体>.pdf` | 传入 `--pdf` 时导出的 A4 PDF |
