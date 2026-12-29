#!/usr/bin/env python3
"""Anteprima in locale: serve la cartella site/ e aggiorna le notizie ogni 10 minuti."""
import functools
import http.server
import threading
import time
from pathlib import Path

import build
import strategia

PORT = 8765
SITE = Path(__file__).parent / "site"


def refresh():
    while True:
        try:
            build.build()
            strategia.update()
        except BaseException as exc:  # anche SystemExit: si riprova al giro dopo
            print("Aggiornamento fallito:", exc)
        time.sleep(600)


if __name__ == "__main__":
    threading.Thread(target=refresh, daemon=True).start()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    print(f"Apri http://localhost:{PORT}")
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler).serve_forever()
