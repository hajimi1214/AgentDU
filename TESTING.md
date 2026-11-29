# AgentDU 测试与验证记录

最近完整自动化验证日期为 2026-11-29。Runtime 解压修复前的 Python 全量复测为 113 项运行、111 项通过，2 项因系统 Python 3.12.10 运行目录 ACL 限制跳过，详见[历史测试日志](docs/desktop/evidence/g2-python-tests-after-appcontainer-cache-fix-2026-11-29.log)。修复后使用内嵌 Python 3.14.10 Runtime 重跑 113/113 通过，详见[完整测试日志](docs/desktop/evidence/g2-python-tests-runtime-extraction-fix-2026-11-29.log)。本地 Provider 夹具编码 Worker 测试验证隔离 Worktree 文件变更、Main 读取 Diff、审批验收命令和结果集成，不代表真实 Provider 调用。最新 Desktop 测试 19/19 通过，TypeScript 检查及 Electron 生产构建通过，日志见[Desktop 测试](docs/desktop/evidence/g2-desktop-tests-post-worker-integration-fix-2026-11-29.log)和[生产构建](docs/desktop/evidence/g2-desktop-build-post-worker-integration-fix-2026-11-29.log)。打包 Host 测试 26/26 通过，日志见[打包 Host 测试](docs/desktop/evidence/g2-packaged-runtime-host-tests-after-cache-fix-2026-11-29.log)。损坏缓存恢复后，使用重新准备的 Python 3.14.10 Runtime 运行 AppContainer 专项测试 4/4 通过，日志见[AppContainer Runtime 测试](docs/desktop/evidence/g2-appcontainer-post-corrupt-cache-recovery-2026-11-29.log)。Windows AppContainer 探针通过。本机 NSIS 构建成功，安装包 SHA-256 为 `E3A0A3AEF1620FC7DF2491AF829E2BFD4157301D5588C911DB8CC8658C25B17E`。最新 unpacked 包位于 `desktop/release/g2-worker-coding-fix-2026-11-29/win-unpacked`，`AgentDU.exe` SHA-256 为 `495424C209458750BE43F66393E4012FA6DD30BC30F9B28E9B4C477AFCEDC457`。GitHub Actions run #5、#10 和 #11 均在 Runtime 准备步骤失败。run #11 详细日志显示 `Expand-Archive` 调用的三参数 `ExtractToDirectory` 重载不受 Runner 当前 .NET Framework 支持。解压修复已在 363a16f 推送。GitHub Actions run #12（46257567527）在 Build Windows NSIS installer 步骤失败，公开页面显示退出码 1；run #13 确认 Runtime 准备和两个 ZIP 回归均通过。run #14（46261103693）在 NSIS 步骤启动约 2 秒后失败，公开页面未展示 Step Summary。CI 已改成重定向输出并捕获 PowerShell 错误，再将末尾 80 行写入 Step Summary。本机在 `ErrorActionPreference=Stop` 下以同一方式构建通过，详见[重定向构建复测](docs/desktop/evidence/g2-nsis-redirection-local-2026-11-29.log)。新诊断版本待托管 Runner 验证。本机以同一 electron-builder 命令构建成功，安装器 SHA-256 为 625CE323EF5717C66168D36C1E9959CE94A0BA1413A4F854ACC2184538BA94AA，本机复现日志见[NSIS 构建记录](docs/desktop/evidence/g2-nsis-local-ci-repro-2026-11-29.log)，但本机通过不能解释托管 Runner 的失败原因。详见 [CI 状态证据](docs/desktop/evidence/g2-ci-runs-2026-11-29.json)。G2 真实 Provider Worker 编程和 Main 集成仍待桌面实测，详见 [G2 进展报告](docs/desktop/g2-runtime-progress-2026-11-29.md)。G1 的真实 Provider 编程与 UI 取消恢复证据来自隔离安装版，详情见[编程验收记录](docs/desktop/evidence/g1-real-provider-current-main-2026-11-29.json)和[取消恢复记录](docs/desktop/evidence/g1-real-provider-cancel-recovery-2026-11-29.json)。

本机按 CI 工作流写入损坏的 Python Runtime ZIP 缓存并执行 `pnpm run prepare:runtime`，恢复脚本首轮重新下载成功，文件摘要与预期一致，打包 Host 导入探针通过。此项本地复现结果见[运行日志](docs/desktop/evidence/g2-runtime-corrupt-cache-recovery-2026-11-29.log)和[结构化证据](docs/desktop/evidence/g2-runtime-cache-recovery-local-2026-11-29.json)。run #11 的托管 Runner 详细日志后来确认原失败来自 `Expand-Archive` 使用了不受 Runner 支持的 .NET 解压重载。Runtime ZIP 解压修复后两种 PowerShell 均在本机通过，run #12 已通过 Runtime 准备并在 NSIS 构建步骤失败，详细失败日志待获取。

Worker 恢复和集成修复后的新 unpacked 包使用包内 Python 3.14.10 Runtime 启动 Desktop Host 专项回归，26/26 通过，日志见[打包 Runtime Host 测试](docs/desktop/evidence/g2-packaged-runtime-host-tests-after-cache-fix-2026-11-29.log)。这验证了新包的 Host 与协议测试路径，仍不替代 Electron Renderer 的 Worker 派发、真实 Provider 请求或窗口级集成验收。

活动 Worker Host 崩溃恢复故障注入的历史 Python 全量套件运行 112 项，112 项通过。日志见 [112 项 Python 回归](docs/desktop/evidence/g2-python-tests-after-worker-crash-recovery-2026-11-29.log)，脱敏状态摘要见 [Worker 恢复证据](docs/desktop/evidence/g2-worker-host-crash-recovery-2026-11-29.json)。测试使用本地 HTTP Provider 夹具，不代表真实 Provider 编程验收。

## G2 Runtime 集成进展（2026-11-29）

当前 G2 工作树验证记录如下。

| 验证 | 结果 | 日志 |
| --- | --- | --- |
| Python 编译和全量测试，使用内嵌 Runtime | 历史首轮 PASS，111 项 | [Python 测试](docs/desktop/evidence/g2-python-tests-2026-11-29.log) |
| Python 全量测试，正常 Windows 用户上下文 | 解压修复前 113 项运行、111 项通过、2 项系统 Python ACL 跳过；修复后 113/113 通过 | [历史复测日志](docs/desktop/evidence/g2-python-tests-after-appcontainer-cache-fix-2026-11-29.log)、[修复后日志](docs/desktop/evidence/g2-python-tests-runtime-extraction-fix-2026-11-29.log) |
| Desktop Host 编码 Worker 闭环，Provider 夹具 | PASS，隔离 Worktree、权限审批、Diff 读取、AppContainer 验收和集成 | `test_desktop_host_runs_implementation_worker_and_integrates_verified_result`，见上方日志 |
| 打包 Runtime Desktop Host 回归 | PASS，26 项 | [Host 测试](docs/desktop/evidence/g2-packaged-runtime-host-tests-after-cache-fix-2026-11-29.log) |
| Desktop 测试 | PASS，19 项 | [最新 Desktop 测试](docs/desktop/evidence/g2-desktop-tests-post-worker-integration-fix-2026-11-29.log) |
| TypeScript 检查和 Electron 生产构建 | PASS | [最新 Desktop 构建](docs/desktop/evidence/g2-desktop-build-post-worker-integration-fix-2026-11-29.log) |
| Windows AppContainer 探针 | PASS | [AppContainer 探针](docs/desktop/evidence/g2-appcontainer-probe-2026-11-29.log) |

Worker 恢复和集成修复后的最新 Python 全量复测运行 113 项，111 项通过，2 项因系统 Python Runtime 目录 ACL 无法临时调整而跳过。使用打包 Python 3.14.10 Runtime 重跑同一 AppContainer 专项时仍有 2 项因 Runtime 目录 ACL 跳过，另 2 项通过。G1 的独立打包 Runtime AppContainer 四项全通过证据仍保留在 G1 报告中。全量测试与 AppContainer Runtime 专项分别记录于[Python 全量测试](docs/desktop/evidence/g2-python-tests-after-appcontainer-cache-fix-2026-11-29.log)和[当前 AppContainer Runtime 专项](docs/desktop/evidence/g2-appcontainer-bundled-runtime-post-worker-recovery-2026-11-29.log)。

Remote GitHub Actions runs #5、#10 和 #11 均在 Runtime 准备步骤失败。run #11 的详细日志确认 `Expand-Archive` 调用了当前 Runner 不支持的 `ZipFile.ExtractToDirectory` 重载。`desktop/scripts/runtime-archive.psm1` 现逐项解压并校验目标路径，两个 PowerShell 版本的专项测试和完整 Runtime 准备均通过。run #12 在 Build Windows NSIS installer 步骤失败，详细失败原因尚未取得。G2 真实 Provider Worker 编程与代码集成保持 NOT VERIFIED。

## D2/G0 收尾复核（2026-11-29）

D2 独立验收状态为 PASS，G0 保持 CONDITIONAL PASS。需求追踪、真实 Provider 中断恢复、profile 差异处置和本轮新增 CI 见 [D2/G0 收尾报告](docs/desktop/d2-closeout-2026-11-29.md)。新增 [Windows GitHub Actions 工作流](.github/workflows/ci.yml) 会运行 Python、Desktop、TypeScript、AppContainer 和 NSIS 打包检查。

当前工作树复核结果为 Python 编译通过，Python 全量 105 项运行结束且 103 项通过、2 项因系统 Python Runtime 目录 ACL 无法调整而跳过。使用内嵌 Runtime 的 AppContainer 专项测试 4/4 通过，Desktop 测试 19/19 通过，`pnpm run build` 与 Windows AppContainer 探针通过。最新 NSIS 实际安装证据引用同一实现源码基线的 G1 安装复验记录。新 CI 的远端运行结果以 GitHub Actions 实际运行状态为准。

## G1 2026-11-29 最终复验

- Python 全量测试为 105/105，Desktop 测试为 19/19。TypeScript、Electron 构建、AppContainer 安全探针和内嵌 Python AppContainer 测试均通过。初次临时目录测试失败日志与修复后 4/4 通过日志均保留。
- 从源码基线重建的最新 NSIS 包安装器 SHA-256 为 `1CA78B446626FBD23992BD803E7869EE6E30F8AA5F0DAB286681BBF6AB89F02E`。安装路径含空格，受限 PATH 下由内嵌 Python 启动 Runtime，隔离副本中的 Provider Profile 可发起真实 Responses 请求，正常关闭和重启后项目及会话恢复，最终 Main 与 Host 进程数为 0。最新安装应用文件与之前完成崩溃和真实编程验证的 139 个文件逐个哈希一致。复验记录见 [最新 NSIS 安装证据](docs/desktop/evidence/g1-nsis-postcommit-current-main-2026-11-29.json)。
- 最新重建安装版的 Provider 配置完成一条无工具 Responses 请求。此前已验证且与最新包应用载荷逐文件一致的隔离安装版完成跨文件编程、真实流式取消和取消后恢复。
- 最新重建安装版又通过已保存的 `OpenAI · gpt-6.2-astra` Profile 完成一条无工具 Responses 请求，重启后请求会话和消息恢复。事件日志记录 1 次模型请求、425 个输入 Token、19 个输出 Token，Provider 未返回费用。
- 原用户 profile 相对 2026-11-28 清单的历史差异为 1 个新增文件、20 个内容哈希差异。差异写入时间早于最新隔离会话，来源未归因。该轮安装版使用隔离 userData。

日志和运行摘要见 [Python 测试](docs/desktop/evidence/g1-python-tests-final-2026-11-29.log)、[Desktop 测试](docs/desktop/evidence/g1-desktop-tests-final-2026-11-29.log)、[TypeScript 检查](docs/desktop/evidence/g1-desktop-typecheck-final-2026-11-29.log)、[Electron 构建](docs/desktop/evidence/g1-desktop-build-final-2026-11-29.log)、[AppContainer 探针](docs/desktop/evidence/g1-appcontainer-probe-final-2026-11-29.log)、[回归摘要](docs/desktop/evidence/g1-current-main-acceptance-2026-11-29.json)、[崩溃恢复记录](docs/desktop/evidence/g1-current-main-crash-recovery-2026-11-29.json)和[真实 Provider 编程记录](docs/desktop/evidence/g1-real-provider-current-main-2026-11-29.json)。

## 历史验证记录

| 验证 | 命令 | 结果 |
| --- | --- | --- |
| Python 编译 | `python -m compileall -q src tests` | PASS |
| Python 自动化测试 | `python -m unittest discover -s tests -v` | PASS，96 项，98.581 秒 |
| Desktop Host 专项测试 | `python -m unittest discover -s tests -p test_desktop_host.py -v` | PASS。22 项专项结果来自 `f5fc15d7b05b7ab4bf76c636fe7385e66c3c6a5c`；`aacf3c2a7dc8ba5536079fbc6f848bfffa62b48e` 上的 96 项全量测试也包含这些 Host 测试 |
| Desktop 自动化测试 | `cd desktop; pnpm test` | PASS，4 个测试文件、19 项 |
| Desktop TypeScript 检查与生产构建 | `cd desktop; pnpm run build` | PASS，类型检查、Vite Renderer 构建和 Electron 构建通过 |
| Windows AppContainer 探针 | `cd desktop; pnpm run verify:appcontainer` | PASS，项目读写限制、loopback 网络限制和子进程限制 |
| NSIS 构建 | `pnpm run prepare:runtime` 后运行 electron-builder | PASS，Electron 45.4.1 与嵌入式 Python 3.14.10 |

当前源码 NSIS 安装器位于 `desktop/release/g1-remaining-c582fa8-2026-11-27/AgentDU-Setup-0.1.0-x64.exe`，SHA-256 为 `C2F2ED20CB62022C71EDD84958B1F45DA8AE9CE3B6EC662C49A8E5DD32F54EA0`。它已安装到 `AgentDU Installed With Spaces` 并在 `AGENTDU_DESKTOP_USER_DATA_DIR` 指定的隔离目录启动。Runtime 使用安装目录的 Embedded Python 3.14.10，合成 Provider 和临时项目在应用重启后恢复。验收曾误启动一个默认 profile 实例，该隔离要求因此判 FAIL。详见 G1 报告。

Python 自动化包含本地 HTTP Provider 夹具、Runtime、会话、工具、CLI Handoff、编排、MCP、Skills、插件及 Windows AppContainer 集成测试。模拟 Provider 结果不代表外部 Provider 的兼容性、质量、延迟或费用。

## G1 安装版与 Provider 验收

- 当前 NSIS 包在含空格安装路径及受限 PATH 下运行，运行证据见 [Runtime 日志](docs/desktop/evidence/g1-installed-runtime-2026-11-27.log)。
- Electron `safeStorage` 保存的合成 Provider 档案在隔离数据目录中重读成功。Runtime 使用该凭据请求本机 `/v1/models`，服务记录为授权通过及 HTTP 200，见 [本地请求记录](docs/desktop/evidence/g1-provider-http-2026-11-27.jsonl)。该检查不是对真实 Provider 的请求。
- 安装版启动后显示 Runtime 在线、合成档案、临时 Git 项目和异常关闭提示，见 [隔离安装恢复截图](docs/desktop/evidence/g1-isolated-install-restore-2026-11-27.jpg)。空闲 Main 被单独终止后 Host 在 8 秒内退出，进程记录见 [空闲 Main 退出记录](docs/desktop/evidence/g1-main-idle-crash-2026-11-27.json)。该会话没有活动任务，所以 Main 崩溃期间的任务恢复保持未验证。
- 自动化原始记录见 [Python 测试](docs/desktop/evidence/g1-python-tests-2026-11-27.log)、[Desktop 测试](docs/desktop/evidence/g1-desktop-tests-2026-11-27.log)、[Desktop 构建](docs/desktop/evidence/g1-desktop-build-2026-11-27.log) 与 [AppContainer 探针](docs/desktop/evidence/g1-appcontainer-2026-11-27.log)。

## 已有桌面运行证据

[D1 验收记录](docs/desktop/d1-implementation.md) 和 [D2 验收记录](docs/desktop/d2-implementation.md) 包含安装包、embedded Python Host、带空格安装路径、Host 生命周期、AppContainer 探针和 Runtime 取消的详细证据。2026-11-27 已额外完成 Renderer UI 取消和 Provider Responses API 表单选项验证，结果和截图记录于 D2 验收记录。

较早的临时 NSIS 安装版位于 `desktop/release/d2-ui-cancel-manual-2026-11-26-60s/installed app with spaces`，Runtime 在线并恢复了最近项目及 Git 状态。该包的 60 秒自检间隔只用于此前的人工取消验证。新源码 NSIS 包位于 `desktop/release/d2-lifecycle-2026-11-27`，SHA-256 为 `71337E8ED4C498C44ED549AAA72700D1D39734E914620E3BF6D1359AF91C334B`。2026-11-27 使用 `/S /D=<目录>` 安装到 `nsis-install-2026-11-27/AgentDU Installed App With Spaces`。从该目录启动时父进程 `PATH` 限制为 `%WINDIR%\System32`，UI 显示 Runtime 在线，Host 映像路径位于安装目录的 embedded Python 中。另将 `win-unpacked` 内容复制到 `installed app with spaces` 目录，完成 Renderer UI 取消和会话生命周期验证。2026-11-27 又在最新 NSIS 安装版中通过 Renderer 启动并取消受控 Runtime 自检。界面显示任务已取消，JSONL 会话记录含 task.accepted、task.cancel_requested 和 task.cancelled，且没有 task.completed。最新安装版证据包括 [UI 截图](docs/desktop/evidence/d2-nsis-ui-cancel-2026-11-27.jpg)、[会话 JSONL](docs/desktop/evidence/d2-nsis-ui-cancel-2026-11-27-session.jsonl) 和 [Host 日志](docs/desktop/evidence/d2-nsis-ui-cancel-2026-11-27-host.log)。先前 unpacked 包验证截图为 `docs/desktop/evidence/d2-runtime-lifecycle-persist-2026-11-27.jpg`。当前 tracked 源码自检间隔为 6 秒。隔离 profile 关闭后 launch marker 已清除。

2026-11-27 又从当前源码构建 NSIS 包，安装器 SHA-256 为 `E25AEE5DC79E4B12CB5F6AC0866CFA27EC3E503D6471823E6426423356E103C8`，安装到 `desktop/release/d2-runtime-recovery-2026-11-27/nsis-install/AgentDU Installed App With Spaces`。父进程 `PATH` 限制为 `%WINDIR%\System32` 时，Host 从安装目录的 embedded Python 启动。两次终止空闲 Runtime Host 后，UI 均显示故障和重启入口，点击后 Runtime 恢复在线。异常与恢复证据见 [错误界面截图](docs/desktop/evidence/d2-nsis-runtime-restart-error-2026-11-27.jpg)、[恢复界面截图](docs/desktop/evidence/d2-nsis-runtime-restart-recovered-2026-11-27.jpg) 和 [Host 日志](docs/desktop/evidence/d2-nsis-runtime-restart-2026-11-27-host.log)。该测试没有活动模型任务。
活动任务崩溃注入已修复并复验。安装版 Host 在受控流任务 `model_request` 后被终止，重启后会话 JSONL 写入唯一的 `task.interrupted`，且不自动重放。重复恢复协议请求均返回 `already_terminal`。证据包括[修复前失败记录](docs/desktop/evidence/d2-nsis-active-task-crash-2026-11-27-session.jsonl)、[修复后会话记录](docs/desktop/evidence/d2-nsis-active-task-recovery-2026-11-27-session.jsonl)、[打包 Host 协议响应](docs/desktop/evidence/d2-nsis-active-task-recovery-2026-11-27-host-protocol.jsonl)和[Host 日志](docs/desktop/evidence/d2-nsis-active-task-recovery-2026-11-27-host-stderr.log)。该测试使用受控任务，不证明真实 Provider 任务的中断恢复。

2026-11-27 在新源码包副本和隔离 `--user-data-dir` 下完成项目与空白会话恢复检查。重启后 UI 自动恢复临时项目、`新会话` 和 `session_created` 活动事件。磁盘上的 `runtime/recent-workspaces.json` 保留项目路径，项目 `.agentdu/sessions/<session-id>.jsonl` 保留创建事件。该测试 profile 没有 Provider，发送按钮禁用，未验证模型消息或模型任务恢复。

## 尚待验收

G1 A–F 已全部通过。G2 Host 集成和本地 Provider 夹具下的编码 Worker 闭环已有自动化验证，真实 Provider 桌面任务和窗口级协作结果仍未验证。D1 与 D2 的独立阶段状态继续见各自的验收记录。

## G1 同一应用载荷真实 Provider 任务

与最新复验包逐文件哈希一致的 AgentDU 0.6 NSIS 隔离安装版使用真实 Responses Provider，在隔离项目中完成 MVA 解析器拆分。编程任务记录 27 次模型请求和 30 次工具调用，没有 Provider 错误。嵌入式 Python 独立测试 4 项通过，成本字段未返回数值。模型请求数、Token 用量、隔离项目 SHA、文件哈希和任务验证记录见 [脱敏编程验收证据](docs/desktop/evidence/g1-real-provider-current-main-2026-11-29.json)。

最新安装版隔离会话还完成了真实 UI 流式取消与恢复验证。取消任务有唯一 `task.cancelled` 终态，且同一会话之后的 Responses 请求成功。持久会话日志记录任务生命周期和用量，不保存流式 `assistant_delta` 内容。脱敏摘要见 [取消恢复证据](docs/desktop/evidence/g1-real-provider-cancel-recovery-2026-11-29.json)。

## 可复现命令

```powershell
python -m compileall -q src tests
python -m unittest discover -s tests -v
cd desktop
pnpm test
pnpm run build
pnpm run verify:appcontainer
pnpm run prepare:runtime
pnpm exec electron-builder --win nsis --x64 --config.electronDist=./node_modules/electron/dist --config.directories.output=release/d2-lifecycle-2026-11-27
```

打包脚本 `pnpm run package:win` 会准备 Python Runtime 并构建 NSIS 安装程序。它当前默认写入 `desktop/release/d2-final`，而该目录有已安装的测试副本。构建不同验证版本时应指定独立的输出目录。
