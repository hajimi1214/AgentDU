# G2 Desktop Runtime 集成进展

复核日期为 2026-11-29。实现基线为 `d535f865f9bbeffa35151eca55e0249f1d21cb76`。当前结论为 **NOT VERIFIED**。

本轮完成 Desktop Host 与现有 `AutonomousCoordinator` 的首段集成。当前结果只证明本机 Provider 夹具下的 Host、Worker 和任务存储流程，不构成真实模型协作或 G2 验收通过证据。

## 已实现范围

- Provider-backed Desktop turn 可安装现有 `AutonomousCoordinator`。没有不同协作模型时保留单模型路径。
- Host 维护 `TaskStateRegistry`，同一 Host 内相同 workspace 和 session 使用共享的 `TaskStateStore`。协调器共享 Worker 并发和模型调用账本。
- Worker 使用单独 session、任务身份和权限策略。Worker 进度写入父 session 时间线，并提供任务列表、详情和取消 Host 请求及 Electron Preload API。
- 父任务取消只取消该父任务拥有的 Worker。排队 Worker 取消后会触发依赖重新检查，依赖其结果的任务转为 `blocked`。
- Worker 全部结束后，新主任务会按当前模型配置重建 Coordinator。活动 Worker 仍运行时，模型配置变化会被拒绝。
- Runtime 关闭时先取消活动 Worker，再关闭 Coordinator。已完成 Worker 记录可在 Host 重启后查询。
- Desktop Host 保留单个活动 Main turn 的限制。Worker 可在其父 turn 返回后继续运行。

## 自动化验证

| 验证 | 结果 | 证据 |
| --- | --- | --- |
| Python 全量测试，含内嵌 Python AppContainer 测试 | PASS，111 项 | [Python 测试日志](evidence/g2-python-tests-2026-11-29.log) |
| Desktop 测试 | PASS，19 项 | [Desktop 测试日志](evidence/g2-desktop-tests-2026-11-29.log) |
| TypeScript 检查和 Electron 生产构建 | PASS | [Desktop 构建日志](evidence/g2-desktop-build-2026-11-29.log) |
| Windows AppContainer 探针 | PASS，项目文件访问、loopback 和子进程边界均有实际结果 | [AppContainer 日志](evidence/g2-appcontainer-probe-2026-11-29.log) |
| 当前源码 NSIS 包与内嵌 Host | PASS，25 个 Runtime 源文件哈希匹配。受限 PATH 下使用隔离 userData 完成 JSONL 初始化、工作区打开、健康检查与正常关闭 | [包与 Host 记录](evidence/g2-packaged-host-smoke-2026-11-29.json)和[Host 日志](evidence/g2-packaged-host-smoke-2026-11-29.log) |
| Desktop Host Worker 流程 | PASS，本地 HTTP Provider 夹具完成咨询 Worker、父 session 事件、任务读取、配置刷新、取消和 Host 重启读取 | 见 `test_desktop_host_installs_coordinator_and_persists_worker_events` |
| Worker 取消和依赖状态 | PASS，覆盖运行、排队、父任务 owner 和取消后依赖阻断 | 见 `test_worker_cancellation_persists_running_and_queued_terminal_states` 与 `test_queued_cancellation_blocks_dependents_and_respects_parent_owner` |

自动化 Provider 夹具只验证协议和控制流。测试没有发送真实 Provider 请求，也没有让 Worker 修改代码。

## 未通过或未验证的 G2 门槛

| 验收项 | 状态 | 缺少的证据 |
| --- | --- | --- |
| 真实 Provider 的桌面 Main 委派 Worker | NOT VERIFIED | 隔离配置当前仅有一个可用模型档案，尚无第二个不同模型身份。 |
| Worker 生成实际代码变更，Main 获取并验证结果 | NOT VERIFIED | 本轮 Worker 是咨询任务，没有文件变更、Worktree Diff、验收命令或集成记录。 |
| Main 与 Worker 使用不同真实 Provider | NOT VERIFIED | 没有使用第二个真实 Provider。 |
| 活动 Worker 遇到 Host 崩溃后的恢复处理 | NOT VERIFIED | 已验证正常关闭和终态记录读取，没有注入活动 Worker 崩溃。 |
| Renderer 多 Agent 任务界面 | NOT IMPLEMENTED | 本轮只加入 Main/Preload IPC API，Renderer 尚无 Worker 卡片、审批、Diff 或集成视图。该界面属于后续桌面工作。 |
| 跨 Host 进程的 TaskStateStore 所有权 | NOT VERIFIED | Registry 只在单个 Host 进程内保证唯一 Store，没有实现跨进程文件锁或多 Host 租约。 |

由于当前隔离 Provider 档案没有第二个模型身份，本轮没有改写凭据档案，也没有发起额外模型请求。真实 Worker 编程和结果验收仍是 G2 的关键准入项。

## CI 结果

远端 GitHub Actions 运行 `46219715049` 在 Python 测试步骤失败。公开页面只展示退出码，日志读取受匿名 API 限流和 Windows 浏览器自动审查限制。运行 `46230971729` 在安装包构建步骤失败，拆分后的运行 `46232530680` 确认失败发生在内嵌 Python Runtime 准备步骤。本机同一源码的 NSIS 构建和打包 Host 冒烟测试通过，Python.org 上的 Runtime 包 SHA-256 匹配项目预期。下载脚本现增加三次有限重试、超时、失败残片清理和明确错误输出。CI 使用独立 `release/ci` 输出路径，并在打包后通过内嵌 Runtime 执行全量 Python 套件。新的远端结果待验证，本机全量 Python 套件为 111/111 通过。

## 后续 G2 验收条件

1. 在隔离 profile 中使用获授权的第二个模型身份，记录真实模型调用、Token 和费用可用性。
2. 通过桌面 Host 完成一个有限范围的 Worker 编程任务，并证明 Main 收到 Worker 结果。
3. 让 Main 对真实 Diff 执行独立验收，记录基线 SHA、结果 SHA、测试退出码和集成决定。
4. 对活动 Worker 执行 Host 崩溃注入，确认任务恢复为 `interrupted`，且不会重放模型或工具副作用。
5. 检查新的 GitHub Actions 运行结果。只有实际运行通过才能记录 CI PASS。

G2 保持 **NOT VERIFIED**，本报告不授权进入 G3。

当前 NSIS 安装器生成于 `desktop/release/g2-runtime-integration-2026-11-29/AgentDU-Setup-0.1.0-x64.exe`。该构建未配置代码签名证书。SHA-256 和 Host 冒烟证据记录于上述 JSON 文件。
