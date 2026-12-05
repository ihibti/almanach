import pytest

from farmanach.config import settings

FULL = {
    "CLICKHOUSE_HOST": "ch.example.net",
    "CLICKHOUSE_PORT": "9440",
    "CLICKHOUSE_USER": "grower",
    "CLICKHOUSE_PASSWORD": "pw",
    "CLICKHOUSE_DATABASE": "other",
    "MISTRAL_API_KEY": "mk",
    "MISTRAL_ORCHESTRATOR_MODEL": "large",
    "MISTRAL_SUBAGENT_MODEL": "small",
    "LANGFUSE_PUBLIC_KEY": "pk",
    "LANGFUSE_SECRET_KEY": "sk",
    "LANGFUSE_HOST": "https://lf.example.net",
    "TIMESTRAL_MODELS_DIR": "/weights",
}


def test_settings_reads_env():
    s = settings(FULL)
    assert (s.clickhouse_host, s.clickhouse_port, s.clickhouse_user, s.clickhouse_password) == ("ch.example.net", 9440, "grower", "pw")
    assert s.clickhouse_database == "other"
    assert (s.mistral_api_key, s.orchestrator_model, s.subagent_model) == ("mk", "large", "small")
    assert (s.langfuse_public_key, s.langfuse_secret_key, s.langfuse_host) == ("pk", "sk", "https://lf.example.net")
    assert s.models_dir == "/weights"


def test_database_defaults_to_farmanach():
    s = settings({})
    assert s.clickhouse_database == "farmanach"
    assert s.models_dir == "models"
    assert s.clickhouse_port == 8443


def test_model_ids_default_to_the_ones_the_api_lists():
    s = settings({})
    assert (s.orchestrator_model, s.subagent_model) == ("mistral-large-4-0", "mistral-medium-latest")


def test_langfuse_base_url_is_accepted_as_the_host():
    assert settings({"LANGFUSE_BASE_URL": "https://eu.example.net"}).langfuse_host == "https://eu.example.net"
    assert settings({"LANGFUSE_HOST": "https://a.example.net", "LANGFUSE_BASE_URL": "https://b.example.net"}).langfuse_host == "https://a.example.net"
    assert settings({}).langfuse_host == "https://cloud.langfuse.com"


def test_bad_port_names_the_variable():
    with pytest.raises(ValueError, match="CLICKHOUSE_PORT"):
        settings({"CLICKHOUSE_PORT": "https"})


def test_settings_is_frozen():
    s = settings({})
    with pytest.raises(AttributeError):
        s.clickhouse_host = "x"
