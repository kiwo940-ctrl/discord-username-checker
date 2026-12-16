# Chercheur de pseudos Discord

Petit outil Windows qui teste une liste de noms d'utilisateur Discord et te dit lesquels sont **libres**.

Il ne touche pas à l'API de Discord : il fait exactement ce que tu ferais à la main. Il tape chaque nom dans le champ « Nom d'utilisateur » de Discord, regarde si le message est **vert** (libre) ou **rouge** (pris), puis passe au suivant. Les noms libres arrivent dans `libre.txt` et, si tu veux, sur un salon Discord grâce à un webhook.

## ⚠️ À lire avant

- Discord interdit l'automatisation des comptes utilisateur. L'outil va doucement, mais il existe un risque de restriction ou de ban. **Utilise un compte secondaire, pas ton compte principal.**
- Discord limite le nombre de vérifications. L'outil fait des pauses quand il est bloqué, donc les grosses listes prennent du temps : compte environ 6 secondes par nom avec un Discord.
- L'utiliser avec 2 comptes va plus vite, mais augmente le risque.

## Fonctionnalités

- Détection vert / rouge directement à l'écran.
- **Message « pris » enregistré au réglage** : un autre message rouge (limite de Discord, nom refusé) n'est pas compté comme pris. Le nom est retesté ou mis de côté dans `a_verifier.txt`.
- **Reprise automatique** quand Discord bloque, avec des pauses de plus en plus longues (1 min → 15 min).
- **2 Discord en même temps**, en alternance (environ 2 fois plus rapide).
- **Webhook Discord** : un message pour chaque nom libre trouvé.
- **Reprise là où tu t'étais arrêté** : `liste.txt` se vide au fur et à mesure.
- Pause avec F9, arrêt avec Échap.
- Générateur de listes (codes de 3 ou 4 caractères, avec ou sans répétitions).

## Installation

### Option 1 : créer l'exe (le plus simple)

1. Installe [Python](https://www.python.org/downloads/) en cochant **« Add python.exe to PATH »**.
2. Télécharge ce dépôt (**Code → Download ZIP**) et dézippe-le.
3. Double-clique sur **`creer_exe.bat`**.
4. L'appli est créée dans **`dist\ChercheurPseudos.exe`**.

### Option 2 : lancer le script directement

```bash
pip install -r requirements.txt
python chercheur_pseudos.py
```

## Utilisation

1. Mets tes noms dans **`liste.txt`**, à côté de l'appli, un par ligne. Au premier lancement, l'appli crée ce fichier si tu ne l'as pas.
2. Ouvre Discord : **Paramètres → Mon compte → Nom d'utilisateur → Modifier**.
3. Lance l'appli, puis choisis **1** ou **2** Discord.
4. Pour chaque Discord, valide chaque étape avec **F8** :
   1. la souris sur le champ du nom d'utilisateur ;
   2. tape un nom forcément pris (par exemple `paul`) pour afficher le message rouge ;
   3. la souris en haut à gauche, puis en bas à droite de la zone du message.
5. Ne touche plus à la souris. L'appli s'occupe du reste.

| Touche | Action |
|---|---|
| F8 | Valider une étape du réglage |
| F9 | Pause / reprise |
| Échap | Arrêter |

Tu peux aussi arrêter en envoyant la souris dans un coin de l'écran.

### Avec 2 Discord

Ouvre le 2e compte dans un autre Discord, par exemple ton navigateur sur [discord.com/app](https://discord.com/app) ou Discord PTB. Mets les deux fenêtres **côte à côte**, sans qu'elles se cachent, puis règle chacune. Si l'une est bloquée, l'autre reprend ses noms.

## Fichiers

Tous ces fichiers sont à côté de l'exe.

| Fichier | Rôle |
|---|---|
| `liste.txt` | Noms à tester, se vide au fur et à mesure |
| `libre.txt` | Noms libres trouvés |
| `pris.txt` | Noms déjà pris |
| `a_verifier.txt` | Noms où Discord a affiché un message inattendu |
| `webhook.txt` | Lien de ton webhook (optionnel) |
| `captures/` | Images des réponses bizarres, pour comprendre un problème |

Ces fichiers sont dans `.gitignore` et ne seront jamais publiés.

## Webhook Discord

1. Dans ton serveur : **Paramètres du salon → Intégrations → Webhooks → Nouveau webhook → Copier l'URL**.
2. Colle l'URL seule dans **`webhook.txt`**.
3. Au lancement, un message « 🔎 Recherche lancée » confirme que ça marche.

Ne partage jamais ce lien : n'importe qui avec ce lien peut écrire dans ton salon.

## Générer des listes

```bash
# Tous les codes de 3 caractères, mélangés
python outils/generer_liste.py --longueur 3

# 4 caractères tous différents (abcd, k9x_…)
python outils/generer_liste.py --longueur 4 --mode sans-repetition

# 4 caractères avec un double collé (qddu, qjkk…), sans les noms déjà pris
python outils/generer_liste.py --longueur 4 --mode doubles-colles --exclure pris.txt

# Fusionner des listes et retirer ce qui est déjà pris ou trouvé
python outils/generer_liste.py --fusionner mots.txt codes.txt --exclure pris.txt libre.txt
```

Autres options : `--lettres-seulement` (seulement a-z), `--sortie autre.txt`, `--pas-melanger`.

Les noms acceptés par Discord font 2 à 32 caractères, avec seulement `a-z`, `0-9`, `.` et `_`, et sans `..`. Le générateur retire automatiquement les noms invalides.

## Réglages

En haut de `chercheur_pseudos.py` :

| Réglage | Par défaut | Rôle |
|---|---|---|
| `DELAI_PAR_DISCORD` | 5 s | Pause entre deux noms sur un même Discord |
| `ATTENTE_REPONSE` | 6 s | Temps max pour voir le message vert ou rouge |
| `PAUSES_BLOCAGE` | 60 → 900 s | Pauses quand Discord bloque |
| `ECHECS_TOTAL_MAX` | 12 | Échecs d'affilée avant l'arrêt |
| `TOLERANCE_LARGEUR` | 20 % | Écart accepté avec le message « pris » de référence |

Descendre sous 5 s fait bloquer Discord plus vite. Au final, ça ne va pas plus vite.

## Dépannage

- **La liste ne se met pas à jour** : une ancienne fenêtre de l'appli tourne encore et réécrit l'ancienne liste. Ferme-la dans le Gestionnaire des tâches, puis remplace `liste.txt`.
- **« Je ne vois pas de message rouge »** au réglage : le message doit être affiché, et la zone doit bien l'entourer.
- **Beaucoup de noms dans `a_verifier.txt`** : regarde les images dans `captures/`. Si le message « pris » de Discord a changé, refais le réglage ou augmente `TOLERANCE_LARGEUR`.
- **Mauvais clics sur un écran zoomé** : l'appli gère le zoom Windows, mais ne déplace pas les fenêtres après le réglage.

## Licence

[MIT](LICENSE)
