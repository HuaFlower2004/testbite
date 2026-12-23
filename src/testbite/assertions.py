"""Does a test check anything at all? Its own text tells, except for what a helper does."""

from __future__ import annotations

import re
from collections.abc import Callable

from testbite.dialects import dialect_for, parse
from testbite.model import TestInfo
from testbite.syntax import BLOCKS, node_at

_CHECK = re.compile(
    r"assert|expect|should|raises|warns|throws|rejects|verify|check|ensure|compare|match|equal"
    r"|snapshot|approx|>>>|\.(?:fail|error|fatal)",
    re.IGNORECASE,
)


def asserts_nothing(test: TestInfo, read: Callable[[str], bytes]) -> bool:
    """True when nothing in the test looks like an assertion. In doubt it is False."""
    dialect = dialect_for(test.file)
    if dialect is None or not test.line:
        return False
    source = read(test.file)
    node = node_at(parse(source, dialect).root_node, source, test.line)
    if node is None:
        return False
    # The whole definition or call that starts there, short of the block around it.
    while node.parent is not None and node.parent.type not in BLOCKS:
        if node.parent.start_point[0] != test.line - 1:
            break
        node = node.parent
    return not _CHECK.search((node.text or b"").decode("utf-8", "replace"))
