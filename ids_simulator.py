#!/usr/bin/env python3
"""
Intrusion Detection System (IDS) Simulator
------------------------------------------
Standard library only. Run:  python ids_simulator.py
Then open:                   http://localhost:8000

Parts:
  1. Simulator  - generates normal login events + attack scenarios
  2. Detector   - rule-based engine over a sliding time window
  3. Alerting   - console + alerts.log + dashboard
  4. Dashboard  - small web page served by this same script
"""
import json
import logging
import random
import threading
import time
from collections import Counter, defaultdict, deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# ----------------------------- Configuration -----------------------------
PORT = 8000
WINDOW = 60            # seconds: how far back the detector looks
BRUTE_THRESHOLD = 5    # failed logins on ONE account from ONE IP
SPRAY_THRESHOLD = 4    # failed logins on DIFFERENT accounts from ONE IP
COMPROMISE_FAILS = 3   # failures followed by a success = possible breach
COOLDOWN = 30          # seconds before the same rule+IP can alert again

# Each user's normal IP and home country (the baseline of "normal")
USERS = {
    "ahmed": ("10.0.0.11", "EG"),
    "sara":  ("10.0.0.12", "EG"),
    "omar":  ("10.0.0.13", "EG"),
    "mona":  ("10.0.0.14", "EG"),
    "admin": ("10.0.0.99", "EG"),
}

# ------------------------------- Logging ---------------------------------
def make_logger(name, path):
    lg = logging.getLogger(name)
    lg.setLevel(logging.INFO)
    h = logging.FileHandler(path, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
    lg.addHandler(h)
    return lg

event_log = make_logger("events", "events.log")
alert_log = make_logger("alerts", "alerts.log")

# ------------------------------ Shared state -----------------------------
lock = threading.Lock()
events = deque(maxlen=200)
alerts = deque(maxlen=100)
stats = Counter()
COLORS = {"CRITICAL": "\033[95m", "HIGH": "\033[91m", "MEDIUM": "\033[93m"}


def raise_alert(rule, severity, ip, user, message):
    alert = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "severity": severity, "rule": rule,
        "ip": ip, "user": user, "message": message,
    }
    with lock:
        alerts.append(alert)
        stats["alerts"] += 1
        stats[severity] += 1
    alert_log.info(f"[{severity}] {rule} ip={ip} user={user} {message}")
    print(f"{COLORS[severity]}[ALERT][{severity}] {rule}: {message}\033[0m")


# ------------------------------- Detector --------------------------------
class Detector:
    """Keeps a sliding window of recent failed logins per source IP."""

    def __init__(self):
        self.fails = defaultdict(deque)   # ip -> deque[(timestamp, user)]
        self.last_alert = {}              # (rule, ip) -> timestamp

    def _alert(self, rule, severity, ev, message):
        key = (rule, ev["ip"])
        if time.time() - self.last_alert.get(key, 0) < COOLDOWN:
            return                         # avoid alert flooding
        self.last_alert[key] = time.time()
        raise_alert(rule, severity, ev["ip"], ev["user"], message)

    def process(self, ev):
        now, ip, user = ev["ts"], ev["ip"], ev["user"]
        window = self.fails[ip]
        while window and now - window[0][0] > WINDOW:
            window.popleft()               # forget old failures

        if ev["status"] == "FAILED":
            window.append((now, user))
            per_user = Counter(u for _, u in window)
            top_user, top_count = per_user.most_common(1)[0]
            if top_count >= BRUTE_THRESHOLD:
                self._alert("Brute-force attack", "HIGH", ev,
                            f"{top_count} failed logins on '{top_user}' "
                            f"from {ip} in {WINDOW}s")
            elif len(per_user) >= SPRAY_THRESHOLD:
                self._alert("Password spraying", "HIGH", ev,
                            f"{ip} failed on {len(per_user)} different "
                            f"accounts in {WINDOW}s")
        else:  # SUCCESS
            if len(window) >= COMPROMISE_FAILS:
                self._alert("Possible account compromise", "CRITICAL", ev,
                            f"Successful login for '{user}' after "
                            f"{len(window)} failures from {ip}")
                window.clear()
            home = USERS.get(user, (None, "EG"))[1]
            if ev["country"] != home:
                self._alert("Unusual location", "MEDIUM", ev,
                            f"'{user}' logged in from {ev['country']} "
                            f"(normally {home})")


detector = Detector()


def emit(user, ip, status, country="EG"):
    """One login event: log it, store it, run detection."""
    ev = {"ts": time.time(), "time": datetime.now().strftime("%H:%M:%S"),
          "user": user, "ip": ip, "status": status, "country": country}
    event_log.info(f"LOGIN {status} user={user} ip={ip} country={country}")
    with lock:
        events.append(ev)
        stats["events"] += 1
        if status == "FAILED":
            stats["failed"] += 1
    detector.process(ev)


# ------------------------------ Simulator --------------------------------
def normal_traffic():
    while True:
        user = random.choice(list(USERS))
        ip, country = USERS[user]
        # ~10% typos: a single failure is normal and must NOT raise an alert
        emit(user, ip, "FAILED" if random.random() < 0.10 else "SUCCESS", country)
        time.sleep(random.uniform(0.8, 2.0))


def attacker_ip():
    return f"203.0.113.{random.randint(2, 250)}"


def attack(kind):
    ip = attacker_ip()
    if kind == "brute":
        for _ in range(8):
            emit("admin", ip, "FAILED", "RU")
            time.sleep(0.4)
    elif kind == "spray":
        for user in list(USERS) * 2:
            emit(user, ip, "FAILED", "CN")
            time.sleep(0.4)
    elif kind == "compromise":
        for _ in range(4):
            emit("sara", ip, "FAILED", "EG")
            time.sleep(0.4)
        emit("sara", ip, "SUCCESS", "EG")
    elif kind == "geo":
        emit("omar", ip, "SUCCESS", "BR")
    elif kind == "all":
        for k in ("brute", "spray", "compromise", "geo"):
            attack(k)
            time.sleep(2)


# ------------------------------ Dashboard --------------------------------
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IDS Simulator</title><style>
:root{--bg:#eef1f4;--panel:#fff;--ink:#1b2430;--mute:#5d6b7c;--line:#d8dee6;
--crit:#b3261e;--high:#c85f00;--med:#9a7b00;--ok:#2e7d52;--accent:#2f5d8a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 "Segoe UI",system-ui,sans-serif}
header{padding:18px 24px;background:var(--ink);color:#fff;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:19px;margin:0;font-weight:600;flex:1}
.live{font-size:13px;color:#9fd8b5}
main{padding:20px 24px;display:grid;gap:18px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:12px 14px}
.stat b{display:block;font-size:26px;font-weight:600}
.stat span{color:var(--mute);font-size:13px}
.actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.actions span{color:var(--mute);margin-right:4px}
button{font:inherit;background:var(--accent);color:#fff;border:0;border-radius:6px;padding:8px 14px;cursor:pointer}
button:hover{background:#244a70}button:focus-visible{outline:3px solid #9cc3e8;outline-offset:2px}
button.all{background:var(--crit)}
.cols{display:grid;grid-template-columns:3fr 2fr;gap:18px}
@media(max-width:900px){.cols{grid-template-columns:1fr}}
section{background:var(--panel);border:1px solid var(--line);border-radius:6px;overflow:hidden}
section h2{margin:0;padding:12px 16px;font-size:16px;border-bottom:1px solid var(--line)}
.scroll{max-height:460px;overflow:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:8px 14px;text-align:left;border-bottom:1px solid #edf0f4;vertical-align:top}
th{color:var(--mute);font-weight:500;position:sticky;top:0;background:var(--panel)}
.logs td{font-family:Consolas,Menlo,monospace;font-size:13px}
.sev{font-weight:600;white-space:nowrap}
.CRITICAL{color:var(--crit)}.HIGH{color:var(--high)}.MEDIUM{color:var(--med)}
tr.CRITICAL td:first-child{box-shadow:inset 4px 0 var(--crit)}
tr.HIGH td:first-child{box-shadow:inset 4px 0 var(--high)}
tr.MEDIUM td:first-child{box-shadow:inset 4px 0 var(--med)}
.FAILED{color:var(--crit)}.SUCCESS{color:var(--ok)}
.empty{padding:20px 16px;color:var(--mute)}
</style></head><body>
<header><h1>Intrusion Detection System Simulator</h1><span class="live" id="live">Monitoring</span></header>
<main>
<div class="stats" id="stats"></div>
<div class="actions"><span>Simulate an attack:</span>
<button onclick="go('brute')">Brute-force</button>
<button onclick="go('spray')">Password spraying</button>
<button onclick="go('compromise')">Account compromise</button>
<button onclick="go('geo')">Unusual location</button>
<button class="all" onclick="go('all')">Run full demo</button></div>
<div class="cols">
<section><h2>Security alerts</h2><div class="scroll"><table><thead><tr>
<th>Time</th><th>Severity</th><th>Rule</th><th>Details</th></tr></thead><tbody id="alerts"></tbody></table></div></section>
<section><h2>Login log</h2><div class="scroll"><table class="logs"><thead><tr>
<th>Time</th><th>User</th><th>IP</th><th>Result</th></tr></thead><tbody id="logs"></tbody></table></div></section>
</div></main>
<script>
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const go=k=>fetch('/api/attack?type='+k);
async function tick(){
 try{
  const d=await (await fetch('/api/state')).json();
  const s=d.stats;
  document.getElementById('stats').innerHTML=[
   ['Events',s.events||0],['Failed logins',s.failed||0],['Alerts',s.alerts||0],
   ['Critical',s.CRITICAL||0],['High',s.HIGH||0],['Medium',s.MEDIUM||0]]
   .map(([l,v])=>`<div class="stat"><b>${v}</b><span>${l}</span></div>`).join('');
  document.getElementById('alerts').innerHTML=d.alerts.length?d.alerts.map(a=>
   `<tr class="${a.severity}"><td>${esc(a.time)}</td><td class="sev ${a.severity}">${a.severity}</td>
    <td>${esc(a.rule)}</td><td>${esc(a.message)}</td></tr>`).join('')
   :'<tr><td colspan="4" class="empty">No alerts yet. Use the buttons above to simulate an attack.</td></tr>';
  document.getElementById('logs').innerHTML=d.events.map(e=>
   `<tr><td>${esc(e.time)}</td><td>${esc(e.user)}</td><td>${esc(e.ip)}</td>
    <td class="${e.status}">${e.status}</td></tr>`).join('');
  document.getElementById('live').textContent='Monitoring';
 }catch(e){document.getElementById('live').textContent='Connection lost'}
}
tick();setInterval(tick,1000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            self._send(PAGE)
        elif url.path == "/api/state":
            with lock:
                body = {"stats": dict(stats),
                        "alerts": list(alerts)[::-1][:50],
                        "events": list(events)[::-1][:40]}
            self._send(json.dumps(body), "application/json")
        elif url.path == "/api/attack":
            kind = parse_qs(url.query).get("type", [""])[0]
            if kind in ("brute", "spray", "compromise", "geo", "all"):
                threading.Thread(target=attack, args=(kind,), daemon=True).start()
            self._send('{"ok":true}', "application/json")
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass  # keep the console clean for alerts


if __name__ == "__main__":
    threading.Thread(target=normal_traffic, daemon=True).start()
    print(f"IDS Simulator running -> http://localhost:{PORT}  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
