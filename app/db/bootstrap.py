from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


def _column_names(engine: Engine, table_name: str) -> set[str]:
    inspector = inspect(engine)
    if not inspector.has_table(table_name):
        return set()
    return {col["name"] for col in inspector.get_columns(table_name)}


def _run_sql(engine: Engine, sql: str) -> None:
    with engine.begin() as conn:
        conn.execute(text(sql))


def migrate_schema(engine: Engine) -> None:
    post_columns = _column_names(engine, "posts")
    if post_columns:
        if "body_raw" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN body_raw TEXT")
        if "content_format" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN content_format VARCHAR(20) NOT NULL DEFAULT 'markdown'")
        if "cover_image_url" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN cover_image_url VARCHAR(512) NOT NULL DEFAULT ''")
        if "is_featured" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN is_featured BOOLEAN NOT NULL DEFAULT 0")
        if "view_count" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN view_count INTEGER NOT NULL DEFAULT 0")
        if "category_id" not in post_columns:
            _run_sql(engine, "ALTER TABLE posts ADD COLUMN category_id INTEGER NULL")

        post_columns_after = _column_names(engine, "posts")
        if "body_raw" in post_columns_after and "content_markdown" in post_columns_after:
            # Backfill from legacy column when upgrading existing data.
            _run_sql(engine, "UPDATE posts SET body_raw = content_markdown WHERE body_raw IS NULL OR body_raw = ''")

    category_columns = _column_names(engine, "categories")
    if category_columns and "created_at" not in category_columns:
        _run_sql(engine, "ALTER TABLE categories ADD COLUMN created_at DATETIME NULL")

    tag_columns = _column_names(engine, "tags")
    if tag_columns and "created_at" not in tag_columns:
        _run_sql(engine, "ALTER TABLE tags ADD COLUMN created_at DATETIME NULL")
