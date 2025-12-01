from fastapi import APIRouter
from starlette.responses import RedirectResponse

root_router = APIRouter(prefix="/", tags=["root"])


@root_router.get("")
def root() -> RedirectResponse:
    return RedirectResponse(url="/health")
