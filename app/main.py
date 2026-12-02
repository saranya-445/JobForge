from fastapi import FastAPI

app = FastAPI(title="JobForge")

@app.get("/health")
def health():
    return {"status": "ok"}