-- v0.1.0: Initial schema
-- kon-OS 索引数据库初始建表

CREATE TABLE IF NOT EXISTS task (
    id          TEXT PRIMARY KEY,       -- 目录名，如 "搜图"
    summary     TEXT NOT NULL,          -- 一行摘要（20-40字），索引AI语义匹配用
    status      TEXT DEFAULT 'active',  -- active / done / hold / kill
    phase       TEXT,                   -- S0-S4
    breakpoint  TEXT,                   -- 上次中断点描述
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS capability (
    id          TEXT PRIMARY KEY,       -- "package.function_name"
    package     TEXT NOT NULL,          -- 所属工具包名
    name        TEXT NOT NULL,          -- 函数名
    description TEXT NOT NULL,          -- 一行描述（15-30字）
    input_json  TEXT NOT NULL,          -- JSON Schema 输入定义
    output_json TEXT NOT NULL,          -- JSON Schema 输出定义
    example     TEXT,                   -- 调用示例
    version     TEXT DEFAULT '0.1.0',
    status      TEXT DEFAULT 'active',  -- active / deprecated / broken
    created_at  TEXT DEFAULT (datetime('now')),
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS dependency (
    capability_id   TEXT REFERENCES capability(id),
    depends_on_id   TEXT REFERENCES capability(id),
    version_req     TEXT,               -- ">=0.3.0"
    PRIMARY KEY (capability_id, depends_on_id)
);

CREATE TABLE IF NOT EXISTS task_capability (
    task_id         TEXT REFERENCES task(id),
    capability_id   TEXT REFERENCES capability(id),
    PRIMARY KEY (task_id, capability_id)
);

-- Schema version tracking
CREATE TABLE IF NOT EXISTS _migration (
    version     TEXT PRIMARY KEY,
    applied_at  TEXT DEFAULT (datetime('now'))
);

INSERT INTO _migration (version) VALUES ('0.1.0');
