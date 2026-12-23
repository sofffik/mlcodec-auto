#!/usr/bin/env python3
"""laws_diff.py - compare two JSONL dumps of law tables.

Usage: python laws_diff.py OLD.jsonl NEW.jsonl

Each input line is a JSON object describing one table.  If a table occurs
more than once in a file, the last occurrence wins.
"""

import json
import math
import statistics
import sys
from collections import Counter

DIFF_INDENT = "    "


# ---------------------------------------------------------------------------
# Input parsing
# ---------------------------------------------------------------------------

def load_tables(path):
    """Read a JSONL file and return {table_name: object}; last one wins."""
    tables = {}
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            text = line.strip()
            if not text:
                continue
            obj = json.loads(text)
            if not isinstance(obj, dict) or "table" not in obj:
                continue
            tables[obj["table"]] = obj
    return tables


def _at(seq, index):
    if isinstance(seq, (list, tuple)) and 0 <= index < len(seq):
        return seq[index]
    return None


class Law:
    """One law entry: [columns, formula, kind, share, rows, bits, level, wide]."""

    __slots__ = (
        "columns", "colset", "formula", "kind", "share", "rows", "bits",
        "level", "wide",
    )

    def __init__(self, raw):
        columns = _at(raw, 0)
        if columns is None:
            columns = []
        elif not isinstance(columns, (list, tuple)):
            columns = [columns]
        self.columns = [str(c) for c in columns]
        self.colset = frozenset(self.columns)
        formula = _at(raw, 1)
        self.formula = "" if formula is None else str(formula)
        self.kind = _at(raw, 2)
        self.share = _at(raw, 3)
        self.rows = _at(raw, 4)
        self.bits = _at(raw, 5)
        self.level = _at(raw, 6)
        self.wide = _at(raw, 7)


def parse_laws(obj):
    laws = []
    raw_laws = obj.get("laws")
    if not isinstance(raw_laws, (list, tuple)):
        return laws
    for raw in raw_laws:
        if isinstance(raw, (list, tuple)):
            laws.append(Law(raw))
    return laws


def implied_sets(obj):
    """Set of implied column sets (each a frozenset; order does not matter)."""
    result = set()
    raw = obj.get("implied")
    if not isinstance(raw, (list, tuple)):
        return result
    for item in raw:
        if isinstance(item, (list, tuple, set, frozenset)):
            result.add(frozenset(str(c) for c in item))
        else:
            result.add(frozenset([str(item)]))
    return result


def is_failed(obj):
    return "fail" in obj and obj.get("fail") is not None


def last_line(text):
    """Return the last non-empty line of a failure message."""
    if text is None:
        return ""
    text = str(text).rstrip("\r\n")
    lines = text.splitlines()
    if not lines:
        return ""
    return lines[-1].strip()


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def as_number(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return None
        return value
    return None


def fmt_num(value):
    if value is None:
        return "-"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return str(value)
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def fmt_share(value):
    if value is None:
        return "-"
    try:
        return f"{float(value):.3f}"
    except (TypeError, ValueError):
        return str(value)


def fmt_speedup(value):
    if value is None:
        return "n/a"
    return f"{value:.1f}x"


def format_law_detail(law):
    return (
        f"share={fmt_share(law.share)}  bits={fmt_num(law.bits)}"
        f"  level={fmt_num(law.level)}"
    )


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

def speedup(old_sec, new_sec):
    old_num = as_number(old_sec)
    new_num = as_number(new_sec)
    if old_num is None or new_num is None or new_num == 0:
        return None
    return float(old_num) / float(new_num)


def common_multiset_count(old_keys, new_keys):
    """Number of items (with multiplicity) whose key occurs in both lists."""
    old_count = Counter(old_keys)
    new_count = Counter(new_keys)
    return sum(min(count, new_count[key]) for key, count in old_count.items()
               if key in new_count)


def formulas_only_in(laws, other_formulas):
    """Laws whose formula is absent from the other side, first occurrence only."""
    seen = set()
    result = []
    for law in laws:
        formula = law.formula
        if formula in other_formulas or formula in seen:
            continue
        seen.add(formula)
        result.append(law)
    return result


def failure_line(name, old, new):
    old_failed = is_failed(old)
    new_failed = is_failed(new)
    if old_failed and new_failed:
        return (
            f"{name}  FAILED in old: {last_line(old.get('fail'))}"
            f" | FAILED in new: {last_line(new.get('fail'))}"
        )
    if old_failed:
        return f"{name}  FAILED in old: {last_line(old.get('fail'))}"
    return f"{name}  FAILED in new: {last_line(new.get('fail'))}"


def build_report(old_tables, new_tables):
    lines = []
    old_names = set(old_tables)
    new_names = set(new_tables)
    shared = sorted(old_names & new_names)
    only_old = sorted(old_names - new_names)
    only_new = sorted(new_names - old_names)

    speedups = []
    total_old_sec = 0.0
    total_new_sec = 0.0
    has_old_sec = False
    has_new_sec = False
    total_laws_old = 0
    total_laws_new = 0
    total_same_formula = 0
    total_same_cols = 0
    tables_all_formulas_identical = 0

    for name in shared:
        old = old_tables[name]
        new = new_tables[name]

        if is_failed(old) or is_failed(new):
            lines.append(failure_line(name, old, new))
            continue

        old_laws = parse_laws(old)
        new_laws = parse_laws(new)

        old_sec_raw = old.get("sec")
        new_sec_raw = new.get("sec")
        old_sec = as_number(old_sec_raw)
        new_sec = as_number(new_sec_raw)
        sp = speedup(old_sec, new_sec)

        if old_sec is not None:
            total_old_sec += old_sec
            has_old_sec = True
        if new_sec is not None:
            total_new_sec += new_sec
            has_new_sec = True
        if sp is not None:
            speedups.append(sp)

        old_formulas = [law.formula for law in old_laws]
        new_formulas = [law.formula for law in new_laws]
        old_formula_set = set(old_formulas)
        new_formula_set = set(new_formulas)

        same_formula = common_multiset_count(old_formulas, new_formulas)
        same_cols = common_multiset_count(
            [law.colset for law in old_laws],
            [law.colset for law in new_laws],
        )
        implied_same = implied_sets(old) == implied_sets(new)

        total_laws_old += len(old_laws)
        total_laws_new += len(new_laws)
        total_same_formula += same_formula
        total_same_cols += same_cols
        if old_formula_set == new_formula_set:
            tables_all_formulas_identical += 1

        lines.append(
            f"{name}  old_sec={fmt_num(old_sec)}  new_sec={fmt_num(new_sec)}"
            f"  speedup={fmt_speedup(sp)}"
            f"  laws_old={len(old_laws)}  laws_new={len(new_laws)}"
            f"  same_formula={same_formula}  same_cols={same_cols}"
            f"  implied_same={'yes' if implied_same else 'no'}"
        )

        for law in formulas_only_in(old_laws, new_formula_set):
            lines.append(
                f"{DIFF_INDENT}- {law.formula}  {format_law_detail(law)}"
            )
        for law in formulas_only_in(new_laws, old_formula_set):
            lines.append(
                f"{DIFF_INDENT}+ {law.formula}  {format_law_detail(law)}"
            )

    # Tables present in only one file.
    if only_old:
        parts = []
        for name in only_old:
            obj = old_tables[name]
            if is_failed(obj):
                parts.append(
                    f"{name} (FAILED in old: {last_line(obj.get('fail'))})"
                )
            else:
                parts.append(name)
        lines.append("Tables only in old: " + ", ".join(parts))
    else:
        lines.append("Tables only in old: (none)")

    if only_new:
        parts = []
        for name in only_new:
            obj = new_tables[name]
            if is_failed(obj):
                parts.append(
                    f"{name} (FAILED in new: {last_line(obj.get('fail'))})"
                )
            else:
                parts.append(name)
        lines.append("Tables only in new: " + ", ".join(parts))
    else:
        lines.append("Tables only in new: (none)")

    # Totals over the tables compared above (present in both, not failed).
    if has_old_sec and has_new_sec and total_new_sec != 0:
        total_sp = total_old_sec / total_new_sec
    else:
        total_sp = None

    lines.append(f"Total seconds old: {fmt_num(total_old_sec)}")
    lines.append(f"Total seconds new: {fmt_num(total_new_sec)}")
    lines.append(f"Total speed-up: {fmt_speedup(total_sp)}")
    if speedups:
        lines.append(f"Median speed-up: {fmt_speedup(statistics.median(speedups))}")
    else:
        lines.append("Median speed-up: n/a")
    lines.append(f"Total laws old: {total_laws_old}")
    lines.append(f"Total laws new: {total_laws_new}")
    lines.append(f"Total laws identical formula: {total_same_formula}")
    lines.append(f"Total laws identical column set: {total_same_cols}")
    lines.append(
        f"Tables with all formulas identical: {tables_all_formulas_identical}"
    )
    return lines


def compare_files(old_path, new_path):
    old_tables = load_tables(old_path)
    new_tables = load_tables(new_path)
    return "\n".join(build_report(old_tables, new_tables)) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: python laws_diff.py OLD.jsonl NEW.jsonl", file=sys.stderr)
        return 2
    output = compare_files(argv[0], argv[1])
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
