"""Helpers for tests of async code."""


def aio(fn):
    """An async version of a plain function: a fake for an async one (`await fake(...)`)."""
    async def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)
    return wrapper
