all: test

version = $(shell python3 -c 'import re; print(re.search(r"version\s*=\s*\"([^\"]+)\"", open("pyproject.toml").read()).group(1))')

.PHONY: all install lint format test test-all integration_test clean

install:
	uv sync --all-extras

lint:
	uv run ruff check ant_nest tests examples
	uv run ruff format --check ant_nest tests examples
	uv run mypy --ignore-missing-imports ant_nest

format:
	-uv run ruff check --fix ant_nest tests examples
	uv run ruff format ant_nest tests examples

test: install lint
	uv run pytest --cov ant_nest --cov-report term-missing tests/

test-all: install
	uv run --with nox --with nox-uv nox

# crawl the real github.com
integration_test: install
	cd examples && uv run ant_nest -a "*"

clean:
	rm -rf .eggs *.egg-info dist build .pytest_cache .coverage .ruff_cache .mypy_cache .nox .venv
