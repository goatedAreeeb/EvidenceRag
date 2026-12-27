"""Launch the local application without a public listener."""

import argparse

import uvicorn

from .routes import create_app

parser = argparse.ArgumentParser()
parser.add_argument("--dataset", choices=("fixture", "scifact"), default="scifact")
parser.add_argument("--port", type=int, default=18765)
args = parser.parse_args()
if not 1024 <= args.port <= 65535:
    parser.error("Choose an unprivileged port.")
uvicorn.run(
    create_app(args.dataset),
    host="127.0.0.1",
    port=args.port,
    access_log=False,
    proxy_headers=False,
    timeout_keep_alive=5,
    limit_concurrency=12,
)
