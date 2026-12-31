from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from core.database import DATABASE_URL

pool = ConnectionPool(
    DATABASE_URL,
    min_size=1,
    max_size=5,
    open=True,
    check=ConnectionPool.check_connection,  # Replaces connections that died while idle
    kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None},
)

# Saves the graph's state after every step, so a stopped run can continue
checkpointer = PostgresSaver(pool)
