"""The admin's data import (D-032, C-012). ADMIN only.

POST starts the schedule and professors pipelines in the background (202; 409 while one runs).
A body `{"confirm": [codes]}` lets those faculties lose over 10% of their classes in that run.
GET answers the state of the current or last run.
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import data_import
from app.models import User
from app.routers.admin_bookings import require_admin

router = APIRouter(prefix="/api/admin/data-import", tags=["admin data import"])


class StartImport(BaseModel):
    confirm: list[str] = Field(default_factory=list, max_length=50)


@router.get("")
def import_state(admin: User = Depends(require_admin)) -> dict:
    return data_import.state()


@router.post("", status_code=202)
def start_import(body: StartImport | None = None, admin: User = Depends(require_admin)) -> dict:
    if not data_import.start(body.confirm if body else []):
        raise HTTPException(409, "An import is already running.")
    return data_import.state()
