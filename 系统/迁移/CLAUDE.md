# 迁移模块

## 定位

kon-OS 数据库 schema 的版本管理系统。每次 schema 变更记录为一次迁移脚本，按版本号顺序执行。

## 当前 Schema 版本

**v0.1.0** — 初始设计，尚未在 index.db 中实际创建表。

## 迁移规范

- 每个迁移文件命名为 `v<版本号>.sql`，如 `v0.1.0.sql`
- 迁移不可逆（只向前不回滚）
- 迁移执行前备份 index.db
- 迁移脚本包含 CREATE TABLE 或 ALTER TABLE 语句

## 计划中的 Migration

### v0.1.0 — 初始建表

```sql
CREATE TABLE task (
    id TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    status TEXT DEFAULT 'active',
    phase TEXT,
    breakpoint TEXT,
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE capability (
    id TEXT PRIMARY KEY,
    package TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    input_json TEXT NOT NULL,
    output_json TEXT NOT NULL,
    example TEXT,
    version TEXT DEFAULT '0.1.0',
    status TEXT DEFAULT 'active',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE dependency (
    capability_id TEXT REFERENCES capability(id),
    depends_on_id TEXT REFERENCES capability(id),
    version_req TEXT,
    PRIMARY KEY (capability_id, depends_on_id)
);

CREATE TABLE task_capability (
    task_id TEXT REFERENCES task(id),
    capability_id TEXT REFERENCES capability(id),
    PRIMARY KEY (task_id, capability_id)
);
```

## 状态

**当前阶段：S1-设计。** index.db 尚未创建，将在首次实际使用时执行 v0.1.0。
