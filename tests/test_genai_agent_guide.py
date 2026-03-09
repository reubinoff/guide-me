from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import MagicMock, patch

import pytest
from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL
from service.db.places_dal import PlacesDAL
from service.db.tables import PlacesTable
from service.db.tables.place_translations import PlaceTranslationsTable
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import LANGUAGE_VOICES, PlaceDetailsAiResponse, VerboseLevel
from service.models.exceptions import GenAiServiceError, GenAiSpeechServiceError
from service.models.location import Coordinates, PlaceDetails, PlaceProvider
from tests.mocks import mock_genai_agent, mock_genai_agent_streaming


@pytest.fixture
async def persisted_sample_place_with_translation(
    places_dal: PlacesDAL, language_en: LanguageAlpha2
) -> tuple[PlacesTable, PlaceTranslationsTable]:
    """Create a place with translation persisted in the database for testing GenAI guide."""
    place_details = PlaceDetails(
        place_id="ChIJ9wQBJOQHbUcRoW8D2tDapRw",
        provider=PlaceProvider.GOOGLE,
        name="Stephansdom",
        address="Stephansplatz 3, 1010 Vienna, Austria",
        coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
        category="church",
        rating=4.7,
        user_ratings_total=50000,
        distance_meters=0,
    )
    return await places_dal.add_new_place(place_details, language_en)


class TestGenAiAgentGuide:
    """Test suite for GenAiAgentGuide class."""

    @pytest.mark.asyncio
    async def test_get_place_details_success(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        sample_ai_response: PlaceDetailsAiResponse,
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test successful place details generation (streaming)."""
        place, translation = persisted_sample_place_with_translation
        expected_text = sample_ai_response.summary
        with mock_genai_agent_streaming(expected_text):
            guide = GenAiAgentGuide(async_service_dal)
            # Collect all streamed chunks
            result_chunks = []
            async for chunk in guide.get_place_details(place, translation, language_en):
                result_chunks.append(chunk)

            # Verify the streamed content
            full_result = "".join(result_chunks)
            assert full_result == expected_text

    @pytest.mark.asyncio
    async def test_get_place_details_agent_failure(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test error handling when agent fails."""
        place, translation = persisted_sample_place_with_translation
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            # Mock run_stream to raise an exception when entering the context
            @asynccontextmanager
            async def mock_run_stream_error(**kwargs):
                raise Exception("Agent failed")
                yield  # noqa: unreachable - required for generator syntax

            mock_agent.run_stream = mock_run_stream_error

            guide = GenAiAgentGuide(async_service_dal)

            with pytest.raises(GenAiServiceError) as exc_info:
                async for _ in guide.get_place_details(place, translation, language_en):
                    pass

            assert "Failed to generate place details" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_model_settings_from_config(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        sample_ai_response: PlaceDetailsAiResponse,
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that model settings are properly loaded from config."""
        place, translation = persisted_sample_place_with_translation
        captured_kwargs: dict = {}

        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            from tests.mocks import MockStreamResult

            @asynccontextmanager
            async def mock_run_stream_capture(**kwargs):
                captured_kwargs.update(kwargs)
                yield MockStreamResult(sample_ai_response.summary)

            mock_agent.run_stream = mock_run_stream_capture

            with patch("service.logic.genai.genai_agent_guide.get_config") as mock_config:
                mock_cfg = MagicMock()
                mock_cfg.azure.openai_max_tokens = 1000
                mock_config.return_value = mock_cfg

                guide = GenAiAgentGuide(async_service_dal)
                async for _ in guide.get_place_details(place, translation, language_en):
                    pass

                # Verify model settings were passed correctly
                model_settings = captured_kwargs["model_settings"]
                assert model_settings["max_tokens"] == 1000


class TestTemplateRendering:
    """Test suite for template rendering in GenAiAgentGuide."""

    def test_prompt_template_rendering(self):
        """Test that the prompt template renders correctly with all variables."""
        from service.logic.genai.genai_agent_guide import (
            DEFAULT_RECOMMENDED_DURATION_MINUTES,
            DEFAULT_VERBOSE_LEVEL,
        )
        from service.logic.genai.templates.template_index import Templates, get_template

        template = get_template(Templates.GET_GUIDE_PROMPT)
        prompt = template.render(
            place_name="Stephansdom",
            place_address="Stephansplatz 3, 1010 Vienna, Austria",
            verbose_level=DEFAULT_VERBOSE_LEVEL,
            recommended_duration_minutes=DEFAULT_RECOMMENDED_DURATION_MINUTES,
            preferred_language="en",
        )

        # Verify all required fields are in the rendered prompt
        assert "Stephansdom" in prompt
        assert "Stephansplatz 3, 1010 Vienna, Austria" in prompt
        duration_in_prompt = (
            str(DEFAULT_RECOMMENDED_DURATION_MINUTES) in prompt
            or f"{DEFAULT_RECOMMENDED_DURATION_MINUTES} minutes" in prompt
        )
        assert duration_in_prompt
        assert DEFAULT_VERBOSE_LEVEL.value in prompt.lower()

    def test_prompt_template_with_different_verbose_levels(self):
        """Test prompt template with different verbose levels."""
        from service.logic.genai.templates.template_index import Templates, get_template

        for verbose_level in VerboseLevel:
            template = get_template(Templates.GET_GUIDE_PROMPT)
            prompt = template.render(
                place_name="Stephansdom",
                place_address="Stephansplatz 3, 1010 Vienna, Austria",
                verbose_level=verbose_level,
                recommended_duration_minutes=3,
                preferred_language="en",
            )

            assert verbose_level.value in prompt.lower()
            assert "3" in prompt or "3 minutes" in prompt

    def test_response_schema_is_valid_json(self):
        """Test that the response schema constant is valid JSON."""
        schema = PlaceDetailsAiResponse.model_json_schema()

        assert "properties" in schema
        assert "summary" in schema["properties"]
        assert "highlights" in schema["properties"]

    def test_build_prompt_method(self, language_en: LanguageAlpha2):
        """Test the _build_prompt static method directly."""
        # Use a non-persisted translation for static method testing
        translation = PlaceTranslationsTable(
            id=1,
            place_id=1,
            language=language_en,
            name="Stephansdom",
            address="Stephansplatz 3, 1010 Vienna, Austria",
        )
        prompt = GenAiAgentGuide._build_prompt(translation, language_en)

        # Verify the prompt contains expected content
        assert translation.name in prompt
        assert translation.address in prompt
        assert "Task: Generate Travel Guide for a Place" in prompt

    @pytest.mark.asyncio
    async def test_prompt_is_built_correctly_in_get_place_details(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        sample_ai_response: PlaceDetailsAiResponse,
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that the prompt is built correctly when calling get_place_details."""
        place, translation = persisted_sample_place_with_translation
        captured_kwargs: dict = {}

        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            from tests.mocks import MockStreamResult

            @asynccontextmanager
            async def mock_run_stream_capture(**kwargs):
                captured_kwargs.update(kwargs)
                yield MockStreamResult(sample_ai_response.summary)

            mock_agent.run_stream = mock_run_stream_capture

            guide = GenAiAgentGuide(async_service_dal)
            async for _ in guide.get_place_details(place, translation, language_en):
                pass

            # Get the prompt that was passed to agent.run_stream
            prompt = captured_kwargs["user_prompt"]

            # Verify the prompt contains expected content
            assert translation.name in prompt
            assert translation.address in prompt


class TestGenAiGuideSpeech:
    """Tests for get_guide_speech and _generate_guide_speech."""

    @pytest.mark.asyncio
    async def test_get_guide_speech_success(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test happy path: agent generates text, TTS produces audio, both saved."""
        place, translation = persisted_sample_place_with_translation
        mock_result = MagicMock()
        mock_result.output = "Welcome to Stephansdom. This is a great cathedral."

        mock_speech_result = MagicMock()
        mock_speech_result.reason = 0  # Will compare against the enum
        mock_speech_result.audio_data = b"\xff\xfb\x90\x00" * 50
        mock_speech_duration = MagicMock()
        mock_speech_duration.total_seconds.return_value = 15.3
        mock_speech_result.audio_duration = mock_speech_duration

        with mock_genai_agent(mock_result):
            with patch.object(GenAiAgentGuide, "_generate_guide_speech") as mock_gen:
                mock_gen.return_value = (b"\xff\xfb\x90\x00" * 50, 15.3)
                guide = GenAiAgentGuide(async_service_dal)
                duration = await guide.get_guide_speech(place, translation, language_en)

        assert duration == 15.3

        stored = await async_service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(place.id, language_en)
        assert stored is not None
        assert stored.guide_speech is not None

    @pytest.mark.asyncio
    async def test_get_guide_speech_agent_failure_raises(
        self,
        persisted_sample_place_with_translation: tuple[PlacesTable, PlaceTranslationsTable],
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that agent failure raises GenAiServiceError."""
        place, translation = persisted_sample_place_with_translation

        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            from unittest.mock import AsyncMock

            mock_agent.run = AsyncMock(side_effect=RuntimeError("OpenAI exploded"))

            guide = GenAiAgentGuide(async_service_dal)
            with pytest.raises(GenAiServiceError, match="Failed to generate place details"):
                await guide.get_guide_speech(place, translation, language_en)

    @pytest.mark.asyncio
    async def test_generate_guide_speech_canceled_raises(
        self,
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that speech synthesis cancellation raises GenAiSpeechServiceError."""
        import azure.cognitiveservices.speech as speechsdk

        mock_synth_result = MagicMock()
        mock_synth_result.reason = speechsdk.ResultReason.Canceled
        mock_synth_result.cancellation_details = MagicMock()
        mock_synth_result.cancellation_details.reason = speechsdk.CancellationReason.Error
        mock_synth_result.cancellation_details.error_details = "Service unavailable"

        mock_synthesizer = MagicMock()
        mock_future = MagicMock()
        mock_future.get.return_value = mock_synth_result
        mock_synthesizer.speak_text_async.return_value = mock_future

        with patch.object(GenAiAgentGuide, "_create_speech_synthesizer", return_value=mock_synthesizer):
            guide = GenAiAgentGuide(async_service_dal)
            with pytest.raises(GenAiSpeechServiceError, match="Failed to generate guide speech"):
                guide._generate_guide_speech.__wrapped__(guide, "Hello world", language_en)

    def test_create_speech_synthesizer_uses_correct_voice(
        self,
        language_en: LanguageAlpha2,
    ):
        """Test that the synthesizer is configured with the correct voice for the language."""
        with patch("service.logic.genai.genai_agent_guide.speechsdk") as mock_sdk:
            mock_config = MagicMock()
            mock_sdk.SpeechConfig.return_value = mock_config
            mock_sdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3 = "mp3_format"

            GenAiAgentGuide._create_speech_synthesizer(language_en)

            mock_config.set_speech_synthesis_output_format.assert_called_once_with("mp3_format")
            assert mock_config.speech_synthesis_voice_name == LANGUAGE_VOICES[language_en]

    def test_build_guide_speech_prompt(self, language_en: LanguageAlpha2):
        """Test that the speech prompt template renders correctly."""
        translation = PlaceTranslationsTable(
            id=1,
            place_id=1,
            language=language_en,
            name="Stephansdom",
            address="Stephansplatz 3, 1010 Vienna, Austria",
        )
        prompt = GenAiAgentGuide._build_guide_speech_prompt(translation, language_en)
        assert "Stephansdom" in prompt
        assert "Stephansplatz" in prompt
