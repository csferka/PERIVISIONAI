import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import Table, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

import app.models  # noqa: F401  (registers tables)
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.seed.demo import DEMO_DOCUMENTS, DEMO_PASSWORD, TABLE_ORDER, build, document_key, sid

logger = logging.getLogger(__name__)

# Never overwritten on re-run, so a re-seed does not change a password or reset a timestamp.
_INSERT_ONLY = {"id", "password_hash", "created_at"}


def _upsert(session: Session, table: Table, rows: list[dict]) -> None:
    stmt = insert(table).values(rows)
    update = {c: stmt.excluded[c] for c in rows[0] if c not in _INSERT_ONLY}
    session.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=update))


def reset(session: Session) -> None:
    """Empty every application table (keeps alembic_version). For demo rehearsals."""
    names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    session.execute(text(f"TRUNCATE {names} CASCADE"))


def run(
    session: Session,
    today: date | None = None,
    now: datetime | None = None,
    *,
    wipe: bool = False,
) -> dict[str, int]:
    """Upsert the demo dataset. Idempotent; returns row counts per table.

    `wipe=True` truncates first, removing rows created while rehearsing the live demo.
    """
    if wipe:
        reset(session)
    tz = ZoneInfo(get_settings().timezone)
    now = now or datetime.now(tz)
    today = today or now.date()
    rows = build(today, now, hash_password(DEMO_PASSWORD), tz)

    _store_demo_images()
    counts: dict[str, int] = {}
    for name in TABLE_ORDER:
        table_rows = rows.tables.get(name, [])
        if table_rows:
            _upsert(session, Base.metadata.tables[name], table_rows)
        counts[name] = len(table_rows)
    session.commit()
    return counts


def _render(lines: tuple[str, ...]) -> bytes:
    """A plain printed-slip image; good enough to compare side by side on stage."""
    import io

    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=30)
    img = Image.new("RGB", (900, 1200), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        draw.text((60, 80 + i * 70), line, fill="black", font=font)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def _store_demo_images() -> None:
    from app.services import storage

    for patient_key, name, _, _, lines in DEMO_DOCUMENTS:
        pregnancy_id = sid(f"pregnancy:{patient_key}")
        storage.put(document_key(pregnancy_id, name), _render(lines), "image/jpeg")
