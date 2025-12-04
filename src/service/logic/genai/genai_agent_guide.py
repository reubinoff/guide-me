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
            "max_tokens": self.cfg.azure.openai_max_tokens,
        }

    async def get_place_details(self, request: PlaceDetailsAiRequest) -> PlaceDetailsAiResponse:
        prompt = self._build_prompt(request)

        logfire.info("Requesting GenAI place details", verbosity=request.verbose_level.value)

        try:
            result = await agent.run(
                user_prompt=prompt, model_settings=self._default_model_settings, output_type=PlaceDetailsAiResponse
            )
        except Exception as exc:
            logfire.exception("Azure GenAI place details request failed")
            raise GenAiServiceError("Failed to generate place details") from exc

        return result.output

    @staticmethod
    def _build_prompt(request: PlaceDetailsAiRequest) -> str:
        return get_template(Templates.GET_GUIDE_PROMPT).render(
            place_name=request.place_name,
            place_address=request.place_address,
            verbose_level=request.verbose_level,
            recommended_duration_minutes=request.recommended_duration_minutes,
            response_schema=PLACE_DETAILS_RESPONSE_SCHEMA,
        )
