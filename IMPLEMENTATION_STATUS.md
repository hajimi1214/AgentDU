# AgentDU 实现状态

最后核对日期为 2026-11-30。G1 被测源码基线为 `c38cba7cccb3f3ba9b1de03b98d68ac1c0333078`，当时本地 `main` 与 `origin/main` 一致。G1 的 A–F 门槛均有证据并通过，详细结果见 [G1 验收记录](docs/desktop/g1-closeout-2026-11-29.md) 与 [测试记录](TESTING.md)。D2/G0 遗留收尾结论见 [D2/G0 收尾报告](docs/desktop/d2-closeout-2026-11-29.md)。

状态枚举使用 `PASS`、`CONDITIONAL PASS`、`FAIL`、`NOT VERIFIED` 与 `BLOCKED`。

## 阶段状态

| 阶段 | 状态 | 当前证据与未完成项 |
| --- | --- | --- |
| G0 仓库审计与基线 | CONDITIONAL PASS | 当前代码、分支、远端、测试基线、真实 Provider 工作流及隔离 profile 验收均有证据。原用户 profile 相对 2026-11-28 清单的 1 个新增文件和 20 个哈希差异早于本轮隔离验收，历史来源未归因。本轮隔离 profile 验收没有修改源 profile，详见 D2/G0 收尾报告。 |
| G1 桌面基础能力稳定化 | PASS | A–F 全部通过。源码基线 Python 105 项、Desktop 19 项、TypeScript 检查、Electron 构建、AppContainer 验证、最新重建 NSIS 包隔离安装、Provider 安全和注入、Main/Host 崩溃恢复、真实 Responses 请求、跨文件编程、UI 取消与后续恢复均有证据。最新安装包应用载荷与已做崩溃和编程验证的载荷逐文件哈希一致。详见 2026-11-29 G1 报告。 |
| D2 单模型桌面编程工作台 | PASS | 独立验收通过。真实 Provider 跨文件任务、测试与 Diff、流式取消后继续请求、真实模型任务崩溃恢复、已有模型会话重启恢复及最新 NSIS 隔离启动均有证据，详见 D2/G0 收尾报告。 |
| G2 多 Agent Runtime 集成 | NOT VERIFIED | Desktop Host 本地 Provider 夹具覆盖咨询与编码 Worker、隔离 Worktree、Diff 审查、权限验收、集成、恢复和崩溃中断。2026-11-30 修复嵌入式 Python 项目模块导入与 AppContainer 测试超时，全量 Python 114/114、Desktop 19/19、生产构建和探针通过，最新 NSIS 包及包内 Host 冒烟通过。真实 Provider 桌面 Main→Worker 编程与集成仍未验证。GitHub Actions #16 在 NSIS 步骤失败；#17 在本机已修复的诊断回归步骤因残留 `$LASTEXITCODE` 失败，详情见 [D2/G0 当前 HEAD 复核](docs/desktop/d2-g0-reaudit-2026-11-30.md)。新托管 Runner 复验待推送后进行。Renderer 多 Agent 监督界面属于 G4。详见 [G2 进展报告](docs/desktop/g2-runtime-progress-2026-11-29.md)。 |
| G3 多 Agent 并行执行 | NOT VERIFIED | CLI 协调器有 Worker、依赖和隔离 Worktree 逻辑。桌面并行执行未验收。 |
| G4 桌面多 Agent 工作台 | NOT VERIFIED | 桌面 Agent、Worker、任务依赖、审批与集成审查界面未完整实现。 |
| G5 自主协作与独立验证 | NOT VERIFIED | 桌面端和真实 Provider 组合未通过自主委派、审核、整合与重新规划验收。 |
| G6 容错与长期运行 | NOT VERIFIED | Host 层受控任务恢复已有证据。真实模型故障、长任务、进程树资源限制和产品级恢复仍未完成。 |
| G7 扩展生态 | NOT VERIFIED | CLI 层已有 MCP、Skills 和插件。桌面产品生命周期集成未验收。 |
| G8 产品化与正式发布 | NOT VERIFIED | 正式签名发布、升级迁移、完整安全审查和真实项目验收未完成。 |

## 2026-11-30 运行时复核基线

本轮 Runtime 与 Desktop 测试基线为 `d5bb24c184a1fc1bd210a2fedbad99a34c353beb`。内嵌 Runtime 全量测试 114/114、Desktop 19/19、本机 NSIS 构建、包内 Host 协议冒烟及 AppContainer 项目模块导入通过。GitHub Actions #16 在 NSIS 步骤失败，具体原因 **NOT VERIFIED**。后续提交 `5f06a0a79b326b948d4e93633917a184c66467ae` 为 NSIS 失败增加 stdout 和 artifact 诊断，但 Actions #17 在诊断回归步骤中失败。根因是测试留下非零 `$LASTEXITCODE`，本机已按 Actions dot-source 包装复验修复，等待新托管 Runner 验证。D2 的历史独立验收结论保留为 PASS，当前源码的真实 Provider 桌面端到端回归为 NOT VERIFIED。G0 保持 CONDITIONAL PASS，G2 保持 NOT VERIFIED。完整证据见 [D2/G0 当前 HEAD 复核](docs/desktop/d2-g0-reaudit-2026-11-30.md)。

## 已核实实现

- Python `AgentRuntime` 管理模型工具循环、事件和 JSONL 会话。Provider 适配覆盖 OpenAI-compatible Chat Completions 与 Responses。
- CLI 的 `AutonomousCoordinator` 支持有界 Worker 调度、依赖、独立会话、结果验收和 Git 集成。
- Handoff 使用版本、owner、快照和验收证据。
- Desktop 使用 Electron、React、TypeScript 和独立 Python Host，通过版本化 JSONL 通信。
- Desktop Host 持久化主任务的 accepted、completed、failed、cancelled 与 interrupted 生命周期事件。Host 恢复扫描会话并恢复未终结任务，不重放不确定的模型或工具操作。
- Desktop Host 已接入 `AutonomousCoordinator`。Host 内共享 `TaskStateRegistry`、Worker 独立 session 和任务权限身份、父 session 进度事件、Worker 任务查询和取消 API，以及活动 Worker Host 崩溃后恢复为 `interrupted` 且不重放请求的路径均有本机自动化测试。新增的本地 Provider 夹具闭环测试覆盖 Worker 隔离 Worktree 变更、Main 读取 Diff、AppContainer 验收及集成。G2 尚未通过真实 Provider 桌面编程验收。
- Windows AppContainer 探针确认项目读写限制、loopback 网络限制和子进程限制。
- 当前源码安装包已在含空格路径下启动，进程映像指向安装目录中的 Embedded Python。隔离 profile 中的合成 Provider 档案、Runtime 配置与最近项目在重启后可见。

## G1 验收结果与范围

- 最新 NSIS 安装通过独立标记 userData 启动。正常关闭后重启恢复 Runtime、项目和会话，最终 Main 与 Host 均退出。原用户 profile 与 2026-11-28 清单有 1 个新增文件和 20 个内容哈希差异。记录中的差异写入时间早于最新隔离会话，来源未归因，本轮使用的 userData 路径与原 profile 分离。
- Provider 安全存储、默认档案切换、密钥更新与删除、Runtime 启动失败回滚、Renderer 密文边界和凭据清理均通过。
- 最新 NSIS 包应用载荷与已验证 Main/Host 崩溃恢复的安装载荷逐文件哈希一致。两类崩溃恢复证据单独记录。
- `/v1/models` 曾返回 Cloudflare 1010/HTTP 403。通过 AgentDU 凭据注入路径执行的真实 Responses API 请求返回 HTTP 200，随后模型在隔离安装版中完成跨文件编程和 4 项独立测试。GET 403 与 Responses POST 的结果分别保留。
- 最新隔离安装版 UI 中的真实长响应任务在部分正文流式显示时被取消，产生唯一 `task.cancelled`。同一会话后续请求成功，证明 Runtime 和 Provider 可继续工作。

G1 已完成。本节仅记录 G1 范围，不代替其他阶段的验收结论。当前 D2 为 PASS、G0 为 CONDITIONAL PASS，G2 为 NOT VERIFIED。
