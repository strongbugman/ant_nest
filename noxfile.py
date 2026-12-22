import nox

# use uv as the virtualenv backend
nox.options.default_venv_backend = "uv"
nox.options.sessions = ["tests"]


@nox.session(python=["3.10", "3.11", "3.12", "3.13", "3.14"])
def tests(session: nox.Session) -> None:
    """Run linting, formatting, typechecking, and unit tests for each Python version."""
    session.install("-e", ".[test]")
    session.run("ruff", "check", "ant_nest", "tests", "examples")
    session.run("ruff", "format", "--check", "ant_nest", "tests", "examples")
    session.run("mypy", "--ignore-missing-imports", "ant_nest")
    session.run("pytest", "--cov=ant_nest", "tests/", *session.posargs)
