"""
Exécute UNE méthode sur UNE instance et écrit ses événements (tracer.py) sur la
sortie standard, un objet JSON par ligne. Lancé par server.py (un processus par
méthode, pour pouvoir l'arrêter à tout moment).

    python live_worker.py --name Petit_N60_S2_0.15_Ete --method final --time-limit 60 --threads 2
"""
import argparse
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))           # racine du dépôt (paquet nep/)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--method', required=True)
    ap.add_argument('--time-limit', type=float, default=60)
    ap.add_argument('--threads', type=int, default=2)
    a = ap.parse_args()
    out = sys.stdout
    sys.stdout = sys.stderr          # les print des bibliothèques ne doivent pas se mêler aux événements

    def emit(ev):
        out.write(json.dumps(ev, ensure_ascii=False, separators=(',', ':')) + '\n')
        out.flush()
    t0 = time.perf_counter()
    try:
        import tracer as T
        from nep.common import load
        emit({'k': 'loading', 'm': a.method, 't': 0})
        inst = load(a.name)
        tr = T.Tracer(inst, emit)
        emit({'k': 'loaded', 'm': a.method, 't': round(time.perf_counter() - t0, 3)})
        T.run_method(tr, a.method, time_limit=a.time_limit, threads=a.threads)
    except Exception as e:
        emit({'k': 'error', 'm': a.method, 't': round(time.perf_counter() - t0, 3), 'msg': repr(e),
              'trace': traceback.format_exc()[-1500:]})
        sys.exit(1)


if __name__ == '__main__':
    main()
