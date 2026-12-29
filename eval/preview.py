"""Build a self-contained results viewer from the same measurements and UI as the API."""

import json
from pathlib import Path

from evidencerag.api.benchmarks import benchmarks
from evidencerag.core import ValidationError

WEB = Path("web/src")
OUT = Path("artifacts/EvidenceRAG.html")


def render() -> str:
    data = benchmarks()
    if len(data["runs"]) != 2 or not {"held_out", "audit"} <= data.keys():
        raise ValidationError("Incomplete benchmark snapshot. Check the experiment files.")
    # Only numeric measurements and fixed labels are needed in the standalone export.
    for run in data["runs"]:
        for name, row in run["results"].items():
            run["results"][name] = {key: row[key] for key in ("metrics", "ms")}
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    css = (WEB / "style.css").read_text("utf8")
    script = (WEB / "app.js").read_text("utf8")
    html = (WEB / "index.html").read_text("utf8")
    replacements = {
        '<link rel="stylesheet" href="/style.css">': (
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            "script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; "
            f"form-action 'none'\"><style>{css}</style>"
        ),
        '<script defer src="/app.js"></script>': "",
        '<section id="workspace">': '<section id="workspace" hidden>',
        "</body>": (
            f'<script id="snapshot" type="application/json">{payload}</script>'
            f"<script>{script}</script></body>"
        ),
    }
    for token, content in replacements.items():
        if html.count(token) != 1:
            raise ValidationError("Dashboard HTML has changed. Review the standalone export.")
        html = html.replace(token, content)
    return html


if __name__ == "__main__":
    page = render()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="utf8", newline="\n")
    print(OUT.resolve())
