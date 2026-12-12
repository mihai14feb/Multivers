from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from multivers_contracts import ApiError
from pydantic import ValidationError


class ApiProblem(Exception):
    """O eroare cu mesaj în română, care spune și cum se repară."""

    def __init__(self, status: int, error: str, message: str):
        self.status, self.error, self.message = status, error, message


def not_found(what: str, id: str) -> ApiProblem:
    return ApiProblem(404, "not_found", f"Nu am găsit {what} „{id}”. Verifică linkul sau reîncarcă lista.")


def install(app) -> None:
    @app.exception_handler(ApiProblem)
    async def _problem(_: Request, exc: ApiProblem):
        return JSONResponse(ApiError(error=exc.error, message=exc.message).model_dump(), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:]) or "cerere"
        msg = f"Câmpul „{field}” nu e valid: {first.get('msg', 'valoare greșită')}. Corectează-l și trimite din nou."
        return JSONResponse(ApiError(error="invalid", message=msg).model_dump(), status_code=422)

    @app.exception_handler(ValidationError)
    async def _invalid_model(_: Request, exc: ValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])) or "cerere"
        msg = f"Câmpul „{field}” nu e valid. Corectează-l și trimite din nou."
        return JSONResponse(ApiError(error="invalid", message=msg).model_dump(), status_code=422)
