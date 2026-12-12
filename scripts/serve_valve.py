#!/usr/bin/env python3
"""Serve the valvesoftware.com replica locally on port 8000."""
import http.server
import socketserver
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 8000

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving Valve replica at http://localhost:{PORT}/")
    print(f"Root: {ROOT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
