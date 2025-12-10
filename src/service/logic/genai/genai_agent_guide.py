from __future__ import annotations

import json

import logfire
from pydantic_ai import ModelSettings
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import ServiceDAL
from service.db.tables import PlacesTable
from service.db.tables.place_translations import PlaceTranslationsTable
from service.logic.genai.models import PlaceDetailsAiResponse, VerboseLevel
from service.logic.genai.templates.template_index import Templates, get_template
from service.models.exceptions import GenAiServiceError

from .agent import agent

PLACE_DETAILS_RESPONSE_SCHEMA = json.dumps(PlaceDetailsAiResponse.model_json_schema(), indent=2)
DEFAULT_VERBOSE_LEVEL = VerboseLevel.DETAILED
DEFAULT_RECOMMENDED_DURATION_MINUTES = 2


class GenAiAgentGuide:
    def __init__(self, service_dal: ServiceDAL) -> None:
        self.cfg = get_config()
        self._default_model_settings: ModelSettings = {
            "max_tokens": self.cfg.azure.openai_max_tokens,
        }
        self.service_dal = service_dal

    async def get_place_details(
        self,
        place: PlacesTable,
        translation: PlaceTranslationsTable,
        preferred_language: LanguageAlpha2,
    ) -> PlaceDetailsAiResponse:
        prompt = self._build_prompt(translation, preferred_language)

        logfire.info("Requesting GenAI place details", verbosity=DEFAULT_VERBOSE_LEVEL.value)

        try:
            result = await agent.run(
                user_prompt=prompt, model_settings=self._default_model_settings, output_type=PlaceDetailsAiResponse
            )
            await self.service_dal.gen_ai_dal.add_new_result(place.id, result.output, preferred_language)
        except Exception as exc:
            logfire.exception("Azure GenAI place details request failed")
            raise GenAiServiceError("Failed to generate place details") from exc

        return result.output

    @staticmethod
    def _build_prompt(translation: PlaceTranslationsTable, preferred_language: LanguageAlpha2) -> str:
        return get_template(Templates.GET_GUIDE_PROMPT).render(
            place_name=translation.name,
            place_address=translation.address,
            verbose_level=DEFAULT_VERBOSE_LEVEL,
            recommended_duration_minutes=DEFAULT_RECOMMENDED_DURATION_MINUTES,
            response_schema=PLACE_DETAILS_RESPONSE_SCHEMA,
            preferred_language=preferred_language,
        )
