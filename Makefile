.PHONY: setup format lint test

setup:
	poetry install
	poetry run pre-commit install

format:
	poetry run black src tests
	poetry run ruff check src tests --fix

lint:
	poetry run black --check src tests
	poetry run ruff check src tests
	poetry run mypy src

test:
	poetry run pytest
