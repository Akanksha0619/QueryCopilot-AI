import pytest

from app.core.config import Settings
from app.core.exceptions import InvalidInput, ModelError, PayloadTooLarge
from app.services.model_service import parse_generation
from app.voice.audio_validation import validate_audio
from app.workers.schema.inspector import APP_TABLES
from app.workers.schema.models import Catalog, Column, ForeignKey, Table
from app.workers.schema.retriever import render, retrieve
from app.workers.sql.validator import validate_sql


def test_settings():
    assert Settings.from_env({}).max_agent_retries == 2
    assert Settings.from_env({}).llm_provider == "groq"
    assert Settings.from_env({}).llm_base_url == "https://api.groq.com/openai/v1"
    with pytest.raises(ValueError, match="OpenAI-compatible generation was removed"):
        Settings.from_env({"LLM_PROVIDER": "openai_compatible"})
    with pytest.raises(ValueError):
        Settings.from_env({"MAX_AGENT_RETRIES": "99"})
    assert "k123" not in repr(Settings.from_env({"LLM_API_KEY": "k123"}))


def test_model_output_parsing():
    assert parse_generation('```json\n{"code":"x=1"}\n```').code == "x=1"
    with pytest.raises(ModelError):
        parse_generation("here is your code")


def test_audio_validation():
    assert validate_audio(b"RIFF0000WAVEfmt ", 100) == "wav"
    for bad in (b"", b"MZ not audio"):
        with pytest.raises(InvalidInput):
            validate_audio(bad, 100)
    with pytest.raises(PayloadTooLarge):
        validate_audio(b"OggS" + b"0" * 100, 10)


def test_retrieval_follows_foreign_keys():
    column = [Column(name="id", type="INT")]
    tables = [Table(schema_name="d", name=f"other{i}", columns=column) for i in range(10)]
    tables += [Table(schema_name="d", name="departments", columns=column),
               Table(schema_name="d", name="employees", columns=column, foreign_keys=[
                   ForeignKey(columns=["id"], target="d.departments", target_columns=["id"])])]
    picked = retrieve(Catalog(tables=tables), "list employees", limit=3)
    assert {t.name for t in picked.tables} == {"employees", "departments"}
    assert "REFERENCES d.departments" in render(picked)
    assert "messages" in APP_TABLES


def test_sql_validator_fails_closed_without_sqlglot():
    try:
        import sqlglot  # noqa: F401
    except ImportError:
        assert validate_sql("SELECT 1", Catalog())["errors"][0]["code"] == "validator_unavailable"
    else:
        pytest.skip("SQLGlot installed; see test_sql_validator.py")
