"""
Serveur local du tableau de bord : fichiers statiques + API de calcul en direct.

    python dashboard/server.py --open     # depuis la racine du dépôt ; ouvre http://127.0.0.1:8050/
    python dashboard/server.py --port 8060
Si le port est pris par un autre programme, le serveur prend le suivant libre ; si le
tableau de bord tourne déjà, --open ouvre seulement le navigateur.

API (JSON, 127.0.0.1 seulement) :
  GET  /api/ping                     état du serveur (coeurs, version de Gurobi)
  GET  /api/instances                les 216 instances (classe, densité, saison, tailles)
  GET  /api/geo?name=...             géométrie d'une instance (positions, arêtes, demandes)
  POST /api/run                      {name, methods: [...], time_limit, threads, parallel} -> {id}
  GET  /api/stream?id=...&from=k     événements du calcul (Server-Sent Events)
  POST /api/stop?id=...              arrête le calcul (tous ses processus)
  GET  /paper/<fichier>.pdf          l'article compilé (même lien relatif qu'en ouverture directe du fichier)
Chaque méthode tourne dans son propre processus (live_worker.py) ; un nouveau
calcul arrête le précédent. Rien n'est écrit dans experiments/results/.
"""
import argparse
import itertools
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                                # racine du dépôt (paquet nep/)
PAPER = ROOT / 'paper'
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))

import tracer as T  # noqa: E402
from nep.common import load  # noqa: E402

METHODS = list(T.HEURISTICS) + list(T.MILPS)
CORES = os.cpu_count() or 4
_ids = itertools.count(1)
RUNS = {}
LOCK = threading.Lock()
CACHE_LOCK = threading.Lock()
GEO = {}


def instance_index():
    with open(ROOT / 'cache' / 'index.json', encoding='utf-8') as f:
        rows = json.load(f)
    out = []
    for r in rows:
        out.append({'name': r['name'], 'cls': r['cls'], 'season': r['season'], 'density': r['name'].split('_')[3],
                    'n_loads': r['n_loads'], 'n_sources': r['n_sources'], 'n_nodes': r['n_nodes'],
                    'n_edges': r['n_edges'], 'infeasible_folder': r['infeasible_folder']})
    order = {'Petit': 0, 'Moyen': 1, 'Grand': 2, 'TrèsGrand': 3}
    out.sort(key=lambda r: (order.get(r['cls'], 9), r['n_loads'], r['name']))
    return out


INDEX = instance_index()
NAMES = {r['name'] for r in INDEX}


class Run:
    def __init__(self, name, methods, time_limit, threads, parallel):
        self.id = next(_ids)
        self.name, self.methods = name, methods
        self.time_limit, self.threads, self.parallel = time_limit, threads, parallel
        self.events = []
        self.cond = threading.Condition()
        self.procs = {}
        self.done = False
        self.stopped = False
        self.t0 = time.time()

    def push(self, ev):
        with self.cond:
            self.events.append(ev)
            self.cond.notify_all()

    def _worker(self, m):
        if self.stopped:
            return
        cmd = [sys.executable, '-u', str(HERE / 'live_worker.py'), '--name', self.name, '--method', m,
               '--time-limit', str(self.time_limit), '--threads', str(self.threads)]
        env = dict(os.environ, PYTHONUTF8='1')
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(ROOT),
                             creationflags=flags, text=True, encoding='utf-8', errors='replace', bufsize=1)
        self.procs[m] = p
        self.push({'k': 'spawn', 'm': m, 't': 0, 'wall': round(time.time() - self.t0, 2)})
        err = []
        th = threading.Thread(target=lambda: err.extend(p.stderr.readlines()), daemon=True)
        th.start()
        ended = False
        for line in p.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(ev, dict):                # sortie parasite d'une bibliothèque
                continue
            ev['m'] = m
            ev['wall'] = round(time.time() - self.t0, 2)
            ended = ended or ev.get('k') in ('end', 'error')
            self.push(ev)
        p.wait()
        th.join(timeout=2)
        if not ended:
            msg = 'arrêté' if self.stopped else (''.join(err[-8:]).strip() or f'code de sortie {p.returncode}')
            self.push({'k': 'stopped' if self.stopped else 'error', 'm': m, 't': None, 'msg': msg[-1500:],
                       'wall': round(time.time() - self.t0, 2)})

    def start(self):
        def go():
            try:                                     # cache de l'instance rempli une seule fois, avant les processus
                with CACHE_LOCK:                     # (sinon ils réécrivent ensemble cache/normalized/<instance>.json)
                    load(self.name)
            except Exception as e:
                self.push({'k': 'error', 'm': None, 't': None, 'msg': repr(e)})
            if self.parallel:
                ths = [threading.Thread(target=self._worker, args=(m,), daemon=True) for m in self.methods]
                for t in ths:
                    t.start()
                for t in ths:
                    t.join()
            else:
                for m in self.methods:
                    self._worker(m)
            self.done = True
            self.push({'k': 'eof', 'm': None, 't': None, 'wall': round(time.time() - self.t0, 2)})
        threading.Thread(target=go, daemon=True).start()

    def stop(self):
        self.stopped = True
        for p in list(self.procs.values()):
            if p.poll() is None:
                try:
                    p.kill()
                except Exception:
                    pass


def stop_all():
    with LOCK:
        for r in RUNS.values():
            if not r.done:
                r.stop()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(HERE), **k)

    def log_message(self, fmt, *args):
        # args[0] est la ligne de requête (log_request) ou un code HTTP (log_error) : texte dans les deux cas
        a0 = str(args[0]) if args else ''
        if '/api/' in a0 and '/api/stream' not in a0:
            sys.stderr.write('%s %s\n' % (time.strftime('%H:%M:%S'), fmt % args))

    def end_headers(self):
        if not self.path.startswith('/api/'):
            self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/api/ping':
            try:
                import gurobipy
                grb = '.'.join(map(str, gurobipy.gurobi.version()))
            except Exception:
                grb = None
            return self._json({'ok': True, 'cores': CORES, 'gurobi': grb, 'methods': METHODS})
        if u.path == '/api/instances':
            return self._json(INDEX)
        if u.path == '/api/geo':
            name = q.get('name')
            if name not in NAMES:
                return self._json({'error': 'instance inconnue'}, 404)
            if name not in GEO:
                GEO[name] = T.geometry(load(name))[0]
            return self._json(GEO[name])
        if u.path == '/api/stream':
            return self._stream(q)
        if u.path.startswith('/paper/') and u.path.endswith('.pdf'):
            return self._pdf(Path(u.path).name)
        if u.path == '/':
            self.path = '/index.html'
        return super().do_GET()

    def do_HEAD(self):
        u = urlparse(self.path)
        if u.path.startswith('/paper/') and u.path.endswith('.pdf'):
            return self._pdf(Path(u.path).name, head=True)
        if u.path == '/':
            self.path = '/index.html'
        return super().do_HEAD()

    def _pdf(self, name, head=False):
        # nom de fichier seul (pas de chemin), uniquement des .pdf du dossier paper/
        f = PAPER / name
        if f.suffix != '.pdf' or f.parent != PAPER or not f.is_file():
            if head:
                self.send_response(404)
                self.end_headers()
                return
            return self._json({'error': 'rapport introuvable'}, 404)
        body = f.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'application/pdf')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def do_POST(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == '/api/run':
            n = int(self.headers.get('Content-Length') or 0)
            try:
                body = json.loads(self.rfile.read(n) or b'{}')
            except json.JSONDecodeError:
                return self._json({'error': 'JSON invalide'}, 400)
            name = body.get('name')
            methods = [m for m in body.get('methods', []) if m in METHODS]
            if name not in NAMES or not methods:
                return self._json({'error': 'instance ou méthodes invalides'}, 400)
            tl = min(1800.0, max(5.0, float(body.get('time_limit', 60))))
            th = min(CORES, max(1, int(body.get('threads', 2))))
            stop_all()
            r = Run(name, methods, tl, th, bool(body.get('parallel', True)))
            with LOCK:
                RUNS[r.id] = r
            r.start()
            return self._json({'id': r.id, 'time_limit': tl, 'threads': th})
        if u.path == '/api/stop':
            r = RUNS.get(int(q.get('id', 0) or 0))
            if r:
                r.stop()
            return self._json({'ok': bool(r)})
        return self._json({'error': 'inconnu'}, 404)

    def _stream(self, q):
        r = RUNS.get(int(q.get('id', 0) or 0))
        if r is None:
            return self._json({'error': 'calcul inconnu'}, 404)
        i = int(q.get('from', 0) or 0)
        try:                                        # reconnexion automatique du navigateur : on reprend où il en était
            i = max(i, int(self.headers.get('Last-Event-ID') or 0))
        except ValueError:
            pass
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()
        try:
            while True:
                with r.cond:
                    if i >= len(r.events):
                        r.cond.wait(timeout=10)
                    new = r.events[i:]
                if new:
                    payload = ''.join(f'id: {i + k + 1}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n'
                                      for k, ev in enumerate(new))
                    i += len(new)
                    self.wfile.write(payload.encode('utf-8'))
                    self.wfile.flush()
                    if new[-1].get('k') == 'eof':
                        return
                else:
                    self.wfile.write(b': ping\n\n')
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'         # sous Windows, SO_REUSEADDR laisserait deux serveurs partager un port


def dashboard_at(port):
    """Vrai si le tableau de bord répond déjà sur ce port."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/ping', timeout=2) as r:
            return bool(json.loads(r.read()).get('ok'))
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description='Tableau de bord : pages + calcul en direct (127.0.0.1 seulement).')
    ap.add_argument('--port', type=int, default=8050, help='premier port essayé ; s\'il est pris, les 20 suivants')
    ap.add_argument('--open', action='store_true', help='ouvre le navigateur sur la page')
    a = ap.parse_args()
    srv = None
    for port in range(a.port, a.port + 21):
        if dashboard_at(port):
            url = f'http://127.0.0.1:{port}/'
            print(f'Le tableau de bord tourne déjà : {url}', flush=True)
            if a.open:
                webbrowser.open(url)
            return
        try:
            srv = Server(('127.0.0.1', port), Handler)
            break
        except OSError:
            continue
    if srv is None:
        sys.exit(f'Aucun port libre entre {a.port} et {a.port + 20} : relancer avec --port <autre port>.')
    url = f'http://127.0.0.1:{port}/'
    if port != a.port:
        print(f'Port {a.port} occupé par un autre programme : port {port}.', flush=True)
    print(f'Tableau de bord sur {url}   (Ctrl+C pour arrêter)', flush=True)
    if a.open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_all()
        srv.server_close()


if __name__ == '__main__':
    main()
