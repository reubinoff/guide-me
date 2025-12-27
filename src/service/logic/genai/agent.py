from __future__ import annotations

import logfire
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.azure import AzureProvider

from service.config import get_config
from service.logic.genai.models import AgentContext
from service.logic.genai.templates.template_index import Templates, get_template
from service.logic.places.wikimedia_service import WikimediaService

provider = AzureProvider(
    azure_endpoint=get_config().azure.openai_endpoint,
    api_key=get_config().azure.openai_api_key,  # type: ignore[attr-defined]
    api_version=get_config().azure.openai_api_version,  # type: ignore[attr-defined]
)

model = OpenAIChatModel(
    model_name=get_config().azure.model_name,  # type: ignore[attr-defined]
    provider=provider,
)

agent = Agent(model=model, deps_type=AgentContext)

NOT_INFO_FOUND_RESPONSE = "information not found"


@agent.tool(
    name="wikipedia_tool",
    description="Search Wikipedia for the current place and return its content. "
    "No parameters needed - automatically uses the place name from context.",
    retries=3,
)
async def wikipedia_tool(ctx: RunContext[AgentContext]) -> str:
    """Search Wikipedia for information about a place and return its content.

    Searches Wikipedia for more information about the current place in the specified language.
    If no results are found or an error occurs, returns "information not found".
    """

    logfire.info("Searching Wikipedia for place", context=ctx.deps)
    try:
        content = await WikimediaService().get_page_content_feeling_lucky(ctx.deps.place_name, ctx.deps.language)
        if not content:
            return NOT_INFO_FOUND_RESPONSE
        return content
    except Exception:
        logfire.exception("Error searching Wikipedia")
        return NOT_INFO_FOUND_RESPONSE


@agent.system_prompt
def get_guide_prompt() -> str:
    return get_template(Templates.SYSTEM_PROMPT).render()
