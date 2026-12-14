import sqlite3
from pathlib import Path
from typing import Optional


PROJECT_DIR = Path(__file__).resolve().parent
DATABASE_PATH = PROJECT_DIR / "data" / "banners.sqlite3"
BANNER_FIELDS = ("title", "product_name", "price_kopecks", "discount_percent", "is_active")
SELECT_BANNERS = "SELECT id, " + ", ".join(BANNER_FIELDS) + " FROM banners"


def initialize_database() -> None:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = (PROJECT_DIR / "schema.sql").read_text(encoding="utf-8")

    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.executescript(schema)
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in connection.execute("PRAGMA table_info(banners)")}
            if "is_active" not in columns:
                connection.execute(
                    """
                    ALTER TABLE banners ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (typeof(is_active) = 'integer' AND is_active IN (0, 1))
                    """
                )
    finally:
        connection.close()


def create_banner(
    title: str,
    product_name: str,
    price_kopecks: int,
    discount_percent: Optional[int] = None,
    is_active: bool = True,
) -> int:
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        cursor = connection.execute(
            """
            INSERT INTO banners (title, product_name, price_kopecks, discount_percent, is_active)
            VALUES (?, ?, ?, ?, ?)
            """,
            (title, product_name, price_kopecks, discount_percent, is_active),
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def banner_from_row(row: sqlite3.Row) -> dict:
    banner = dict(row)
    banner["is_active"] = bool(banner["is_active"])
    return banner


def select_banner(connection: sqlite3.Connection, banner_id: int) -> Optional[dict]:
    row = connection.execute(SELECT_BANNERS + " WHERE id = ?", (banner_id,)).fetchone()
    if row is None:
        return None
    return banner_from_row(row)


def list_banners() -> list[dict]:
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(SELECT_BANNERS + " ORDER BY id").fetchall()
        return [banner_from_row(row) for row in rows]
    finally:
        connection.close()


def get_banner(banner_id: int) -> Optional[dict]:
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.row_factory = sqlite3.Row
        return select_banner(connection, banner_id)
    finally:
        connection.close()


def update_banner(banner_id: int, values: dict) -> Optional[dict]:
    assignments = ", ".join(
        f"{field} = :{field}" for field in BANNER_FIELDS if field in values
    )
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        connection.row_factory = sqlite3.Row
        with connection:
            cursor = connection.execute(
                f"UPDATE banners SET {assignments} WHERE id = :id",
                {**values, "id": banner_id},
            )
            if cursor.rowcount:
                return select_banner(connection, banner_id)
        return None
    finally:
        connection.close()


def delete_banner(banner_id: int) -> bool:
    connection = sqlite3.connect(DATABASE_PATH)
    try:
        with connection:
            cursor = connection.execute("DELETE FROM banners WHERE id = ?", (banner_id,))
            return cursor.rowcount > 0
    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
    print(f"База готова: {DATABASE_PATH}")
