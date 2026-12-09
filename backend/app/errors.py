from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ResourceNotFound(Exception):
    def __init__(self, resource: str, resource_id: int):
        self.resource = resource
        self.resource_id = resource_id


class ConflictError(Exception):
    def __init__(self, detail: str):
        self.detail = detail


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ResourceNotFound)
    async def not_found_handler(request: Request, exc: ResourceNotFound):
        return JSONResponse(
            status_code=404,
            media_type="application/problem+json",
            content={
                "type": "about:blank",
                "title": f"{exc.resource} Not Found",
                "status": 404,
                "detail": f"{exc.resource} with ID {exc.resource_id} was not found.",
            },
        )

    @app.exception_handler(ConflictError)
    async def conflict_handler(request: Request, exc: ConflictError):
        return JSONResponse(
            status_code=409,
            media_type="application/problem+json",
            content={
                "type": "about:blank",
                "title": "Conflict",
                "status": 409,
                "detail": exc.detail,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            media_type="application/problem+json",
            content={
                "type": "about:blank",
                "title": "Validation Error",
                "status": 422,
                "detail": "The request contains invalid or missing fields.",
                "errors": [
                    {
                        "location": list(error["loc"]),
                        "message": error["msg"],
                        "code": error["type"],
                    }
                    for error in exc.errors()
                ],
            },
        )
