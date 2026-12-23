"""Prints what testbite has to know about an interpreter before it runs tests with it."""

import importlib.util
import json
import os
import sys


def version(name):
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return ""


def has_bytecode():
    """False when pytest comes from an installer that does not compile, such as uv."""
    found = importlib.util.find_spec("_pytest")
    if found is None or not found.origin:
        return True
    return os.path.exists(importlib.util.cache_from_source(found.origin))


modules = ("pytest", "xdist", "pytest_cov", "pytest_rerunfailures", "pytest_randomly")
print(
    json.dumps(
        {
            "python": ".".join(str(part) for part in sys.version_info[:3]),
            "executable": sys.executable,
            "pytest": version("pytest"),
            "modules": [m for m in modules if importlib.util.find_spec(m)],
            "warm": has_bytecode(),
        }
    )
)
