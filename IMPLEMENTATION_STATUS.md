# AgentDU 实现状态

最后核对日期为 2026-11-29。G1 被测源码基线为 `c38cba7cccb3f3ba9b1de03b98d68ac1c0333078`，当时本地 `main` 与 `origin/main` 一致。G1 的 A–F 门槛均有证据并通过，详细结果见 [G1 验收记录](docs/desktop/g1-closeout-2026-11-29.md) 与 [测试记录](TESTING.md)。后续记录提交只更新文档和脱敏证据，不变更被测运行时代码。

状态枚举使用 `PASS`、`CONDITIONAL PASS`、`FAIL`、`NOT VERIFIED` 与 `BLOCKED`。

## 阶段状态

| 阶段 | 状态 | 当前证据与未完成项 |
| --- | --- | --- |
| G0 仓库审计与基线 | CONDITIONAL PASS | 当前代码、分支、远端和测试基线已核对。真实 Provider 工作流与隔离 profile 未修改验收仍未通过。 |
| G1 桌面基础能力稳定化 | PASS | A–F 全部通过。源码基线 Python 105 项、Desktop 19 项、TypeScript 检查、Electron 构建、AppContainer 验证、最新重建 NSIS 包隔离安装、Provider 安全和注入、Main/Host 崩溃恢复、真实 Responses 请求、跨文件编程、UI 取消与后续恢复均有证据。最新安装包应用载荷与已做崩溃和编程验证的载荷逐文件哈希一致。详见 2026-11-29 G1 报告。 |
| G2 多 Agent Runtime 集成 | NOT VERIFIED | G2 设计已完成二次审计并补足取消、Host 资源、Worker 权限与状态存储所有权契约。桌面 Host 尚未接入 `AutonomousCoordinator`。G1 已通过，G2 尚未开始。D2 独立验收状态仍以 D2 报告为准。 |
| G3 多 Agent 并行执行 | NOT VERIFIED | CLI 协调器有 Worker、依赖和隔离 Worktree 逻辑。桌面并行执行未验收。 |
| G4 桌面多 Agent 工作台 | NOT VERIFIED | 桌面 Agent、Worker、任务依赖、审批与集成审查界面未完整实现。 |
| G5 自主协作与独立验证 | NOT VERIFIED | 桌面端和真实 Provider 组合未通过自主委派、审核、整合与重新规划验收。 |
| G6 容错与长期运行 | NOT VERIFIED | Host 层受控任务恢复已有证据。真实模型故障、长任务、进程树资源限制和产品级恢复仍未完成。 |
| G7 扩展生态 | NOT VERIFIED | CLI 层已有 MCP、Skills 和插件。桌面产品生命周期集成未验收。 |
| G8 产品化与正式发布 | NOT VERIFIED | 正式签名发布、升级迁移、完整安全审查和真实项目验收未完成。 |

## 已核实实现

- Python `AgentRuntime` 管理模型工具循环、事件和 JSONL 会话。Provider 适配覆盖 OpenAI-compatible Chat Completions 与 Responses。
- CLI 的 `AutonomousCoordinator` 支持有界 Worker 调度、依赖、独立会话、结果验收和 Git 集成。
- Handoff 使用版本、owner、快照和验收证据。
- Desktop 使用 Electron、React、TypeScript 和独立 Python Host，通过版本化 JSONL 通信。
- Desktop Host 持久化主任务的 accepted、completed、failed、cancelled 与 interrupted 生命周期事件。Host 恢复扫描会话并恢复未终结任务，不重放不确定的模型或工具操作。
- Windows AppContainer 探针确认项目读写限制、loopback 网络限制和子进程限制。
- 当前源码安装包已在含空格路径下启动，进程映像指向安装目录中的 Embedded Python。隔离 profile 中的合成 Provider 档案、Runtime 配置与最近项目在重启后可见。

## G1 验收结果与范围

- 最新 NSIS 安装通过独立标记 userData 启动。正常关闭后重启恢复 Runtime、项目和会话，最终 Main 与 Host 均退出。原用户 profile 与 2026-11-28 清单有 1 个新增文件和 20 个内容哈希差异。记录中的差异写入时间早于最新隔离会话，来源未归因，本轮使用的 userData 路径与原 profile 分离。
- Provider 安全存储、默认档案切换、密钥更新与删除、Runtime 启动失败回滚、Renderer 密文边界和凭据清理均通过。
- 最新 NSIS 包应用载荷与已验证 Main/Host 崩溃恢复的安装载荷逐文件哈希一致。两类崩溃恢复证据单独记录。
- `/v1/models` 曾返回 Cloudflare 1010/HTTP 403。通过 AgentDU 凭据注入路径执行的真实 Responses API 请求返回 HTTP 200，随后模型在隔离安装版中完成跨文件编程和 4 项独立测试。GET 403 与 Responses POST 的结果分别保留。
- 最新隔离安装版 UI 中的真实长响应任务在部分正文流式显示时被取消，产生唯一 `task.cancelled`。同一会话后续请求成功，证明 Runtime 和 Provider 可继续工作。

G1 已完成。本记录不表示 D2 独立验收状态已改变，也不表示 G2 已开始。
