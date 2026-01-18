# Juniperware Database Library

Handles database connections and data models using SQLAlchemy.

## Quick Concepts

### What is SQLAlchemy?

SQLAlchemy lets you work with databases using Python code instead of writing SQL. You define "models" (Python classes) that represent your data tables.

### SQLite vs PostgreSQL

- **SQLite**: A file-based database. Simple, no setup required. Good for development and small tools. Data stored in a `.db` file.
- **PostgreSQL**: A server-based database. More powerful, handles multiple users. Good for production web apps.

The library handles both - just change the connection string.

## Basic Usage

### Setting Up the Database

```python
from juniperware.db import init_db

# Creates all tables defined in your models
init_db()
```

### Creating a Model

A model defines what data you want to store:

```python
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from juniperware.db import Base

class Project(Base):
    __tablename__ = "projects"  # Name of the database table

    # Base gives you: id, created_at, updated_at automatically

    # Add your own fields
    name: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(50), default="active")
    notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
```

**Field Types Explained:**
- `Mapped[str]` = Required text field
- `Mapped[str | None]` = Optional text field (can be empty)
- `Mapped[int]` = Required number
- `String(255)` = Text up to 255 characters

### Working with Data

```python
from juniperware.db import get_session

# Create a new record
with get_session() as session:
    project = Project(name="My Project", status="active")
    session.add(project)
    session.commit()
    print(f"Created project with ID: {project.id}")

# Find records
with get_session() as session:
    # Get all projects
    projects = session.query(Project).all()

    # Get one by ID
    project = session.query(Project).get(1)

    # Filter
    active = session.query(Project).filter(Project.status == "active").all()

# Update a record
with get_session() as session:
    project = session.query(Project).get(1)
    project.status = "completed"
    session.commit()

# Delete a record
with get_session() as session:
    project = session.query(Project).get(1)
    session.delete(project)
    session.commit()
```

## Built-in Mixins

Mixins add common fields to your models. Use them like building blocks:

### NameDescriptionMixin

Adds `name` and `description` fields:

```python
from juniperware.db import Base, NameDescriptionMixin

class Task(Base, NameDescriptionMixin):
    __tablename__ = "tasks"
    # Now has: id, created_at, updated_at, name, description
```

### SoftDeleteMixin

Instead of permanently deleting records, mark them as deleted:

```python
from juniperware.db import Base, SoftDeleteMixin

class Document(Base, SoftDeleteMixin):
    __tablename__ = "documents"
    # Now has: id, created_at, updated_at, deleted_at

# Usage:
doc.soft_delete()    # Mark as deleted
doc.is_deleted       # True
doc.restore()        # Undo deletion
```

### StatusMixin

Adds a `status` field:

```python
from juniperware.db import Base, StatusMixin

class Order(Base, StatusMixin):
    __tablename__ = "orders"
    # Now has: id, created_at, updated_at, status (default: "active")
```

### SlugMixin

Adds a URL-friendly identifier:

```python
from juniperware.db import Base, SlugMixin

class Article(Base, SlugMixin):
    __tablename__ = "articles"
    # Now has: id, created_at, updated_at, slug
    # slug example: "my-article-title"
```

### OrderMixin

Adds a `sort_order` field for ordering records:

```python
from juniperware.db import Base, OrderMixin

class MenuItem(Base, OrderMixin):
    __tablename__ = "menu_items"
    # Now has: id, created_at, updated_at, sort_order
```

## Database Connection Strings

Set via `JUNIPER_DATABASE_URL` environment variable:

```ini
# SQLite (file in current directory)
JUNIPER_DATABASE_URL=sqlite:///./data.db

# SQLite (absolute path)
JUNIPER_DATABASE_URL=sqlite:///C:/Users/you/data/myapp.db

# PostgreSQL
JUNIPER_DATABASE_URL=postgresql://username:password@localhost:5432/dbname
```

## Complete Example

```python
from sqlalchemy import String, Integer
from sqlalchemy.orm import Mapped, mapped_column
from juniperware.db import Base, NameDescriptionMixin, StatusMixin, init_db, get_session

# Define your model
class AuditItem(Base, NameDescriptionMixin, StatusMixin):
    __tablename__ = "audit_items"

    area: Mapped[str] = mapped_column(String(100))
    score: Mapped[int] = mapped_column(Integer, default=0)

# Initialize database (creates tables)
init_db()

# Add some data
with get_session() as session:
    item = AuditItem(
        name="Workstation cleanliness",
        description="Is the workstation clean and organized?",
        area="Production Floor",
        score=3
    )
    session.add(item)
    session.commit()

# Query data
with get_session() as session:
    items = session.query(AuditItem).filter(AuditItem.area == "Production Floor").all()
    for item in items:
        print(f"{item.name}: {item.score}/5")
```
