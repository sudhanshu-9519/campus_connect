from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)):
    version = get_settings().app_version
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        body = HealthOut(status="degraded", database="unavailable", version=version)
        return JSONResponse(status_code=503, content=body.model_dump())
    return HealthOut(status="ok", database="ok", version=version)
