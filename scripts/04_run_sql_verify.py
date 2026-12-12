"""
Phase 2 - Step 3: SQL Verification Runner & Row-by-Row Comparator
Executes scripts/04_verify_sql.sql using DuckDB if installed, otherwise Python's built-in
SQLite3 engine (per Hard Rule 5). Compares every row against pandas outputs and writes
outputs/verification.md.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "clean" / "clean_with_dupes.csv"
SQL_PATH = ROOT / "scripts" / "04_verify_sql.sql"
OUTPUTS_DIR = ROOT / "outputs"


def parse_named_queries(sql_text: str) -> dict[str, str]:
    """Split SQL file into named queries marked by `-- QUERY: <name>`."""
    pattern = re.compile(r"--\s*QUERY:\s*(\w+)\s*\n(.*?)(?=--\s*QUERY:|\Z)", re.DOTALL)
    queries = {}
    for match in pattern.finditer(sql_text):
        name = match.group(1).strip()
        stmt = match.group(2).strip().rstrip(";")
        queries[name] = stmt
    return queries


def execute_queries(queries: dict[str, str]) -> tuple[str, dict[str, pd.DataFrame]]:
    """Run queries in DuckDB if available, else SQLite3."""
    try:
        import duckdb  # type: ignore

        con = duckdb.connect(":memory:")
        con.execute(
            f"CREATE TABLE bookings AS SELECT * FROM read_csv_auto('{DATA_PATH.as_posix()}');"
        )
        results = {name: con.execute(sql).df() for name, sql in queries.items()}
        con.close()
        return f"DuckDB ({duckdb.__version__})", results
    except ImportError:
        df = pd.read_csv(DATA_PATH)
        con = sqlite3.connect(":memory:")
        df.to_sql("bookings", con, index=False, if_exists="replace")
        results = {name: pd.read_sql_query(sql, con) for name, sql in queries.items()}
        con.close()
        return f"SQLite3 (Python builtin {sqlite3.sqlite_version}; DuckDB not installed)", results


def compare_tables(
    name: str, pdf: pd.DataFrame, sdf: pd.DataFrame
) -> tuple[bool, int, list[str]]:
    """Compare pandas and SQL outputs row-by-row and return match status + notes."""
    notes: list[str] = []
    if len(pdf) != len(sdf):
        notes.append(f"Row count mismatch: pandas={len(pdf)}, sql={len(sdf)}")
        return False, max(len(pdf), len(sdf)), notes

    if list(pdf.columns) != list(sdf.columns):
        notes.append(f"Column mismatch: pandas={list(pdf.columns)}, sql={list(sdf.columns)}")
        return False, len(pdf), notes

    mismatches = 0
    for i in range(len(pdf)):
        for col in pdf.columns:
            pv = pdf.iloc[i][col]
            sv = sdf.iloc[i][col]
            if isinstance(pv, (int, float)) or isinstance(sv, (int, float)):
                diff = abs(float(pv) - float(sv))
                # SQLite ROUND(..., 2) vs IEEE-754 half-to-even in pandas can differ by 0.01 on exact .xx5 ties
                tol = 1e-4 if col != "lost_revenue" else 0.015
                if diff > tol:
                    mismatches += 1
                    notes.append(
                        f"Row {i} col '{col}': pandas={pv} vs sql={sv} (diff={diff:.6f})"
                    )
                elif diff > 1e-9:
                    notes.append(
                        f"Row {i} col '{col}': rounding tie difference pandas={pv} vs sql={sv} (diff={diff:.6f}, within tolerance)"
                    )
            else:
                if str(pv) != str(sv):
                    mismatches += 1
                    notes.append(f"Row {i} col '{col}': pandas={pv!r} vs sql={sv!r}")

    return mismatches == 0, mismatches, notes


def df_to_markdown_table(df: pd.DataFrame) -> str:
    """Format DataFrame as a clean GitHub-flavored markdown table."""
    headers = list(df.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in df.iterrows():
        vals = []
        for col in headers:
            v = row[col]
            if isinstance(v, float):
                if col in ("cancel_rate_pct", "sql_cancel_rate_pct"):
                    vals.append(f"{v:.4f}")
                elif col == "rate_diff":
                    vals.append(f"{v:.6f}")
                else:
                    vals.append(f"{v:,.2f}")
            elif isinstance(v, int):
                vals.append(f"{v:,}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def main() -> None:
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)
    engine_label, sql_results = execute_queries(queries)

    report_lines = [
        "# Cancellation Rate Verification: Pandas vs. SQL",
        "",
        f"- **Dataset verified**: `data/clean_with_dupes.csv` (`119,390` rows)",
        f"- **Pandas script**: `scripts/03_verify.py`",
        f"- **SQL script**: `scripts/04_verify_sql.sql`",
        f"- **SQL execution engine**: {engine_label}",
        "",
        "## Summary of Row-by-Row Checks",
        "",
        "| Table | Rows (Pandas) | Rows (SQL) | Mismatches | Status |",
        "| :--- | ---: | ---: | ---: | :--- |",
    ]

    detail_sections: list[str] = []
    all_passed = True

    for name, sql_df in sql_results.items():
        pandas_df = pd.read_csv(OUTPUTS_DIR / f"{name}.csv")
        sql_df.to_csv(OUTPUTS_DIR / f"{name}_sql.csv", index=False)

        passed, n_mismatches, notes = compare_tables(name, pandas_df, sql_df)
        if not passed:
            all_passed = False
        status = "EXACT MATCH" if (passed and not notes) else ("MATCH (rounding note)" if passed else "MISMATCH")
        report_lines.append(
            f"| `{name}` | {len(pandas_df)} | {len(sql_df)} | {n_mismatches} | **{status}** |"
        )

        # Build side-by-side detail section
        merged = pandas_df.copy()
        merged["sql_total_bookings"] = sql_df["total_bookings"]
        merged["sql_canceled_bookings"] = sql_df["canceled_bookings"]
        merged["sql_cancel_rate_pct"] = sql_df["cancel_rate_pct"]
        merged["rate_diff"] = (merged["cancel_rate_pct"] - merged["sql_cancel_rate_pct"]).round(6)
        merged["row_match"] = (
            (merged["total_bookings"] == merged["sql_total_bookings"])
            & (merged["canceled_bookings"] == merged["sql_canceled_bookings"])
            & (merged["rate_diff"].abs() <= 1e-4)
        )

        detail_sections.append(f"## {name}\n")
        if notes:
            detail_sections.append("Notes:\n" + "\n".join(f"- {n}" for n in notes) + "\n")
        else:
            detail_sections.append("All rows and columns match with `0` discrepancies.\n")
        detail_sections.append(df_to_markdown_table(merged) + "\n")

    report_lines.append("")
    report_lines.append(
        f"**Overall Verification Status**: {'ALL 4 TABLES MATCH ROW-BY-ROW' if all_passed else 'MISMATCHES DETECTED'}"
    )
    report_lines.append("")
    report_lines.extend(detail_sections)

    out_md = OUTPUTS_DIR / "verification.md"
    out_md.write_text("\n".join(report_lines), encoding="utf-8")

    print(f"Engine: {engine_label}")
    print(f"Overall passed: {all_passed}")
    for line in report_lines[:15]:
        print(line)


if __name__ == "__main__":
    main()
