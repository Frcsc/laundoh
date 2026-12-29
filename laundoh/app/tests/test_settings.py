import pytest
from pydantic import ValidationError

from app.core.settings import (
    DevSettings,
    FactorySettings,
    GlobalSettings,
    ProdSettings,
)

STRONG_KEY = "a" * 32


def test_factory_settings_dev_returns_dev_settings():
    settings = FactorySettings("dev")()

    assert isinstance(settings, DevSettings)


@pytest.mark.parametrize("settings_cls", [DevSettings, ProdSettings])
def test_missing_secret_key_refuses_to_start(monkeypatch, settings_cls):
    monkeypatch.delenv("AUTH_JWT__SECRET_KEY", raising=False)
    monkeypatch.setenv(
        "SQLALCHEMY_DATABASE_URL__SQLALCHEMY_DATABASE_URL",
        "postgresql://laundoh:laundoh@localhost:5432/laundoh",
    )

    with pytest.raises(ValidationError, match="AUTH_JWT"):
        settings_cls(_env_file=None)


def test_short_secret_key_is_rejected(monkeypatch):
    monkeypatch.setenv("AUTH_JWT__SECRET_KEY", "dev-secret-key")

    with pytest.raises(ValidationError, match="too_short") as exc:
        DevSettings(_env_file=None)

    assert "dev-secret-key" not in str(exc.value)


def test_secret_key_read_from_env_file(monkeypatch, tmp_path):
    monkeypatch.delenv("AUTH_JWT__SECRET_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"AUTH_JWT__SECRET_KEY={STRONG_KEY}\nANTHROPIC_API_KEY=unrelated\n"
    )

    settings = DevSettings(_env_file=env_file)

    assert settings.AUTH_JWT.SECRET_KEY.get_secret_value() == STRONG_KEY


def test_environment_variable_overrides_env_file(monkeypatch, tmp_path):
    from_env = "b" * 32
    monkeypatch.setenv("AUTH_JWT__SECRET_KEY", from_env)
    env_file = tmp_path / ".env"
    env_file.write_text(f"AUTH_JWT__SECRET_KEY={STRONG_KEY}\n")

    settings = DevSettings(_env_file=env_file)

    assert settings.AUTH_JWT.SECRET_KEY.get_secret_value() == from_env


def test_log_level_defaults_to_debug(monkeypatch):
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    assert GlobalSettings(_env_file=None).LOG_LEVEL == "DEBUG"


def test_log_level_set_from_env(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "WARNING")

    assert GlobalSettings(_env_file=None).LOG_LEVEL == "WARNING"


def test_invalid_log_level_is_rejected(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")

    with pytest.raises(ValidationError, match="LOG_LEVEL"):
        GlobalSettings(_env_file=None)


def _ai_settings(monkeypatch, **env):
    monkeypatch.setenv("AUTH_JWT__SECRET_KEY", STRONG_KEY)
    monkeypatch.setenv(
        "SQLALCHEMY_DATABASE_URL__SQLALCHEMY_DATABASE_URL",
        "postgresql://laundoh:laundoh@localhost:5432/laundoh",
    )
    for name in (
        "AI_PROVIDER",
        "AI_MODERATION_ENABLED",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return DevSettings(_env_file=None)


def test_ai_provider_defaults_to_openai(monkeypatch):
    assert _ai_settings(monkeypatch, OPENAI_API_KEY="key").AI_PROVIDER == "openai"


@pytest.mark.parametrize(
    "env, missing",
    [
        ({}, "OPENAI_API_KEY"),
        ({"AI_PROVIDER": "anthropic", "OPENAI_API_KEY": "key"}, "ANTHROPIC_API_KEY"),
    ],
)
def test_chosen_ai_provider_key_is_required(monkeypatch, env, missing):
    with pytest.raises(ValidationError, match=missing):
        _ai_settings(monkeypatch, **env)


def test_empty_key_counts_as_missing(monkeypatch):
    with pytest.raises(ValidationError, match="ANTHROPIC_API_KEY is required"):
        _ai_settings(monkeypatch, AI_PROVIDER="anthropic", ANTHROPIC_API_KEY="")


def test_anthropic_provider_without_moderation_does_not_need_openai_key(monkeypatch):
    settings = _ai_settings(
        monkeypatch,
        AI_PROVIDER="anthropic",
        ANTHROPIC_API_KEY="key",
        AI_MODERATION_ENABLED="false",
    )

    assert settings.OPENAI_API_KEY is None


def test_moderation_is_on_by_default(monkeypatch):
    assert _ai_settings(monkeypatch, OPENAI_API_KEY="key").AI_MODERATION_ENABLED


def test_moderation_needs_openai_key_with_anthropic_provider(monkeypatch):
    with pytest.raises(ValidationError, match="AI_MODERATION_ENABLED"):
        _ai_settings(monkeypatch, AI_PROVIDER="anthropic", ANTHROPIC_API_KEY="key")


def test_unknown_ai_provider_is_rejected(monkeypatch):
    with pytest.raises(ValidationError, match="AI_PROVIDER"):
        _ai_settings(monkeypatch, AI_PROVIDER="gemini", OPENAI_API_KEY="key")
