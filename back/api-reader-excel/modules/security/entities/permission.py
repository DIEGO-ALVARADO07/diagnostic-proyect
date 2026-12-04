"""Permisos: qué acciones puede hacer un rol.

Las rutas revisan un **código** de permiso (``PermissionCode``). Los permisos
del sistema (``is_system``) los crea la migración: desde la interfaz se cambia
su nombre y descripción, y a qué roles se asignan, pero su código no se cambia
ni se borra, porque las rutas dependen de él.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from core.orm import Base, DeactivationMixin, utcnow


class PermissionCode(StrEnum):
    VIEW_RESULTS = "view_results"
    """Dashboard, ESE y CORHUILA: resultados, filtros y detalle."""
    VIEW_PROGRAMS = "view_programs"
    VIEW_PARTICIPATION = "view_participation"
    """Participación: por programa, cuántos debían presentar cada prueba y cuántos lo hicieron."""
    VIEW_STUDENTS = "view_students"
    VIEW_COURSES = "view_courses"
    MANAGE_COURSES = "manage_courses"
    """Crear, inscribir y eliminar (desactivar) cursos."""
    UPLOAD_EXCEL = "upload_excel"
    MANAGE_CORHUILA_PROGRAMS = "manage_corhuila_programs"
    """Asignar a mano el programa de un estudiante de CORHUILA y recalcular el cruce."""
    VIEW_HISTORY = "view_history"
    MANAGE_IMPORTS = "manage_imports"
    """Ver todas las importaciones y desactivarlas."""
    MANAGE_ENROLLMENT = "manage_enrollment"
    """Subir y consultar el archivo de matriculados."""
    READ_USERS = "read_users"
    UPDATE_USERS = "update_users"
    CREATE_USERS = "create_users"
    DELETE_USERS = "delete_users"
    MANAGE_ROLES = "manage_roles"
    MANAGE_FACULTIES = "manage_faculties"
    VIEW_SYSTEM = "view_system"
    """Módulos técnicos: consumo de los servicios y estado del sistema."""
    VIEW_AUDIT = "view_audit"
    """Módulo técnico: auditoría (quién hizo qué)."""
    READ_OWN_PROFILE = "read_own_profile"
    UPDATE_OWN_PROFILE = "update_own_profile"


class Permission(DeactivationMixin, Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )
