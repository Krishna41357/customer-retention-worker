from checkpointer import checkpointer, pool
from database import Base, engine
from schema import activities, customers, messages, orders

Base.metadata.create_all(engine)
checkpointer.setup()  # LangGraph makes its own tables
pool.close()
print("Tables ready:", ", ".join(Base.metadata.tables))
