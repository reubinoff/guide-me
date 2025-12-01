from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from service.logic.genai.genai_agent_guide import PLACE_DETAILS_RESPONSE_SCHEMA, GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse, VerboseLevel
from service.models.exceptions import GenAiServiceError
from service.models.location import PlaceDetails


@pytest.fixture
def sample_ai_request(sample_place_details: PlaceDetails) -> PlaceDetailsAiRequest:
    """Create sample AI request for testing."""
    return PlaceDetailsAiRequest(
        place_data=sample_place_details,
        verbose_level=VerboseLevel.BALANCED,
        recommended_duration_minutes=30,
    )


class TestGenAiAgentGuide:
    """Test suite for GenAiAgentGuide class."""

    @pytest.mark.asyncio
    async def test_get_place_details_success(
        self,
        sample_ai_request: PlaceDetailsAiRequest,
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
    ):
        """Test successful place details generation."""
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            mock_agent.run = AsyncMock(return_value=mock_agent_result)

            guide = GenAiAgentGuide()
            result = await guide.get_place_details(sample_ai_request)

            assert result == sample_ai_response
            assert result.summary == sample_ai_response.summary
            assert result.highlights == sample_ai_response.highlights
            assert result.recommended_duration_minutes == sample_ai_response.recommended_duration_minutes

            # Verify agent.run was called with correct parameters
            mock_agent.run.assert_called_once()
            call_kwargs = mock_agent.run.call_args.kwargs
            assert "user_prompt" in call_kwargs
            assert "model_settings" in call_kwargs

    @pytest.mark.asyncio
    async def test_get_place_details_with_different_verbose_levels(
        self,
        sample_place_details: PlaceDetails,
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
    ):
        """Test place details generation with different verbose levels."""
        for verbose_level in VerboseLevel:
            with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
                mock_agent.run = AsyncMock(return_value=mock_agent_result)

                guide = GenAiAgentGuide()
                request = PlaceDetailsAiRequest(
                    place_data=sample_place_details,
                    verbose_level=verbose_level,
                    recommended_duration_minutes=30,
                )

                result = await guide.get_place_details(request)

                assert result == sample_ai_response
                mock_agent.run.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_place_details_agent_failure(
        self,
        sample_ai_request: PlaceDetailsAiRequest,
    ):
        """Test error handling when agent fails."""
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            mock_agent.run = AsyncMock(side_effect=Exception("Agent failed"))

            guide = GenAiAgentGuide()

            with pytest.raises(GenAiServiceError) as exc_info:
                await guide.get_place_details(sample_ai_request)

            assert "Failed to generate place details" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_place_details_invalid_json_response(
        self,
        sample_ai_request: PlaceDetailsAiRequest,
    ):
        """Test error handling when agent returns invalid JSON."""
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            mock_result = MagicMock()
            mock_result.output = "invalid json"
            mock_agent.run = AsyncMock(return_value=mock_result)

            guide = GenAiAgentGuide()

            with pytest.raises(Exception):  # Pydantic validation error
                await guide.get_place_details(sample_ai_request)

    @pytest.mark.asyncio
    async def test_model_settings_from_config(
        self,
        sample_ai_request: PlaceDetailsAiRequest,
        mock_agent_result: MagicMock,
    ):
        """Test that model settings are properly loaded from config."""
        with (
            patch("service.logic.genai.genai_agent_guide.agent") as mock_agent,
            patch("service.logic.genai.genai_agent_guide.get_config") as mock_config,
        ):
            mock_agent.run = AsyncMock(return_value=mock_agent_result)
            mock_cfg = MagicMock()
            mock_cfg.azure_openai_temperature = 0.7
            mock_cfg.azure_openai_max_tokens = 1000
            mock_config.return_value = mock_cfg

            guide = GenAiAgentGuide()
            await guide.get_place_details(sample_ai_request)

            # Verify model settings were passed correctly
            call_kwargs = mock_agent.run.call_args.kwargs
            model_settings = call_kwargs["model_settings"]
            assert model_settings["temperature"] == 0.7
            assert model_settings["max_tokens"] == 1000


class TestTemplateRendering:
    """Test suite for template rendering in GenAiAgentGuide."""

    def test_prompt_template_rendering(self, sample_place_details: PlaceDetails):
        """Test that the prompt template renders correctly with all variables."""
        from service.logic.genai.templates.template_index import Templates, get_template

        template = get_template(Templates.GET_GUIDE_PROMPT)
        prompt = template.render(
            place_data=sample_place_details,
            verbose_level=VerboseLevel.BALANCED,
            recommended_duration_minutes=30,
        )

        # Verify all required fields are in the rendered prompt
        assert "Stephansdom" in prompt
        assert "Stephansplatz 3, 1010 Vienna, Austria" in prompt
        assert "30 minutes" in prompt
        assert "balanced" in prompt.lower()

    def test_prompt_template_with_concise_verbose(self, sample_place_details: PlaceDetails):
        """Test prompt template with concise verbose level."""
        from service.logic.genai.templates.template_index import Templates, get_template

        template = get_template(Templates.GET_GUIDE_PROMPT)
        prompt = template.render(
            place_data=sample_place_details,
            verbose_level=VerboseLevel.CONCISE,
            recommended_duration_minutes=15,
        )

        assert "concise" in prompt.lower()
        assert "15 minutes" in prompt

    def test_prompt_template_with_detailed_verbose(self, sample_place_details: PlaceDetails):
        """Test prompt template with detailed verbose level."""
        from service.logic.genai.templates.template_index import Templates, get_template

        template = get_template(Templates.GET_GUIDE_PROMPT)
        prompt = template.render(
            place_data=sample_place_details,
            verbose_level=VerboseLevel.DETAILED,
            recommended_duration_minutes=60,
        )

        assert "detailed" in prompt.lower()
        assert "60 minutes" in prompt

    def test_response_schema_is_valid_json(self):
        """Test that the response schema constant is valid JSON."""
        import json

        schema = json.loads(PLACE_DETAILS_RESPONSE_SCHEMA)
        assert "properties" in schema
        assert "summary" in schema["properties"]
        assert "highlights" in schema["properties"]
        assert "recommended_duration_minutes" in schema["properties"]

    @pytest.mark.asyncio
    async def test_prompt_is_built_correctly_in_get_place_details(
        self,
        sample_ai_request: PlaceDetailsAiRequest,
        mock_agent_result: MagicMock,
    ):
        """Test that the prompt is built correctly when calling get_place_details."""
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            mock_agent.run = AsyncMock(return_value=mock_agent_result)

            guide = GenAiAgentGuide()
            await guide.get_place_details(sample_ai_request)

            # Get the prompt that was passed to agent.run
            call_kwargs = mock_agent.run.call_args.kwargs
            prompt = call_kwargs["user_prompt"]

            # Verify the prompt contains expected content
            assert sample_ai_request.place_data.name in prompt
            assert sample_ai_request.place_data.address in prompt
            assert str(sample_ai_request.recommended_duration_minutes) in prompt
            assert sample_ai_request.verbose_level.value in prompt


class TestPlaceDetailsAiResponseSchema:
    """Test suite for PlaceDetailsAiResponse schema validation."""

    def test_valid_response_parsing(self):
        """Test parsing a valid AI response."""
        json_response = """
        {
            "summary": "A beautiful historic site",
            "highlights": ["Great architecture", "Rich history"],
            "recommended_duration_minutes": 45
        }
        """
        response = PlaceDetailsAiResponse.model_validate_json(json_response)
        assert response.summary == "A beautiful historic site"
        assert len(response.highlights) == 2
        assert response.recommended_duration_minutes == 45

    def test_response_with_null_duration(self):
        """Test parsing a response with null recommended_duration_minutes."""
        json_response = """
        {
            "summary": "A beautiful historic site",
            "highlights": ["Great architecture"],
            "recommended_duration_minutes": null
        }
        """
        response = PlaceDetailsAiResponse.model_validate_json(json_response)
        assert response.recommended_duration_minutes is None

    def test_response_requires_highlights(self):
        """Test that highlights field is required and must have at least 1 item."""
        json_response = """
        {
            "summary": "A beautiful historic site",
            "highlights": [],
            "recommended_duration_minutes": 45
        }
        """
        with pytest.raises(Exception):  # Pydantic validation error
            PlaceDetailsAiResponse.model_validate_json(json_response)

    def test_response_negative_duration_fails(self):
        """Test that negative duration values are rejected."""
        json_response = """
        {
            "summary": "A beautiful historic site",
            "highlights": ["Great architecture"],
            "recommended_duration_minutes": -10
        }
        """
        with pytest.raises(Exception):  # Pydantic validation error
            PlaceDetailsAiResponse.model_validate_json(json_response)
