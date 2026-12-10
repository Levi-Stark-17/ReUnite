from app.config import Settings, production_problems


def make(**kw):
    return Settings(_env_file=None, **kw)


def test_development_has_no_startup_checks():
    assert production_problems(make()) == ([], [])


def test_production_rejects_weak_secret_key():
    errors, _ = production_problems(make(app_env="production"))
    assert errors and "SECRET_KEY" in errors[0]
    errors, _ = production_problems(make(app_env="production", secret_key="short"))
    assert errors


def test_production_accepts_strong_key_and_warns_about_console_mail():
    errors, warnings = production_problems(make(app_env="production", secret_key="x" * 40))
    assert errors == [] and warnings


def test_production_with_smtp_has_no_warnings():
    errors, warnings = production_problems(
        make(app_env="production", secret_key="x" * 40, email_backend="smtp"))
    assert errors == [] and warnings == []
