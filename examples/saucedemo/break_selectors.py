"""Make every saved selector in a spec stale, to watch Healwright heal on a live site.

We can't redesign www.saucedemo.com, but we can make the test's selector cache out of
date, which is what a redesign does to a test. This script changes each saved selector
so it no longer matches anything (e.g. [data-test="login-button"] becomes
[data-test="login-button-old"]). Fingerprints are kept: they are what Healwright
remembers about each element, and what it heals with.

Usage (run the spec once with --update first, so it has selectors):
    python examples/saucedemo/break_selectors.py /tmp/sd.yaml
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

# [attr="value"] at the end of a selector -> [attr="value-old"]
_ATTR = re.compile(r'\[([\w-]+)="([^"]*)"\]$')


def stale(selector: str) -> str:
    """A version of ``selector`` that no longer matches the page."""
    m = _ATTR.search(selector)
    if m:
        return selector[: m.start()] + f'[{m.group(1)}="{m.group(2)}-old"]'
    return f".hw-old-layout {selector}"  # a parent class that doesn't exist


def break_file(path: str | Path) -> int:
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    changed = 0
    for n, step in enumerate(data.get("steps", []), 1):
        if step.get("selector"):
            old, step["selector"] = step["selector"], stale(step["selector"])
            print(f"{n:>2}. {old}  ->  {step['selector']}")
            changed += 1
    if not changed:
        sys.exit(f"{path} has no saved selectors. Run it once with --update first.")
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100),
                    encoding="utf-8")
    print(f"\nBroke {changed} selector(s) in {path}. Now run it again to watch it heal.")
    return changed


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python break_selectors.py SPEC.yaml")
    break_file(sys.argv[1])
