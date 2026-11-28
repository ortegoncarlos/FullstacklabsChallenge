import logging

import pytest

from ridgeline.config import load_settings


def write_env(tmp_path, text):
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    return path


# --- cycle 1: loading, defaults, missing keys ---------------------------------

def test_missing_env_file_gives_defaults(tmp_path):
    s = load_settings(tmp_path / "nope.env", environ={})
    assert s.AZ_LLM_APIKEY is None
    assert s.AZ_OCR_URL is None
    assert s.MATCH_THRESHOLD == 0.8
    assert s.ENABLE_LLM is False
    assert s.llm_available is False
    assert s.ocr_available is False


def test_canonical_keys_loaded(tmp_path):
    env = write_env(tmp_path, (
        "AZ_LLM_APIKEY=llm-key\nAZ_LLM_URL=https://llm.example\n"
        "AZ_DEPLOYMENT_LLM_NAME=gpt\nAZ_OCR_APIKEY=ocr-key\nAZ_OCR_URL=https://ocr.example\n"
        "AZ_DECISION_NAME=dec\nMATCH_THRESHOLD=0.9\nENABLE_LLM=true\n"
    ))
    s = load_settings(env, environ={})
    assert s.AZ_LLM_APIKEY.get_secret_value() == "llm-key"
    assert s.AZ_LLM_URL == "https://llm.example"
    assert s.AZ_OCR_URL == "https://ocr.example"
    assert s.AZ_DECISION_NAME == "dec"
    assert s.MATCH_THRESHOLD == 0.9
    assert s.ENABLE_LLM is True
    assert s.llm_available is True
    assert s.ocr_available is True


def test_empty_values_are_none_and_defaults(tmp_path):
    env = write_env(tmp_path, "AZ_LLM_APIKEY=\nAZ_OCR_URL=  \nMATCH_THRESHOLD=\nENABLE_LLM=\n")
    s = load_settings(env, environ={})
    assert s.AZ_LLM_APIKEY is None
    assert s.AZ_OCR_URL is None
    assert s.MATCH_THRESHOLD == 0.8
    assert s.ENABLE_LLM is False


def test_llm_needs_flag_and_keys(tmp_path):
    s = load_settings(write_env(tmp_path, "ENABLE_LLM=true\n"), environ={})
    assert s.ENABLE_LLM is True
    assert s.llm_available is False  # no keys: feature disabled, no crash


def test_process_environment_overrides_file(tmp_path):
    env = write_env(tmp_path, "AZ_DECISION_NAME=from-file\n")
    s = load_settings(env, environ={"AZ_DECISION_NAME": "from-env"})
    assert s.AZ_DECISION_NAME == "from-env"


@pytest.mark.parametrize("value", ["1.5", "-0.1", "abc"])
def test_invalid_threshold_rejected(tmp_path, value):
    with pytest.raises(ValueError):
        load_settings(write_env(tmp_path, f"MATCH_THRESHOLD={value}\n"), environ={})


# --- cycle 2: legacy malformed key names ---------------------------------------

def test_legacy_keys_accepted_with_warning(tmp_path, caplog):
    env = write_env(tmp_path, (
        "AZ_OCR-URL=https://ocr.example\n"
        "AZ_DEPLOYMENT_LLM_NAME =gpt-legacy\n"
        "AZ_OCR_APIKEY=ocr-secret-value\n"
    ))
    with caplog.at_level("WARNING", logger="ridgeline.config"):
        s = load_settings(env, environ={})
    assert s.AZ_OCR_URL == "https://ocr.example"
    assert s.AZ_DEPLOYMENT_LLM_NAME == "gpt-legacy"
    assert s.ocr_available is True
    assert "AZ_OCR-URL" in caplog.text and "AZ_OCR_URL" in caplog.text
    assert "AZ_DEPLOYMENT_LLM_NAME" in caplog.text
    # The warning names keys only, never values.
    assert "https://ocr.example" not in caplog.text
    assert "gpt-legacy" not in caplog.text
    assert "ocr-secret-value" not in caplog.text


def test_canonical_key_wins_over_legacy_in_either_order(tmp_path):
    env = write_env(tmp_path, "AZ_OCR_URL=https://new.example\nAZ_OCR-URL=https://old.example\n")
    assert load_settings(env, environ={}).AZ_OCR_URL == "https://new.example"


def test_canonical_key_wins_over_legacy(tmp_path):
    env = write_env(tmp_path, "AZ_OCR-URL=https://old.example\nAZ_OCR_URL=https://new.example\n")
    assert load_settings(env, environ={}).AZ_OCR_URL == "https://new.example"


# --- cycle 3: ENABLE_LLM parsing ----------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("true", True), ("TRUE", True), ("1", True), ("yes", True), ("on", True),
    ("false", False), ("0", False), ("no", False), ("off", False),
])
def test_enable_llm_bool_parsing(tmp_path, raw, expected):
    assert load_settings(write_env(tmp_path, f"ENABLE_LLM={raw}\n"), environ={}).ENABLE_LLM is expected


def test_enable_llm_garbage_rejected(tmp_path):
    with pytest.raises(ValueError):
        load_settings(write_env(tmp_path, "ENABLE_LLM=maybe\n"), environ={})


# --- secret masking --------------------------------------------------------------

SECRETS = {"AZ_LLM_APIKEY": "llm-secret-1", "AZ_OCR_APIKEY": "ocr-secret-2", "AZ_DECISION_APIKEY": "dec-secret-3"}


def test_secrets_never_in_repr_str_dump_or_logs(tmp_path, caplog):
    env = write_env(tmp_path, "".join(f"{k}={v}\n" for k, v in SECRETS.items()))
    with caplog.at_level("DEBUG"):
        s = load_settings(env, environ={})
        logging.getLogger("ridgeline.test").warning("settings: %s %r", s, s)
    rendered = repr(s) + str(s) + str(s.model_dump()) + s.model_dump_json() + caplog.text
    for key, secret in SECRETS.items():
        assert secret not in rendered
        assert getattr(s, key).get_secret_value() == secret
