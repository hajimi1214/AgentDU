# G2 Desktop Runtime 集成进展

复核日期为 2026-11-30。Runtime 集成首段基线为 `d535f865f9bbeffa35151eca55e0249f1d21cb76`，CI 缓存修复基线为 `a0526cafe3e50d9783c8540665982ade7c5a5a31`。当前结论为 **NOT VERIFIED**。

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
| Desktop Host 编码 Worker 闭环 | PASS，本地 Provider 夹具驱动 Worker 在隔离 Worktree 写入文件，Main 读取真实 Diff，审批验收命令后集成，且主工作区只在集成后出现文件 | 见 `test_desktop_host_runs_implementation_worker_and_integrates_verified_result`，完整回归日志见[Python 测试日志](evidence/g2-python-tests-after-host-coding-worker-2026-11-29.log) |
| Worker 取消和依赖状态 | PASS，覆盖运行、排队、父任务 owner 和取消后依赖阻断 | 见 `test_worker_cancellation_persists_running_and_queued_terminal_states` 与 `test_queued_cancellation_blocks_dependents_and_respects_parent_owner` |
| 活动 Worker Host 崩溃恢复 | PASS，Host 被强制终止后任务转为 `interrupted`，重复读取不重放 Worker 模型请求，并幂等补写父 Session 的恢复事件 | [崩溃恢复记录](evidence/g2-worker-host-crash-recovery-2026-11-29.json)、[Host 恢复事件测试](evidence/g2-worker-crash-event-host-test-2026-11-29.log)和[状态存储恢复测试](evidence/g2-worker-state-recovery-test-2026-11-29.log)，本地 Provider 夹具 |
| 最新 Python 全量复测 | PASS，113 项运行，111 项通过，2 项因系统 Python 3.12.10 运行目录 ACL 无法临时授权而跳过。使用独立临时目录，在正常 Windows 用户上下文执行 | [本轮复测日志](evidence/g2-python-tests-after-appcontainer-cache-fix-2026-11-29.log) |
| Worker 恢复和集成修复后的 Desktop 回归 | PASS，19 项 | [Desktop 测试日志](evidence/g2-desktop-tests-post-worker-integration-fix-2026-11-29.log) |
| Worker 集成修复后的生产构建 | PASS，TypeScript 检查、Renderer 和 Electron 构建 | [Desktop 构建日志](evidence/g2-desktop-build-post-worker-integration-fix-2026-11-29.log) |
| 最新 Windows unpacked 包 | 已构建并由系统窗口清单确认正在运行，尚未完成窗口级验收。`AgentDU.exe` SHA-256 为 `495424C209458750BE43F66393E4012FA6DD30BC30F9B28E9B4C477AFCEDC457` | [Electron 构建日志](evidence/g2-electron-unpacked-build-2026-11-29.log)。用户已批准隔离 profile 启动和最多 6 次真实请求，但 Computer Use 在选取 AgentDU 窗口时返回 `Computer Use was not approved to use AgentDU`。尚未在桌面打开项目或发送请求。 |
| 最新 unpacked 包内嵌 Python Host 回归 | PASS，26 项 | [打包 Runtime Host 测试](evidence/g2-packaged-runtime-host-tests-after-cache-fix-2026-11-29.log)。测试进程使用最新包内 Python 3.14.10 启动 Host，覆盖协议、Worker 持久化与崩溃事件恢复。 |
| 内嵌 Python AppContainer 专项复测 | 2 项 PASS，2 项因 Runtime ACL 跳过 | [复测日志](evidence/g2-appcontainer-bundled-runtime-post-worker-recovery-2026-11-29.log)。G1 有独立打包 Runtime 的 4/4 通过证据。 |
| 损坏缓存恢复后 AppContainer 专项复测 | PASS，4/4 | [复测日志](evidence/g2-appcontainer-post-corrupt-cache-recovery-2026-11-29.log)。使用 `desktop/build/runtime/python` 中刚由缓存恢复脚本准备的 Runtime，四项均通过。 |

自动化 Provider 夹具不发送真实 Provider 请求。新增编码闭环测试在临时仓库中验证了 Worker 文件变更、隔离 Worktree Diff、Main 结果读取、权限审批、AppContainer 验收命令和结果集成，不作为真实 Provider 验收证据。

## 未通过或未验证的 G2 门槛

| 验收项 | 状态 | 缺少的证据 |
| --- | --- | --- |
| 真实 Provider 的桌面 Main 委派 Worker | NOT VERIFIED | 隔离 profile 配置了 Main `gpt-6.2-astra` 与 Worker `gpt-6.1-sol` 两个模型身份。真实桌面任务尚未执行。 |
| Worker 生成实际代码变更，Main 获取并验证结果 | NOT VERIFIED | 本地 Provider 夹具已有闭环证据。仍需真实桌面任务的文件变更、Diff、验收命令和集成记录。 |
| 跨 Provider 协作 | 未纳入 G2 准入 | 当前获批 profile 的两个模型使用同一 Provider endpoint。G2 验收聚焦真实 Worker 委派闭环，不要求跨 Provider；跨模型 Provider 差异仍需后续评估。 |
| 真实 Provider Worker 的崩溃恢复 | 尚未实测 | 本地 HTTP Provider 故障注入已验证恢复事件和不重放。G2 当前真实验收任务不注入崩溃。 |
| Renderer 多 Agent 任务界面 | NOT IMPLEMENTED | 当前提供 Main/Preload IPC API，Renderer 尚无 Worker 卡片、审批、Diff 或集成视图。统一多 Agent 工作台属于 G4 范围。 |
| 跨 Host 进程的 TaskStateStore 所有权 | NOT VERIFIED | Registry 只在单个 Host 进程内保证唯一 Store，没有实现跨进程文件锁或多 Host 租约。 |

隔离 profile 副本包含 `OpenAI / gpt-6.2-astra` 与 `OpenAIWorker / gpt-6.1-sol` 两个配置，两个配置使用同一 Provider endpoint，凭据副本来源相同。用户已批准启动该隔离 profile 并最多发起 6 次真实模型请求。系统窗口清单显示 G2 隔离版已运行，但 Computer Use 在选取 AgentDU 窗口时拒绝控制，错误为 `Computer Use was not approved to use AgentDU`。本轮尚未打开测试项目或发送模型请求，也没有读取或写出凭据值。最新包已重建，内嵌 `windows_sandbox.py` 与源码哈希一致。真实 Worker 编程、Main 验收和结果集成仍是 G2 的关键准入项。

## CI 结果

较早的 GitHub Actions 运行 `46219715049` 在 Python 测试步骤失败，`46230971729` 在安装包构建步骤失败。`3f06eb3` 增加下载重试后，运行 `46233379755` 的公开错误指向内嵌 Python Runtime 准备步骤。本机损坏缓存恢复、NSIS 构建和打包 Host 回归均通过，但不能据此推断托管 Runner 的失败原因。

本机复核发现准备脚本只在缓存文件不存在时下载。若已有缓存损坏，脚本会直接进入摘要校验并退出，重试分支不会运行。脚本现先校验缓存 SHA-256，丢弃不匹配缓存，并在每次下载后立即校验摘要。下载错误和摘要不匹配均进入三次有限重试，超时、失败残片清理和明确错误输出继续保留。该改动修复了缓存及下载结果的可恢复性，但不能单独证明它就是 GitHub Runner 上此次失败的原因。

2026-11-29 本机按 CI 步骤注入了损坏的 Python Runtime ZIP 缓存。准备脚本识别错误摘要、删除缓存、首轮重新下载，并验证期望 SHA-256 与 Python Host 导入，结果 PASS。[运行日志](evidence/g2-runtime-corrupt-cache-recovery-2026-11-29.log)和[机器可读记录](evidence/g2-runtime-cache-recovery-local-2026-11-29.json)保存了实际摘要。该本地结果不替代 GitHub-hosted Runner 的运行结果。

本轮在同一源码上运行 PowerShell Runtime 准备脚本，使用 SHA-256 为 `90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159` 的 Python 3.14.10 Runtime 完成准备与 Host 导入检查。Python 全量测试 111/111 通过，Desktop 测试 19/19 通过，TypeScript/Electron 构建及 Windows AppContainer 探针通过。Windows NSIS 安装包构建成功，SHA-256 为 `E3A0A3AEF1620FC7DF2491AF829E2BFD4157301D5588C911DB8CC8658C25B17E`。各项本机日志见本目录下 `g2-*-post-runtime-prep-fix-2026-11-29.log`。本地成功不能替代远端运行结果。对故意损坏缓存的端到端故障注入未执行，因此重试恢复分支仍需验证。

为验证缓存恢复分支，Windows CI 新增步骤在临时 Runner 工作区写入无效 Python Runtime 缓存，再执行 Runtime 准备脚本。本地同脚本故障注入通过。Run #12 已通过 Runtime 准备步骤并在后续 NSIS 构建步骤失败，因此缓存恢复分支已到达，但整体 CI 仍为 NOT VERIFIED。既有机器可读准备记录见[Runtime 准备复测摘要](evidence/g2-runtime-prep-fix-2026-11-29.json)。

GitHub Actions 的 run #5、#10 和基线 `6ed1d03` 对应的 run #11（`46254264158`）均在 `Prepare embedded Python Runtime and verify cache recovery` 步骤失败。已读取的托管 Runner 日志显示，`Expand-Archive` 调用了 Runner 所带 .NET Framework 不支持的 `ZipFile.ExtractToDirectory` 三参数重载。`prepare-runtime.ps1` 现改用 `runtime-archive.psm1` 逐项解压，并在写入前拒绝绝对路径、盘符路径及逃逸目标目录的 ZIP 条目。Windows PowerShell 5.1.26100.9818 与 PowerShell Core 7.6.9 的解压和路径穿越回归均通过，完整 Runtime 准备在两者下均成功，Python 3.14.10 SHA-256 为 `90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159`。使用该 Runtime 的 Python 全量测试为 113/113 通过。Runtime 解压修复已于 363a16f 推送。GitHub Actions run #12（46257567527）在 Build Windows NSIS installer 步骤失败，公开页面显示退出码 1；run #13（46259502790）确认 Runtime 准备和两个 ZIP 回归步骤均通过。失败日志需要 GitHub 登录。run #14（46261103693）在 NSIS 步骤启动约 2 秒后失败，公开页面未展示 Step Summary。为定位该失败，CI 改成重定向输出文件并捕获 PowerShell 错误，再将日志末尾 80 行写入 Step Summary。本机在 `ErrorActionPreference=Stop` 下以同一重定向方式完整打包通过，记录见[重定向构建复测](evidence/g2-nsis-redirection-local-2026-11-29.log)。这版诊断尚待新的托管 Runner 验证。本机使用 `DEBUG=electron-builder` 运行同一 NSIS 构建命令也成功，安装器 SHA-256 为 `D2E30E9F945AE096654BE50F56F57D812EA321F73422674A1DBB512F66130E53`，详细日志见[调试构建日志](evidence/g2-nsis-debug-local-verified-2026-11-29.log)。普通本机复现的安装器 SHA-256 为 625CE323EF5717C66168D36C1E9959CE94A0BA1413A4F854ACC2184538BA94AA，本机复现日志见[NSIS 构建记录](evidence/g2-nsis-local-ci-repro-2026-11-29.log)，但本机通过不能解释托管 Runner 的失败原因。[CI 状态记录](evidence/g2-ci-runs-2026-11-29.json)、[PowerShell 解压测试](evidence/g2-runtime-extraction-windows-powershell-2026-11-29.log)、[PowerShell Core 解压测试](evidence/g2-runtime-extraction-powershell-core-2026-11-29.log)、[完整 Python 测试](evidence/g2-python-tests-runtime-extraction-fix-2026-11-29.log)。

## 后续 G2 验收条件

1. 在隔离 profile 中使用获授权的第二个模型身份，记录真实模型调用、Token 和费用可用性。
2. 通过桌面 Host 完成一个有限范围的 Worker 编程任务，并证明 Main 收到 Worker 结果。
3. 让 Main 对真实 Diff 执行独立验收，记录基线 SHA、结果 SHA、测试退出码和集成决定。
4. 对活动 Worker 执行 Host 崩溃注入，确认任务恢复为 `interrupted`，且不会重放模型或工具副作用。
5. 推送 Runtime 解压修复并检查新的 GitHub Actions 运行结果。只有实际运行通过才能记录 CI PASS。

## 2026-11-30 Runtime 项目导入路径复核

内嵌 Python 3.14.10 的 `python314._pth` 使解释器保持隔离，但也导致从桌面项目运行 `python -m unittest ...` 时看不到项目工作目录。`sitecustomize.py` 现在只在 AgentDU 命令执行环境收到 `AGENTDU_PROJECT_IMPORT_ROOT` 时添加该项目路径。AppContainer 启动器只在隔离命令脚本中将该值设为已解析的项目目录。Electron Runtime Host 仍使用 Main Process 环境允许列表。

同时将 AppContainer 终端审批回归的等待阈值从 30 秒提高到 120 秒。单项实际执行用时为 37.149 秒，旧阈值会让测试过早终止 Host 并触发目录清理竞争。

内嵌 Python 全量测试 114/114 通过，Desktop 测试 19/19 通过，TypeScript 检查、Renderer/Electron 构建及 Windows AppContainer 探针通过。新增回归确认 AppContainer 中的嵌入式 Python 可导入项目模块，CLI Git Handoff 夹具在嵌入式 Runtime 下通过。测试日志见[完整 Python 测试](evidence/g2-python-tests-after-runtime-project-import-fix-2026-11-30.log)。

从最新源码构建的 NSIS 安装包 SHA-256 为 `80B3FB87814E83302920D3F2DFEF3AD9E19BC0D3AFFF87FE022202B664A7D0A9`。该包的 AppContainer 项目模块导入冒烟通过，包内 Runtime Host 完成 initialize、health、shutdown 协议测试并以退出码 0 关闭。机器可读记录见[Runtime 与安装包复核](evidence/g2-runtime-project-import-fix-2026-11-30.json)。

真实 Main→Worker Provider 任务仍无运行证据，G2 继续为 **NOT VERIFIED**。新的 GitHub-hosted CI 运行仍待本轮修复提交推送。

G2 保持 **NOT VERIFIED**，本报告不授权进入 G3。

当前 NSIS 安装器生成于 `desktop/release/g2-runtime-integration-2026-11-29/AgentDU-Setup-0.1.0-x64.exe`。该构建未配置代码签名证书。SHA-256 和 Host 冒烟证据记录于上述 JSON 文件。
