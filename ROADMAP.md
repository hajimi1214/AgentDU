# AgentDU 长期研发路线

最后更新日期为 2026-11-28。G1 验收记录更新前 `main` 与 `origin/main` 的共同基线为 `b2aeec54b510c97b3d1181e9c0aafcbe0a9935a0`。G1 A–F 最终门槛全部通过。总目标是建设可日常使用、可靠、可验证的多模型协同 AI Agent 桌面工作站。构建成功或单次测试通过不代表阶段验收完成。

## 状态定义

阶段状态使用 `PASS`、`CONDITIONAL PASS`、`FAIL`、`NOT VERIFIED` 与 `BLOCKED`。结论由实现、测试和运行证据支撑。详细结果见 [测试记录](TESTING.md)、[实现状态](IMPLEMENTATION_STATUS.md)、[G1 验收报告](docs/desktop/g1-closeout-2026-11-28.md)、[D1 验收记录](docs/desktop/d1-implementation.md) 与 [D2 验收记录](docs/desktop/d2-implementation.md)。

## 阶段路线

| 阶段 | 目标 | 当前状态 | 进入下一步前的主要条件 |
| --- | --- | --- | --- |
| G0 | 现有仓库审计与基线 | CONDITIONAL PASS | 当前代码和测试基线已核对。真实 Provider 与隔离 profile 未修改验收仍需完成。 |
| G1 | 桌面基础能力稳定化 | PASS | A–F 全部通过。自动化、最新 NSIS 安装、Provider 安全、凭据清理、Main 活动任务崩溃恢复、真实 Responses 请求和 AgentDU 真实跨文件编程均有证据。 |
| G2 | 多 Agent Runtime 集成 | NOT VERIFIED | [集成方案](docs/desktop/g2-runtime-integration.md) 已完成二次设计审计。桌面 Host 尚未接入 `AutonomousCoordinator`，没有开始 G2 实现。 |
| G3 | 多 Agent 并行执行 | NOT VERIFIED | 验证独立工作区、依赖调度、结果检查、冲突处理和集成恢复。 |
| G4 | 桌面多 Agent 工作台 | NOT VERIFIED | 将 Agent、任务、依赖、事件、审批和结果审查接入桌面交互。 |
| G5 | 自主协作与独立验证 | NOT VERIFIED | 通过真实多模型任务验证自主委派、审查、整合和重新规划。 |
| G6 | 容错与长期运行 | NOT VERIFIED | 通过故障注入和长任务验证崩溃恢复、重试、接管、资源控制与状态一致性。 |
| G7 | 扩展生态 | NOT VERIFIED | 验证桌面产品中的 MCP、Skills、插件和自定义 Agent 生命周期。 |
| G8 | 产品化与正式发布 | NOT VERIFIED | 完成 Windows 安装升级、迁移、文档、安全审计、完整回归及真实项目验收。 |

## 当前推进门槛

G1 已通过最终验收并停止在本阶段。旧版 `GET /v1/models` 检查的 Cloudflare 1010/HTTP 403 与真实 Responses API HTTP 200 和真实编程结果分别记录。G2 仍未验收或实现，须等待后续明确阶段指令和准入审查。D1/D2 各自验收状态仍以对应报告为准。
