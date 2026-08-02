"""Prune old archive files by age while protecting the newest N."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

DURATION_RE = re.compile(r"^(?P<value>\d+)(?P<unit>[smhdw])$")
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}
ARCHIVE_PATTERNS = ("*.tar.gz", "*.tgz", "*.tar", "*.zip")
EXIT_OK = 0
EXIT_USAGE = 2


class PruneError(Exception):
    """Raised when the requested run cannot be carried out safely."""


@dataclass(frozen=True)
class Candidate:
    path: Path
    mtime: float
    size: int

    def as_dict(self) -> dict:
        return {
            "path": str(self.path),
            "modified": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.mtime)),
            "size": self.size,
        }


def parse_duration(text):
    match = DURATION_RE.match(text.strip().lower())
    if match is None:
        raise PruneError(f"cannot read duration {text!r}; try 30d, 12h or 90m")
    amount = int(match.group("value"))
    if amount <= 0:
        raise PruneError("duration must be larger than zero")
    return amount * UNIT_SECONDS[match.group("unit")]


def collect(root, patterns=ARCHIVE_PATTERNS):
    root = Path(root)
    if not root.is_dir():
        raise PruneError(f"{root} is not a directory")
    found = {}
    for pattern in patterns:
        for path in root.glob(pattern):
            if path.is_file() and not path.is_symlink():
                found[path.resolve()] = path
    return sorted(found.values(), key=str)


def build_candidates(paths):
    candidates = []
    for path in paths:
        info = path.stat()
        candidates.append(Candidate(path=path, mtime=info.st_mtime, size=info.st_size))
    return candidates


def order_newest_first(candidates):
    return sorted(candidates, key=lambda item: (item.mtime, str(item.path)), reverse=True)


def select(candidates, older_than_seconds, keep, now=None):
    if keep < 0:
        raise PruneError("--keep cannot be negative")
    if older_than_seconds <= 0:
        raise PruneError("age threshold must be larger than zero")
    now = time.time() if now is None else now
    cutoff = now - older_than_seconds
    ordered = order_newest_first(candidates)
    protected = {str(item.path) for item in ordered[:keep]}
    doomed = []
    for item in ordered:
        if str(item.path) in protected:
            continue
        if item.mtime < cutoff:
            doomed.append(item)
    return doomed


def prune(root, older_than, keep, dry_run=False, patterns=ARCHIVE_PATTERNS, now=None):
    if keep < 0:
        raise PruneError("--keep cannot be negative")
    if isinstance(older_than, str):
        seconds = parse_duration(older_than)
    else:
        seconds = int(older_than)
    candidates = build_candidates(collect(root, patterns))
    doomed = select(candidates, seconds, keep, now=now)
    report = {
        "scanned": len(candidates),
        "matched": len(doomed),
        "bytes": 0,
        "dry_run": dry_run,
        "removed": [],
    }
    for candidate in doomed:
        if not dry_run:
            candidate.path.unlink()
        report["bytes"] += candidate.size
        report["removed"].append(candidate.as_dict())
    return report


def build_parser():
    parser = argparse.ArgumentParser(
        prog="archive-pruner",
        description="Delete old archives while keeping the newest ones.",
    )
    parser.add_argument("root", help="directory that holds the archive files")
    parser.add_argument("--older-than", default="30d", help="age threshold such as 30d, 12h or 90m")
    parser.add_argument("--keep", type=int, default=3, help="how many of the newest archives to protect")
    parser.add_argument("--dry-run", action="store_true", help="report what would go without deleting")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def format_report(report):
    lines = [f"scanned {report['scanned']} archive(s), matched {report['matched']}"]
    verb = "would remove" if report["dry_run"] else "removed"
    for item in report["removed"]:
        lines.append(f"{verb} {item['path']} ({item['size']} bytes)")
    if report["dry_run"]:
        lines.append("dry run, nothing was deleted")
    return "\n".join(lines)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        report = prune(args.root, args.older_than, args.keep, dry_run=args.dry_run)
    except PruneError as error:
        print(f"error: {error}", file=sys.stderr)
        return EXIT_USAGE
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
