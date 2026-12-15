# 易合成 AIPHACAS 化学研发助手（Antigravity 原生插件包）

连接易合成 AIPHACAS 化学研发平台，提供化合物身份解析、一站式概览、市场可得性与参考报价、反应条件检索及逆合成路线分析。

- 远程 MCP 服务地址：`https://mcp.aiphacas.com/mcp`
- 直达 Token 生成页：https://agent.aiphacas.com/mcp-token?agent=antigravity
- 接入与 Token 文档：https://agent.aiphacas.com/docs/mcp-connect
- 官方仓库：https://github.com/aiphacas/agent-plugins
- 平台首页：https://agent.aiphacas.com
- 版本：`1.2.0`

## 安装与接入步骤

1) 将 `aiphacas-chem-antigravity.zip` 解压为 `aiphacas-chem-rd/`，放到 `~/.gemini/config/plugins/`（全局）或 `.agents/plugins/`（工作区）。
2) Antigravity 会自动发现 `plugin.json`、`mcp_config.json`、`skills/`、`agents/` 与 `rules/AGENTS.md`。
3) 首次连接 `https://mcp.aiphacas.com/mcp` 按提示完成易合成账号 OAuth 登录即可使用；如需手动 Token 可直达 `https://agent.aiphacas.com/mcp-token?agent=antigravity`。

## 包含能力（7 个只读与受控计算 MCP 工具）

1) `resolve_compound`：CAS / SMILES / InChIKey / 中英文名身份确认
2) `get_compound_overview`：化合物基础信息、结构与报价一站式概览
3) `check_catalog`：市场现货可得性与精选参考报价
4) `search_reactions`：反应条件记录检索
5) `submit_reaction_search`：发起反应搜索或反应式模板检索
6) `submit_retrosynthesis`：发起逆合成路线分析
7) `fetch_retrosynthesis`：读取逆合成候选路线、合成树与 AI 四项评分

## 安全与合规声明

- 当前插件仅开放只读查询与受控计算能力，不含下单、退款、改库存或写实验记录等任何业务写操作。
- 受管制化学品（剧毒/易制毒/易制爆）由服务端强制拦截，依法不提供合成路线。
- 逆合成路线与评分由算法生成，仅用于辅助评估，不替代实验验证与专业判断。
