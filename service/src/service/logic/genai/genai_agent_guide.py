from __future__ import annotations

from collections.abc import AsyncGenerator

import azure.cognitiveservices.speech as speechsdk  # type: ignore[import-untyped]
import logfire
from asyncer import asyncify
from pydantic_ai import ModelSettings
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import ServiceDAL
from service.db.tables import PlacesTable
from service.db.tables.place_translations import PlaceTranslationsTable
from service.logic.genai.models import (
    LANGUAGE_VOICES,
    AgentContext,
    VerboseLevel,
)
from service.logic.genai.templates.template_index import Templates, get_template
from service.models.exceptions import GenAiServiceError, GenAiSpeechServiceError

from .agent import agent

DEFAULT_VERBOSE_LEVEL = VerboseLevel.DETAILED
DEFAULT_RECOMMENDED_DURATION_MINUTES = 2
DEFAULT_AUDIENCE_TYPE = "general tourists of mixed ages and backgrounds"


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
    ) -> AsyncGenerator[str]:
        prompt = self._build_prompt(translation, preferred_language)

        logfire.info("Requesting GenAI place details", verbosity=DEFAULT_VERBOSE_LEVEL.value)
        try:
            final_result: str | None = ""
            async with agent.run_stream(
                user_prompt=prompt,
                deps=AgentContext(place_name=translation.name, language=str(preferred_language)),
                model_settings=self._default_model_settings,
            ) as res:
                async for message in res.stream_output(debounce_by=0.01):
                    yield message
                if res.response.finish_reason == "stop":
                    final_result = res.response.text

            if final_result and final_result.strip():
                await self.service_dal.gen_ai_dal.update_new_ai_result(
                    place.id, language=preferred_language, summary=final_result
                )
        except Exception as exc:
            logfire.exception("Azure GenAI place details request failed")
            raise GenAiServiceError("Failed to generate place details") from exc

    @staticmethod
    def _build_prompt(translation: PlaceTranslationsTable, preferred_language: LanguageAlpha2) -> str:
        return get_template(Templates.GET_GUIDE_PROMPT).render(
            place_name=translation.name,
            place_address=translation.address,
            verbose_level=DEFAULT_VERBOSE_LEVEL,
            preferred_language=preferred_language.name,
        )

    async def get_guide_speech(
        self,
        place: PlacesTable,
        translation: PlaceTranslationsTable,
        preferred_language: LanguageAlpha2,
    ) -> float:
        logfire.info(
            "Getting guide speech", place=place.id, translation=translation.id, preferred_language=preferred_language
        )
        prompt = self._build_guide_speech_prompt(translation, preferred_language)
        try:
            result = await agent.run(
                deps=AgentContext(place_name=translation.name, language=str(preferred_language)),
                user_prompt=prompt,
                model_settings=self._default_model_settings,
                output_type=str,
            )
            await self.service_dal.gen_ai_dal.update_new_ai_result(place.id, preferred_language, text=result.output)
            audio_data, duration_seconds = await self._generate_guide_speech(result.output, preferred_language)
            await self.service_dal.gen_ai_dal.update_new_ai_result(
                place.id, preferred_language, audio_data=audio_data, duration_seconds=duration_seconds
            )
        except Exception as exc:
            logfire.exception("Azure GenAI place details request failed")
            raise GenAiServiceError("Failed to generate place details") from exc
        logfire.info("Guide speech generated", duration_seconds=duration_seconds)

        return duration_seconds

    @staticmethod
    def _create_speech_synthesizer(language: LanguageAlpha2) -> speechsdk.SpeechSynthesizer:
        speech_config = speechsdk.SpeechConfig(
            subscription=get_config().azure.speech_key, endpoint=get_config().azure.speech_endpoint
        )
        speech_config.speech_synthesis_voice_name = LANGUAGE_VOICES[language]
        speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3
        )
        # Use audio_config=None to output to memory only (no audio device needed)
        # This is required for headless environments like Docker containers
        return speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)

    @asyncify
    def _generate_guide_speech(self, text: str, language: LanguageAlpha2) -> tuple[bytes, float]:
        logfire.info("Generating guide speech", text=text, language=language)
        speech_synthesizer = self._create_speech_synthesizer(language)

        result: speechsdk.SpeechSynthesisResult = speech_synthesizer.speak_text_async(text).get()
        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            logfire.info("Speech synthesized for text", text=text)
            audio_data = result.audio_data
            duration_seconds = result.audio_duration.total_seconds()
            return audio_data, duration_seconds
        elif result.reason == speechsdk.ResultReason.Canceled:
            cancellation_details = result.cancellation_details
            print(f"Speech synthesis canceled: {cancellation_details.reason}")
            if cancellation_details.reason == speechsdk.CancellationReason.Error:
                print(f"Error details: {cancellation_details.error_details}")

        raise GenAiSpeechServiceError("Failed to generate guide speech")

    @staticmethod
    def _build_guide_speech_prompt(translation: PlaceTranslationsTable, preferred_language: LanguageAlpha2) -> str:
        return get_template(Templates.GUIDE_SPEECH_PROMPT).render(
            place_name=translation.name,
            place_address=translation.address,
            place_description=None,  # TODO: add place description
            speech_duration_minutes=DEFAULT_RECOMMENDED_DURATION_MINUTES,
            audience_type=DEFAULT_AUDIENCE_TYPE,
            preferred_language=preferred_language,
        )
