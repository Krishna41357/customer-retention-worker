from sqlalchemy import text

from core.checkpointer import checkpointer, pool
from core.database import Base, engine
from schema import activities, customers, messages, metrics, orders

Base.metadata.create_all(engine)
# create_all doesn't add new columns to a table that already exists
with engine.begin() as connection:
    connection.execute(text("ALTER TABLE activities ADD COLUMN IF NOT EXISTS approach VARCHAR"))
    connection.execute(text("ALTER TABLE activities ADD COLUMN IF NOT EXISTS offer_code VARCHAR"))
    connection.execute(text("ALTER TABLE activities ADD COLUMN IF NOT EXISTS owner_decided_at TIMESTAMPTZ"))
checkpointer.setup()  # LangGraph makes its own tables
pool.close()
print("Tables ready:", ", ".join(Base.metadata.tables))
