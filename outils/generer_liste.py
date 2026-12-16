# -*- coding: utf-8 -*-
"""
Générateur de listes pour le Chercheur de pseudos Discord.

Exemples :
  python generer_liste.py --longueur 3
  python generer_liste.py --longueur 4 --mode sans-repetition
  python generer_liste.py --longueur 4 --mode doubles-colles --exclure pris.txt
  python generer_liste.py --fusionner mots.txt codes.txt --exclure pris.txt libre.txt

Par défaut, la liste est mélangée et écrite dans liste.txt.
"""
import argparse
import itertools
import random
import re
import sys

CARACTERES = "abcdefghijklmnopqrstuvwxyz0123456789._"
LETTRES = "abcdefghijklmnopqrstuvwxyz"
NOM_VALIDE = re.compile(r"^[a-z0-9_.]{2,32}$")
DOUBLE_COLLE = re.compile(r"(.)\1")


def lire(fichier):
    with open(fichier, "r", encoding="utf-8", errors="ignore") as f:
        return [l.strip().lower() for l in f if l.strip()]


def garder(nom, mode):
    if mode == "tout":
        return True
    if mode == "sans-repetition":          # abc, k9x_ : chaque caractère une seule fois
        return len(set(nom)) == len(nom)
    if mode == "doubles-colles":           # qddu, qjkk : au moins un caractère doublé collé
        return bool(DOUBLE_COLLE.search(nom))
    raise ValueError(mode)


def generer(longueurs, alphabet, mode):
    for n in longueurs:
        for t in itertools.product(alphabet, repeat=n):
            nom = "".join(t)
            if garder(nom, mode):
                yield nom


def main():
    p = argparse.ArgumentParser(description="Crée une liste de noms à tester.")
    p.add_argument("--longueur", type=int, nargs="+",
                   help="longueur(s) des codes à générer, ex. 3 ou 3 4")
    p.add_argument("--lettres-seulement", action="store_true",
                   help="seulement a-z (pas de chiffres, ni . ni _)")
    p.add_argument("--mode", default="tout",
                   choices=["tout", "sans-repetition", "doubles-colles"])
    p.add_argument("--fusionner", nargs="+", default=[], metavar="FICHIER",
                   help="listes existantes à ajouter")
    p.add_argument("--exclure", nargs="+", default=[], metavar="FICHIER",
                   help="noms à retirer (pris.txt, libre.txt...)")
    p.add_argument("--sortie", default="liste.txt")
    p.add_argument("--pas-melanger", action="store_true")
    a = p.parse_args()

    if not a.longueur and not a.fusionner:
        p.error("donne au moins --longueur ou --fusionner")
    if a.longueur and any(n < 2 or n > 32 for n in a.longueur):
        p.error("Discord accepte de 2 à 32 caractères")
    if a.longueur and max(a.longueur) > 4:
        print("Attention : au-delà de 4 caractères, la liste devient énorme.", file=sys.stderr)

    exclus = set()
    for f in a.exclure:
        exclus.update(lire(f))

    vus, noms = set(), []

    def ajouter(nom):
        if nom in vus or nom in exclus:
            return
        if not NOM_VALIDE.match(nom) or ".." in nom:   # Discord refuse ".."
            return
        vus.add(nom)
        noms.append(nom)

    for f in a.fusionner:
        for nom in lire(f):
            ajouter(nom)
    if a.longueur:
        alphabet = LETTRES if a.lettres_seulement else CARACTERES
        for nom in generer(a.longueur, alphabet, a.mode):
            ajouter(nom)

    if not a.pas_melanger:
        random.shuffle(noms)
    with open(a.sortie, "w", encoding="utf-8") as f:
        f.write("\n".join(noms) + ("\n" if noms else ""))
    print(f"{len(noms)} noms écrits dans {a.sortie}")


if __name__ == "__main__":
    main()
