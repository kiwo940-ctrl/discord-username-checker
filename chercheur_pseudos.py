# -*- coding: utf-8 -*-
"""
Chercheur de pseudos Discord  -  v3
===================================
Fichiers (à côté de l'appli) :
  liste.txt       noms à tester, un par ligne (se vide au fur et à mesure)
  libre.txt       noms libres trouvés (aussi envoyés sur le webhook)
  pris.txt        noms pris
  a_verifier.txt  noms où Discord a affiché autre chose (limite, nom refusé...)
  webhook.txt     lien du webhook Discord (optionnel)
  captures/       images des réponses bizarres, pour comprendre ce qui se passe

Touches : F8 = valider pendant le réglage
          F9 = pause / reprise
          Échap = arrêter
"""
import os
import re
import sys
import json
import time
import queue
import threading
import collections
import urllib.request
import urllib.error
from datetime import datetime

# Évite les décalages de position sur les écrans avec zoom Windows (125 %, 150 %...)
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import numpy as np
import pyautogui
import pyperclip
from PIL import ImageGrab
from pynput import keyboard

# ---------------- Réglages ----------------
DELAI_PAR_DISCORD = 5.0     # pause minimale entre deux noms sur un même Discord
ATTENTE_REPONSE = 6.0       # temps max pour que le message vert/rouge apparaisse
ATTENTE_VIDE = 3.0          # temps max pour que l'ancien message disparaisse
PAUSES_BLOCAGE = [60, 120, 300, 600, 900]  # pauses de plus en plus longues si Discord bloque
ESSAIS_PAR_NOM = 2          # après 2 réponses bizarres, le nom part dans a_verifier.txt
ECHECS_TOTAL_MAX = 12       # échecs d'affilée (tous Discord confondus) avant d'arrêter
PIXELS_MIN = 15             # pixels colorés minimum pour voir un message
TOLERANCE_LARGEUR = 0.20    # écart de largeur accepté avec le message "pris" de référence
MAX_CAPTURES = 50           # nombre max d'images gardées dans captures\
# ------------------------------------------

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.03

if getattr(sys, "frozen", False):
    DOSSIER = os.path.dirname(sys.executable)
else:
    DOSSIER = os.path.dirname(os.path.abspath(__file__))

LISTE = os.path.join(DOSSIER, "liste.txt")
LIBRE = os.path.join(DOSSIER, "libre.txt")
PRIS = os.path.join(DOSSIER, "pris.txt")
A_VERIFIER = os.path.join(DOSSIER, "a_verifier.txt")
WEBHOOK_FICHIER = os.path.join(DOSSIER, "webhook.txt")
CAPTURES = os.path.join(DOSSIER, "captures")

NOM_VALIDE = re.compile(r"^[a-z0-9_.]{2,32}$")
WEBHOOK_VALIDE = re.compile(
    r"^https://(?:\w+\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+$")

stop = threading.Event()
f8 = threading.Event()
en_pause = threading.Event()


# ================= Clavier =================

def on_press(key):
    if key == keyboard.Key.esc:
        stop.set()
    elif key == keyboard.Key.f8:
        f8.set()
    elif key == keyboard.Key.f9:
        if en_pause.is_set():
            en_pause.clear()
            print("\n>>> Reprise.\n")
        else:
            en_pause.set()
            print("\n>>> PAUSE. Appuie sur F9 pour reprendre.\n")


def pause(secondes):
    """Attend sans bloquer Échap. Renvoie True s'il faut s'arrêter."""
    return stop.wait(max(0.0, secondes))


def attendre_si_pause():
    while en_pause.is_set() and not stop.is_set():
        stop.wait(0.2)
    return stop.is_set()


def attendre_f8(message):
    print(message)
    f8.clear()
    while not f8.wait(0.1):
        if stop.is_set():
            return None
    pos = pyautogui.position()
    print(f"   -> position enregistrée : {pos.x}, {pos.y}")
    return pos.x, pos.y


# ================= Webhook =================

webhook_url = None
webhook_file = queue.Queue()


def lire_webhook():
    if not os.path.exists(WEBHOOK_FICHIER):
        with open(WEBHOOK_FICHIER, "w", encoding="utf-8") as f:
            f.write("")
        return None
    with open(WEBHOOK_FICHIER, "r", encoding="utf-8", errors="ignore") as f:
        url = f.read().strip()
    return url if WEBHOOK_VALIDE.match(url) else None


def envoyer_webhook(message):
    """Envoie un message sur le webhook. Renvoie True si c'est passé."""
    if not webhook_url:
        return False
    donnees = json.dumps({"content": message,
                          "username": "Chercheur de pseudos"}).encode("utf-8")
    for _ in range(3):
        req = urllib.request.Request(
            webhook_url, data=donnees, method="POST",
            headers={"Content-Type": "application/json",
                     "User-Agent": "ChercheurPseudos/3.0"})
        try:
            with urllib.request.urlopen(req, timeout=10):
                return True
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    attente = float(json.loads(e.read().decode()).get("retry_after", 2))
                except Exception:
                    attente = 2
                time.sleep(min(attente, 30))
                continue
            print(f"   (webhook refusé : erreur {e.code})")
            return False
        except Exception as e:
            print(f"   (webhook injoignable : {e})")
            time.sleep(2)
    return False


def travailleur_webhook():
    """Envoie les messages en arrière-plan pour ne pas ralentir la recherche."""
    while True:
        msg = webhook_file.get()
        if msg is None:
            return
        envoyer_webhook(msg)


def webhook(msg):
    if webhook_url:
        webhook_file.put(msg)


# ================= Fichiers =================

def lire_liste():
    if not os.path.exists(LISTE):
        return None
    with open(LISTE, "r", encoding="utf-8", errors="ignore") as f:
        lignes = [l.strip().lower() for l in f]
    vus, noms = set(), []
    for n in lignes:
        if n and n not in vus:
            vus.add(n)
            noms.append(n)
    return noms


def sauver_liste(noms):
    """Écriture sûre : si l'appli est coupée en plein milieu, la liste reste intacte."""
    tmp = LISTE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(noms) + ("\n" if noms else ""))
    os.replace(tmp, LISTE)


def ajouter(fichier, nom):
    with open(fichier, "a", encoding="utf-8") as f:
        f.write(nom + "\n")


def sauver_capture(img, nom, d):
    if img is None:
        return
    try:
        os.makedirs(CAPTURES, exist_ok=True)
        fichiers = sorted(os.listdir(CAPTURES))
        while len(fichiers) >= MAX_CAPTURES:
            os.remove(os.path.join(CAPTURES, fichiers.pop(0)))
        horo = datetime.now().strftime("%Y%m%d-%H%M%S")
        img.save(os.path.join(CAPTURES, f"{horo}_discord{d.numero}_{nom}.png"))
    except Exception:
        pass


# ================= Lecture de l'écran =================

def capture(zone):
    return ImageGrab.grab(bbox=zone, all_screens=True)


def lire_zone(zone):
    img = capture(zone)
    a = np.asarray(img.convert("RGB"), dtype=np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    vert = (g > 130) & (g - r > 50) & (g - b > 20)
    rouge = (r > 170) & (r - g > 80) & (r - b > 60)
    return img, vert, rouge


def signature(masque):
    """(nombre de pixels, largeur, hauteur) du texte coloré, ou None."""
    ys, xs = np.nonzero(masque)
    if xs.size < PIXELS_MIN:
        return None
    return (int(xs.size), int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1))


def meme_message(sig, ref):
    """Le message rouge ressemble-t-il au message 'pris' enregistré au réglage ?"""
    largeur_ok = abs(sig[1] - ref[1]) <= max(8, TOLERANCE_LARGEUR * ref[1])
    pixels_ok = 0.5 <= sig[0] / ref[0] <= 2.0
    return largeur_ok and pixels_ok


def etat_zone(zone, ref_pris):
    """'libre', 'pris', 'autre' (rouge mais pas le message habituel) ou None."""
    img, vert, rouge = lire_zone(zone)
    sv, sr = signature(vert), signature(rouge)
    if sv and (not sr or sv[0] >= sr[0]):
        return "libre", img
    if sr:
        if ref_pris is None or meme_message(sr, ref_pris):
            return "pris", img
        return "autre", img
    return None, img


# ================= Un Discord =================

class Discord:
    def __init__(self, numero, champ, zone, ref_pris):
        self.numero = numero
        self.champ = champ
        self.zone = zone
        self.ref_pris = ref_pris
        self.pret_a = 0.0
        self.niveau_blocage = 0
        self.testes = 0

    @property
    def nom(self):
        return f"D{self.numero}"


def vider_champ(d):
    pyautogui.click(d.champ)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.press("backspace")
    t0 = time.time()
    while time.time() - t0 < ATTENTE_VIDE:
        etat, _ = etat_zone(d.zone, d.ref_pris)
        if etat is None:
            return True
        if pause(0.1):
            return False
    return False


def tester(d, nom):
    """Renvoie (résultat, image). Résultat : libre, pris, autre, rien, coince ou None (arrêt)."""
    if not vider_champ(d):
        if stop.is_set():
            return None, None
        return "coince", capture(d.zone)
    pyperclip.copy(nom)
    pyautogui.hotkey("ctrl", "v")
    t0 = time.time()
    img = None
    while time.time() - t0 < ATTENTE_REPONSE:
        if pause(0.15):
            return None, None
        etat, img = etat_zone(d.zone, d.ref_pris)
        if etat:
            # on relit une fois pour ne pas prendre un message en train de s'afficher
            if pause(0.15):
                return None, None
            etat2, img2 = etat_zone(d.zone, d.ref_pris)
            if etat2 == etat:
                return etat, img2
    return "rien", img


def regler(numero):
    print(f"\n----------- Réglage du Discord {numero} -----------")
    champ = attendre_f8(f"[D{numero}] 1/3  Mets la souris SUR le champ du nom d'utilisateur, puis F8.")
    if not champ:
        return None
    print(f"[D{numero}] Tape dans ce champ un nom forcément PRIS (par ex. paul)")
    print("       pour faire apparaître le message ROUGE.")
    while True:
        hg = attendre_f8(f"[D{numero}] 2/3  Souris en HAUT À GAUCHE de la zone du message rouge, puis F8.")
        if not hg:
            return None
        bd = attendre_f8(f"[D{numero}] 3/3  Souris en BAS À DROITE de cette zone, puis F8.")
        if not bd:
            return None
        zone = (min(hg[0], bd[0]), min(hg[1], bd[1]), max(hg[0], bd[0]), max(hg[1], bd[1]))
        if zone[2] - zone[0] < 10 or zone[3] - zone[1] < 5:
            print("   Zone trop petite, recommence.\n")
            continue
        _, _, rouge = lire_zone(zone)
        ref = signature(rouge)
        if ref is None:
            print("   Je ne vois pas de message rouge dans cette zone.")
            print("   Vérifie que le message rouge est affiché et que la zone l'entoure, puis recommence.\n")
            continue
        print(f"   OK : message 'pris' enregistré ({ref[1]} px de large).")
        return Discord(numero, champ, zone, ref)


# ================= Boucle principale =================

RAISONS = {"autre": "message inattendu (limite de Discord ?)",
           "rien": "pas de réponse",
           "coince": "l'ancien message ne s'efface pas"}


def boucle(discords, noms, stats):
    restants = collections.deque(noms)
    essais = collections.Counter()
    echecs_total = 0
    total = len(noms)
    debut = time.time()

    while restants and not stop.is_set():
        if attendre_si_pause():
            break
        d = min(discords, key=lambda x: x.pret_a)
        attente = d.pret_a - time.time()
        if attente > 0:
            if pause(min(attente, 1.0)):
                break
            continue

        nom = restants.popleft()
        res, img = tester(d, nom)
        if res is None:                      # Échap pendant le test
            restants.appendleft(nom)
            break

        if res in ("libre", "pris"):
            d.niveau_blocage = 0
            d.testes += 1
            echecs_total = 0
            d.pret_a = time.time() + DELAI_PAR_DISCORD
            stats[res] += 1
            fait = stats["libre"] + stats["pris"]
            if res == "libre":
                ajouter(LIBRE, nom)
                print(f"[{d.nom}] {fait}/{total}  {nom:<32} LIBRE")
                webhook(f"✅ **`{nom}`** est libre !")
            else:
                ajouter(PRIS, nom)
                print(f"[{d.nom}] {fait}/{total}  {nom:<32} pris")
            if fait % 50 == 0:
                minutes = (time.time() - debut) / 60
                print(f"   --- {fait} testés, {stats['libre']} libres, "
                      f"{fait / max(minutes, 0.01):.1f} noms/min ---")
        else:
            echecs_total += 1
            stats["echecs"] += 1
            essais[nom] += 1
            sauver_capture(img, nom, d)
            if essais[nom] >= ESSAIS_PAR_NOM:
                ajouter(A_VERIFIER, nom)
                suite = "mis dans a_verifier.txt"
            else:
                restants.appendleft(nom)     # sera retesté (par l'autre Discord s'il y en a un)
                suite = "sera retesté"
            p = PAUSES_BLOCAGE[min(d.niveau_blocage, len(PAUSES_BLOCAGE) - 1)]
            d.niveau_blocage += 1
            d.pret_a = time.time() + p
            print(f"[{d.nom}] {nom:<32} ?  {RAISONS[res]} -> {suite}, "
                  f"pause de {p} s pour ce Discord")
            if d.niveau_blocage == 3:
                webhook(f"⚠️ Discord {d.numero} est bloqué depuis un moment, "
                        f"pauses de plus en plus longues.")
            if echecs_total >= ECHECS_TOTAL_MAX:
                print(f"\n{ECHECS_TOTAL_MAX} échecs d'affilée : j'arrête.")
                print("Regarde les images dans le dossier captures pour voir ce que Discord affiche.")
                webhook(f"🛑 Arrêt : {ECHECS_TOTAL_MAX} échecs d'affilée.")
                break

        sauver_liste(list(restants))

    return restants


def main():
    global webhook_url
    print("=" * 60)
    print("          CHERCHEUR DE PSEUDOS DISCORD  -  v3")
    print("=" * 60 + "\n")

    noms = lire_liste()
    if noms is None:
        sauver_liste([])
        print("J'ai créé liste.txt à côté de l'appli.")
        print("Mets-y tes noms (un par ligne), puis relance l'appli.")
        input("\nEntrée pour fermer...")
        return

    invalides = [n for n in noms if not NOM_VALIDE.match(n) or ".." in n]
    noms = [n for n in noms if NOM_VALIDE.match(n) and ".." not in n]
    if invalides:
        print(f"{len(invalides)} nom(s) ignoré(s) : pas valides pour Discord.")
        sauver_liste(noms)
    if not noms:
        print("liste.txt est vide. Ajoute des noms puis relance.")
        input("\nEntrée pour fermer...")
        return
    print(f"{len(noms)} nom(s) à tester.\n")

    webhook_url = lire_webhook()
    if webhook_url:
        if envoyer_webhook(f"🔎 Recherche lancée : **{len(noms)}** noms à tester."):
            print("Webhook OK : un message de test vient d'être envoyé sur ton salon.\n")
        else:
            print("ATTENTION : le webhook ne marche pas. Vérifie le lien dans webhook.txt.\n")
            webhook_url = None
    else:
        print("Pas de webhook (colle son lien dans webhook.txt si tu en veux un).\n")
    threading.Thread(target=travailleur_webhook, daemon=True).start()

    while True:
        rep = input("Combien de Discord en même temps ? (1 ou 2) : ").strip()
        if rep in ("1", "2"):
            nb = int(rep)
            break
    print("\nAVANT DE COMMENCER :")
    if nb == 2:
        print(" - Ouvre ton 2e compte dans un autre Discord (navigateur sur discord.com/app,")
        print("   ou Discord PTB) et mets les deux fenêtres côte à côte, sans qu'elles se cachent.")
    print(" - Dans chaque Discord : Paramètres > Mon compte > Nom d'utilisateur > Modifier.")
    print(" - Ne bouge plus les fenêtres une fois le réglage fait.")

    ecoute = keyboard.Listener(on_press=on_press)
    ecoute.daemon = True
    ecoute.start()

    discords = []
    for i in range(1, nb + 1):
        d = regler(i)
        if d is None:
            return
        discords.append(d)

    print("\nC'est parti dans 3 secondes. Ne touche plus à la souris.")
    print("F9 = pause / reprise     Échap = arrêter\n")
    if pause(3):
        return

    stats = collections.Counter()
    try:
        restants = boucle(discords, noms, stats)
    except pyautogui.FailSafeException:
        print("\nArrêt : souris envoyée dans un coin de l'écran.")
        restants = lire_liste() or []

    print("\n" + "-" * 60)
    print(f"Libres : {stats['libre']}   ->  libre.txt")
    print(f"Pris   : {stats['pris']}   ->  pris.txt")
    print(f"Réponses bizarres : {stats['echecs']}  (voir a_verifier.txt et captures)")
    print(f"Restants à tester : {len(restants)}  (dans liste.txt)")
    print("-" * 60)
    webhook(f"⏹️ Recherche arrêtée. Libres : **{stats['libre']}** · Pris : **{stats['pris']}** · "
            f"Restants : **{len(restants)}**")
    webhook_file.put(None)
    time.sleep(1.5)
    input("\nEntrée pour fermer...")


if __name__ == "__main__":
    main()
