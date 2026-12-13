from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class ReportCreate(BaseModel):
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=8, max_length=3000)
    location: str = Field(min_length=2, max_length=240)
    latitude: Optional[float] = None
    longitude: Optional[float] = None

class StatusUpdate(BaseModel):
    status: str
    note: str = ""

class ReportOut(BaseModel):
    id: int
    title: str
    description: str
    category: str
    severity: str
    priority: int
    status: str
    location: str
    latitude: Optional[float]
    longitude: Optional[float]
    image_url: Optional[str]
    duplicate_of: Optional[int]
    ai_note: str
    created_at: datetime
    class Config:
        from_attributes = True
