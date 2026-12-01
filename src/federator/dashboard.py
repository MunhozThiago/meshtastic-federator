import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HTML = r'''<!doctype html>
<html><head><meta charset="utf-8"><title>Meshtastic Federation</title>
<style>
body{font:14px system-ui;margin:0;background:#10151c;color:#e8eef5}header{padding:18px 24px;background:#182332}
h1{margin:0;font-size:22px}.grid{display:grid;grid-template-columns:1fr 1.5fr;gap:16px;padding:16px}
.card{background:#182332;border:1px solid #2c3d51;border-radius:10px;padding:14px}.metric{font-size:28px;color:#63e6be}
.pill{padding:3px 7px;border-radius:9px;background:#29435c}.accept{color:#63e6be}.drop{color:#ff8787}
table{width:100%;border-collapse:collapse;font-size:12px}td,th{text-align:left;padding:6px;border-bottom:1px solid #2c3d51}
#map{height:330px;border-radius:8px;background:#25364a;position:relative;overflow:hidden}.node{position:absolute;width:14px;height:14px;border-radius:50%;background:#63e6be;box-shadow:0 0 0 5px #63e6be33}
.label{position:absolute;font-size:12px;color:white}.muted{color:#9fb1c4}.wide{grid-column:1/-1}
</style></head>
<body><header><h1>Meshtastic Federation</h1><div class="muted">Live MQTT observation · RF status is shown separately when available</div></header>
<div class="grid">
<section class="card"><h2>Live status</h2><div id="stats"></div><h2>Node graph</h2><div id="map" aria-label="Node and broker graph"></div></section>
<section class="card"><h2>Topics being heard</h2><table><thead><tr><th>Topic</th><th>Packets</th><th>Accepted</th><th>Dropped</th><th>Last seen</th></tr></thead><tbody id="topics"></tbody></table></section>
<section class="card wide"><h2>Observed nodes</h2><table><thead><tr><th>Node</th><th>Peer</th><th>Transport</th><th>Last seen</th><th>Packet</th><th>Port</th><th>RSSI</th><th>SNR</th><th>Position</th></tr></thead><tbody id="nodes"></tbody></table></section>
<section class="card wide"><h2>Packet trace</h2><table><thead><tr><th>Time</th><th>Peer</th><th>Decision</th><th>Reason</th><th>Packet</th><th>Topic</th></tr></thead><tbody id="packets"></tbody></table></section></div>
<script>
function esc(s){return String(s??'').replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[c]))}
async function refresh(){
  const d=await (await fetch('/api/summary')).json(), p=d.packets, n=d.nodes, t=d.topics;
  document.getElementById('stats').innerHTML='<span class="metric">'+p.length+'</span> recent traces &nbsp; <span class="pill">accepted '+p.filter(x=>x.decision==='accept').length+'</span> <span class="pill">duplicates '+p.filter(x=>x.reason==='duplicate').length+'</span> <span class="pill">nodes '+n.length+'</span>';
  document.getElementById('topics').innerHTML=t.map(x=>'<tr><td>'+esc(x.topic)+'</td><td>'+x.packets+'</td><td>'+x.accepted+'</td><td>'+x.dropped+'</td><td>'+new Date(x.last_seen*1000).toLocaleTimeString()+'</td></tr>').join('');
  document.getElementById('nodes').innerHTML=n.map(x=>'<tr><td>'+esc(x.node_id)+'</td><td>'+esc(x.peer)+'</td><td>MQTT peer'+(x.via_mqtt?' · via_mqtt flag':'')+'</td><td>'+new Date(x.last_seen*1000).toLocaleTimeString()+'</td><td>'+esc(x.packet_id)+'</td><td>'+esc(x.portnum)+'</td><td>'+esc(x.rx_rssi)+'</td><td>'+esc(x.rx_snr)+'</td><td>'+(x.latitude?x.latitude.toFixed(5)+', '+x.longitude.toFixed(5):'-')+'</td></tr>').join('');
  document.getElementById('packets').innerHTML=p.map(x=>'<tr><td>'+new Date(x.seen_at*1000).toLocaleTimeString()+'</td><td>'+esc(x.peer)+'</td><td class="'+x.decision+'">'+x.decision+'</td><td>'+esc(x.reason)+'</td><td>'+esc(x.packet_id)+'</td><td>'+esc(x.topic)+'</td></tr>').join('');
  const m=document.getElementById('map'); m.innerHTML=''; const peers=[...new Set(n.map(x=>x.peer))];
  peers.forEach((peer,i)=>{const left=20+i*60; m.innerHTML+='<div class="node" style="left:'+left+'%;top:50%"></div><div class="label" style="left:'+(left-8)+'%;top:58%">'+esc(peer)+'</div>'});
  n.slice(0,20).forEach((x,i)=>{const left=10+(i%10)*8, top=10+Math.floor(i/10)*28; m.innerHTML+='<div class="node" style="left:'+left+'%;top:'+top+'%;background:#74c0fc"></div><div class="label" style="left:'+(left-2)+'%;top:'+(top+5)+'%">'+esc(x.node_id)+'</div>'});
}
refresh(); setInterval(refresh,1500);
</script></body></html>'''


def serve(store, gateway, host: str, port: int):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/":
                body = HTML.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(body); return
            if self.path.startswith("/api/summary"):
                body = json.dumps({"packets": store.recent(), "nodes": store.nodes(), "topics": store.topics()}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body); return
            if self.path.startswith("/api/packets"):
                body = json.dumps({"packets": store.recent()}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body); return
            self.send_response(404); self.end_headers()

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer((host, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
