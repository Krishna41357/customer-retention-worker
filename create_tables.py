from database import Base, engine
from schema import activities, customers, messages, orders

Base.metadata.create_all(engine)
print("Tables ready:", ", ".join(Base.metadata.tables))
