"""Points imports at the isolated copy instead of the project it was made from.

An editable install puts the original source directory on `sys.path`, or registers a finder for it.
Without this the tests would import the original code, and every mutant would seem to survive.
"""

from __future__ import annotations

import os
import sys

_OURS = os.path.dirname(os.path.abspath(__file__))


def _inside(path, root):
    path, root = os.path.normcase(os.path.abspath(path)), os.path.normcase(root)
    return path == root or path.startswith(root + os.sep)


def moved(path, original, box):
    """The same path inside the box, or None when it is not project code."""
    if not isinstance(path, str) or not path or not _inside(path, original):
        return None
    if _inside(path, sys.prefix):  # an environment that lives in the project directory
        return None
    if _inside(path, _OURS):  # testbite is being tested with itself
        return None
    relative = os.path.relpath(os.path.abspath(path), original)
    target = os.path.normpath(os.path.join(box, relative))
    return target if os.path.exists(target) else None


def remap(original, box):
    for i, entry in enumerate(sys.path):
        sys.path[i] = moved(entry, original, box) or entry
    for name, module in list(sys.modules.items()):
        # setuptools writes a finder module per editable install, with the package locations in it
        mapping = getattr(module, "MAPPING", None)
        if name.startswith("__editable__") and isinstance(mapping, dict):
            for package, location in mapping.items():
                mapping[package] = moved(location, original, box) or location


def strays(original, box):
    """Modules that were imported from the original project after all."""
    found = {}
    for name, module in list(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename and not _inside(filename, box) and moved(filename, original, box):
            found[name] = filename
    return found
