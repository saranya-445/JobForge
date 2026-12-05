from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    task_type: str
    payload: dict = Field(default_factory=dict)
    priority: int = 0


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_type: str
    payload: dict
    status: str
    priority: int
    attempts: int
    max_attempts: int
    created_at: datetime
    result: dict | None = None
    error: str | None = None
    updated_at: datetime