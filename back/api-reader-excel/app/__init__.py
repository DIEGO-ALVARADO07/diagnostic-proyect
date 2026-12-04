from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api import router
from core.exceptions import (
    ApplicationError,
    AuthenticationError,
    ConflictError,
    DomainError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
)
from core.logging_config import configure_logging
from modules.audit.origin import RequestOriginMiddleware
from modules.system.middleware import MetricsMiddleware

# Código HTTP de cada error del dominio. Los servicios no conocen HTTP: esta
# tabla es el único lugar donde se decide.
DOMAIN_ERROR_STATUS: dict[type[DomainError], HTTPStatus] = {
    NotFoundError: HTTPStatus.NOT_FOUND,
    ConflictError: HTTPStatus.CONFLICT,
    ForbiddenError: HTTPStatus.FORBIDDEN,
    InvalidDataError: HTTPStatus.UNPROCESSABLE_ENTITY,
    AuthenticationError: HTTPStatus.UNAUTHORIZED,
}


def domain_error_status(error: DomainError) -> HTTPStatus:
    for error_type in type(error).__mro__:
        status = DOMAIN_ERROR_STATUS.get(error_type)
        if status is not None:
            return status
    return HTTPStatus.BAD_REQUEST


def create_app() -> FastAPI:
    configure_logging()
    application = FastAPI(
        title="Diagnostic API",
        description="API modular para cuentas, roles y lectura de archivos Excel.",
        version="1.0.0",
    )
    application.include_router(router)
    # Mide cada petición para el módulo Sistema → Consumo de servicios.
    application.add_middleware(MetricsMiddleware)
    # IP y navegador de quien hace la petición, para la auditoría.
    application.add_middleware(RequestOriginMiddleware)

    @application.exception_handler(DomainError)
    async def handle_domain_error(
        _request: Request, error: DomainError
    ) -> JSONResponse:
        status = domain_error_status(error)
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if status == HTTPStatus.UNAUTHORIZED
            else None
        )
        return JSONResponse(
            status_code=status, content={"detail": error.detail}, headers=headers
        )

    @application.exception_handler(ApplicationError)
    async def handle_application_error(
        _request: Request, error: ApplicationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            content={"detail": error.detail},
            headers=error.headers,
        )

    return application


app = create_app()
