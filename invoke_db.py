"""InvokeAI database reader (read-only)."""

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class InvokePrompt:
    prompt_text: str
    generation_count: int
    generation_modes: list[str] = field(default_factory=list)
    models: list[str] = field(default_factory=list)
    first_used: str = ""
    last_used: str = ""
    negative_prompt: str = ""


@dataclass
class DBStats:
    total_images: int = 0
    unique_prompts: int = 0
    images_with_metadata: int = 0
    null_metadata: int = 0


def load_prompts(db_path: Path) -> tuple[list[InvokePrompt], DBStats]:
    """Load and deduplicate prompts from an InvokeAI database (read-only).

    Returns (prompts sorted by gen count desc, stats).
    """
    uri = f"file:{db_path}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        stats = _collect_stats(conn)
        prompts = _extract_prompts(conn)
        return prompts, stats
    finally:
        conn.close()


def _collect_stats(conn: sqlite3.Connection) -> DBStats:
    cur = conn.cursor()
    total = cur.execute("SELECT COUNT(*) FROM images").fetchone()[0]
    with_meta = cur.execute(
        "SELECT COUNT(*) FROM images WHERE metadata IS NOT NULL"
    ).fetchone()[0]
    unique = cur.execute(
        "SELECT COUNT(DISTINCT json_extract(metadata, '$.positive_prompt')) "
        "FROM images WHERE metadata IS NOT NULL"
    ).fetchone()[0]
    return DBStats(
        total_images=total,
        unique_prompts=unique,
        images_with_metadata=with_meta,
        null_metadata=total - with_meta,
    )


def _extract_prompts(conn: sqlite3.Connection) -> list[InvokePrompt]:
    sql = """
        SELECT
            json_extract(metadata, '$.positive_prompt')   AS prompt,
            COUNT(*)                                       AS gen_count,
            GROUP_CONCAT(DISTINCT json_extract(metadata, '$.generation_mode')) AS modes,
            GROUP_CONCAT(DISTINCT json_extract(metadata, '$.model.name'))      AS model_names,
            MIN(created_at)                                AS first_used,
            MAX(created_at)                                AS last_used,
            -- pick any non-null negative prompt from the group
            MAX(json_extract(metadata, '$.negative_prompt')) AS neg_prompt
        FROM images
        WHERE metadata IS NOT NULL
          AND json_extract(metadata, '$.positive_prompt') IS NOT NULL
        GROUP BY json_extract(metadata, '$.positive_prompt')
        ORDER BY gen_count DESC
    """
    rows = conn.execute(sql).fetchall()
    prompts: list[InvokePrompt] = []
    for r in rows:
        prompts.append(InvokePrompt(
            prompt_text=r["prompt"],
            generation_count=r["gen_count"],
            generation_modes=_split(r["modes"]),
            models=_split(r["model_names"]),
            first_used=r["first_used"] or "",
            last_used=r["last_used"] or "",
            negative_prompt=r["neg_prompt"] or "",
        ))
    return prompts


def _split(csv_str: str | None) -> list[str]:
    if not csv_str:
        return []
    return [s.strip() for s in csv_str.split(",") if s.strip()]
