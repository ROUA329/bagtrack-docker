

import queue
import threading
import time
import random

print("=== TEST DU TAPIS TAMPON ===\n")


BUFFER_SIZE = 10
frame_buffer = queue.Queue(maxsize=BUFFER_SIZE)

frames_produites = 0
frames_perdues = 0
frames_consommees = 0


def producteur():
    global frames_produites, frames_perdues
    for i in range(60):  
        frame = f"FRAME-{i:03d}"
        try:
            frame_buffer.put_nowait(frame)
            frames_produites += 1
            print(f"  [PROD] {frame} ajoutée  | tampon: {frame_buffer.qsize()}/{BUFFER_SIZE}")
        except queue.Full:
            frames_perdues += 1
            print(f"  [PROD] FRAME-{i:03d} PERDUE  | tampon PLEIN ({BUFFER_SIZE}/{BUFFER_SIZE})")
        time.sleep(1/30)  


def consommateur():
    global frames_consommees
    while True:
        try:
            frame = frame_buffer.get(timeout=2)
            frames_consommees += 1
            
            duree = random.uniform(0.05, 0.15)
            time.sleep(duree)
            print(f"  [CONS] {frame} traitée en {duree*1000:.0f}ms | tampon: {frame_buffer.qsize()}/{BUFFER_SIZE}")
        except queue.Empty:
            break  


print("Lancement producteur (30fps) + consommateur (lent)...\n")
t_prod = threading.Thread(target=producteur)
t_cons = threading.Thread(target=consommateur, daemon=True)

t_cons.start()
t_prod.start()
t_prod.join()
time.sleep(3)  


print("\n=== RÉSULTATS ===")
print(f"Frames produites  : {frames_produites}")
print(f"Frames perdues    : {frames_perdues}")
print(f"Frames traitées   : {frames_consommees}")
print(f"Tampon final      : {frame_buffer.qsize()} restantes")
print(f"Taux de perte     : {frames_perdues/frames_produites*100:.1f}%")

if frames_perdues == 0:
    print("\n[OK] Tampon fonctionne parfaitement — aucune frame perdue")
elif frames_perdues < frames_produites * 0.1:
    print("\n[OK] Tampon fonctionne — perte < 10% (acceptable)")
else:
    print("\n[!!] Trop de frames perdues — augmenter BUFFER_SIZE")