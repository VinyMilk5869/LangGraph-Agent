import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel


REQUIRED_ENV_VARS = [
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "LANGSMITH_TRACING",
    "LANGSMITH_API_KEY",
    "LANGSMITH_PROJECT",
]


class Settings(BaseModel):
    openai_api_key: str
    openai_model: str
    langsmith_tracing: str
    langsmith_api_key: str
    langsmith_project: str
    langsmith_endpoint: Optional[str] = None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv()

    missing = [name for name in REQUIRED_ENV_VARS if not os.environ.get(name)]
    if missing:
        missing_names = ", ".join(missing)
        raise RuntimeError(
            f"Missing required environment variables: {missing_names}. "
            "Create a .env file from .env.example and set every required value."
        )

    return Settings(
        openai_api_key=os.environ["OPENAI_API_KEY"],
        openai_model=os.environ["OPENAI_MODEL"],
        langsmith_tracing=os.environ["LANGSMITH_TRACING"],
        langsmith_api_key=os.environ["LANGSMITH_API_KEY"],
        langsmith_project=os.environ["LANGSMITH_PROJECT"],
        langsmith_endpoint=os.environ.get("LANGSMITH_ENDPOINT") or None,
    )
