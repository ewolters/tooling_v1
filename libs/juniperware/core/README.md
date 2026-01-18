# Juniperware Core Library

Handles configuration and logging for all Juniperware tools and apps.

## Configuration (config.py)

### What It Does

Automatically loads settings from:
1. Environment variables (like `JUNIPER_ENV=prod`)
2. A `.env` file in your project folder

### Basic Usage

```python
from juniperware.core import get_settings

# Get the settings object
settings = get_settings()

# Access settings
print(settings.env)           # "dev", "staging", or "prod"
print(settings.debug)         # True or False
print(settings.database_url)  # Database connection string
print(settings.log_level)     # "DEBUG", "INFO", etc.
print(settings.data_dir)      # Path to data folder
```

### Available Settings

| Setting | Environment Variable | Default | Description |
|---------|---------------------|---------|-------------|
| env | JUNIPER_ENV | "dev" | Environment name |
| debug | JUNIPER_DEBUG | False | Enable debug mode |
| database_url | JUNIPER_DATABASE_URL | "sqlite:///./data.db" | Database connection |
| log_level | JUNIPER_LOG_LEVEL | "INFO" | Logging verbosity |
| log_format | JUNIPER_LOG_FORMAT | "text" | "text" or "json" |
| data_dir | JUNIPER_DATA_DIR | "./data" | Data file directory |

### Helper Methods

```python
settings = get_settings()

# Check database type
if settings.is_sqlite():
    print("Using SQLite")

if settings.is_postgres():
    print("Using PostgreSQL")
```

### Custom Settings for Your Tool

Create your own settings by extending the base:

```python
from juniperware.core import Settings

class MyToolSettings(Settings):
    # Add your own settings
    api_key: str = ""
    max_retries: int = 3

# These will look for JUNIPER_API_KEY and JUNIPER_MAX_RETRIES
```

## Logging (logging.py)

### What It Does

Sets up consistent, pretty logging across all your tools.

### Basic Usage

```python
from juniperware.core import setup_logging, get_logger

# Set up logging (call once at startup)
setup_logging()

# Get a logger for your module
logger = get_logger("mytool")

# Log messages at different levels
logger.debug("Detailed info for debugging")
logger.info("Normal operation info")
logger.warning("Something might be wrong")
logger.error("Something went wrong")
```

### Log Levels Explained

| Level | When to Use |
|-------|-------------|
| DEBUG | Detailed info only needed when troubleshooting |
| INFO | Normal operations, "everything is working" |
| WARNING | Something unexpected but not breaking |
| ERROR | Something failed |

### Output Formats

**Text format** (default, good for development):
```
2024-01-15 10:30:45 | INFO     | juniperware.mytool | Starting process
```

**JSON format** (good for production/log aggregation):
```json
{"timestamp": "2024-01-15T10:30:45Z", "level": "INFO", "logger": "juniperware.mytool", "message": "Starting process"}
```

Set format via environment variable: `JUNIPER_LOG_FORMAT=json`

### Verbose Mode Pattern

Common pattern for CLI tools:

```python
import typer
from juniperware.core import setup_logging, get_logger

app = typer.Typer()
logger = get_logger("mytool")

@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")):
    if verbose:
        setup_logging(level="DEBUG")
    else:
        setup_logging()

@app.command()
def run():
    logger.info("Starting...")
    logger.debug("This only shows with --verbose")
```
