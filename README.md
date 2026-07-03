# kon-OS — Agent 操作系统

**kon-OS** 是一个运行在 Claude Code 平台之上的 Agent 操作系统层。它的核心使命：让 AI Agent 成为一个可以**持续积累经验、独立完成工作、自我改进工具链**的职业角色，而非每次从零开始的对话机器人。

## 设计理念

### 核心问题：AI Agent 的"失忆症"

当前 AI Agent 面临三个结构性缺陷：

| 问题 | 表现 | 根因 |
|------|------|------|
| **上下文爆炸** | 所有规则/历史/工具说明全量注入 prompt，越用越慢 | 无按需加载机制 |
| **会话失忆** | 每次新会话从零开始，不知道之前做了什么、卡在哪 | 无持久工作状态 |
| **工具僵化** | 工具是黑盒，AI 只能调用不能改进，能力无法积累 | 工具对 AI 封闭 |

### 解决方案：给 AI 一个操作系统

kon-OS 把操作系统的核心思想移植到 Agent 层：

```
传统 OS                          kon-OS

虚拟内存（按需调页）    →     上下文按需加载（索引 AI + 调度器）
进程控制块（PCB）       →     任务 CLAUDE.md（L2 任务状态）
文件系统               →     任务/ 工具/ 系统/ 三级目录
包管理器（npm/pip）     →     工具能力注册 + 依赖图（index.db）
内核门禁               →     Hook 规则（数据完整性、安全约束）
系统调用               →     工具调用契约（输入/输出 JSON Schema）
```

### 核心设计原则

**确定性事务交给代码，不确定性判断交给 AI。**

```
代码负责：索引、路由、校验、版本追踪、格式验证、门禁阻断
AI 负责：  理解、判断、生成、语义匹配、方案选择、工具改进
```

## 系统架构

```
E:\kon_OS\
├── CLAUDE.md              ← L1 系统层：自述 + 路由协议 + 摘要规范
├── index.db               ← SQLite 索引数据库
│
├── 任务/                  ← 用户工作单元
│   └── <任务名>/
│       └── CLAUDE.md      ← L2 任务层：目标、阶段、中断点、尝试/否决记录
│
├── 工具/                  ← AI 可调用的能力包
│   └── <工具名>/
│       └── CLAUDE.md      ← L3 工具层：输入/输出契约、依赖、使用示例
│
└── 系统/                  ← kon-OS 自身零件
    ├── 索引匹配/           ← 本地 AI 语义匹配器（Ollama + qwen2.5:7b）
    ├── 上下文调度/         ← 按需加载 L2/L3 的机制
    ├── 门禁/              ← Hook 规则
    └── 迁移/              ← 数据库 schema 版本管理
```

### 提示词分层架构

每一层有且只有一个职责，上层不插手下层，下层不污染上层：

| 层 | 位置 | 职责 | 示例内容 |
|----|------|------|---------|
| **L0** 平台层 | `~/.claude/CLAUDE.md` | AI 模型行为、通用安全红线 | 语言偏好、编码规范 |
| **L1** 系统层 | `E:\kon_OS\CLAUDE.md` | 系统运转规则、用户画像 | 怎么查索引、怎么匹配任务 |
| **L2** 任务层 | `任务/<名>/CLAUDE.md` | 单个任务的状态快照 | 当前阶段、中断点、尝试方案 |
| **L3** 工具层 | `工具/<名>/CLAUDE.md` | 工具的 API 契约 | 输入输出格式、依赖 |
| **系统/** | `系统/<模块>/` | OS 自身零件 | 索引匹配器、门禁 |

**AI 会话启动时仅常驻 L0 + L1。**

### 上下文按需调页

```
用户需求 → 任务 AI 调用索引匹配器（本地 AI 语义匹配）
                    │
                    ▼
         匹配到已有任务 → 加载 L2 → 从断点继续
         无匹配         → 创建新任务 → 注册到 index.db
                    │
                    ▼
         加载匹配到的工具 L3 → AI 有精确的调用信息
                    │
                    ▼
         执行任务 → 结束时写回 L2 状态
```

## 索引匹配器

kon-OS 使用**本地 AI 模型（Ollama + qwen2.5:7b）**做语义匹配，解决"搜图"匹配"图片处理"这类关键词搜索无法处理的语义差距。

### 为什么是本地模型

- 索引匹配任务单一（输入查询+摘要列表 → 输出匹配 ID），7B 模型足够
- 延迟低（本地推理 <1s vs API 往返 2-5s）
- 免费、无限调用
- 隐私数据不离开本机

### 匹配效果

| 用户查询 | 匹配结果 | 相关度 |
|---------|---------|--------|
| "反编译地址 0x180001234 的函数" | ghidra.decompile_function | 0.90 |
| "提取 PE 文件的导入表" | pefile.extract_imports | 0.85 |
| "扫描二进制里有没有 AES 加密" | crypto_detect.scan_constants | 0.90 |
| "找一些图片" | image-search (任务) | 0.85 |

### 调用方式

```bash
python "E:/kon_OS/系统/索引匹配/matcher.py" "查询描述" "[可选上下文]"
# 返回 JSON：{"matched_tasks": [...], "matched_capabilities": [...], "suggestion": "..."}
```

## 提示词改动路由协议

每当需要修改提示词时，按决策树路由，**不能凭感觉**：

| 改动内容 | 目标层 | 示例 |
|---------|--------|------|
| AI 模型行为特征 | L0 | "回复短一点" |
| 通用编码规范 | L0 | "所有代码要有类型注解" |
| kon-OS 运转规则 | L1 | "新工具要注册到 index.db" |
| 用户偏好/习惯 | L1 | "主攻逆向方向" |
| 任务进度/坑/决策 | L2 | "方案 A 内存溢出被否决" |
| 工具契约/局限 | L3 | "需要先启动 Ghidra GUI" |
| 系统模块规格 | 系统/ | "索引匹配器超时改为 60s" |

**关键纪律：不能因为"用户在这个会话里说的"就默认写到当前任务的 L2。先分类，再路由。**

## 人类管理指南

### 日常操作

**查看所有任务状态：**
```bash
sqlite3 "E:/kon_OS/index.db" "SELECT id, status, phase, updated_at FROM task ORDER BY updated_at DESC;"
```

**查看所有工具能力：**
```bash
sqlite3 "E:/kon_OS/index.db" "SELECT id, package, description, version FROM capability WHERE status='active';"
```

**手动触发索引匹配：**
```bash
python "E:/kon_OS/系统/索引匹配/matcher.py" "你的需求描述"
```

**检查 Ollama 和模型状态：**
```bash
ollama list                                          # 确认模型可用
ollama run qwen2.5:7b "回复OK"                        # 预热模型
```

### 调试场景

**场景 A：AI 找不到明显的任务/工具**

诊断步骤：
1. 手动运行 matcher.py，查看匹配结果
2. 检查 index.db 中对应条目的 summary/description 是否写得清晰
3. 改写摘要（参考 CLAUDE.md 中的摘要写入规范）
4. 重新匹配，验证改善

**场景 B：索引数据库损坏**

```bash
# 备份当前数据库
cp "E:/kon_OS/index.db" "E:/kon_OS/index.db.bak"
# 重建数据库
sqlite3 "E:/kon_OS/index.db" < "E:/kon_OS/系统/迁移/v0.1.0.sql"
# 手动重新注册任务和工具
```

**场景 C：Ollama 未运行**

```bash
# 检查 Ollama 进程
powershell -Command "Get-Process ollama* -ErrorAction SilentlyContinue"
# 如果未运行，手动启动
ollama serve
# 或通过 Windows 开始菜单启动 Ollama 应用
```

**场景 D：任务状态混乱**

直接编辑 `任务/<任务名>/CLAUDE.md`：
- 修改"当前状态"段中的阶段、中断点
- 清理过期的"已尝试方案"
- 删除不再相关的"注意事项"

### 架构升级

kon-OS 使用数据库迁移管理 schema 变更：

1. 在 `系统/迁移/` 创建新的 `vX.Y.Z.sql` 文件
2. 备份当前 index.db
3. 执行迁移：`sqlite3 index.db < 系统/迁移/vX.Y.Z.sql`
4. 更新 `系统/迁移/CLAUDE.md` 记录变更

### 目录操作

**创建新任务：**
1. 复制 `任务/_模板/` → `任务/<新任务名>/`
2. 编辑 `任务/<新任务名>/CLAUDE.md` 填写目标
3. 注册到 index.db：`INSERT INTO task (id, summary) VALUES ('<任务名>', '<摘要>')`

**注册新工具能力：**
```sql
INSERT INTO capability (id, package, name, description, input_json, output_json, example)
VALUES ('tool.function_name', 'tool-package', 'function_name',
        '中文描述，包含关键词',
        '{"param": "type"}',
        '{"result": "type"}',
        'function_name(arg)');
```

**废弃任务/工具：**
```sql
UPDATE task SET status='kill' WHERE id='<任务名>';
UPDATE capability SET status='deprecated' WHERE id='<能力ID>';
```
不要物理删除目录——保留历史记录是这套系统的核心价值。

---

## 环境依赖

- **Python**: 3.8+
- **Ollama**: 本地 AI 推理
- **模型**: qwen2.5:7b（4.7GB，适配 8GB VRAM）
- **数据库**: SQLite3

## 运行上下文

kon-OS 设计为 Claude Code 对话的**启动目录**。

```bash
cd E:\kon_OS
# 在此目录启动 Claude Code 会话
# Claude Code 会自动加载 CLAUDE.md (L1)
# AI 按 CLAUDE.md 中的启动流程工作
```

## 许可证

MIT
