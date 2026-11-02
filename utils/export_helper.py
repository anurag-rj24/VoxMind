import csv
import io
from typing import Iterable, Mapping, Sequence


def rows_to_csv(rows: Iterable[Mapping], columns: Sequence[str]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row[col] if col in row else "" for col in columns])
    return buffer.getvalue()
