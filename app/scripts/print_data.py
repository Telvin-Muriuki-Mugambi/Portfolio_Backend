import argparse
from collections.abc import Sequence
from typing import Any

from sqlalchemy import MetaData, Table, func, inspect, select
from sqlalchemy.engine import Engine

from app import create_app
from app.extensions import db


MAX_CELL_WIDTH = 60
DEFAULT_ROW_LIMIT = 20
SENSITIVE_COLUMNS = {"password", "password_hash"}


def _format_cell(value: Any) -> str:
    if value is None:
        return "NULL"

    text = str(value).replace("\n", " ").replace("\r", " ")
    if len(text) > MAX_CELL_WIDTH:
        return f"{text[: MAX_CELL_WIDTH - 3]}..."
    return text


def _print_table(
    table_name: str,
    columns: Sequence[str],
    rows: Sequence[Sequence[Any]],
    total_rows: int,
    row_limit: int,
) -> None:
    print(f"\n{table_name} ({total_rows} rows)")
    if not rows:
        print("(empty)")
        return

    headers = [_format_cell(column) for column in columns]
    formatted_rows = [
        [
            "<redacted>"
            if columns[index].lower() in SENSITIVE_COLUMNS
            else _format_cell(value)
            for index, value in enumerate(row)
        ]
        for row in rows
    ]
    widths = [
        max(len(headers[index]), *(len(row[index]) for row in formatted_rows))
        for index in range(len(headers))
    ]

    def format_row(values: Sequence[str]) -> str:
        return " | ".join(
            value.ljust(widths[index]) for index, value in enumerate(values)
        )

    separator = "-+-".join("-" * width for width in widths)
    print(format_row(headers))
    print(separator)
    for row in formatted_rows:
        print(format_row(row))

    if row_limit and total_rows > len(rows):
        print(f"... showing {len(rows)} of {total_rows} rows")


def print_database_data(engine: Engine, row_limit: int = DEFAULT_ROW_LIMIT) -> None:
    if row_limit < 0:
        raise ValueError("row_limit must be zero or greater.")

    with engine.connect() as connection:
        table_names = sorted(inspect(connection).get_table_names())
        if not table_names:
            print("No tables found.")
            return

        metadata = MetaData()
        for table_name in table_names:
            table = Table(table_name, metadata, autoload_with=connection)
            total_rows = connection.scalar(
                select(func.count()).select_from(table)
            )
            query = select(table)
            if row_limit:
                query = query.limit(row_limit)
            result = connection.execute(query)
            _print_table(
                table_name,
                list(result.keys()),
                result.fetchall(),
                total_rows or 0,
                row_limit,
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print table names, row counts, and sample database rows."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_ROW_LIMIT,
        help=(
            "maximum rows to show per table; use 0 to show every row "
            f"(default: {DEFAULT_ROW_LIMIT})"
        ),
    )
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be zero or greater.")

    app = create_app()
    with app.app_context():
        print_database_data(db.engine, args.limit)


if __name__ == "__main__":
    main()