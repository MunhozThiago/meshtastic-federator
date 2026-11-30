import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HTML = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>Meshtastic Federation Lab</title>
<style>body{font:14px system-ui;margin:0;background:#10151c;color:#e8eef5}header{padding:18px 24px;background:#182332}h1{margin:0;font-size:22px}.grid{display:grid;grid-template-columns:1fr 1.5fr;gap:16px;padding:16px}.card{background:#182332;border:1px solid #2c3d51;border-radius:10px;padding:14px}.metric{font-size:28px;color:#63e6be}.pill{padding:3px 7px;border-radius:9px;background:#29435c}.accept{color:#63e6be}.drop{color:#ff8787}table{width:100%;border-collapse:collapse;font-size:12px}td,th{text-align:left;padding:6px;border-bottom:1px solid #2c3d51}#map{height:330px;border-radius:8px;background:#25364a;position:relative;overflow:hidden}.node{position:absolute;width:14px;height:14px;border-radius:50%;background:#63e6be;box-shadow:0 0 0 5px #63e6be33}.label{position:absolute;font-size:12px;color:white}.line{position:absolute;height:2px;background:#63e6be99;transform-origin:left center}.muted{color:#9fb1c4}</style></head>
<body><header><h1>Meshtastic Federation Lab</h1><div class="muted">Local two-broker simulation · no community traffic</div></header>
<div class="grid"><section class="card"><h2>Live status</h2><div id="stats"></div><h2>Topology</h2><div id="map"><div class="node" style="left:18%;top:55%"></div><div class="label" style="left:12%;top:62%">Galicia broker</div><div class="node" style="left:78%;top:35%;background:#74c0fc"></div><div class="label" style="left:70%;top:42%">Portugal broker</div><div class="line" style="left:20%;top:57%;width:58%;transform:rotate(-10deg)"></div></div></section>
<section class="card"><h2>Packet trace</h2><table><thead><tr><th>Time</th><th>Peer</th><th>Decision</th><th>Reason</th><th>Packet</th><th>Topic</th></tr></thead><tbody id="packets"></tbody></table></section></div>
<script>async function refresh(){let r=await fetch('/api/packets');let d=await r.json();let p=d.packets;document.getElementById('stats').innerHTML='<span class="metric">'+p.length+'</span> recent traces &nbsp; <span class="pill">accepted '+p.filter(x=>x.decision==='accept').length+'</span> <span class="pill">duplicates '+p.filter(x=>x.reason==='duplicate').length+'</span>';document.getElementById('packets').innerHTML=p.map(x=>'<tr><td>'+new Date(x.seen_at*1000).toLocaleTimeString()+'</td><td>'+x.peer+'</td><td class="'+x.decision+'">'+x.decision+'</td><td>'+x.reason+'</td><td>'+(x.packet_id??'-')+'</td><td>'+x.topic+'</td></tr>').join('')}</script><script>refresh();setInterval(refresh,1500)</script></body></html>'''


def serve(store, gateway, host: str, port: int):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body = HTML.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
            if self.path.startswith("/api/packets"):
                body = json.dumps({"packets": store.recent()}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body); return
            self.send_response(404); self.end_headers()
        def log_message(self, *_): pass
    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
