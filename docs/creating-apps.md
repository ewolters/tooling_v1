# Creating Web Applications

This guide walks you through creating a FastAPI web application.

## What is FastAPI?

FastAPI lets you build web APIs (backends) that other applications can talk to. It automatically creates interactive documentation and handles data validation.

## Step 1: Create the Folder Structure

```
apps/
└── juniper_myapp/
    ├── __init__.py
    ├── main.py              # App entry point
    ├── models.py            # Database models
    └── routes/              # API endpoints
        ├── __init__.py
        └── items.py
```

**PowerShell commands:**
```powershell
mkdir apps/juniper_myapp/routes
```

## Step 2: Create the Files

### __init__.py

```python
"""juniper-myapp: My web application."""

__version__ = "0.1.0"
```

### main.py

```python
"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from juniperware import __version__
from juniperware.core import get_settings, setup_logging
from juniperware.db import init_db

from .routes import items


@asynccontextmanager
async def lifespan(app: FastAPI) -> Any:
    """Runs when app starts and stops."""
    # Startup
    setup_logging()
    init_db()
    yield
    # Shutdown (cleanup if needed)


def create_app() -> FastAPI:
    """Create and configure the app."""
    settings = get_settings()

    app = FastAPI(
        title="My Juniperware App",
        description="What this app does",
        version=__version__,
        lifespan=lifespan,
    )

    # Allow requests from web browsers
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Restrict in production
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Add routes
    app.include_router(items.router, prefix="/items", tags=["Items"])

    return app


app = create_app()
```

### routes/__init__.py

```python
"""API routes."""
```

### routes/items.py

```python
"""Item management endpoints."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


# Request/Response schemas
class ItemCreate(BaseModel):
    name: str
    description: str | None = None


class ItemResponse(BaseModel):
    id: int
    name: str
    description: str | None = None


# In-memory storage (replace with database)
_items: dict[int, dict] = {}
_next_id = 1


@router.get("/")
def list_items() -> list[ItemResponse]:
    """Get all items."""
    return list(_items.values())


@router.post("/", status_code=201)
def create_item(item: ItemCreate) -> ItemResponse:
    """Create a new item."""
    global _next_id
    new_item = {"id": _next_id, **item.model_dump()}
    _items[_next_id] = new_item
    _next_id += 1
    return new_item


@router.get("/{item_id}")
def get_item(item_id: int) -> ItemResponse:
    """Get a specific item."""
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")
    return _items[item_id]


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    """Delete an item."""
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")
    del _items[item_id]
```

## Step 3: Run the App

```powershell
# Make sure venv is activated
.\.venv\Scripts\Activate.ps1

# Run from the tooling folder
uvicorn apps.juniper_myapp.main:app --reload
```

**Flags:**
- `--reload`: Auto-restart when you change code (development only)
- `--port 8000`: Change the port (default is 8000)

## Step 4: Test It

Open your browser to:
- **http://localhost:8000/docs** - Interactive API documentation
- **http://localhost:8000/items** - Your items endpoint

The `/docs` page lets you try out your API directly in the browser!

## Understanding the Code

### Routes and Endpoints

```python
@router.get("/")           # GET /items/
@router.post("/")          # POST /items/
@router.get("/{item_id}")  # GET /items/123
@router.delete("/{item_id}") # DELETE /items/123
```

### Request/Response Models

Pydantic models define what data looks like:

```python
class ItemCreate(BaseModel):
    """What the client sends to create an item."""
    name: str                       # Required
    description: str | None = None  # Optional

class ItemResponse(BaseModel):
    """What we send back to the client."""
    id: int
    name: str
    description: str | None = None
```

### HTTP Status Codes

| Code | Meaning | When to Use |
|------|---------|-------------|
| 200 | OK | Default for successful GET |
| 201 | Created | After creating something |
| 204 | No Content | Successful DELETE |
| 404 | Not Found | Item doesn't exist |
| 422 | Validation Error | Bad input data |

## Adding Database Support

### models.py

```python
"""Database models."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from juniperware.db import Base, NameDescriptionMixin


class Item(Base, NameDescriptionMixin):
    __tablename__ = "items"
    # Gets: id, created_at, updated_at, name, description
```

### Updated routes/items.py

```python
"""Item endpoints with database."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from juniperware.db import get_session
from ..models import Item

router = APIRouter()


class ItemCreate(BaseModel):
    name: str
    description: str | None = None


class ItemResponse(BaseModel):
    id: int
    name: str
    description: str | None = None

    class Config:
        from_attributes = True  # Allows converting from SQLAlchemy models


@router.get("/")
def list_items() -> list[ItemResponse]:
    """Get all items."""
    with get_session() as session:
        items = session.query(Item).all()
        return items


@router.post("/", status_code=201)
def create_item(data: ItemCreate) -> ItemResponse:
    """Create a new item."""
    with get_session() as session:
        item = Item(**data.model_dump())
        session.add(item)
        session.commit()
        session.refresh(item)
        return item


@router.get("/{item_id}")
def get_item(item_id: int) -> ItemResponse:
    """Get a specific item."""
    with get_session() as session:
        item = session.query(Item).get(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")
        return item


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    """Delete an item."""
    with get_session() as session:
        item = session.query(Item).get(item_id)
        if not item:
            raise HTTPException(status_code=404, detail="Item not found")
        session.delete(item)
        session.commit()
```

## Adding a Health Check

Create `routes/health.py`:

```python
"""Health check endpoints."""

from fastapi import APIRouter

from juniperware import __version__
from juniperware.core import get_settings

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    """Basic health check."""
    return {"status": "healthy"}


@router.get("/health/detailed")
def detailed_health() -> dict:
    """Detailed health check."""
    settings = get_settings()
    return {
        "status": "healthy",
        "version": __version__,
        "environment": settings.env,
    }
```

Add to main.py:
```python
from .routes import health, items

# In create_app():
app.include_router(health.router, tags=["Health"])
app.include_router(items.router, prefix="/items", tags=["Items"])
```

## Common Patterns

### Query Parameters

```python
@router.get("/")
def list_items(
    skip: int = 0,          # ?skip=10
    limit: int = 100,       # ?limit=20
    status: str | None = None,  # ?status=active
) -> list[ItemResponse]:
    """List items with filtering."""
    query = session.query(Item)
    if status:
        query = query.filter(Item.status == status)
    return query.offset(skip).limit(limit).all()
```

### Path Parameters

```python
@router.get("/areas/{area_name}/items")
def get_items_by_area(area_name: str) -> list[ItemResponse]:
    """Get items for a specific area."""
    # area_name comes from the URL
    ...
```

## Testing with curl or PowerShell

```powershell
# List items
Invoke-RestMethod http://localhost:8000/items

# Create item
$body = @{name="Test"; description="A test item"} | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/items -Method POST -Body $body -ContentType "application/json"

# Get specific item
Invoke-RestMethod http://localhost:8000/items/1

# Delete item
Invoke-RestMethod http://localhost:8000/items/1 -Method DELETE
```

## Checklist for New Apps

- [ ] Create folder structure with routes/
- [ ] Create __init__.py with version
- [ ] Create main.py with lifespan and create_app
- [ ] Create at least one route file
- [ ] Add health check endpoint
- [ ] Test with `uvicorn apps.juniper_myapp.main:app --reload`
- [ ] Check /docs for interactive documentation
