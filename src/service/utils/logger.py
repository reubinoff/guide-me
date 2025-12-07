import logfire
from fastapi import FastAPI

from service.config import get_config


def setup_logfire(app: FastAPI) -> None:
    config = get_config()

    logfire.configure(
        send_to_logfire=bool(config.logfire_token),
        token=config.logfire_token,
        service_name=config.service_name,
    )
    logfire.instrument_fastapi(app)
    logfire.instrument_pydantic_ai()

    logfire.info(
        "Logfire initialized",
        service_name=config.service_name,
        log_level=config.log_level,
    )
