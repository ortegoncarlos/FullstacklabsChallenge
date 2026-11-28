"""Project settings loaded from .env (python-dotenv) and the process environment.

Missing Azure keys never crash: the setting is None and the feature is off.
API keys are SecretStr, so they never show up in repr/str/logs.
"""

import logging
import os
import re
from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

logger = logging.getLogger(__name__)

_TRUE = {"true", "1", "yes", "on"}
_FALSE = {"false", "0", "no", "off"}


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
            word = v.strip().lower()
            if word in _TRUE:
                return True
            if word in _FALSE:
                return False
            raise ValueError("ENABLE_LLM must be true/false, 1/0, yes/no or on/off")
        return v

    @property
    def llm_available(self) -> bool:
        return bool(self.ENABLE_LLM and self.AZ_LLM_APIKEY and self.AZ_LLM_URL and self.AZ_DEPLOYMENT_LLM_NAME)

    @property
    def ocr_available(self) -> bool:
        return bool(self.AZ_OCR_APIKEY and self.AZ_OCR_URL)


# Malformed key names found in older .env files -> canonical name.
LEGACY_ALIASES = {"AZ_OCR-URL": "AZ_OCR_URL"}

# "KEY =value": python-dotenv already drops the space, but we still warn.
_SPACED_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][\w.-]*)\s+=", re.MULTILINE)


def _read_env_file(path: Path) -> dict[str, str | None]:
    """dotenv_values with stripped key names and legacy aliases (logged by key name only)."""
    values = {}
    for key in _SPACED_KEY_RE.findall(path.read_text(encoding="utf-8")):
        logger.warning("%s: key %r has whitespace before '='; please remove it", path.name, key)
    for raw_key, value in dotenv_values(path).items():
        key = raw_key.strip()
        if key in LEGACY_ALIASES:
            canonical = LEGACY_ALIASES[key]
            logger.warning("%s: legacy key %s, please rename it to %s", path.name, key, canonical)
            values.setdefault(canonical, value)  # the canonical key wins if both exist
        else:
            values[key] = value
    return values


def load_settings(env_file: str | Path | None = ".env", environ: Mapping[str, str] | None = None) -> Settings:
    """Read env_file (if it exists), then let the process environment override it."""
    environ = os.environ if environ is None else environ
    values = {}
    if env_file is not None and Path(env_file).is_file():
        values.update(_read_env_file(Path(env_file)))
    values.update({k: v for k, v in environ.items() if k in Settings.model_fields})
    # Empty values mean "not set".
    values = {k: v for k, v in values.items() if v is not None and str(v).strip()}
    return Settings(**values)
