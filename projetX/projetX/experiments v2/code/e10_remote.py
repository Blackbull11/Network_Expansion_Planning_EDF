"""
Expérience 10, fin sur les machines de l'École (saumon, truite, raie) : même appel que e10_run.py
(attack, 30 min, 4 threads par instance), mais sur une liste d'instances fixée, avec le nom de la
machine dans le journal. Chaque machine a sa propre copie de `experiments v2/` : ses résultats
(results/E10/attack.jsonl, attack.log, results/solutions/attack/) sont ensuite ajoutés à ceux du
portable. Reprise : relancer la même commande saute les instances déjà présentes dans le JSONL.

Usage : python e10_remote.py <fichier de noms> <workers>
"""
import platform
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS
import campaign


if __name__ == '__main__':
    names = [l.strip() for l in open(sys.argv[1], encoding='utf-8') if l.strip()]
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    out = RESULTS / 'E10' / 'attack.jsonl'
    logf = RESULTS / 'E10' / 'attack.log'
    logf.parent.mkdir(parents=True, exist_ok=True)
    host = socket.gethostname().split('.')[0]

    def log(msg):
        print(msg, flush=True)
        with open(logf, 'a', encoding='utf-8') as f:
            f.write(msg + "\n")
    log(f"=== E10 [{host}] : {len(names)} instances non résolues")
    log(f"workers = {workers} ({host}, {platform.processor() or platform.machine()}, Python {platform.python_version()})")
    campaign.run('attack', names, out, {'time_limit': 1800, 'threads': 4}, workers=workers, stop_after=None, log=log)
    log("=== fin")
