import sqlite3
from regex_engine_app.core.settings import get_settings


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_settings().db_path)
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
                queued_at TEXT,
                started_at TEXT,
                completed_at TEXT,
                failed_at TEXT,
                canceled_at TEXT,
                error_message TEXT,
                request_payload TEXT,
                retry_of_scan_id INTEGER,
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
        _ensure_scans_columns(conn)
        _seed_demo_tenants(conn)


def _ensure_scans_columns(conn: sqlite3.Connection) -> None:
    columns = conn.execute("PRAGMA table_info(scans)").fetchall()
    column_names = {column["name"] for column in columns}
    required: dict[str, str] = {
        "tenant_id": "INTEGER",
        "queued_at": "TEXT",
        "started_at": "TEXT",
        "completed_at": "TEXT",
        "failed_at": "TEXT",
        "canceled_at": "TEXT",
        "error_message": "TEXT",
        "request_payload": "TEXT",
        "retry_of_scan_id": "INTEGER",
    }
    for column_name, column_type in required.items():
        if column_name not in column_names:
            conn.execute(f"ALTER TABLE scans ADD COLUMN {column_name} {column_type}")


def _seed_demo_tenants(conn: sqlite3.Connection) -> None:
    settings = get_settings()
    if not settings.seed_demo_tenants:
        return

    conn.execute("INSERT OR IGNORE INTO tenants (name) VALUES (?)", (settings.tenant_a.name,))
    conn.execute("INSERT OR IGNORE INTO tenants (name) VALUES (?)", (settings.tenant_b.name,))

    tenant_a = conn.execute("SELECT id FROM tenants WHERE name = ?", (settings.tenant_a.name,)).fetchone()
    tenant_b = conn.execute("SELECT id FROM tenants WHERE name = ?", (settings.tenant_b.name,)).fetchone()
    if tenant_a:
        conn.execute(
            "INSERT OR IGNORE INTO api_keys (tenant_id, api_key) VALUES (?, ?)",
            (int(tenant_a["id"]), settings.tenant_a.api_key),
        )
    if tenant_b:
        conn.execute(
            "INSERT OR IGNORE INTO api_keys (tenant_id, api_key) VALUES (?, ?)",
            (int(tenant_b["id"]), settings.tenant_b.api_key),
        )
