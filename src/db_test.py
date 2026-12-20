from sqlalchemy import text

from db import get_engine

engine = get_engine()

with engine.connect() as conn:
    print(conn.execute(text('SELECT version()')).scalar())
    schemas = conn.execute(text(
        "SELECT schema_name FROM information_schema.schemata "
        "WHERE schema_name IN ('raw', 'staging', 'analytics') "
        "ORDER BY schema_name"
    )).fetchall()
    print('Schemas found:', [s[0] for s in schemas])
    