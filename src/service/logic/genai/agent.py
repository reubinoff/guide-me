from __future__ import annotations

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.azure import AzureProvider

from service.config import get_config
from service.logic.genai.templates.template_index import Templates, get_template

provider = AzureProvider(
    azure_endpoint=get_config().azure_openai_endpoint,
    api_key=get_config().azure_openai_api_key,  # type: ignore[attr-defined]
    api_version=get_config().azure_openai_api_version,  # type: ignore[attr-defined]
)

model = OpenAIChatModel(
    model_name=get_config().azure_openai_deployment,  # type: ignore[attr-defined]
    provider=provider,
)

agent = Agent(model=model)


@agent.system_prompt
def get_guide_prompt() -> str:
    return get_template(Templates.SYSTEM_PROMPT).render()
