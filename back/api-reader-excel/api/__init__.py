from fastapi import APIRouter

from modules.audit.routes import router as audit_router
from modules.courses.routes import router as courses_router
from modules.enrollment.routes import router as enrollment_router
from modules.excel.routes import router as excel_router
from modules.faculties.routes import router as faculties_router
from modules.security.roles.routes import permissions_router, roles_router
from modules.security.routes import router as auth_router
from modules.security.users.routes import router as users_router
from modules.system.routes import router as system_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(roles_router)
router.include_router(permissions_router)
router.include_router(faculties_router)
router.include_router(excel_router)
router.include_router(courses_router)
router.include_router(enrollment_router)
router.include_router(system_router)
router.include_router(audit_router)


@router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
