from __future__ import annotations

import json

import logfire
from pydantic_ai import ModelSettings

from service.config import get_config
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse
from service.logic.genai.templates.template_index import Templates, get_template
from service.models.exceptions import GenAiServiceError

from .agent import agent

PLACE_DETAILS_RESPONSE_SCHEMA = json.dumps(PlaceDetailsAiResponse.model_json_schema(), indent=2)


class GenAiAgentGuide:
    def __init__(self) -> None:
        self.cfg = get_config()
        self._default_model_settings: ModelSettings = {
            "temperature": self.cfg.azure_openai_temperature,
            "max_tokens": self.cfg.azure_openai_max_tokens,
        }

    async def get_place_details(self, request: PlaceDetailsAiRequest) -> PlaceDetailsAiResponse:
        prompt = self._build_prompt(request)

        logfire.info("Requesting GenAI place details", verbosity=request.verbose_level.value)

        try:
            result = await agent.run(user_prompt=prompt, model_settings=self._default_model_settings)
        except Exception as exc:
            logfire.exception("Azure GenAI place details request failed")
            raise GenAiServiceError("Failed to generate place details") from exc

        return PlaceDetailsAiResponse.model_validate_json(result.output)

    @staticmethod
    def _build_prompt(request: PlaceDetailsAiRequest) -> str:
        return get_template(Templates.GET_GUIDE_PROMPT).render(
            place_data=request.place_data,
            verbose_level=request.verbose_level,
            recommended_duration_minutes=request.recommended_duration_minutes,
        )
