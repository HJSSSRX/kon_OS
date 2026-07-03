# 门禁模块

## 定位

kon-OS 的内核安全层。用 Hook 机制强制执行系统级别的约束，对任务 AI 完全透明。

## 门禁清单

### G1: 数据库写入校验

触发条件：任务 AI 执行 INSERT/UPDATE 操作 index.db 时
规则：
- capability.input_json 和 output_json 必须是有效 JSON Schema
- task.summary 不能为空
- capability.summary 长度 20-200 字
违规处理：写入回滚 + 错误消息

### G2: 依赖循环检测

触发条件：注册新的依赖关系（INSERT INTO dependency）时
规则：不允许 A→B→A 的循环依赖
违规处理：拒绝写入

### G3: 目录删除确认

触发条件：删除 任务/<name>/ 或 工具/<name>/ 目录时
规则：必须先确认，不可静默删除
违规处理：阻断操作，等待人工确认

### G4: 索引一致性

触发条件：任务/工具目录被删除，但 index.db 中仍有对应记录
规则：定期检查 index.db 中的 id 是否有对应的目录存在
违规处理：标记为 orphan，提醒清理

## 状态

**当前阶段：S1-设计。** Hook 机制已有基础设施（agent优化测试的 24 个 Hook），kon-OS 的门禁将在此基础上适配。
