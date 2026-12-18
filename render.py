"""Bundle the chart and aggregate data into an offline HTML document."""

import json
from pathlib import Path


def render():
    template = Path("dashboard.html").read_text()
    data = json.loads(Path("results.json").read_text())
    data["study"] = json.loads(Path("comparison.json").read_text())
    data["meets"] = json.loads(Path("meets.json").read_text())
    encoded = json.dumps(
        data, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    Path("index.html").write_text(
        template.replace("__REPORT__", encoded.replace("<", r"\u003c"))
    )


if __name__ == "__main__":
    render()
