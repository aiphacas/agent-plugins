# 易合成 AIPHACAS · 跨平台化学研发 Agent 插件库

[![Website](https://img.shields.io/badge/ChemAgent-agent.aiphacas.com-3E63DD?style=flat-square)](https://agent.aiphacas.com)
[![MCP](https://img.shields.io/badge/MCP-Streamable_HTTP_%2B_OAuth_2.1-18794E?style=flat-square)](https://agent.aiphacas.com/docs/mcp-connect)
[![Spec](https://img.shields.io/badge/Standard-Agent_Plugins_1.0.0-1f2430?style=flat-square)](https://agent-plugins.org)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue?style=flat-square)](./LICENSE)

本仓库由 [易合成 AIPHACAS](https://github.com/aiphacas) 官方维护，将 ChemAgent 的专业化学研发能力（远程 MCP 服务 + 化学研发专家 Agent + 标准 `SKILL.md` + 常驻防幻觉规则）封装为跨平台插件包，支持在以下主流 AI Agent 平台中上传、安装或连接调用：

- WorkBuddy
- OpenAI Codex（Codex UI 创建插件 / Codex CLI）
- Claude（Claude Code / Claude Cowork / Claude Desktop / claude.ai）
- Antigravity（AGY CLI / Antigravity IDE）
- 豆包工作 / 豆包开放平台
- 千问工作 / 千问办公（QwenWork）

---

## 一、统一远程 MCP 服务地址

所有支持远程 Streamable HTTP MCP 的客户端均可直接连接：

```text
https://mcp.aiphacas.com/mcp
```

- 鉴权方式一（推荐）：标准 MCP OAuth 2.1（PKCE S256 / CIMD / 动态注册），WorkBuddy、Claude、Codex、Antigravity、豆包工作等客户端连接时会自动拉起浏览器完成登录授权，无需手动复制密钥。
- 鉴权方式二（兼容手动凭证 · 支持按平台直达）：前往 [https://agent.aiphacas.com/mcp-token](https://agent.aiphacas.com/mcp-token) 生成 API Token（支持带平台参数直达，如 `?agent=workbuddy`、`?agent=claude`、`?agent=codex`、`?agent=antigravity`、`?agent=doubao`、`?agent=qwen`，登录后自动选中对应平台并提供一键复制即用配置）。
- 详细接入文档：[https://agent.aiphacas.com/docs/mcp-connect](https://agent.aiphacas.com/docs/mcp-connect)

---

## 二、各平台插件包与安装指南

可直接前往本仓库 [Releases 页面](https://github.com/aiphacas/agent-plugins/releases) 或 `dist/` 目录下载对应平台的 `.zip` 压缩包，也可直接引用 `plugins/` 下展开的标准插件目录：

| 平台 | 插件目录 / 压缩包 | 规范格式 | 安装方式 |
| :--- | :--- | :--- | :--- |
| WorkBuddy | `plugins/workbuddy` · `dist/aiphacas-chem-workbuddy.zip` | `.codebuddy-plugin/plugin.json` + `.mcp.json` | 导入专家包 `.zip`，连接时自动走 OAuth 或粘贴 API Token |
| OpenAI Codex | `plugins/codex` · `dist/aiphacas-chem-codex.zip` | Agent Plugins 1.0.0（根 `plugin.json` + `mcp.json` + `skills/`） | 在 Codex「创建插件」直接上传 `.zip`；或执行下方 CLI 命令 |
| Claude（Code / Cowork） | `plugins/claude` · `dist/aiphacas-chem-claude.zip` | `.claude-plugin/plugin.json` + `.mcp.json` | Cowork 直接上传 `.zip`；Claude Code 执行下方市场命令 |
| Antigravity | `plugins/antigravity` · `dist/aiphacas-chem-antigravity.zip` | `plugin.json` + `mcp_config.json` + `rules/AGENTS.md` | 解压至 `~/.gemini/config/plugins/aiphacas-chem-rd/` 或 `.agents/plugins/` |
| 豆包工作 / 开放平台 | `plugins/doubao` · `dist/aiphacas-chem-doubao.zip` | 豆包标准协议插件（根 `plugin.json` + `extensions["com.doubao"]` + `mcp.json` + `skills/`） | 豆包工作客户端「插件 · 技能 → 上传插件」直接上传 `.zip`，连接时自动走标准 OAuth |
| 千问工作 / 千问办公 | `plugins/claude` / `plugins/skill-only` · `dist/aiphacas-chem-skill.zip` | 企业套件兼容 `.claude-plugin`；个人端纯 `SKILL.md` | 个人端「扩展 → 技能」传纯技能包 +「连接器」粘贴 MCP JSON |

### 常用命令行一键接入

Claude Code（直接把本仓库作为官方插件市场添加）：

```bash
/plugin marketplace add aiphacas/agent-plugins
/plugin install aiphacas-chem-rd@aiphacas
```

OpenAI Codex CLI：

```bash
codex mcp add aiphacas-chem-rd --url https://mcp.aiphacas.com/mcp
codex mcp login aiphacas-chem-rd
```

---

## 三、开放的 11 个专业化学研发 MCP 工具

当前对外开放只读查询与受控计算能力，不含下单、退款、改库存或写实验记录等任何业务写操作：

1) `resolve_compound`：按 CAS / SMILES / InChIKey / 中英文名确认权威化合物身份与标准 SMILES（多候选自动消歧）
2) `batch_resolve_compounds`：一次并发批量解析最多 15 个化合物身份与结构
3) `get_compound_overview`：一次性并行聚合基础物性、结构与市场报价概览
4) `analyze_molecules`：原生 RDKit 批量校验、分子式/精确分子量、R/S 手性中心、cLogP/TPSA、酸碱/保护基识别与后处理分离提示
5) `read_literature`：读取指定 DOI 文献或专利号的本地全文 PDF 正文与摘要（未收录新论文自动兜底公开学术摘要）
6) `check_catalog`：查询指定 CAS 的市场现货可得性与精选参考报价（附抓取时点）
7) `search_reactions`：检索文献反应条件（反应物 >> 产物、条件、产率、相似度、DOI）
8) `submit_reaction_search`：发起反应搜索或反应式模板检索（支持 `原料>>产物` 反应式 SMILES）
9) `submit_retrosynthesis`：基于目标分子标准 SMILES 发起逆合成路线规划（返回任务号与交互式直达链接）
10) `fetch_retrosynthesis`：读取逆合成候选路线、完整合成树及 AI 四项评分（支持断点续查）
11) `get_account_quota`：免费自检当前账号各项剩余调用额度与积分余额

安全与合规底线：
- 服务端内置 RDKit 语法校验、危化品目录核验与 SMARTS 拓扑子结构硬拦截，依法不对受管制化学品提供合成路线。
- 所有工具返回均带 `source`、`queried_at`、`trace_id`，便于专业数据溯源。
- 逆合成路线与评分由算法生成，仅用于辅助评估，不替代实验验证与专业判断。

---

## 四、仓库结构与本地构建

本仓库采用单一真相源（SSOT）架构，改动核心 Skill、Agent 或元数据后只需执行一次构建脚本即可同步产出全部 6 个平台目录与 `.zip` 包：

```text
.
├── .claude-plugin/marketplace.json   # Claude Code 官方插件市场索引
├── skills/aiphacas-chem-rd/SKILL.md  # 核心技能 SOP（单一真相源）
├── agents/                           # 化学研发专家角色定义
├── rules/AGENTS.md                   # 防 CAS/俗名幻觉与合规常驻规则
├── source/meta.json                  # 统一元数据与版本配置
├── assets/                           # 官方矢量与 PNG 图标
├── plugins/                          # 自动生成的 6 个平台展开目录
├── dist/                             # 自动生成的 6 个平台即用 .zip 与 manifest.json
└── scripts/build.py                  # 一键构建 + Agent Plugins 1.0.0 Schema 与脱敏校验脚本
```

本地重新构建与校验：

```bash
python scripts/build.py
python scripts/build.py --check
```

---

## 五、联系我们

- 官方平台：[https://agent.aiphacas.com](https://agent.aiphacas.com)
- 官网主页：[https://aiphacas.com](https://aiphacas.com)
- 技术支持：support@aiphacas.com
