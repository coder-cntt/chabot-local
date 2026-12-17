
from types import SimpleNamespace

from app.table_extraction.table_detector import detect_tables


class FakeTable:
    def __init__(self, bbox):
        self.bbox = bbox


class FakePage:
    def __init__(self):
        self.calls = []

        self.table = FakeTable(
            (10, 20, 300, 400)
        )

    def find_tables(self, **kwargs):
        self.calls.append(kwargs)

        return SimpleNamespace(
            tables=[self.table]
        )


def test_detect_tables_uses_valid_strategies():
    page = FakePage()

    tables = detect_tables(page)

    assert len(tables) == 1
    assert len(page.calls) == 2

    assert page.calls[0] == {
        "vertical_strategy": "lines",
        "horizontal_strategy": "lines",
    }

    assert page.calls[1]["vertical_strategy"] == "text"
    assert page.calls[1]["horizontal_strategy"] == "text"


def test_detect_tables_removes_duplicate_bbox():
    page = FakePage()

    tables = detect_tables(page)

    assert len(tables) == 1


def test_detect_tables_returns_empty_when_no_table():
    page = FakePage()

    page.find_tables = lambda **kwargs: SimpleNamespace(
        tables=[]
    )

    assert detect_tables(page) == []
