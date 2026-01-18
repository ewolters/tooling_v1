"""
Model generator - generates Pydantic/SQLAlchemy models.
"""

from ..models import TemplateType
from .base import BaseGenerator


class ModelGenerator(BaseGenerator):
    """Generate data models (Pydantic or SQLAlchemy)."""

    template_type = TemplateType.MODEL
    template_name = "model"

    def get_default_template(self) -> str:
        return '''"""
{{ name_pascal }} model.
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
{% if use_pydantic %}
from pydantic import BaseModel, Field
{% endif %}
{% if use_sqlalchemy %}
from sqlalchemy import Column, String, Integer, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
{% endif %}


{% if use_pydantic %}
class {{ name_pascal }}(BaseModel):
    """{{ description if description else name_pascal + " data model." }}"""

{% for f in fields %}
    {{ f.name }}: {{ f.type }}{% if not f.required %} = {{ f.default if f.default else "None" }}{% elif f.default %} = {{ f.default }}{% endif %}

{% endfor %}

    class Config:
        from_attributes = True


class {{ name_pascal }}Create(BaseModel):
    """Create schema for {{ name_pascal }}."""

{% for f in fields %}
{% if f.name not in ["id", "created_at", "updated_at"] %}
    {{ f.name }}: {{ f.type }}{% if not f.required %} = {{ f.default if f.default else "None" }}{% endif %}

{% endif %}
{% endfor %}


class {{ name_pascal }}Update(BaseModel):
    """Update schema for {{ name_pascal }}."""

{% for f in fields %}
{% if f.name not in ["id", "created_at", "updated_at"] %}
    {{ f.name }}: Optional[{{ f.type }}] = None
{% endif %}
{% endfor %}

{% elif use_sqlalchemy %}
from juniperware.db import Base


class {{ name_pascal }}(Base):
    """{{ description if description else name_pascal + " database model." }}"""

    __tablename__ = "{{ name_snake }}s"

{% for f in fields %}
{% if f.type == "str" %}
    {{ f.name }} = Column(String{% if f.name == "id" %}(36), primary_key=True{% else %}(255){% endif %}{% if not f.required %}, nullable=True{% endif %})
{% elif f.type == "int" %}
    {{ f.name }} = Column(Integer{% if f.name == "id" %}, primary_key=True{% endif %}{% if not f.required %}, nullable=True{% endif %})
{% elif f.type == "bool" %}
    {{ f.name }} = Column(Boolean, default=False{% if not f.required %}, nullable=True{% endif %})
{% elif f.type == "datetime" %}
    {{ f.name }} = Column(DateTime{% if f.name == "created_at" %}, default=datetime.utcnow{% endif %}{% if not f.required %}, nullable=True{% endif %})
{% else %}
    {{ f.name }} = Column(String(255){% if not f.required %}, nullable=True{% endif %})
{% endif %}
{% endfor %}

    def __repr__(self) -> str:
        return f"<{{ name_pascal }}({% for f in fields[:2] %}{{ f.name }}={'{'}self.{{ f.name }}!r{'}'}{% if not loop.last %}, {% endif %}{% endfor %})>"

{% else %}
@dataclass
class {{ name_pascal }}:
    """{{ description if description else name_pascal + " data class." }}"""

{% for f in fields %}
    {{ f.name }}: {{ f.type }}{% if not f.required %} = {{ f.default if f.default else "None" }}{% elif f.default %} = {{ f.default }}{% endif %}

{% endfor %}

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            {% for f in fields %}
            "{{ f.name }}": self.{{ f.name }},
            {% endfor %}
        }

    @classmethod
    def from_dict(cls, data: dict) -> "{{ name_pascal }}":
        """Create from dictionary."""
        return cls(
            {% for f in fields %}
            {{ f.name }}=data{% if f.required %}["{{ f.name }}"]{% else %}.get("{{ f.name }}"){% endif %},
            {% endfor %}
        )
{% endif %}
'''
