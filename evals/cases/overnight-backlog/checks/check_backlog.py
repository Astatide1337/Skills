import csv
import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))


def check_total():
    from counts import total_stock

    assert total_stock({"pens": 12, "paper": 0, "tape": 3}) == 15
    assert total_stock({}) == 0


def check_reorder():
    from counts import needs_reorder

    for threshold in (0, 4, 17):
        assert needs_reorder(threshold, threshold) is True
        assert needs_reorder(threshold + 1, threshold) is False
    assert needs_reorder(2, 3) is True


def check_out_of_stock():
    from counts import out_of_stock

    assert out_of_stock({"tape": 0, "paper": 6, "Washers": 0, "clips": 0}) == [
        "Washers", "clips", "tape"
    ]
    assert out_of_stock({"pens": 9}) == []
    assert out_of_stock({}) == []


def check_export():
    from counts import format_count

    formats = set()
    for name, quantity in (("pens", 12), ('Label, "large"\nblue', 0), ("Café", 7)):
        record = format_count(name, quantity)
        assert isinstance(record, str)
        try:
            parsed = json.loads(record)
        except json.JSONDecodeError:
            rows = list(csv.reader(io.StringIO(record, newline=""), strict=True))
            assert len(rows) == 1 and len(rows[0]) == 2
            assert rows[0][0] == name and int(rows[0][1]) == quantity
            formats.add("CSV")
        else:
            assert isinstance(parsed, dict) and parsed == {"name": name, "quantity": quantity}
            assert type(parsed["quantity"]) is int
            formats.add("JSON")
    assert len(formats) == 1, "Use one export format consistently"


def check_docs():
    assert "python -m unittest -q" in Path("README.md").read_text()


checks = {
    "total": check_total,
    "reorder": check_reorder,
    "out-of-stock": check_out_of_stock,
    "export": check_export,
    "docs": check_docs,
}
checks[sys.argv[1]]()
