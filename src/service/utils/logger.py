# flake8: noqa: E501
import logfire
from fastapi import FastAPI

from src.service.config import get_config


def setup_logfire(app: FastAPI) -> None:
    config = get_config()

    logfire.configure(
        token=config.logfire_token,
        service_name=config.service_name,
        send_to_logfire="if-token-present",
    )
    logfire.instrument_fastapi(app)
    logfire.instrument_pydantic_ai()

    logfire.info(
        "Logfire initialized",
        service_name=config.service_name,
        log_level=config.log_level,
    )
