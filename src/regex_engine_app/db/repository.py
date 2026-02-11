import logging
from datetime import datetime

from regex_engine_app.db.database import get_connection

logger = logging.getLogger(__name__)


def create_scan(
    tenant_id: int, source_type: str, locator_type: str, location: str, status: str
) -> tuple[int, datetime]:
    logger.info("Creating scan record", extra={"source_type": source_type, "location": location})
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO scans (tenant_id, source_type, locator_type, location, status)
            VALUES (?, ?, ?, ?, ?)
            """,
            (tenant_id, source_type, locator_type, location, status),
        )
        scan_id = int(cursor.lastrowid)
        row = conn.execute("SELECT created_at FROM scans WHERE id = ?", (scan_id,)).fetchone()

    created_at = datetime.fromisoformat(row["created_at"])
    return scan_id, created_at


def insert_matches(scan_id: int, pattern_to_matches: dict[str, list[str]]) -> None:
    logger.info("Inserting matches", extra={"scan_id": scan_id})
    with get_connection() as conn:
        for pattern, matches in pattern_to_matches.items():
            for matched_text in matches:
                conn.execute(
                    """
                    INSERT INTO matches (scan_id, pattern, matched_text)
                    VALUES (?, ?, ?)
                    """,
                    (scan_id, pattern, matched_text),
                )


def update_scan_status(scan_id: int, status: str) -> None:
    logger.info("Updating scan status", extra={"scan_id": scan_id, "status": status})
    with get_connection() as conn:
        conn.execute("UPDATE scans SET status = ? WHERE id = ?", (status, scan_id))


def get_all_scans_with_matches(tenant_id: int) -> list[dict[str, object]]:
    logger.info("Fetching tenant scans with matches", extra={"tenant_id": tenant_id})
    with get_connection() as conn:
        scan_rows = conn.execute(
            """
            SELECT id, source_type, locator_type, location, status, created_at
            FROM scans
            WHERE tenant_id = ?
            ORDER BY id DESC
            """,
            (tenant_id,),
        ).fetchall()

        matches_rows = conn.execute(
            """
            SELECT matches.scan_id, matches.pattern, matches.matched_text
            FROM matches
            JOIN scans ON scans.id = matches.scan_id
            WHERE scans.tenant_id = ?
            ORDER BY matches.id ASC
            """,
            (tenant_id,),
        ).fetchall()

    matches_by_scan_id: dict[int, list[dict[str, str]]] = {}
    for row in matches_rows:
        scan_id = int(row["scan_id"])
        matches_by_scan_id.setdefault(scan_id, []).append(
            {"pattern": row["pattern"], "matched_text": row["matched_text"]}
        )

    scans: list[dict[str, object]] = []
    for row in scan_rows:
        scan_id = int(row["id"])
        scans.append(
            {
                "scan_id": scan_id,
                "source_type": row["source_type"],
                "locator_type": row["locator_type"],
                "location": row["location"],
                "status": row["status"],
                "created_at": datetime.fromisoformat(row["created_at"]),
                "matches": matches_by_scan_id.get(scan_id, []),
            }
        )
    return scans


def query_scans_with_matches(
    tenant_id: int,
    limit: int,
    offset: int,
    status: str | None = None,
    source_type: str | None = None,
    locator_type: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict[str, object]:
    logger.info(
        "Querying tenant scans with filters",
        extra={
            "tenant_id": tenant_id,
            "limit": limit,
            "offset": offset,
            "status": status,
            "source_type": source_type,
            "locator_type": locator_type,
            "created_from": created_from,
            "created_to": created_to,
            "sort_by": sort_by,
            "sort_order": sort_order,
        },
    )
    where_clauses = ["tenant_id = ?"]
    where_params: list[object] = [tenant_id]

    if status is not None:
        where_clauses.append("status = ?")
        where_params.append(status)
    if source_type is not None:
        where_clauses.append("source_type = ?")
        where_params.append(source_type)
    if locator_type is not None:
        where_clauses.append("locator_type = ?")
        where_params.append(locator_type)
    if created_from is not None:
        where_clauses.append("created_at >= ?")
        where_params.append(created_from)
    if created_to is not None:
        where_clauses.append("created_at <= ?")
        where_params.append(created_to)

    where_sql = " AND ".join(where_clauses)

    safe_sort_by = "created_at" if sort_by not in {"created_at", "id"} else sort_by
    safe_sort_order = "DESC" if sort_order.lower() != "asc" else "ASC"

    with get_connection() as conn:
        total_row = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM scans
            WHERE {where_sql}
            """,
            tuple(where_params),
        ).fetchone()
        total = int(total_row["total"]) if total_row else 0

        scan_rows = conn.execute(
            f"""
            SELECT id, source_type, locator_type, location, status, created_at
            FROM scans
            WHERE {where_sql}
            ORDER BY {safe_sort_by} {safe_sort_order}, id DESC
            LIMIT ? OFFSET ?
            """,
            tuple([*where_params, limit, offset]),
        ).fetchall()

        scan_ids = [int(row["id"]) for row in scan_rows]
        matches_by_scan_id: dict[int, list[dict[str, str]]] = {}
        if scan_ids:
            placeholders = ",".join(["?"] * len(scan_ids))
            match_rows = conn.execute(
                f"""
                SELECT scan_id, pattern, matched_text
                FROM matches
                WHERE scan_id IN ({placeholders})
                ORDER BY id ASC
                """,
                tuple(scan_ids),
            ).fetchall()
            for row in match_rows:
                sid = int(row["scan_id"])
                matches_by_scan_id.setdefault(sid, []).append(
                    {"pattern": row["pattern"], "matched_text": row["matched_text"]}
                )

    items: list[dict[str, object]] = []
    for row in scan_rows:
        scan_id = int(row["id"])
        items.append(
            {
                "scan_id": scan_id,
                "source_type": row["source_type"],
                "locator_type": row["locator_type"],
                "location": row["location"],
                "status": row["status"],
                "created_at": datetime.fromisoformat(row["created_at"]),
                "matches": matches_by_scan_id.get(scan_id, []),
            }
        )

    return {"items": items, "total": total, "limit": limit, "offset": offset}


def get_scan_with_matches(tenant_id: int, scan_id: int) -> dict[str, object] | None:
    logger.info("Fetching tenant scan", extra={"tenant_id": tenant_id, "scan_id": scan_id})
    with get_connection() as conn:
        scan_row = conn.execute(
            """
            SELECT id, source_type, locator_type, location, status, created_at
            FROM scans
            WHERE tenant_id = ? AND id = ?
            """,
            (tenant_id, scan_id),
        ).fetchone()
        if scan_row is None:
            return None

        match_rows = conn.execute(
            """
            SELECT pattern, matched_text
            FROM matches
            WHERE scan_id = ?
            ORDER BY id ASC
            """,
            (scan_id,),
        ).fetchall()

    return {
        "scan_id": int(scan_row["id"]),
        "source_type": scan_row["source_type"],
        "locator_type": scan_row["locator_type"],
        "location": scan_row["location"],
        "status": scan_row["status"],
        "created_at": datetime.fromisoformat(scan_row["created_at"]),
        "matches": [
            {"pattern": row["pattern"], "matched_text": row["matched_text"]} for row in match_rows
        ],
    }


def resolve_tenant_by_api_key(api_key: str) -> dict[str, object] | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT tenants.id AS tenant_id, tenants.name AS tenant_name
            FROM api_keys
            JOIN tenants ON tenants.id = api_keys.tenant_id
            WHERE api_keys.api_key = ?
            """,
            (api_key,),
        ).fetchone()
    if row is None:
        return None
    return {"tenant_id": int(row["tenant_id"]), "tenant_name": row["tenant_name"]}
