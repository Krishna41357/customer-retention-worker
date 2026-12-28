from fastapi import FastAPI

app = FastAPI(title="Customer Retention Agent")


@app.get("/health")
def health():
    return {"status": "ok"}
