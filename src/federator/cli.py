import argparse
import http.server
import logging
import os
import signal
import threading
import time

import yaml

from .gateway import Gateway
from .store import Store
from .dashboard import serve
from .config import validate


def _metrics_server(gateway, host, port):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/healthz":
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok\n"); return
            if self.path == "/readyz":
                ready = bool(gateway.clients) and all(gateway.peer_connected.get(name, False) for name in gateway.peers)
                self.send_response(200 if ready else 503); self.end_headers(); self.wfile.write(("ready\n" if ready else "not ready\n").encode()); return
            if self.path != "/metrics":
                self.send_response(404); self.end_headers(); return
            lines = [f'federator_info{{gateway="{gateway.gateway_id}",mode="{gateway.mode}"}} 1']
            lines.extend(f'federator_peer_connected{{peer="{name}"}} {int(connected)}'
                         for name, connected in gateway.peer_connected.items())
            for key, value in gateway.stats.items():
                lines.append(f'federator_{key} {value}')
            body = ("\n".join(lines) + "\n").encode()
            self.send_response(200); self.send_header("Content-Type", "text/plain; version=0.0.4"); self.end_headers(); self.wfile.write(body)
        def log_message(self, *_): pass
    server = http.server.ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="Meshtastic MQTT federation gateway")
    parser.add_argument("--config", required=True)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)
    logging.basicConfig(level=getattr(logging, args.log_level.upper()), format="%(asctime)s %(levelname)s %(name)s %(message)s")
    with open(args.config, encoding="utf-8") as fh:
        config = yaml.safe_load(os.path.expandvars(fh.read()))
    validate(config)
    store = Store(config.get("database", "./federator.db"))
    gateway = Gateway(config, store)
    metrics = config.get("metrics", {})
    server = _metrics_server(gateway, metrics.get("host", "127.0.0.1"), int(metrics.get("port", 9108)))
    dashboard_config = config.get("dashboard", {})
    dashboard = serve(store, gateway, dashboard_config.get("host", "127.0.0.1"), int(dashboard_config.get("port", 8088)))
    gateway.start()
    stop = threading.Event()
    # The service normally runs in the main thread, but keeping this guard
    # makes the runtime usable from integration tests and embedding hosts.
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, lambda *_: stop.set())
        signal.signal(signal.SIGTERM, lambda *_: stop.set())
    try:
        while not stop.wait(1):
            pass
    finally:
        gateway.stop(); server.shutdown(); dashboard.shutdown(); store.close()


if __name__ == "__main__":
    main()
