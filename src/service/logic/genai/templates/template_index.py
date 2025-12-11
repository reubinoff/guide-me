from enum import StrEnum
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, Template

TEMPLATE_DIR = Path(__file__).parent
jinja_env = Environment(loader=FileSystemLoader(TEMPLATE_DIR), trim_blocks=True, lstrip_blocks=True)  # noqa: S701


class Templates(StrEnum):
    # System prompt
    SYSTEM_PROMPT = "system_prompt.jinja2"

    GET_GUIDE_PROMPT = "get_guide_prompt.jinja2"
    GUIDE_SPEECH_PROMPT = "guide_speech_prompt.jinja2"


def get_template(template_name: Templates) -> Template:
    return jinja_env.get_template(template_name.value)


def get_template_data(template_name: Templates) -> str:
    path_to_read = TEMPLATE_DIR / template_name.value
    return path_to_read.read_text()
