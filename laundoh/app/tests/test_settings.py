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
