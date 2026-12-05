"""Shared pytest settings for this repository."""


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ANN001
    """Treat "no tests were collected" (pytest exit code 5) as success.

    This keeps CI green on a branch that has no tests in `tests/` yet.
    """
    if exitstatus == 5:  # noqa: PLR2004
        session.exitstatus = 0
