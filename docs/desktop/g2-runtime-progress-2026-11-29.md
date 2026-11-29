# G2 Desktop Runtime 集成进展

复核日期为 2026-11-29。Runtime 集成首段基线为 `d535f865f9bbeffa35151eca55e0249f1d21cb76`，CI 缓存修复基线为 `a0526cafe3e50d9783c8540665982ade7c5a5a31`。当前结论为 **NOT VERIFIED**。

本轮完成 Desktop Host 与现有 `AutonomousCoordinator` 的首段集成。当前结果只证明本机 Provider 夹具下的 Host、Worker 和任务存储流程，不构成真实模型协作或 G2 验收通过证据。

## 已实现范围

- Provider-backed Desktop turn 可安装现有 `AutonomousCoordinator`。没有不同协作模型时保留单模型路径。
- Host 维护 `TaskStateRegistry`，同一 Host 内相同 workspace 和 session 使用共享的 `TaskStateStore`。协调器共享 Worker 并发和模型调用账本。
- Worker 使用单独 session、任务身份和权限策略。Worker 进度写入父 session 时间线，并提供任务列表、详情和取消 Host 请求及 Electron Preload API。
- 父任务取消只取消该父任务拥有的 Worker。排队 Worker 取消后会触发依赖重新检查，依赖其结果的任务转为 `blocked`。
- Worker 全部结束后，新主任务会按当前模型配置重建 Coordinator。活动 Worker 仍运行时，模型配置变化会被拒绝。
- Runtime 关闭时先取消活动 Worker，再关闭 Coordinator。已完成 Worker 记录可在 Host 重启后查询。
- Desktop Host 保留单个活动 Main turn 的限制。Worker 可在其父 turn 返回后继续运行。
- Host 崩溃时运行中的 Worker 持久记录在重启查询后转为 `interrupted`。重复查询保持同一状态版本，不自动重发 Provider 请求，详见[Worker 崩溃恢复证据](evidence/g2-worker-host-crash-recovery-2026-11-29.json)。

## 自动化验证

| 验证 | 结果 | 证据 |
| --- | --- | --- |
| Python 全量测试，含内嵌 Python AppContainer 测试 | 历史首轮 PASS，111 项 | [首轮 Python 测试日志](evidence/g2-python-tests-2026-11-29.log) |
| Desktop 测试 | PASS，19 项 | [Desktop 测试日志](evidence/g2-desktop-tests-2026-11-29.log) |
| TypeScript 检查和 Electron 生产构建 | PASS | [Desktop 构建日志](evidence/g2-desktop-build-2026-11-29.log) |
| Windows AppContainer 探针 | PASS，项目文件访问、loopback 和子进程边界均有实际结果 | [AppContainer 日志](evidence/g2-appcontainer-probe-2026-11-29.log) |
| 当前源码 NSIS 包与内嵌 Host | PASS，25 个 Runtime 源文件哈希匹配。受限 PATH 下使用隔离 userData 完成 JSONL 初始化、工作区打开、健康检查与正常关闭 | [包与 Host 记录](evidence/g2-packaged-host-smoke-2026-11-29.json)和[Host 日志](evidence/g2-packaged-host-smoke-2026-11-29.log) |
| Desktop Host Worker 流程 | PASS，本地 HTTP Provider 夹具完成咨询 Worker、父 session 事件、任务读取、配置刷新、取消和 Host 重启读取 | 见 `test_desktop_host_installs_coordinator_and_persists_worker_events` |
| Worker 取消和依赖状态 | PASS，覆盖运行、排队、父任务 owner 和取消后依赖阻断 | 见 `test_worker_cancellation_persists_running_and_queued_terminal_states` 与 `test_queued_cancellation_blocks_dependents_and_respects_parent_owner` |
| 活动 Worker Host 崩溃恢复 | PASS，Host 被强制终止后任务转为 `interrupted`，重复读取不重放 Worker 模型请求，并幂等补写父 Session 的恢复事件 | [崩溃恢复记录](evidence/g2-worker-host-crash-recovery-2026-11-29.json)、[Host 恢复事件测试](evidence/g2-worker-crash-event-host-test-2026-11-29.log)和[状态存储恢复测试](evidence/g2-worker-state-recovery-test-2026-11-29.log)，本地 Provider 夹具 |
| 最新 Python 全量复测 | PASS，112 项运行，110 项通过，2 项系统 Python ACL 跳过 | [正常 Windows 用户上下文日志](evidence/g2-python-tests-user-context-2026-11-29.log) |
| Worker 恢复事件修复后的 Desktop 回归 | PASS，19 项 | [Desktop 测试日志](evidence/g2-desktop-tests-post-worker-event-recovery-2026-11-29.log) |
| Worker 恢复事件修复后的生产构建 | PASS，TypeScript 检查、Renderer 和 Electron 构建 | [Desktop 构建日志](evidence/g2-desktop-build-post-worker-event-recovery-2026-11-29.log) |
| 恢复事件修复后的 Windows unpacked 包 | 已构建，尚未完成窗口级验收 | [构建清单](evidence/g2-worker-event-recovery-build-2026-11-29.json)。启动过的较早隔离包 Host 在线，但本轮 Computer Use 未获 AgentDU 窗口控制授权，没有通过界面打开项目或发送模型请求。 |
| 新 unpacked 包内嵌 Python Host 回归 | PASS，25 项 | [打包 Runtime Host 测试](evidence/g2-packaged-runtime-host-tests-2026-11-29.log)。测试进程使用新包内 Python 3.14.10 启动 Host，覆盖协议、Worker 持久化与崩溃事件恢复。 |
| 内嵌 Python AppContainer 专项复测 | 2 项 PASS，2 项因 Runtime ACL 跳过 | [复测日志](evidence/g2-appcontainer-bundled-runtime-post-worker-recovery-2026-11-29.log)。G1 有独立打包 Runtime 的 4/4 通过证据。 |
| 损坏缓存恢复后 AppContainer 专项复测 | PASS，4/4 | [复测日志](evidence/g2-appcontainer-post-corrupt-cache-recovery-2026-11-29.log)。使用 `desktop/build/runtime/python` 中刚由缓存恢复脚本准备的 Runtime，四项均通过。 |

自动化 Provider 夹具只验证协议和控制流。测试没有发送真实 Provider 请求，也没有让 Worker 修改代码。

## 未通过或未验证的 G2 门槛

| 验收项 | 状态 | 缺少的证据 |
| --- | --- | --- |
| 真实 Provider 的桌面 Main 委派 Worker | NOT VERIFIED | 隔离配置当前仅有一个可用模型档案，尚无第二个不同模型身份。 |
| Worker 生成实际代码变更，Main 获取并验证结果 | NOT VERIFIED | 本轮 Worker 是咨询任务，没有文件变更、Worktree Diff、验收命令或集成记录。 |
| Main 与 Worker 使用不同真实 Provider | NOT VERIFIED | 没有使用第二个真实 Provider。 |
| 活动 Worker 遇到 Host 崩溃后的恢复处理 | 自动化夹具 PASS，真实 Provider 场景 NOT VERIFIED | 本地 HTTP Provider 故障注入已验证任务恢复、父 Session 终态事件和不重放。尚无真实 Provider Worker 崩溃恢复记录。 |
| Renderer 多 Agent 任务界面 | NOT IMPLEMENTED | 本轮只加入 Main/Preload IPC API，Renderer 尚无 Worker 卡片、审批、Diff 或集成视图。该界面属于后续桌面工作。 |
| 跨 Host 进程的 TaskStateStore 所有权 | NOT VERIFIED | Registry 只在单个 Host 进程内保证唯一 Store，没有实现跨进程文件锁或多 Host 租约。 |

隔离 profile 副本现在包含 `OpenAI / gpt-6.2-astra` 与 `OpenAIWorker / gpt-6.1-sol` 两个配置，两个加密凭据副本来源相同。本轮启动了使用该 profile 的打包应用，Runtime Host 在线，但 Computer Use 未获 AgentDU 窗口控制授权，因此没有打开测试项目或发送真实模型请求，也没有读取或写出凭据值。真实 Worker 编程、Main 验收和结果集成仍是 G2 的关键准入项。

## CI 结果

远端 GitHub Actions 运行 `46219715049` 在 Python 测试步骤失败。公开页面只展示退出码，日志读取受匿名 API 限流和登录状态限制。运行 `46230971729` 在安装包构建步骤失败，拆分后的运行 `46232530680` 确认失败发生在内嵌 Python Runtime 准备步骤。本机同一源码的 NSIS 构建和打包 Host 冒烟测试通过，Python.org 上的 Runtime 包 SHA-256 匹配项目预期。`3f06eb3` 加入下载重试后，运行 `46233379755` 仍在相同步骤失败。失败页面未公开具体异常，本轮无法确认远端失败根因。

本机复核发现准备脚本只在缓存文件不存在时下载。若已有缓存损坏，脚本会直接进入摘要校验并退出，重试分支不会运行。脚本现先校验缓存 SHA-256，丢弃不匹配缓存，并在每次下载后立即校验摘要。下载错误和摘要不匹配均进入三次有限重试，超时、失败残片清理和明确错误输出继续保留。该改动修复了缓存及下载结果的可恢复性，但不能单独证明它就是 GitHub Runner 上此次失败的原因。

2026-11-29 本机按 CI 步骤注入了损坏的 Python Runtime ZIP 缓存。准备脚本识别错误摘要、删除缓存、首轮重新下载，并验证期望 SHA-256 与 Python Host 导入，结果 PASS。[运行日志](evidence/g2-runtime-corrupt-cache-recovery-2026-11-29.log)和[机器可读记录](evidence/g2-runtime-cache-recovery-local-2026-11-29.json)保存了实际摘要。该本地结果不替代 GitHub-hosted Runner 的运行结果。

本轮在同一源码上运行 PowerShell Runtime 准备脚本，使用 SHA-256 为 `90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159` 的 Python 3.14.10 Runtime 完成准备与 Host 导入检查。Python 全量测试 111/111 通过，Desktop 测试 19/19 通过，TypeScript/Electron 构建及 Windows AppContainer 探针通过。Windows NSIS 安装包构建成功，SHA-256 为 `E3A0A3AEF1620FC7DF2491AF829E2BFD4157301D5588C911DB8CC8658C25B17E`。各项本机日志见本目录下 `g2-*-post-runtime-prep-fix-2026-11-29.log`。本地成功不能替代远端运行结果。对故意损坏缓存的端到端故障注入未执行，因此重试恢复分支仍需验证。

为验证缓存恢复分支，Windows CI 新增步骤在临时 Runner 工作区写入无效 Python Runtime 缓存，再执行 Runtime 准备脚本。本地同脚本故障注入通过。该检查尚未由新的可见远端运行确认，远端状态保持 NOT VERIFIED。既有机器可读准备记录见[Runtime 准备复测摘要](evidence/g2-runtime-prep-fix-2026-11-29.json)。

远端 CI 运行 `46233379755` 在 `Prepare embedded Python Runtime` 退出码 1。匿名 GitHub API 达到速率限制，运行页面要求登录后查看详细日志。提交 `a0526ca` 曾触发后续运行。本次复核尝试通过 GitHub 页面读取 CI 详情，被应用访问审批拦截，未改用其他方式。该提交及后续 Actions 的当前状态未核实，不记录为通过。后续需在允许的 GitHub 访问路径下检查失败步骤详情与最新运行。

## 后续 G2 验收条件

1. 在隔离 profile 中使用获授权的第二个模型身份，记录真实模型调用、Token 和费用可用性。
2. 通过桌面 Host 完成一个有限范围的 Worker 编程任务，并证明 Main 收到 Worker 结果。
3. 让 Main 对真实 Diff 执行独立验收，记录基线 SHA、结果 SHA、测试退出码和集成决定。
4. 对活动 Worker 执行 Host 崩溃注入，确认任务恢复为 `interrupted`，且不会重放模型或工具副作用。
5. 检查新的 GitHub Actions 运行结果。只有实际运行通过才能记录 CI PASS。

G2 保持 **NOT VERIFIED**，本报告不授权进入 G3。

当前 NSIS 安装器生成于 `desktop/release/g2-runtime-integration-2026-11-29/AgentDU-Setup-0.1.0-x64.exe`。该构建未配置代码签名证书。SHA-256 和 Host 冒烟证据记录于上述 JSON 文件。
