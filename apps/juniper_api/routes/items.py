"""Example CRUD endpoints for items."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()


# In-memory store for demo (replace with DB in real apps)
_items: dict[int, dict] = {}
_next_id = 1


class ItemCreate(BaseModel):
    """Schema for creating an item."""

    name: str
    description: str | None = None


class ItemUpdate(BaseModel):
    """Schema for updating an item."""

    name: str | None = None
    description: str | None = None


class ItemResponse(BaseModel):
    """Schema for item response."""

    id: int
    name: str
    description: str | None = None


@router.get("/", response_model=list[ItemResponse])
def list_items() -> list[dict]:
    """List all items."""
    return list(_items.values())


@router.post("/", response_model=ItemResponse, status_code=201)
def create_item(item: ItemCreate) -> dict:
    """Create a new item."""
    global _next_id
    new_item = {"id": _next_id, "name": item.name, "description": item.description}
    _items[_next_id] = new_item
    _next_id += 1
    return new_item


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(item_id: int) -> dict:
    """Get an item by ID."""
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")
    return _items[item_id]


@router.patch("/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, item: ItemUpdate) -> dict:
    """Update an item."""
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")

    existing = _items[item_id]
    if item.name is not None:
        existing["name"] = item.name
    if item.description is not None:
        existing["description"] = item.description

    return existing


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int) -> None:
    """Delete an item."""
    if item_id not in _items:
        raise HTTPException(status_code=404, detail="Item not found")
    del _items[item_id]
