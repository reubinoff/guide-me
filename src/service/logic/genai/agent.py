from __future__ import annotations

import logfire
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.azure import AzureProvider

from service.config import get_config
from service.logic.genai.models import AgentContext
from service.logic.genai.templates.template_index import Templates, get_template
from service.logic.genai.wikipedia_tool import WikipediaTool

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


@agent.tool(name="wikipedia_tool", description="Search Wikipedia for information about a place and return its content.")
async def wikipedia_tool(ctx: RunContext[AgentContext]) -> str:
    """Search Wikipedia for information about a place and return its content.

    Searches Wikipedia for the given place name in the specified language,
    retrieves the first matching article, and returns its content. If no
    results are found or an error occurs, returns "information not found".

    Args:
        context: The context of the place.

    Returns:
        The content of the Wikipedia article if found, otherwise "information not found"
    """

    logfire.info("Searching Wikipedia for place", context=ctx.deps)
    try:
        content = await WikipediaTool().get_page_content_feeling_lucky(ctx.deps.place_name, ctx.deps.language)
        if not content:
            return NOT_INFO_FOUND_RESPONSE
        return content
    except Exception:
        logfire.exception("Error searching Wikipedia")
        return NOT_INFO_FOUND_RESPONSE


@agent.system_prompt
def get_guide_prompt() -> str:
    return get_template(Templates.SYSTEM_PROMPT).render()
