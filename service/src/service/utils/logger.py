import logfire
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

from service.config import get_config


def setup_logfire(app: FastAPI) -> None:
    config = get_config()

    logfire.configure(
        send_to_logfire=config.use_logfire,
        token=config.logfire_token,
        service_name=config.service_name,
        environment=config.environment,
    )
    # Logfire 6.2's dependency hook assumes every lifespan dependency has an HTTP request.
    FastAPIInstrumentor.instrument_app(app, exclude_spans=["receive", "send"])
    logfire.instrument_pydantic_ai()

    logfire.info(
        "Logfire initialized",
        service_name=config.service_name,
        log_level=config.log_level,
    )
