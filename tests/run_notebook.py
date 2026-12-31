"""Runs a notebook on this computer, with small stand-ins for `spark` and `dbutils`.

    python tests/run_notebook.py 04_evaluate split=dev

It runs in the folder of the notebook, as in Databricks, and forgets all variables at a restart.
The table is a JSON file named by FAKE_TABLE. %pip does nothing.
"""

import json
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

BOOKS = Path(__file__).parents[1] / "notebooks"
TABLE = Path(os.environ["FAKE_TABLE"])
settings: dict[str, str] = dict(s.split("=", 1) for s in sys.argv[2:])


class Exit(Exception):
    """dbutils.notebook.exit ends a notebook this way too."""


class Rows:
    def __init__(self, rows):
        self.rows = rows
        self.write = SimpleNamespace(insertInto=self.save)

    def save(self, name, overwrite=False):
        assert name == "workspace.copilot.passages" and overwrite
        TABLE.write_text(json.dumps(self.rows))

    def select(self, *columns):
        assert columns == ("id", "page", "title", "text", "search_text")
        return self

    def collect(self):
        return self.rows

    def first(self):
        return self.rows[0]

    def count(self):
        return len(self.rows)


class Spark:
    def table(self, name):
        assert name == "workspace.copilot.passages"
        return Rows(json.loads(TABLE.read_text()) if TABLE.exists() else [])

    def sql(self, text):
        if text == "SELECT current_user()":
            return Rows([["me@example.com"]])
        if text.startswith("SELECT count(*), count(DISTINCT id)"):
            rows = self.table(text.split()[-1]).rows
            return Rows([[len(rows), len({r[0] for r in rows})]])
        assert re.match(r"\s*CREATE (SCHEMA|TABLE|VOLUME) IF NOT EXISTS workspace\.copilot", text), text
        return Rows([])

    def createDataFrame(self, rows, schema):
        assert [c.split()[0] for c in schema.split(", ")] == ["id", "page", "title", "text", "search_text"]
        return Rows(rows)


class Widgets:
    def text(self, name, default, label=None):
        settings.setdefault(name, default)

    def dropdown(self, name, default, choices, label=None):
        settings.setdefault(name, default)
        assert settings[name] in choices

    def get(self, name):
        return settings[name]


def leave(text):
    assert isinstance(text, str)
    raise Exit(text)


def fresh() -> dict:
    return {
        "__name__": "__main__",
        "spark": Spark(),
        "dbutils": SimpleNamespace(
            widgets=Widgets(),
            notebook=SimpleNamespace(exit=leave),
            library=SimpleNamespace(restartPython=lambda: None),
        ),
    }


def cells(name: str) -> list[str]:
    text = (BOOKS / f"{name}.py").read_text()
    first = "# Databricks notebook source\n"
    assert text.startswith(first), "Databricks wouldn't see a notebook"
    return [c.strip() for c in text.removeprefix(first).split("# COMMAND ----------")]


def run(name: str, space: dict) -> None:
    for cell in cells(name):
        magic = [x.removeprefix("# MAGIC ") for x in cell.splitlines() if x.startswith("# MAGIC")]
        if magic:
            assert len(magic) == len(cell.splitlines()), f"a cell mixes magic and code: {cell}"
            if magic[0].startswith("%run "):
                run(magic[0].split()[1].removeprefix("./"), space)
            continue
        exec(compile(cell, name, "exec"), space)
        if "restartPython" in cell:
            space.clear()
            space.update(fresh())


if __name__ == "__main__":
    os.chdir(BOOKS)
    try:
        run(sys.argv[1], fresh())
    except Exit as e:
        print("\nEXIT", e)
    else:
        sys.exit("the notebook gave nothing back")
