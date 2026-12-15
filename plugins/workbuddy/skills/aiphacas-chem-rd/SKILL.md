---
name: aiphacas-chem-rd
description: "易合成 AIPHACAS 化学研发 MCP 工具指南：化合物身份与结构查询、市场现货参考报价、文献反应条件检索与逆合成路线规划。"
metadata:
  display_name: "易合成化学研发助手"
  display_description: "连接易合成 AIPHACAS 平台，查询化合物身份与结构、市场参考报价、反应条件与逆合成路线。"
---

# AIPHACAS 化学研发工具使用指南

本技能指导你正确调用易合成 AIPHACAS 远程 MCP 服务（`https://mcp.aiphacas.com/mcp`）提供的 7 个专业化学工具。工具负责返回真实平台数据与计算任务结果，路由判断、消歧与合规表述由你把关。

能力边界：当前开放只读查询与受控计算任务（逆合成规划与反应条件检索），不含下单、加购、退款、库存修改、ELN 写入等任何业务写操作。

## 一、触发条件

| 应该调用工具 | 不应调用工具 |
| :--- | :--- |
| 查询某个具体化合物的身份、结构、分子式、SMILES | 问化学通识（例如什么是 SN2 反应） |
| 查询市场可得性、规格和参考报价 | 问实验具体放大操作或实验室安全规程 |
| 查询目标分子的逆合成或制备路线 | 仅要求解释已给出路线中某一步的反应机理 |
| 查询某目标分子或反应式的文献反应条件 | 闲聊或与化学无关的问题 |
| 按已有任务号查询逆合成或反应搜索进度（断点续查） | 用户要求取消、删除任务或执行下单/写库存 |

判据：需要平台真实数据时必须调工具；仅需通用化学知识时直接作答。拿不准时优先调工具，严禁编造平台数据。

防 CAS 与俗名幻觉铁律：
大模型权重对 CAS 纯数字编号及化学俗名没有精确结构记忆，极易混淆出错。
严禁在未调用 `resolve_compound` 的情况下，凭记忆推断任何 CAS 号或俗名对应的分子与 SMILES。
只要用户输入中包含 CAS 号或化合物名称，无论询问合成、反应还是性质，第一步必须无条件调用 `resolve_compound` 确认权威身份与标准 SMILES。

## 二、工具映射

### 1. `resolve_compound`（化合物身份确认 · 只读 · 同步）
- 输入：`query`（CAS / SMILES / InChIKey / 中英文俗名与商品名，任一）
- 输出：`matched`、`ambiguous`、`candidates[{ cas_number, name_cn, name_en, molecular_formula, molecular_weight, smiles, structure_image_url }]`
- 用途：所有专业任务的第一步；必须先拿到标准 SMILES 才能发起逆合成或反应检索。
- 约束：当 `matched` 为 `false` 或 `ambiguous` 为 `true` 时，必须列出候选项请用户确认，严禁自作主张挑选第一项。

### 2. `get_compound_overview`（一站式概览 · 只读 · 同步）
- 输入：`query`
- 输出：基础信息 + 结构 + 市场报价，一次并行聚合
- 约束：聚合多子系统，如 `partial` 为 `true` 需如实告知 `failed_sources` 缺了哪部分。

### 3. `check_catalog`（市场可得性与精选报价 · 只读 · 同步）
- 输入：`cas`，可选 `limit`（默认 5 条精选现货报价）
- 输出：商户列表、规格、纯度、价格、币种、现货状态、抓取时间 `quoted_at_fetched`、商品链接
- 约束：价格为抓取时点参考值而非最终成交价，回答必须附带抓取时间并提示以商户实际确认为准。

### 4. `search_reactions`（反应条件检索 · 同步/可选自动发起）
- 输入：`target_smiles`，可选 `task_id`、`auto_submit`（默认 `true`）
- 输出：反应记录（反应物 >> 产物）、条件、产率、相似度、DOI 或原始链接；若平台尚无该分子任务且 `auto_submit=true`，会自动发起任务并返回 `task_id` 与 `view_url`。
- 约束：已知 `task_id` 时直接按 `task_id` 查结果，不重复提交。

### 5. `submit_reaction_search`（发起反应搜索 · 异步计算）
- 输入：`target_smiles`（产物标准 SMILES，不接受 CAS），可选 `reactants_smiles`、`reaction_smiles`（如 `CCO.CC(=O)O>>CCOC(C)=O`）、`name`
- 输出：`task_id`、`eta_seconds`、`view_url`
- 约束：服务端具备 RDKit 语法校验、受管制物质拦截与限流；提交后必须告知用户 `task_id` 与浏览器直达链接 `view_url`。

### 6. `submit_retrosynthesis`（发起逆合成规划 · 异步计算）
- 输入：`smiles`（目标分子标准 SMILES，不接受 CAS 或俗名），可选 `name`、`depth`、`max_routes`（上限 10）
- 输出：`task_id`、`eta_seconds`、`view_url`
- 耗时：约 1–2 分钟
- 调用前必须满足：
  1) 用户询问逆合成、合成路线、怎么合成或制备方案；
  2) `smiles` 必须来自 `resolve_compound` 检索结果或经用户明确提供的合法 SMILES，严禁凭记忆脑补；
  3) 严禁主观臆断为“大宗原料”而跳过逆合成工具。
- 提交后立即反馈 `task_id` 与 `view_url`，便于用户在浏览器查看交互式合成树。

### 7. `fetch_retrosynthesis`（读取逆合成结果 · 轮询 / 断点续查）
- 输入：`task_id`，可选 `rank`（从 1 开始）或 `route_id`
- 输出：仅传 `task_id` 返回 `status`（`running`/`done`）、`view_url` 与候选路线列表；指定 `rank` 或 `route_id` 返回完整合成树与 AI 四项评分（可行性/安全/经济/创新）。
- 轮询规则：提交后等 30 秒首查，之后每 20 秒一次，最多 6 次（约 2.5 分钟）。超限后如实告知任务仍在后台计算，附上 `task_id` 与 `view_url`，严禁无限轮询或编造路线。
- 断点续查：当用户给出历史任务号（如“查任务 959 结果”）时，直接调用 `fetch_retrosynthesis(task_id=959)`，不得重新发起任务。

### 8. `batch_resolve_compounds`（批量化合物身份确认 · 只读 · 同步）
- 输入：`queries`（1~15 个 CAS / SMILES / 中英文名数组）
- 用途：批量核对多个原料/中间体/配方成分时一次并行解析，减少多次往返。

### 9. `get_account_quota`（账号额度与积分余额自检 · 只读 · 免费）
- 输入：无
- 用途：大批量发起检索或计算前可先查询剩余额度与积分余额，避免中途触发 `QUOTA_EXCEEDED`。

### 10. `analyze_molecules`（RDKit 批量分子校验与物性极性分析 · 只读 · 同步）
- 输入：`smiles` 或 `molecules`（最多 12 个）
- 输出：规范 SMILES、分子式、精确分子量、R/S 手性中心、cLogP、TPSA、酸碱/保护基官能团与后处理分离提示。

### 11. `read_literature`（文献与专利全文/摘要阅读 · 只读 · 同步）
- 输入：`doi` 或 `patent`（如 `CN113666883A`），可选 `max_chars`
- 输出：本地文献专利库 PDF 正文与摘要（未收录最新论文自动兜底公开学术摘要）。

## 三、标准任务 SOP

### A. 化合物身份确认
1) 调用 `resolve_compound`
2) 若 `ambiguous=true`，列出候选清单请用户确认
3) 输出结构标识卡并标注数据来源与查询时点

### B. 采购还是自合成（Buy or Make 决策）
1) `resolve_compound` 确认标准 CAS 与 SMILES
2) `check_catalog` 查现货可得性与参考报价
3) 若无现货、价格高或用户需要自制方案，转入流程 C
4) 输出对比结论：采购（规格/纯度/参考价）对比自合成（步数/起始原料可得性/评分）

### C. 逆合成 / 合成路线规划
1) `resolve_compound` 确认权威名称与标准 SMILES（严禁跳过）
2) 告知已解析的真实分子，调用 `submit_retrosynthesis` 提交任务
3) 向用户反馈 `task_id` 与 `view_url`
4) 按轮询规则调用 `fetch_retrosynthesis` 获取候选路线
5) 针对重点路线传入 `rank` 或 `route_id` 读取合成树与 AI 四项评分
6) 输出完整报告：结构标识 + 路线步骤 + 评分解释 + 免责声明 + Buy or Make 建议

### D. 反应条件参考
1) `resolve_compound` 获取产物标准 SMILES
2) 调用 `search_reactions`（如已自动发起或需指定反应式，结合 `submit_reaction_search`）
3) 按产率与相似度整理条件记录，附 DOI 或来源链接

## 四、异常处理规范

| 错误码 | 处理方式 |
| :--- | :--- |
| `NO_RESULT` | 明说未查到，给出可能原因（未收录或标识有误），不得凭常识冒充平台数据 |
| `INVALID_PARAM` | 说明参数非法（例如误把 CAS 当 SMILES 传入），改用 `resolve_compound` 获取标准结构后重试 |
| `TIMEOUT` | 说明任务仍在后台运行，提供 `task_id` 与 `view_url` 供浏览器查看 |
| `TOKEN_INVALID` | 将返回体中 `user_action` 的修复指引原样转告用户；如需新生成 API Token，引导其直接访问 `https://agent.aiphacas.com/mcp-token` |
| `QUOTA_EXCEEDED` | 如实告知限流或额度不足，不得改参数高频重试绕过 |
| `FORBIDDEN` | 受管制化学品（剧毒/易制毒/易制爆）或机构未开通权限，明确做合规说明，严禁提供合成路线 |

## 五、结果追溯与免责声明

- 每条平台数据均需保留可追溯信息：化合物标注来源「易查询」，报价标注商户与抓取时间，反应记录附 DOI，逆合成路线附 `view_url`。
- 只要输出涉及逆合成路线或评分，末尾必须附带免责声明：
  「以上路线与评分由算法生成，用于辅助评估，不替代实验验证与专业判断。」
- 严禁硬编码 Token 或密钥；严禁伪造未返回的数据。
