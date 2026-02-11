import sqlite3
from pathlib import Path

DB_PATH = Path("./regex_engine.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE
            );

            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER NOT NULL,
                api_key TEXT NOT NULL UNIQUE,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id)
            );

            CREATE TABLE IF NOT EXISTS scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id INTEGER,
                source_type TEXT NOT NULL,
                locator_type TEXT NOT NULL,
                location TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id)
            );

            CREATE TABLE IF NOT EXISTS matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                scan_id INTEGER NOT NULL,
                pattern TEXT NOT NULL,
                matched_text TEXT NOT NULL,
                FOREIGN KEY (scan_id) REFERENCES scans(id)
            );
            """
        )
        _ensure_scans_tenant_column(conn)
        _seed_demo_tenants(conn)


def _ensure_scans_tenant_column(conn: sqlite3.Connection) -> None:
    columns = conn.execute("PRAGMA table_info(scans)").fetchall()
    column_names = {column["name"] for column in columns}
    if "tenant_id" not in column_names:
        conn.execute("ALTER TABLE scans ADD COLUMN tenant_id INTEGER")


def _seed_demo_tenants(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT OR IGNORE INTO tenants (name) VALUES (?)", ("tenant-a",))
    conn.execute("INSERT OR IGNORE INTO tenants (name) VALUES (?)", ("tenant-b",))

    tenant_a = conn.execute("SELECT id FROM tenants WHERE name = ?", ("tenant-a",)).fetchone()
    tenant_b = conn.execute("SELECT id FROM tenants WHERE name = ?", ("tenant-b",)).fetchone()
    if tenant_a:
        conn.execute(
            "INSERT OR IGNORE INTO api_keys (tenant_id, api_key) VALUES (?, ?)",
            (int(tenant_a["id"]), "demo-key-tenant-a"),
        )
    if tenant_b:
        conn.execute(
            "INSERT OR IGNORE INTO api_keys (tenant_id, api_key) VALUES (?, ?)",
            (int(tenant_b["id"]), "demo-key-tenant-b"),
        )
