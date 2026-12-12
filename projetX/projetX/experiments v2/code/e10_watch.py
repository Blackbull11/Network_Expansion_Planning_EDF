"""
Surveille l'E10 et rend la main sur un événement : FIN, PROGRES (n instances de plus), ARRET (processus
disparu), BLOCAGE (aucune activité depuis longtemps hors pause batterie).
Usage : python e10_watch.py <pas de progrès> <minutes de blocage>
"""
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / 'results' / 'E10' / 'attack.log'
step = int(sys.argv[1]) if len(sys.argv) > 1 else 10
stall_min = float(sys.argv[2]) if len(sys.argv) > 2 else 70


def state():
    txt = LOG.read_text(encoding='utf-8', errors='ignore')
    last_run = txt.rsplit('=== E10', 1)[-1]
    done = txt.count('done  attack')
    finished = '=== fin' in last_run
    stamps = re.findall(r'^\[(\d\d:\d\d:\d\d)\] (start|done)', txt, re.M)
    batt = re.findall(r'^\[(\d\d:\d\d:\d\d)\] batterie', txt, re.M)
    return done, finished, stamps[-1][0] if stamps else None, batt[-1] if batt else None, txt


def alive():
    out = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                          "(Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                          "Where-Object { $_.CommandLine -like '*e10_run*' }).Count"],
                         capture_output=True, text=True).stdout.strip()
    return out not in ('', '0')


def minutes_since(hhmmss):
    if hhmmss is None:
        return 0
    now = datetime.now()
    t = datetime.combine(now.date(), datetime.strptime(hhmmss, '%H:%M:%S').time())
    d = (now - t).total_seconds() / 60
    return d if d >= 0 else d + 1440


done0, *_ = state()
target = done0 + step
while True:
    done, finished, last, batt, txt = state()
    if finished:
        print(f"FIN : {done} instances traitées")
        break
    if done >= target:
        print(f"PROGRES : {done} instances traitées")
        break
    if not alive():
        print(f"ARRET : processus e10_run absent ({done} traitées)")
        break
    if minutes_since(last) > stall_min and minutes_since(batt) > 15:
        print(f"BLOCAGE : aucune activité depuis {minutes_since(last):.0f} min ({done} traitées)")
        break
    time.sleep(120)
print('\n'.join(l for l in txt.splitlines() if 'done  attack' in l)[-1500:])
