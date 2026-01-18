"""
API endpoint generator - generates FastAPI routes.
"""

from ..models import TemplateType
from .base import BaseGenerator


class APIEndpointGenerator(BaseGenerator):
    """Generate FastAPI API endpoints."""

    template_type = TemplateType.API_ENDPOINT
    template_name = "api_endpoint"

    def get_default_template(self) -> str:
        return '''"""
{{ name_pascal }} API endpoints.
"""

from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query, Path
from pydantic import BaseModel

{% if use_db %}
from sqlalchemy.orm import Session
from juniperware.db import get_db
{% endif %}


router = APIRouter(prefix="/{{ name_kebab }}s", tags=["{{ name_pascal }}s"])


# Request/Response Models

class {{ name_pascal }}Base(BaseModel):
    """Base schema for {{ name_pascal }}."""
{% for f in fields %}
{% if f.name not in ["id", "created_at", "updated_at"] %}
    {{ f.name }}: {{ f.type }}{% if not f.required %} = {{ f.default if f.default else "None" }}{% endif %}

{% endif %}
{% endfor %}


class {{ name_pascal }}Create({{ name_pascal }}Base):
    """Create schema for {{ name_pascal }}."""
    pass


class {{ name_pascal }}Update(BaseModel):
    """Update schema for {{ name_pascal }}."""
{% for f in fields %}
{% if f.name not in ["id", "created_at", "updated_at"] %}
    {{ f.name }}: Optional[{{ f.type }}] = None
{% endif %}
{% endfor %}


class {{ name_pascal }}Response({{ name_pascal }}Base):
    """Response schema for {{ name_pascal }}."""
    id: {{ id_type if id_type else "int" }}
{% if has_timestamps %}
    created_at: str
    updated_at: Optional[str] = None
{% endif %}

    class Config:
        from_attributes = True


class {{ name_pascal }}ListResponse(BaseModel):
    """List response for {{ name_pascal }}s."""
    items: list[{{ name_pascal }}Response]
    total: int
    page: int
    per_page: int


# Endpoints

@router.get("", response_model={{ name_pascal }}ListResponse)
async def list_{{ name_snake }}s(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(20, ge=1, le=100, description="Items per page"),
{% for p in parameters %}
{% if p.source == "query" %}
    {{ p.name }}: Optional[{{ p.type }}] = Query({{ p.default if p.default else "None" }}, description="{{ p.description if p.description else p.name }}"),
{% endif %}
{% endfor %}
{% if use_db %}
    db: Session = Depends(get_db),
{% endif %}
) -> {{ name_pascal }}ListResponse:
    """List all {{ name_snake }}s with pagination."""
    # TODO: Implement list logic
    return {{ name_pascal }}ListResponse(
        items=[],
        total=0,
        page=page,
        per_page=per_page,
    )


@router.get("/{{ '{' }}{{ name_snake }}_id{{ '}' }}", response_model={{ name_pascal }}Response)
async def get_{{ name_snake }}(
    {{ name_snake }}_id: {{ id_type if id_type else "int" }} = Path(..., description="{{ name_pascal }} ID"),
{% if use_db %}
    db: Session = Depends(get_db),
{% endif %}
) -> {{ name_pascal }}Response:
    """Get a specific {{ name_snake }} by ID."""
    # TODO: Implement get logic
    raise HTTPException(status_code=404, detail="{{ name_pascal }} not found")


@router.post("", response_model={{ name_pascal }}Response, status_code=201)
async def create_{{ name_snake }}(
    {{ name_snake }}: {{ name_pascal }}Create,
{% if use_db %}
    db: Session = Depends(get_db),
{% endif %}
) -> {{ name_pascal }}Response:
    """Create a new {{ name_snake }}."""
    # TODO: Implement create logic
    raise HTTPException(status_code=501, detail="Not implemented")


@router.patch("/{{ '{' }}{{ name_snake }}_id{{ '}' }}", response_model={{ name_pascal }}Response)
async def update_{{ name_snake }}(
    {{ name_snake }}_id: {{ id_type if id_type else "int" }} = Path(..., description="{{ name_pascal }} ID"),
    {{ name_snake }}_update: {{ name_pascal }}Update = ...,
{% if use_db %}
    db: Session = Depends(get_db),
{% endif %}
) -> {{ name_pascal }}Response:
    """Update a {{ name_snake }}."""
    # TODO: Implement update logic
    raise HTTPException(status_code=404, detail="{{ name_pascal }} not found")


@router.delete("/{{ '{' }}{{ name_snake }}_id{{ '}' }}", status_code=204)
async def delete_{{ name_snake }}(
    {{ name_snake }}_id: {{ id_type if id_type else "int" }} = Path(..., description="{{ name_pascal }} ID"),
{% if use_db %}
    db: Session = Depends(get_db),
{% endif %}
) -> None:
    """Delete a {{ name_snake }}."""
    # TODO: Implement delete logic
    raise HTTPException(status_code=404, detail="{{ name_pascal }} not found")
'''
