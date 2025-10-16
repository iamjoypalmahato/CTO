# Web3 Jobs Scraping Toolkit

Bootstrap project that provides a foundation for building Web3 job scraping pipelines with a command line interface.

## Requirements

- Python 3.11
- [Poetry](https://python-poetry.org/) for dependency management
- (Optional) GNU Make for convenience tasks

## Getting Started

1. Clone the repository and navigate into the project directory.
2. Create a virtual environment or rely on Poetry's built-in environment management.
3. Install dependencies and configure tooling:

   ```bash
   make setup
   ```

   The setup target runs `poetry install` and installs the configured pre-commit hooks.

## Development Tasks

Common workflows are available through the provided `Makefile`:

```bash
make format  # Run Black and Ruff to auto-format and lint
make lint    # Run Ruff and Mypy for linting and type checking
make test    # Execute the test suite with pytest
```

You can also work directly with Poetry:

```bash
poetry shell            # Activate the project's virtual environment
poetry run web3-jobs --help  # Run the CLI
```

## Command Line Interface

The CLI is exposed as the `web3-jobs` command once the environment is installed:

```bash
poetry run web3-jobs --help
```

This prints the available commands and descriptions. Additional commands can be added within `src/web3_jobs/cli.py`.

## Environment Variables

Copy `.env.example` to `.env` and fill in any required values when connecting to external services.

```bash
cp .env.example .env
```

## Project Structure

```
├── Makefile
├── README.md
├── pyproject.toml
├── .env.example
├── src/
│   └── web3_jobs/
│       ├── __init__.py
│       ├── adapters/
│       │   └── __init__.py
│       ├── pipelines/
│       │   └── __init__.py
│       └── cli.py
└── tests/
    └── test_placeholder.py
```

- `web3_jobs.adapters`: Place abstractions for network providers, data stores, or any external resources.
- `web3_jobs.pipelines`: Implement data ingestion, enrichment, and normalization pipelines here.
- `web3_jobs.cli`: Typer-powered CLI entry point for interacting with the toolkit.

## Testing

Run the test suite with coverage using:

```bash
make test
```

The default configuration runs pytest with coverage reporting enabled through `pytest-cov`.
