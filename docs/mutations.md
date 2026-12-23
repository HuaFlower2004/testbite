# What testbite breaks, and what it leaves alone

Every example on this page is checked by [tests/test_docs.py](../tests/test_docs.py): the change in
the right column is one that testbite makes to the code in the middle column.

## The changes

Coarse changes run first. When one of them survives, nothing checks that code at all, and finer
changes in the same function would only repeat the message.

| Change | Code | becomes |
| --- | --- | --- |
| branch never taken | `if total > 100: total -= 5` | `if False: total -= 5` |
| branch always taken | `if total > 100: total -= 5` | `if True: total -= 5` |
| return value replaced | `return self.items` | `return None` |
| statement removed | `self.items.append(item)` | `pass` |
| handler emptied | `except KeyError: retry()` | `except KeyError: pass` |
| boundary moved | `ok = total > limit` | `ok = total >= limit` |
| comparison negated | `same = a == b` | `same = a != b` |
| condition ignored | `ok = a and b` | `ok = a` |
| condition ignored | `ok = a and b` | `ok = b` |
| condition ignored | `label = name or "nobody"` | `label = name` |
| arithmetic swapped | `total = price * quantity` | `total = price / quantity` |
| opposite function | `best = max(a, b)` | `best = min(a, b)` |
| conversion dropped | `key = name.strip()` | `key = name` |
| copy dropped | `rows = self.rows.copy()` | `rows = self.rows` |
| arguments swapped | `move(source, target)` | `move(target, source)` |
| constant off by one | `last = rows[0]` | `last = rows[1]` |
| boolean flipped | `strict = True` | `strict = False` |
| loop exit changed | `for x in xs: continue` | `for x in xs: break` |
| collection emptied | `found = [a, b]` | `found = []` |
| string emptied | `return "yes"` | `return ""` |

JavaScript and TypeScript have some more:

| Change | Code | becomes |
| --- | --- | --- |
| null handling changed | `const n = a ?? b;` | `const n = a;` |
| null handling changed | `const n = a ?? b;` | `const n = a \|\| b;` |
| null handling changed | `const n = a?.b;` | `const n = a.b;` |
| await dropped | `await save();` | `save();` |
| copy dropped | `const next = { ...state.user, name };` | `const next = Object.assign(state.user, { name });` |

And so does Go:

| Change | Code | becomes |
| --- | --- | --- |
| error dropped | `return 0, err` | `return 0, nil` |
| return value replaced | `return s.name, nil` | `return "", nil` |

## Two rules

**A change has to be hard to notice.** Turning `if a:` into `if not a:` is caught by a test of either
side. testbite forces the condition to one side instead: "never" and "always" each need a test of
their own. For the same reason `a and b` does not become `a or b`, which almost any test catches.
Each part is left out once, and it takes a test in which this part decides to notice that.

**One gap, one mutant.** When the same assertion would catch two changes, only the subtler one is
made. `x > 10` becomes `x >= 10`. It does not also become `x > 11`, `x < 10`, `x == 10` and `False`.

## What it leaves alone

A survivor that nobody would fix is worse than none, because it teaches people to ignore the report.
So testbite does not touch:

- logging, `print`, warnings, and the texts of errors,
- `__repr__`, `__slots__`, `__all__`, `module.exports`, imports, decorators, types and annotations,
- time limits, buffer sizes, ports, seeds and the like, recognised by their names,
- calls that close, flush, lock, unlock or sleep,
- `if __name__ == "__main__"`, `if TYPE_CHECKING` and checks of the platform or version,
- generated files, migrations, vendored code, configuration and build files, and tests,
- boundaries where both sides give the same value, as in `if x > high: return high` before
  `return x`.

To leave out a line yourself, put `testbite: ignore` into a comment on it.

## When a change survives

It means one of three things:

1. No test checks this behaviour. This is what you are looking for.
2. The change makes no difference. testbite says "may be equivalent" when it has seen the changed
   condition or value come out differently for at least two inputs while the result stayed the same.
   That is a hint, not a proof.
3. The code does nothing useful. Some survivors are best fixed by deleting the line.
