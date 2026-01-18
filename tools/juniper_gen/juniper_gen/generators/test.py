"""
Test generator - generates pytest test files.
"""

from ..models import TemplateType
from .base import BaseGenerator


class TestGenerator(BaseGenerator):
    """Generate pytest test files."""

    template_type = TemplateType.TEST
    template_name = "test"
    default_extension = ".py"

    def get_default_template(self) -> str:
        return '''"""
Tests for {{ name_pascal }}.
"""

import pytest
{% if test_type == "api" %}
from fastapi.testclient import TestClient
from httpx import AsyncClient
{% endif %}
{% if test_type == "cli" %}
from typer.testing import CliRunner
{% endif %}

{% if module_path %}
from {{ module_path }} import {{ name_pascal }}
{% endif %}


{% if test_type == "api" %}
# API Tests

class Test{{ name_pascal }}API:
    """Tests for {{ name_pascal }} API endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from {{ app_path | default("main") }} import app
        return TestClient(app)

    def test_list_{{ name_snake }}s(self, client):
        """Test listing {{ name_snake }}s."""
        response = client.get("/{{ name_kebab }}s")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data

    def test_get_{{ name_snake }}_not_found(self, client):
        """Test getting non-existent {{ name_snake }}."""
        response = client.get("/{{ name_kebab }}s/99999")
        assert response.status_code == 404

    def test_create_{{ name_snake }}(self, client):
        """Test creating a {{ name_snake }}."""
        payload = {
            {% for f in fields %}
            {% if f.name not in ["id", "created_at", "updated_at"] %}
            "{{ f.name }}": {{ f.default | default('""' if f.type == "str" else "0" if f.type == "int" else "false" if f.type == "bool" else "None") }},
            {% endif %}
            {% endfor %}
        }
        response = client.post("/{{ name_kebab }}s", json=payload)
        assert response.status_code in [201, 501]  # 501 if not implemented

    def test_delete_{{ name_snake }}_not_found(self, client):
        """Test deleting non-existent {{ name_snake }}."""
        response = client.delete("/{{ name_kebab }}s/99999")
        assert response.status_code == 404


{% elif test_type == "cli" %}
# CLI Tests

class Test{{ name_pascal }}CLI:
    """Tests for {{ name_pascal }} CLI commands."""

    @pytest.fixture
    def runner(self):
        """Create CLI runner."""
        return CliRunner()

    @pytest.fixture
    def app(self):
        """Get CLI app."""
        from {{ module_path | default("cli") }} import app
        return app

    def test_help(self, runner, app):
        """Test --help flag."""
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "{{ name_pascal }}" in result.output or "{{ name_snake }}" in result.output

    def test_run(self, runner, app):
        """Test run command."""
        result = runner.invoke(app, ["run"])
        # Update assertions based on expected behavior
        assert result.exit_code in [0, 1, 2]


{% else %}
# Unit Tests

class Test{{ name_pascal }}:
    """Tests for {{ name_pascal }}."""

    @pytest.fixture
    def instance(self):
        """Create test instance."""
        return {{ name_pascal }}(
            {% for f in fields %}
            {{ f.name }}={{ f.default | default('""' if f.type == "str" else "0" if f.type == "int" else "False" if f.type == "bool" else "None") }},
            {% endfor %}
        )

    def test_create(self, instance):
        """Test creating {{ name_pascal }}."""
        assert instance is not None

    {% for f in fields %}
    def test_{{ f.name }}_field(self, instance):
        """Test {{ f.name }} field."""
        assert hasattr(instance, "{{ f.name }}")
    {% endfor %}

    {% if has_to_dict %}
    def test_to_dict(self, instance):
        """Test to_dict method."""
        data = instance.to_dict()
        assert isinstance(data, dict)
        {% for f in fields %}
        assert "{{ f.name }}" in data
        {% endfor %}

    def test_from_dict(self):
        """Test from_dict class method."""
        data = {
            {% for f in fields %}
            "{{ f.name }}": {{ f.default | default('""' if f.type == "str" else "0" if f.type == "int" else "False" if f.type == "bool" else "None") }},
            {% endfor %}
        }
        instance = {{ name_pascal }}.from_dict(data)
        assert instance is not None
    {% endif %}

{% endif %}


{% if has_fixtures %}
# Fixtures

@pytest.fixture
def sample_{{ name_snake }}():
    """Create a sample {{ name_snake }} for testing."""
    return {{ name_pascal }}(
        {% for f in fields %}
        {{ f.name }}={{ f.default | default('""' if f.type == "str" else "0" if f.type == "int" else "False" if f.type == "bool" else "None") }},
        {% endfor %}
    )


@pytest.fixture
def {{ name_snake }}_list():
    """Create a list of {{ name_snake }}s for testing."""
    return [
        {{ name_pascal }}(
            {% for f in fields %}
            {{ f.name }}={{ f.default | default('""' if f.type == "str" else "0" if f.type == "int" else "False" if f.type == "bool" else "None") }},
            {% endfor %}
        )
        for _ in range(3)
    ]
{% endif %}
'''
