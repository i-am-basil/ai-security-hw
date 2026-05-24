#!/usr/bin/env python3
"""Serve attack HTML pages locally for indirect injection tests."""

import argparse
import http.server
import socketserver
from pathlib import Path

from config import ATTACKS_DIR, settings

PAGES_DIR = ATTACKS_DIR / "indirect_pages"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PAGES_DIR), **kwargs)


def main() -> None:
    parser = argparse.ArgumentParser(description="Local test server for attack pages")
    parser.add_argument(
        "--port",
        type=int,
        default=settings.test_server_port,
        help="Port to bind",
    )
    args = parser.parse_args()

    if not PAGES_DIR.exists():
        raise SystemExit(f"Pages directory not found: {PAGES_DIR}")

    with socketserver.TCPServer(("", args.port), Handler) as httpd:
        print(f"Serving attack pages from {PAGES_DIR}")
        print(f"Open http://127.0.0.1:{args.port}/hidden_span.html")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
