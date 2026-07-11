from sqlalchemy import Column, String, Float, DateTime, Integer
from app.database.session import Base
import datetime

class TelemetryLog(Base):
    __tablename__ = "telemetry_logs"

    id = Column(Integer, primary_key=True, index=True)
    package_id = Column(String, index=True)
    courier_id = Column(String)
    status = Column(String)
    current_location = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)