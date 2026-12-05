from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import engine, get_db

from app.redis_queue import enqueue

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="JobForge")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/jobs", response_model=schemas.JobOut, status_code=201)
def create_job(job_in: schemas.JobCreate, db: Session = Depends(get_db)):
    job = models.Job(**job_in.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    enqueue(job.id)
    return job


@app.get("/jobs/{job_id}", response_model=schemas.JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.get(models.Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job