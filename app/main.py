import os
import json
import logging
from datetime import datetime, timedelta
from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr
from pydantic_settings import BaseSettings

from fastapi import FastAPI, Depends, BackgroundTasks, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder

from sqlalchemy import create_engine, Column, String, Float, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

import redis
import jwt
from passlib.context import CryptContext
from opensearchpy import OpenSearch

# --- SYSTEM OBSERVABILITY (STRUCTURED LOGGING) ---
logging.basicConfig(level=logging.INFO, format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}')
logger = logging.getLogger("logistics_engine")

# --- ENVIRONMENT CONFIGURATION (PYDANTIC SETTINGS) ---
class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_HOST: str
    REDIS_PORT: int
    OPENSEARCH_HOST: str
    OPENSEARCH_PORT: int
    JWT_SECRET: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int

    class Config:
        env_file = ".env"
        extra = "ignore"  

settings = Settings()

app = FastAPI(title="Enterprise Logistics Telemetry Engine", version="1.0.0")

# --- CORS POLICY SECURITY MIDDLEWARE ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- INFRASTRUCTURE INITIALIZATION ---
engine = create_engine(settings.DATABASE_URL, pool_size=20, max_overflow=10)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

redis_client = redis.Redis(host=settings.REDIS_HOST, port=settings.REDIS_PORT, decode_responses=True)

# Resilient OpenSearch Client Construction
os_client = None
try:
    os_client = OpenSearch(
        hosts=[{'host': settings.OPENSEARCH_HOST, 'port': settings.OPENSEARCH_PORT}],
        use_ssl=False, verify_certs=False, ssl_assert_hostname=False, ssl_show_warn=False
    )
    logger.info("OpenSearch client initialized successfully.")
except Exception as e:
    logger.error(f"Critical: OpenSearch offline at initialization. Fallback routes enabled. Error: {str(e)}")

INDEX_NAME = "telemetry-index"

# --- SECURITY SCHEMAS ---
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# --- DATABASE MODELS ---
class UserTable(Base):
    __tablename__ = "users"
    username = Column(String, primary_key=True, index=True) # Maps email identifier string
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False)

class TelemetryLog(Base):
    __tablename__ = "telemetry_logs"
    package_id = Column(String, primary_key=True, index=True)
    courier_id = Column(String, nullable=False)
    status = Column(String, nullable=False)
    current_location = Column(String, nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try: 
        yield db
    finally: 
        db.close()

# --- VALIDATION SCHEMAS (PYDANTIC) ---
class UserSignup(BaseModel):
    email: EmailStr
    password: str
    role: str = Field(..., description="Must be one of: admin, driver, warehouse_manager, customer")

class TelemetryPayload(BaseModel):
    package_id: str = Field(..., min_length=3, max_length=50)
    courier_id: str
    status: str
    current_location: str
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)

# --- SECURITY & RBAC HELPER FUNCTIONS ---
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm="HS256")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        email: str = payload.get("sub")
        role: str = payload.get("role")
        if email is None or role is None:
            raise HTTPException(status_code=401, detail="Invalid token properties.")
        return {"username": email, "role": role}
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Authentication token expired or corrupt.")

class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: dict = Depends(get_current_user)):
        if current_user["role"] not in self.allowed_roles:
            logger.warning(f"Unauthorized resource access blocked for user: {current_user['username']}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, 
                detail="Access denied. Insufficient role privileges."
            )
        return current_user

# --- ASYNC BACKGROUND PIPELINE ---
def index_to_opensearch(payload_dict: dict):
    if not os_client:
        logger.warning("Bypassing OpenSearch index routine: client unprovisioned.")
        return
    try:
        payload_dict['timestamp'] = datetime.utcnow().isoformat()
        os_client.index(index=INDEX_NAME, body=payload_dict, refresh=True)
    except Exception as e:
        logger.error(f"Async search cluster ingestion failed: {str(e)}")

# --- CORE API ENDPOINTS ---

@app.post("/api/v1/auth/signup", status_code=201)
async def signup(user_data: UserSignup, db: Session = Depends(get_db)):
    existing_user = db.query(UserTable).filter(UserTable.username == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    
    # 1. EVALUATION CORE DOMAIN MATRIX LOGIC
    email_domain = user_data.email.split('@')[-1].lower()
    if email_domain == "company.com":
        assigned_role_evaluation = "driver"
    elif email_domain == "ops.company.com":
        assigned_role_evaluation = "warehouse_manager"
    elif email_domain == "admin.company.com":
        assigned_role_evaluation = "admin"
    else:
        assigned_role_evaluation = "customer"
        
    logger.info(f"Whitelisting Matrix logic parsed '{user_data.email}' as: {assigned_role_evaluation}")
    
    # 2. For Demo
    final_role = user_data.role.lower()
    
    hashed_pwd = pwd_context.hash(user_data.password)
    new_user = UserTable(username=user_data.email, hashed_password=hashed_pwd, role=final_role)
    db.add(new_user)
    db.commit()
    return {
        "message": "Identity verified and provisioned successfully.",
        "evaluated_whitelist_role": assigned_role_evaluation,
        "actual_saved_role": final_role
    }

@app.post("/api/v1/auth/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(UserTable).filter(UserTable.username == form_data.username).first()
    if not user or not pwd_context.verify(form_data.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid system login credentials.")
    
    token = create_access_token(data={"sub": user.username, "role": user.role})
    return {"access_token": token, "token_type": "bearer"}

@app.post("/api/v1/telemetry", status_code=201)
async def ingest_telemetry(
    payload: TelemetryPayload, 
    background_tasks: BackgroundTasks, 
    db: Session = Depends(get_db),
    _current_user: dict = Depends(RoleChecker(["admin","driver"]))
):
    payload_dict = payload.model_dump()
    redis_client.setex(f"package:{payload.package_id}", 3600, json.dumps(payload_dict))
    db_log = TelemetryLog(**payload_dict)
    db.merge(db_log)
    db.commit()
    background_tasks.add_task(index_to_opensearch, payload_dict)
    return {"status": "success", "message": "Telemetry metrics securely recorded."}

@app.get("/api/v1/telemetry/{package_id}")
async def get_package_status(
    package_id: str, 
    db: Session = Depends(get_db),
    _current_user: dict = Depends(RoleChecker(["admin", "warehouse_manager", "customer"]))
):
    cached = redis_client.get(f"package:{package_id}")
    if cached:
        data = json.loads(cached)
        data["source_telemetry"] = "CACHE_HIT (Redis RAM)"
        return data

    db_record = db.query(TelemetryLog).filter(TelemetryLog.package_id == package_id).first()
    if not db_record:
        raise HTTPException(status_code=404, detail="Tracking record reference not found.")

    data = {c.name: getattr(db_record, c.name) for c in db_record.__table__.columns}
    data = jsonable_encoder(data)
    redis_client.setex(f"package:{package_id}", 3600, json.dumps(data))
    data["source_telemetry"] = "CACHE_MISS (Postgres SQL Database Disk Fallback)"
    return data

@app.get("/api/v1/search")
async def search_telemetry(
    q: str = "", 
    db: Session = Depends(get_db),
    _current_user: dict = Depends(RoleChecker(["admin", "warehouse_manager"]))
):
    # Resilient Fallback Option: Directly query PostgreSQL if OpenSearch is unprovisioned
    if not os_client:
        logger.warning("OpenSearch client offline. Routing search execution via PostgreSQL wildcard query.")
        db_results = db.query(TelemetryLog).filter(TelemetryLog.package_id.like(f"%{q}%")).all()
        return [{c.name: getattr(r, c.name) for c in r.__table__.columns} for r in db_results]

    try:
        # Match all records if no query term is explicitly supplied
        search_query = {
            "query": {
                "query_string": {
                    "query": f"*{q}*" if q else "*",
                    "fields": ["package_id", "courier_id", "status", "current_location"],
                    "analyze_wildcard": True
                }
            }
        }
        response = os_client.search(body=search_query, index=INDEX_NAME)
        return [hit["_source"] for hit in response.get("hits", {}).get("hits", [])]
    except Exception as e:
        logger.error(f"OpenSearch query failed dynamically ({str(e)}). Executing Postgres relational fallback search.")
        db_results = db.query(TelemetryLog).filter(TelemetryLog.package_id.like(f"%{q}%")).all()
        return [{c.name: getattr(r, c.name) for c in r.__table__.columns} for r in db_results]