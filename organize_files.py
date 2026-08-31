#!/usr/bin/env python3
"""Organize <name>_YYYYMMDD.{csv,xls} files into processed/YYYY/MM/DD/."""

import datetime
import pathlib
import re
import sys

SOURCE_DIR = pathlib.Path(__file__).resolve().parent
DEST_ROOT = SOURCE_DIR / "processed"

VALID_EXTENSIONS = {"csv", "xls"}
TYPO_EXTENSIONS = {"xlsx", "xlsm", "xlsb", "xlx", "csvx", "tsv"}

# name_digits.ext, matched against an already-lowercased filename
MAIN_PATTERN = re.compile(r"^(?P<company>[a-z0-9]+)_(?P<datestr>\d+)\.(?P<ext>csv|xls)$")

# a run of 4+ digits after an underscore looks like an attempted date
DATE_TOKEN = re.compile(r"_\d{4,}")


class FormatError(Exception):
    pass


def is_candidate(name: str) -> bool:
    """Files worth validating: real csv/xls files, or anything with an
    underscore-digit run that looks like an attempt at the convention."""
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return ext in VALID_EXTENSIONS or bool(DATE_TOKEN.search(name))


def classify(files: list[pathlib.Path]):
    """Single validation pass over all candidate files.

    Returns (good, warnings) where `good` maps original path -> (normalized
    name, parsed date). Raises FormatError (listing every offending file) if
    any hard-error case is found, before anything is moved.
    """
    good: dict[pathlib.Path, tuple[str, datetime.date]] = {}
    warnings: list[tuple[pathlib.Path, str]] = []
    hard_errors: list[str] = []

    for f in files:
        normalized = f.name.lower()
        match = MAIN_PATTERN.match(normalized)

        if match:
            datestr = match.group("datestr")
            if len(datestr) != 8:
                hard_errors.append(
                    f"'{f.name}': expected date portion 'YYYYMMDD' (8 digits), got '{datestr}'"
                )
                continue
            try:
                date = datetime.datetime.strptime(datestr, "%Y%m%d").date()
            except ValueError as e:
                hard_errors.append(f"'{f.name}': invalid date '{datestr}' ({e})")
                continue
            good[f] = (normalized, date)
            continue

        ext = normalized.rsplit(".", 1)[-1] if "." in normalized else ""
        if ext in TYPO_EXTENSIONS:
            hard_errors.append(
                f"'{f.name}': extension '.{ext}' looks like a typo of .csv or .xls"
            )
            continue

        warnings.append((f, "does not match the '<name>_YYYYMMDD.csv|xls' convention"))

    if hard_errors:
        raise FormatError("\n".join(hard_errors))

    return good, warnings


def resolve_destination(dest_dir: pathlib.Path, filename: str) -> pathlib.Path:
    dest_path = dest_dir / filename
    if not dest_path.exists():
        return dest_path

    stem, ext = filename.rsplit(".", 1)
    n = 1
    while True:
        candidate = dest_dir / f"{stem}_{n}.{ext}"
        if not candidate.exists():
            return candidate
        n += 1


def organize(good: dict[pathlib.Path, tuple[str, datetime.date]], dest_root: pathlib.Path) -> None:
    for f, (normalized_name, date) in good.items():
        dest_dir = dest_root / f"{date.year:04d}" / f"{date.month:02d}" / f"{date.day:02d}"
        dest_dir.mkdir(parents=True, exist_ok=True)

        dest_path = resolve_destination(dest_dir, normalized_name)
        f.rename(dest_path)
        print(f"{f.name} -> {dest_path.relative_to(dest_root.parent)}")


def main() -> None:
    files = [f for f in SOURCE_DIR.iterdir() if f.is_file() and is_candidate(f.name)]

    if not files:
        print("No matching files found.")
        return

    try:
        good, warnings = classify(files)
    except FormatError as e:
        print(f"Error: invalid filename(s) found, aborting before moving anything:\n{e}", file=sys.stderr)
        sys.exit(1)

    if not good:
        print("No well-formed files to organize.")
    else:
        organize(good, DEST_ROOT)
        print(f"\nOrganized {len(good)} file(s) into {DEST_ROOT}")

    if warnings:
        print(f"\n{len(warnings)} file(s) skipped (left in place):")
        for f, reason in warnings:
            print(f"  '{f.name}': {reason}")


if __name__ == "__main__":
    main()
