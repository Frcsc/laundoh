from app.core.settings import FactorySettings, DevSettings


def test_factory_settings_dev_returns_dev_settings():
    settings = FactorySettings("dev")()

    assert isinstance(settings, DevSettings)
