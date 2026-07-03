# 上下文调度模块

## 定位

kon-OS 的内存管理单元。根据索引匹配结果，按需加载 L2（任务）和 L3（工具）的 CLAUDE.md 到任务 AI 的上下文中。

## 核心原则

- 不预加载 — 只有任务 AI 确定了具体任务或工具 ID 后才加载
- 不重复加载 — 同一次会话中已加载的内容缓存
- 可降级 — 如果调度模块不可用，任务 AI 可以直接读 CLAUDE.md 文件

## 输入

```json
{
  "load_tasks": ["软件逆向"],
  "load_capabilities": ["ghidra.decompile_function", "pefile_parser.extract_imports"]
}
```

## 输出

```json
{
  "loaded": {
    "tasks": {
      "软件逆向": "<CLAUDE.md 全文>"
    },
    "capabilities": {
      "ghidra.decompile_function": "<CLAUDE.md 全文>"
    }
  },
  "dependencies": {
    "ghidra.decompile_function": ["ghidra.list_functions"]
  }
}
```

## 加载顺序

```
1. 任务 AI 调用索引匹配器 → 获得 ID 列表
2. 任务 AI 调用上下文调度器 → 传入 ID 列表
3. 调度器读文件 → 检查依赖 → 返回所有需要的内容
4. 任务 AI 将返回内容纳入当前上下文
```

## 状态

**当前阶段：S1-设计。** 此模块尚未实现。暂时由任务 AI 直接读取 CLAUDE.md 文件作为替代。
