from alembic import command
from sqlalchemy import create_engine, inspect

from app.models import Base
from tests.conftest import alembic_config


def test_upgrade_downgrade_upgrade_roundtrip(recreate_database) -> None:
    url = recreate_database("perinatal_test_migrations")
    cfg = alembic_config(url)

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")

    engine = create_engine(url)
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    engine.dispose()
    assert tables == set(Base.metadata.tables)


def test_design_indexes_exist(engine) -> None:
    """Design §8 names three indexes the dashboard queries depend on."""
    insp = inspect(engine)

    def cols(table: str) -> list[list[str]]:
        return [ix["column_names"] for ix in insp.get_indexes(table)]

    assert ["doctor_id", "status"] in cols("alert")
    assert ["doctor_id", "current_zone"] in cols("pregnancy")
    zone_event_ix = {ix["name"]: ix for ix in insp.get_indexes("zone_event")}
    ix = zone_event_ix["ix_zone_event_pregnancy_id_created_at"]
    assert ix["column_names"][0] == "pregnancy_id"
    assert ix["column_sorting"] == {"created_at": ("desc",)}
