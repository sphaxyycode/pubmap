"""Preview: small local HTTP server (127.0.0.1 only), for the duration of the QGIS session.

The final site does not need it: it is hosted as plain files. The server is only there
to open the preview, because ES modules (MapLibre 6) do not load from file://.
"""
import functools
import http.server
import threading


class _Quiet(http.server.SimpleHTTPRequestHandler):
    # Types set here: on Windows the registry may declare .js as text/plain and block ES modules
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
                      ".geojson": "application/geo+json", ".woff2": "font/woff2", ".png": "image/png",
                      ".svg": "image/svg+xml", ".css": "text/css", ".html": "text/html; charset=utf-8"}

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class PreviewServer:
    def __init__(self):
        self.httpd = None
        self.thread = None
        self.directory = None

    def serve(self, directory):
        """Serves `directory`; returns the URL. Restarts if the folder changes."""
        if self.httpd and self.directory == directory:
            return self.url
        self.stop()
        handler = functools.partial(_Quiet, directory=directory)
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.directory = directory
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self.url

    @property
    def url(self):
        return "http://127.0.0.1:%d/" % self.httpd.server_address[1] if self.httpd else None

    def stop(self):
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None
            self.directory = None
