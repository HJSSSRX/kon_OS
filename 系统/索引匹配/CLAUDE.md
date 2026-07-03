# 索引匹配模块

## 定位

kon-OS 的语义搜索引擎。接收任务 AI 的自然语言查询，在 INDEX 数据库中匹配最相关的任务和工具能力。不参与任务逻辑，不消耗任务 AI 上下文。

## 技术选型

- **模型**: Ollama + qwen2.5:7b (4.7GB, 适配 8GB VRAM)
- **选型理由**: 中文语义理解强、结构化 JSON 输出稳定、4.7GB 留足显存余量、本地推理 <1s 延迟
- **备选方案**: 若 qwen2.5:7b 不可用，可用 llama3.2-vision:11b (7.8GB, 勉强塞入 8GB) 做 fallback

## 输入契约

```
输入：自然语言查询字符串 + 可选上下文提示

通过 CLI 调用：
  python matcher.py "<查询>" ["<上下文>"]

示例：
  python matcher.py "我需要反编译一个 PE 文件的函数" "用户在做逆向分析"
```

## 输出契约

```json
{
  "matched_tasks": [
    {"id": "软件逆向", "relevance": 0.92}
  ],
  "matched_capabilities": [
    {"id": "ghidra.decompile_function", "relevance": 0.95},
    {"id": "pefile_parser.extract_imports", "relevance": 0.73}
  ],
  "suggestion": "任务'软件逆向'可能相关，ghidra.decompile_function 是核心需要"
}
```

- 只返回 relevance >= 0.5 的条目
- 无匹配时返回空数组
- 若 JSON 解析失败，返回 error + raw_output 用于调试

## 工作流程

```
任务 AI 调用 matcher.py
        │
        ▼
Python 读取 index.db → 提取所有活跃摘要
        │
        ▼
构建 prompt → ollama run qwen2.5:7b
        │
        ▼
解析 JSON → 返回任务 AI
```

## 系统提示词（内嵌于 matcher.py）

核心约束：
- 只输出 JSON，不输出 markdown、不解释、不闲聊
- 语义匹配优先于字面匹配（"图片处理"→"搜图"）
- 相关度评分：0.9+ = 同一件事，0.7-0.89 = 相关领域，0.5-0.69 = 可能相关
- 无匹配时返回空数组，不要编造

## 已知局限

- 当前依赖 qwen2.5:7b，需 Ollama 运行中
- relevance 评分无绝对基准，迭代调优
- 摘要质量决定匹配质量 — 垃圾进垃圾出
- 不支持模糊拼音、不支持拼写纠错
