"""Project settings loaded from .env (python-dotenv) and the process environment.

Missing Azure keys never crash: the setting is None and the feature is off.
API keys are SecretStr, so they never show up in repr/str/logs.
"""

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    AZ_LLM_APIKEY: SecretStr | None = None
    AZ_LLM_URL: str | None = None
    AZ_PROJECT_ENDPOINT: str | None = None
    AZ_DEPLOYMENT_LLM_NAME: str | None = None
    AZ_OCR_APIKEY: SecretStr | None = None
    AZ_OCR_URL: str | None = None
    AZ_DECISION_APIKEY: SecretStr | None = None
    AZ_DECISION_URL: str | None = None
    AZ_DECISION_NAME: str | None = None
    MATCH_THRESHOLD: float = Field(default=0.8, ge=0, le=1)
    ENABLE_LLM: bool = False

    @field_validator("ENABLE_LLM", mode="before")
    @classmethod
    def _parse_bool(cls, v):
        if isinstance(v, str):
            return v.strip().lower() == "true"
        return v

    @property
    def llm_available(self) -> bool:
        return bool(self.ENABLE_LLM and self.AZ_LLM_APIKEY and self.AZ_LLM_URL and self.AZ_DEPLOYMENT_LLM_NAME)

    @property
    def ocr_available(self) -> bool:
        return bool(self.AZ_OCR_APIKEY and self.AZ_OCR_URL)


def load_settings(env_file: str | Path | None = ".env", environ: Mapping[str, str] | None = None) -> Settings:
    """Read env_file (if it exists), then let the process environment override it."""
    environ = os.environ if environ is None else environ
    values = {}
    if env_file is not None and Path(env_file).is_file():
        values.update(dotenv_values(env_file))
    values.update({k: v for k, v in environ.items() if k in Settings.model_fields})
    # Empty values mean "not set".
    values = {k: v for k, v in values.items() if v is not None and str(v).strip()}
    return Settings(**values)
