from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class TelemetryPayload(BaseModel):
    package_id: str = Field(..., example="order123")
    courier_id: str = Field(..., example="driver5")
    status: str = Field(..., example="delivered")
    current_location: str = Field(..., example="Boston Warehouse")
    latitude: float = Field(..., example=47.6062)
    longitude: float = Field(..., example=-122.3321)
    timestamp: Optional[datetime] = Field(default_factory=datetime.utcnow)

class TelemetryResponse(BaseModel):
    package_id: str
    status: str
    source: str