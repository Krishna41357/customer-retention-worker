from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI

from api.routes import router
from core.checkpointer import pool
from core.database import SessionLocal
from services.metrics import save_metrics
from workflow.orchestrator import run_audit


def save_daily_metrics():
    with SessionLocal() as db:
        save_metrics(db)
        db.commit()


# If the app was busy at the exact time, a job may still start up to an hour late
scheduler = BackgroundScheduler(timezone="Asia/Kolkata", job_defaults={"misfire_grace_time": 3600})
# Metrics come first, so each row shows the shop before that day's audit
scheduler.add_job(save_daily_metrics, "cron", hour=9, id="metrics")
scheduler.add_job(run_audit, "cron", hour=10, id="audit")


@asynccontextmanager
async def lifespan(app):
    scheduler.start()
    yield
    scheduler.shutdown()  # Waits for a running audit to finish
    pool.close()


app = FastAPI(title="Customer Retention Agent", lifespan=lifespan)
app.include_router(router)
