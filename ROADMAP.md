# AgentDU 长期研发路线

最后更新日期为 2026-11-30。G1 被测源码基线为 `c38cba7cccb3f3ba9b1de03b98d68ac1c0333078`，A–F 最终门槛全部通过。总目标是建设可日常使用、可靠、可验证的多模型协同 AI Agent 桌面工作站。构建成功或单次测试通过不代表阶段验收完成。

## 状态定义

阶段状态使用 `PASS`、`CONDITIONAL PASS`、`FAIL`、`NOT VERIFIED` 与 `BLOCKED`。结论由实现、测试和运行证据支撑。详细结果见 [测试记录](TESTING.md)、[实现状态](IMPLEMENTATION_STATUS.md)、[G1 验收报告](docs/desktop/g1-closeout-2026-11-29.md)、[D1 验收记录](docs/desktop/d1-implementation.md) 与 [D2 验收记录](docs/desktop/d2-implementation.md)。

## 阶段路线

| 阶段 | 目标 | 当前状态 | 进入下一步前的主要条件 |
| --- | --- | --- | --- |
| G0 | 现有仓库审计与基线 | CONDITIONAL PASS | 当前代码、真实 Provider 工作流与隔离 profile 验收均有证据。原用户 profile 的历史哈希差异来源未归因，本轮隔离验收没有修改该 profile。处置见 [D2/G0 收尾报告](docs/desktop/d2-closeout-2026-11-29.md)。 |
| G1 | 桌面基础能力稳定化 | PASS | A–F 全部通过。最新源码完整回归、隔离 NSIS 安装、Provider 安全、凭据清理、Main/Host 崩溃恢复、真实 Responses 编程、流式取消与取消后恢复均有证据。 |
| D2 | 单模型桌面编程工作台 | PASS | 历史独立验收通过，真实 Provider UI 证据基线为 `c38cba7`。当前 HEAD 的真实 Provider 桌面端到端回归尚未复验。本机 NSIS、Host 协议和 AppContainer 回归通过。远端 Actions #16 的 NSIS 步骤失败，job log API 不含 `NSIS build diagnostics` 摘要，具体原因未核实。详见 [D2/G0 当前 HEAD 复核](docs/desktop/d2-g0-reaudit-2026-11-30.md)。 |
| G2 | 多 Agent Runtime 集成 | NOT VERIFIED | [集成方案](docs/desktop/g2-runtime-integration.md) 已完成二次设计审计。Desktop Host 本地 Provider 夹具验证了编码 Worker 隔离 Worktree、Main Diff 审查、审批验收和集成。2026-11-30 内嵌 Runtime 全量 Python 114/114 通过，嵌入式 Python 项目导入、AppContainer、NSIS 与 Host 协议冒烟均有本机证据。GitHub Actions #16 在 NSIS 步骤失败，具体错误只写入 Actions 步骤摘要，API job log 不含该摘要。当前工作树新增失败日志转发和 artifact 保留，并有本机回归测试，托管 CI 复验待推送后进行。真实 Provider 桌面 Worker 编程仍未验证，Renderer 多 Agent 工作台属于 G4，详见 [G2 进展报告](docs/desktop/g2-runtime-progress-2026-11-29.md)。 |
| G3 | 多 Agent 并行执行 | NOT VERIFIED | 验证独立工作区、依赖调度、结果检查、冲突处理和集成恢复。 |
| G4 | 桌面多 Agent 工作台 | NOT VERIFIED | 将 Agent、任务、依赖、事件、审批和结果审查接入桌面交互。 |
| G5 | 自主协作与独立验证 | NOT VERIFIED | 通过真实多模型任务验证自主委派、审查、整合和重新规划。 |
| G6 | 容错与长期运行 | NOT VERIFIED | 通过故障注入和长任务验证崩溃恢复、重试、接管、资源控制与状态一致性。 |
| G7 | 扩展生态 | NOT VERIFIED | 验证桌面产品中的 MCP、Skills、插件和自定义 Agent 生命周期。 |
| G8 | 产品化与正式发布 | NOT VERIFIED | 完成 Windows 安装升级、迁移、文档、安全审计、完整回归及真实项目验收。 |

## 当前推进门槛

G1 和 D2 的历史阶段验收已通过。旧版 `GET /v1/models` 检查的 Cloudflare 1010/HTTP 403 与真实 Responses API HTTP 200 和真实编程结果分别记录。G0 保持 CONDITIONAL PASS，因为原用户 profile 的历史差异来源未归因。当前 HEAD 的真实 Provider D2 桌面端到端回归尚未验证。GitHub Actions #16 的 NSIS 步骤失败，job log API 不含写入 Actions 步骤摘要的详细构建错误。G2 Runtime 已接入桌面 Host，真实 Provider Worker 编程仍未验收。当前 HEAD 复核见 [D2/G0 当前 HEAD 复核](docs/desktop/d2-g0-reaudit-2026-11-30.md)。
