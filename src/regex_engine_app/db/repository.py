import logging
from datetime import datetime

from regex_engine_app.db.database import get_connection

logger = logging.getLogger(__name__)


def create_scan(source_type: str, locator_type: str, location: str, status: str) -> tuple[int, datetime]:
    logger.info("Creating scan record", extra={"source_type": source_type, "location": location})
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO scans (source_type, locator_type, location, status)
            VALUES (?, ?, ?, ?)
            """,
            (source_type, locator_type, location, status),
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


def get_all_scans_with_matches() -> list[dict[str, object]]:
    logger.info("Fetching all scans with matches")
    with get_connection() as conn:
        scan_rows = conn.execute(
            """
            SELECT id, source_type, locator_type, location, status, created_at
            FROM scans
            ORDER BY id DESC
            """
        ).fetchall()

        matches_rows = conn.execute(
            """
            SELECT scan_id, pattern, matched_text
            FROM matches
            ORDER BY id ASC
            """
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
