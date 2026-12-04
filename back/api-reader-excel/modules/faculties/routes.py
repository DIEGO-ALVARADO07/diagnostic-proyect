"""Facultades.

Ver, crear, editar y desactivar pide ``manage_faculties``. Ver las
desactivadas, reactivarlas y eliminarlas permanentemente es solo del
superadmin.
"""

from fastapi import APIRouter, Depends, status

from core.db_session import DbSession
from modules.faculties.dtos import FacultyCreateRequest, FacultyResponse, FacultyUpdateRequest
from modules.faculties.service import FacultyService
from modules.security.dependencies import (
    CurrentAccount,
    require_permission,
    require_superadmin,
)
from modules.security.entities.permission import PermissionCode

_MANAGE = [Depends(require_permission(PermissionCode.MANAGE_FACULTIES))]
_ADMIN = [Depends(require_superadmin)]

router = APIRouter(prefix="/faculties", tags=["faculties"])


@router.get("", response_model=list[FacultyResponse], dependencies=_MANAGE)
def list_faculties(db: DbSession) -> list[FacultyResponse]:
    return FacultyService(db).list_faculties(active=True)


@router.get("/inactive", response_model=list[FacultyResponse], dependencies=_ADMIN)
def list_inactive_faculties(db: DbSession) -> list[FacultyResponse]:
    return FacultyService(db).list_faculties(active=False)


@router.post(
    "", response_model=FacultyResponse, status_code=status.HTTP_201_CREATED, dependencies=_MANAGE
)
def create_faculty(
    payload: FacultyCreateRequest, account: CurrentAccount, db: DbSession
) -> FacultyResponse:
    return FacultyService(db).create_faculty(payload, account)


@router.patch("/{faculty_id}", response_model=FacultyResponse, dependencies=_MANAGE)
def update_faculty(
    faculty_id: int, payload: FacultyUpdateRequest, account: CurrentAccount, db: DbSession
) -> FacultyResponse:
    return FacultyService(db).update_faculty(faculty_id, payload, account)


@router.delete(
    "/{faculty_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_MANAGE
)
def deactivate_faculty(faculty_id: int, account: CurrentAccount, db: DbSession) -> None:
    FacultyService(db).deactivate_faculty(faculty_id, account)


@router.post("/{faculty_id}/reactivate", response_model=FacultyResponse, dependencies=_ADMIN)
def reactivate_faculty(faculty_id: int, account: CurrentAccount, db: DbSession) -> FacultyResponse:
    return FacultyService(db).reactivate_faculty(faculty_id, account)


@router.delete(
    "/{faculty_id}/permanent", status_code=status.HTTP_204_NO_CONTENT, dependencies=_ADMIN
)
def delete_faculty_permanently(faculty_id: int, account: CurrentAccount, db: DbSession) -> None:
    FacultyService(db).delete_faculty_permanently(faculty_id, account)
