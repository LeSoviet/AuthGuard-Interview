"""Startup guards: test-mode Stripe keys only, no fake extractor in production."""

import pytest
from pydantic import SecretStr, ValidationError

from app.settings import Settings


def test_stripe_live_key_refuses_to_start() -> None:
    with pytest.raises(ValidationError):
        Settings(stripe_secret_key=SecretStr("sk_live_invalid"))


def test_stripe_test_key_is_accepted() -> None:
    settings = Settings(stripe_secret_key=SecretStr("sk_test_valid"))
    assert settings.stripe_secret_key is not None


def test_fake_extractor_refuses_production() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production", extractor="fake")


def test_local_defaults_are_insecure_on_purpose() -> None:
    settings = Settings(app_env="local")
    assert settings.cookie_secure is False
    prod = Settings(app_env="production", extractor="groq")
    assert prod.cookie_secure is True
