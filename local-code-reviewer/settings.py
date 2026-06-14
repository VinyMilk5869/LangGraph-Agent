import os
from functools import lru_cache
from typing import Optional

from dotenv import load_dotenv
from pydantic import BaseModel


REQUIRED_ENV_VARS = [
    "AZURE_OPENAI_API_KEY",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_DEPLOYMENT_NAME",
    "LANGSMITH_TRACING",
    "LANGSMITH_API_KEY",
    "LANGSMITH_PROJECT",
    "LANGSMITH_ENDPOINT",
]


class Settings(BaseModel):
    azure_openai_api_key: str
    azure_openai_endpoint: str
    azure_openai_deployment_name: str
    langsmith_tracing: str
    langsmith_api_key: str
    langsmith_project: str
    langsmith_endpoint: str
    langsmith_workspace_id: Optional[str] = None

    @property
    def azure_openai_base_url(self) -> str:
        endpoint = self.azure_openai_endpoint.rstrip("/")
        if endpoint.endswith("/openai/v1"):
            return endpoint + "/"
        return endpoint + "/openai/v1/"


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
        azure_openai_api_key=os.environ["AZURE_OPENAI_API_KEY"],
        azure_openai_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        azure_openai_deployment_name=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"],
        langsmith_tracing=os.environ["LANGSMITH_TRACING"],
        langsmith_api_key=os.environ["LANGSMITH_API_KEY"],
        langsmith_project=os.environ["LANGSMITH_PROJECT"],
        langsmith_endpoint=os.environ["LANGSMITH_ENDPOINT"],
        langsmith_workspace_id=os.environ.get("LANGSMITH_WORKSPACE_ID") or None,
    )
