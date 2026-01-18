# Juniperware Tooling

A Python toolkit for building CLI tools and web applications for operational excellence.

## Quick Start

### 1. Activate the Virtual Environment

Every time you open a new terminal to work on Juniperware tools, run:

```powershell
# PowerShell (Windows)
.\.venv\Scripts\Activate.ps1
```

You'll see `(.venv)` appear at the start of your prompt - this means you're in the virtual environment.

### 2. Try the Example Tool

```powershell
juniper-hello --help          # See available commands
juniper-hello greet World     # Say hello
juniper-hello greet You -l    # Say hello LOUDLY
juniper-hello config          # Show current settings
juniper-hello info            # Show system info
```

## Project Structure

```
tooling/
├── .venv/                    # Python virtual environment (don't edit)
├── libs/juniperware/         # Shared code libraries
│   ├── core/                 # Settings & logging
│   ├── db/                   # Database utilities
│   └── cli/                  # Command-line helpers
├── tools/                    # CLI tools you build
│   └── juniper_hello/        # Example tool
├── apps/                     # Web applications you build
│   └── juniper_api/          # Example FastAPI app
├── scripts/                  # Helper scripts
├── pyproject.toml            # Main package configuration
├── .env.example              # Example environment settings
└── .env                      # Your local settings (create this)
```

## Core Concepts

### Virtual Environment (.venv)

Think of this as a "sandbox" for Python. It keeps all your Juniperware packages separate from other Python projects. Always activate it before working.

### Libraries (libs/)

Reusable code that all your tools and apps can use:
- **core**: Configuration and logging
- **db**: Database connections and models
- **cli**: Pretty command-line output

### Tools (tools/)

Command-line programs you run in the terminal. Each tool is its own folder with its own `pyproject.toml`.

### Apps (apps/)

Web applications with APIs you can access from a browser or other programs.

## Configuration

### Environment Variables

Create a `.env` file in the tooling folder (copy from `.env.example`):

```ini
# Environment: dev, staging, prod
JUNIPER_ENV=dev

# Show extra debug info
JUNIPER_DEBUG=false

# Database location
JUNIPER_DATABASE_URL=sqlite:///./data.db

# Logging level: DEBUG, INFO, WARNING, ERROR
JUNIPER_LOG_LEVEL=INFO
```

### Using Settings in Code

```python
from juniperware.core import get_settings

settings = get_settings()
print(settings.env)           # "dev"
print(settings.database_url)  # "sqlite:///./data.db"
```

## Common Tasks

### Installing a New Tool You've Built

```powershell
pip install -e ./tools/juniper_yourtool
```

The `-e` means "editable" - changes you make to the code take effect immediately.

### Running the Example API

```powershell
cd apps/juniper_api
uvicorn main:app --reload
```

Then open http://localhost:8000/docs in your browser.

### Updating Dependencies

```powershell
pip install -e ".[all]" --upgrade
```

### Checking What's Installed

```powershell
pip list
```

## Troubleshooting

### "Command not found" errors

Make sure you activated the virtual environment:
```powershell
.\.venv\Scripts\Activate.ps1
```

### Import errors

Reinstall the package:
```powershell
pip install -e ".[all]"
```

### Database errors

Delete `data.db` and let the app recreate it.

## Next Steps

- See `docs/creating-tools.md` for how to build your own CLI tools
- See `docs/creating-apps.md` for how to build web applications
- See the `libs/juniperware/*/README.md` files for library documentation
