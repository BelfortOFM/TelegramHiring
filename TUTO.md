# TUTO — Installer et faire marcher le bot de recrutement Telegram (ChatterShiring)

Ce tuto part du principe que tu n'as **jamais** installé de bot Telegram ni utilisé
de terminal. Chaque étape est détaillée, dans l'ordre. Ne saute pas d'étape, même
si elle te paraît évidente.

Ce bot est une **copie d'exercice** : tu vas l'installer avec **tes propres
identifiants** (ton propre bot Telegram, créé par toi, et un compte Telegram de
diffusion à toi — pas ceux de quelqu'un d'autre). À la fin, tu auras un bot qui
t'appartient entièrement, que tu comprends et que tu sais faire tourner seul.

---

## 0. C'est quoi, ce bot ?

Le bot s'appelle **ChatterShiring**. Il fait une seule chose, en automatique :

> Il publie régulièrement un message de recrutement (une annonce) dans une liste
> de groupes/canaux Telegram que tu lui indiques.

Il y a en réalité **deux comptes Telegram différents** dans ce système :

1. **Le bot "admin"** : c'est un robot Telegram classique (créé via @BotFather)
   que **toi seul** peux piloter avec un menu à boutons (ajouter des groupes,
   écrire le message, régler la fréquence, démarrer/arrêter...). Il ne poste
   jamais lui-même l'annonce.
2. **Le compte de diffusion** : c'est un **vrai compte Telegram** (avec un vrai
   numéro de téléphone) qui, lui, va réellement entrer dans les groupes et poster
   le message. C'est ce compte qui doit être membre des groupes visés.

Retiens bien cette séparation, tout le tuto est construit autour de ça.

---

## 1. Ce qu'il te faut avant de commencer

- [ ] Un Mac (c'est ton cas) avec une connexion internet.
- [ ] Ton propre compte Telegram, installé sur ton téléphone (pour piloter le bot).
- [ ] Un **deuxième** compte Telegram avec son propre numéro de téléphone — celui
  qui postera les annonces. Ça peut être une carte SIM prépayée, un numéro
  secondaire, etc. (voir l'avertissement sécurité en bas de page — ne pas utiliser
  ton compte Telegram principal/important).
- [ ] Ce compte de diffusion doit déjà avoir rejoint (ou être admin de) les
  groupes/canaux où tu veux poster l'annonce.
- [ ] Environ 30 minutes la première fois.

---

## 2. Installer Python (si ce n'est pas déjà fait)

1. Ouvre l'app **Terminal** sur ton Mac : appuie sur `Cmd + Espace`, tape
   `Terminal`, appuie sur `Entrée`.
2. Dans la fenêtre noire qui s'ouvre, tape cette commande puis `Entrée` :
   ```bash
   python3 --version
   ```
3. Si tu vois une ligne du type `Python 3.9.x` ou plus récent → c'est bon, passe
   à l'étape 3.
4. Si tu vois une erreur (`command not found`) → installe Python depuis
   https://www.python.org/downloads/ (télécharge la version pour macOS, ouvre le
   fichier `.pkg`, suis l'installeur), puis retente la commande ci-dessus.

---

## 3. Ouvrir le dossier du bot dans le Terminal

Dans le Terminal, copie-colle cette commande exactement (elle t'emmène dans le
dossier du bot) :

```bash
cd "/Users/lavine/Desktop/COACHING/BIBOK/TELEGRAM/active/RECRUTEMENT/bot_telegram"
```

Vérifie que tu es au bon endroit :

```bash
pwd
```

Ça doit afficher le chemin ci-dessus. Vérifie aussi le contenu du dossier :

```bash
ls
```

Tu dois voir `main.py`, `requirements.txt`, `config`, `database`, `bot`, etc.

---

## 4. Créer un environnement virtuel et installer les dépendances

Un "environnement virtuel" (venv) est juste une boîte isolée pour installer les
bibliothèques Python de ce projet sans toucher au reste de ton Mac. Toujours
dans le Terminal, dans le dossier `bot_telegram` :

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Après la 2e commande, tu dois voir `(.venv)` apparaître au début de la ligne du
Terminal. **Ça veut dire que l'environnement est actif.** Il faudra refaire
`source .venv/bin/activate` à chaque fois que tu ouvres un nouveau Terminal pour
relancer le bot.

Installe maintenant les bibliothèques nécessaires :

```bash
pip install -r requirements.txt
```

Ça peut prendre 1-2 minutes. Attends que ça revienne à la ligne normale sans
erreur rouge.

---

## 5. Créer le bot "admin" avec @BotFather

1. Sur ton téléphone (ou Telegram Desktop), ouvre Telegram et utilise la barre
   de recherche en haut pour chercher : `BotFather` (compte officiel, coché bleu).
2. Ouvre la conversation avec **@BotFather** et envoie :
   ```
   /newbot
   ```
3. Il te demande un **nom** (ex : `Recrutement Strive`) — tape-le et envoie.
4. Il te demande ensuite un **username** qui doit obligatoirement se terminer par
   `bot` (ex : `StriveRecrutementBot`) — tape-le et envoie.
5. BotFather te répond avec un message contenant une ligne comme :
   ```
   Use this token to access the HTTP API:
   7123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   **Cette longue chaîne est ton `ADMIN_BOT_TOKEN`.** Copie-la, tu vas la coller
   dans le fichier `.env` à l'étape 8.

⚠️ Ne partage jamais ce token publiquement : n'importe qui qui le possède peut
piloter ton bot.

---

## 6. Récupérer ton identifiant Telegram personnel (ADMIN_CHAT_ID)

Le bot doit savoir que **c'est toi** qui as le droit de le piloter (sinon
n'importe qui pourrait l'utiliser).

1. Dans Telegram, cherche le compte **@userinfobot**.
2. Ouvre la conversation et envoie n'importe quel message (ex : `salut`).
3. Il te répond avec ton **Id** : un nombre, par exemple `123456789`.
4. **Ce nombre est ton `ADMIN_CHAT_ID`.** Note-le, tu vas le coller dans `.env`.

(Si ce bot n'existe plus le jour où tu lis ça, cherche un autre bot utilitaire
du type "get my telegram id" — c'est une fonction très courante et il en
existe toujours plusieurs.)

---

## 7. Créer les accès API pour le compte de diffusion

C'est l'étape où on donne au programme la permission technique d'agir "comme"
le vrai compte Telegram qui va poster les annonces.

1. Sur un ordinateur, va sur https://my.telegram.org
2. Entre le **numéro de téléphone du compte de diffusion** (celui qui va poster,
   pas forcément le tien), au format international (ex : `+33612345678`).
3. Telegram envoie un code de connexion **dans l'app Telegram** de ce numéro
   (regarde les messages système sur le téléphone qui a ce numéro). Entre ce
   code sur le site.
4. Une fois connecté, clique sur **"API development tools"**.
5. Remplis le petit formulaire :
   - **App title** : ce que tu veux (ex : `ChatterShiring`)
   - **Short name** : ce que tu veux, sans espace (ex : `chattershiring`)
   - **Platform** : choisis `Desktop`
   - Le reste : laisse vide
6. Valide. La page affiche maintenant deux valeurs :
   - **App api_id** (un nombre)
   - **App api_hash** (une longue chaîne de lettres/chiffres)

   **Note les deux**, ce sont ton `POSTING_API_ID` et `POSTING_API_HASH`.

Si tu veux un **deuxième** compte de diffusion plus tard, refais cette étape
avec le numéro du deuxième compte (donnera `POSTING_2_API_ID` /
`POSTING_2_API_HASH`). Sinon, laisse tout ce qui concerne le compte 2 vide dans
le `.env`.

---

## 8. Remplir le fichier `.env`

Toujours dans le Terminal, dans le dossier `bot_telegram`, remonte d'un dossier
et copie le modèle fourni :

```bash
cd ..
cp .env.example .env
```

⚠️ Important : le fichier `.env` doit être **ici, dans le dossier `RECRUTEMENT`**
(pas dans `bot_telegram`). C'est normal, c'est comme ça que le programme est
conçu. Tu dois maintenant être dans :
`/Users/lavine/Desktop/COACHING/BIBOK/TELEGRAM/active/RECRUTEMENT`

Ouvre le fichier `.env` avec TextEdit pour le remplir :

```bash
open -e .env
```

Remplis chaque ligne avec les valeurs récupérées plus haut :

| Variable                 | Valeur à mettre                                   | Récupérée à l'étape |
|---------------------------|----------------------------------------------------|----------------------|
| `ADMIN_BOT_TOKEN`         | Le token donné par @BotFather                      | 5                    |
| `ADMIN_CHAT_ID`           | Ton Id personnel donné par @userinfobot            | 6                    |
| `POSTING_API_ID`          | App api_id de my.telegram.org                      | 7                    |
| `POSTING_API_HASH`        | App api_hash de my.telegram.org                    | 7                    |
| `POSTING_PHONE`           | Numéro du compte de diffusion, format `+33...`     | —                    |
| `POSTING_SESSION_STRING`  | **Laisse vide pour l'instant**, voir étape 9        | 9                    |

Enregistre le fichier (`Cmd + S`) puis ferme TextEdit.

---

## 9. Connecter le vrai compte Telegram (générer la "session")

Cette étape connecte le compte de diffusion une bonne fois pour toutes. Tu ne
la refais jamais, sauf si tu déconnectes le compte plus tard.

Retourne dans le dossier `bot_telegram` et active le venv si besoin :

```bash
cd "/Users/lavine/Desktop/COACHING/BIBOK/TELEGRAM/active/RECRUTEMENT/bot_telegram"
source .venv/bin/activate
python3 setup_session.py
```

Le script te pose des questions, réponds-y :

1. `Which account? (1 or 2) [1]:` → appuie juste sur `Entrée` (compte 1).
2. `Enter POSTING_API_ID:` → colle le `POSTING_API_ID` de l'étape 7.
3. `Enter POSTING_API_HASH:` → colle le `POSTING_API_HASH` de l'étape 7.
4. `Enter phone number...:` → tape le numéro, format international
   (ex : `+33612345678`).
5. Telegram envoie un code sur ce téléphone → entre-le quand le script le
   demande.
6. (Si ce compte a une double authentification par mot de passe, le script te
   le demandera aussi — entre ce mot de passe.)

Le script affiche alors une ligne du type :

```
POSTING_SESSION_STRING=1BVtsOKIBu1J8....(très longue chaîne)....
```

**Copie toute cette ligne**, ouvre à nouveau le fichier `.env`
(`cd .. && open -e .env`), colle la valeur dans `POSTING_SESSION_STRING=`, puis
enregistre.

⚠️ Cette chaîne donne un accès **total** à ce compte Telegram (lire, écrire, se
faire passer pour lui). Ne la mets jamais sur GitHub, Discord, dans un email,
etc.

---

## 10. Lancer le bot pour la première fois

Dans le Terminal (dossier `bot_telegram`, venv activé) :

```bash
cd "/Users/lavine/Desktop/COACHING/BIBOK/TELEGRAM/active/RECRUTEMENT/bot_telegram"
source .venv/bin/activate
python3 main.py
```

Tu dois voir des lignes de log qui se terminent par :

```
Bot is polling. Press Ctrl+C to stop.
```

Ça veut dire que ça marche. **Laisse ce Terminal ouvert**, c'est lui qui fait
vivre le bot (voir section 16 pour les options pour le garder actif en continu).

Si tu vois une erreur, va directement à la section **17. Dépannage**.

---

## 11. Premier contact avec le bot sur Telegram

1. Sur Telegram, cherche le username que tu as donné à ton bot à l'étape 5
   (ex : `@StriveRecrutementBot`).
2. Ouvre la conversation, envoie :
   ```
   /start
   ```
3. Tu dois voir apparaître un menu avec des boutons :
   - 📋 Group List
   - ➕ Add Group
   - ▶️ Start Automation
   - ⏹ Stop Automation
   - ⚙️ Set Frequency
   - ✉️ Set Message
   - 📊 Statistics
   - 🚀 Force Send Now
   - ℹ️ System Status

Si rien ne se passe → va directement à la section **17. Dépannage**
("Le bot ne répond à rien").

---

## 12. Ajouter les groupes où poster l'annonce

⚠️ **Avant d'ajouter un groupe, vérifie que le compte de diffusion (celui connecté
à l'étape 9) est bien déjà membre de ce groupe/canal**, et qu'il n'y est pas
restreint (s'il s'agit d'un canal, il doit être admin avec le droit de poster).
Si ce n'est pas le cas, fais-le rejoindre le groupe depuis l'app Telegram de ce
compte avant de continuer.

Il te faut maintenant le **chat ID** ou le **@username** du groupe :

- **Si le groupe/canal a un @username public** (visible dans ses infos) :
  utilise-le directement, ex : `@mongroupe`. C'est le cas le plus simple.
- **Si le groupe est privé (pas de @username)** :
  1. Ouvre https://web.telegram.org/k/ dans un navigateur, connecté avec
     n'importe quel compte qui est dans ce groupe.
  2. Clique sur le groupe pour l'ouvrir.
  3. Regarde l'adresse dans la barre du navigateur : elle ressemble à
     `https://web.telegram.org/k/#-1001234567890`
  4. Le nombre après le `#` (en gardant le `-` devant) est le **chat ID** à
     utiliser, ici `-1001234567890`.

Dans le bot Telegram :

1. Appuie sur **➕ Add Group**.
2. (Si tu as 2 comptes de diffusion configurés, il te demande lequel utiliser
   pour ce groupe — choisis.)
3. Envoie le chat ID ou le `@username` récupéré ci-dessus.
4. Envoie un **nom d'affichage** pour t'y retrouver (ex : `Groupe recrutement FR`).
5. Envoie des notes, ou tape `skip` pour passer.

Le groupe apparaît maintenant dans **📋 Group List**, actif par défaut (✅).
Répète pour chaque groupe où tu veux poster.

---

## 13. Écrire le message de recrutement

1. Dans le menu du bot, appuie sur **✉️ Set Message**.
2. (Si 2 comptes : choisis pour quel compte configurer le message — chaque
   compte peut avoir son propre texte par défaut.)
3. Envoie le texte de ton annonce de recrutement en **texte brut** (pas de gras
   ni de lien cliquable spécial, juste du texte normal — limite 4096
   caractères).
4. Le bot confirme avec un aperçu.

Astuce : si un groupe précis doit recevoir un message différent de celui par
défaut, tu peux ouvrir ce groupe depuis **📋 Group List → le groupe**, il existe
une option de message spécifique à ce groupe qui remplace le message par défaut
seulement pour lui.

---

## 14. Régler la fréquence d'envoi

1. Dans le menu, appuie sur **⚙️ Set Frequency**.
2. Choisis le type :
   - **minutes** → toutes les X minutes (minimum 5)
   - **hours** → toutes les X heures
   - **daily** → une fois par jour à une heure précise (format `HH:MM`, en
     heure UTC — donc si tu veux 9h00 heure de Paris en hiver, mets `08:00`;
     décale selon l'heure d'été/hiver)
3. Envoie la valeur demandée.

⚠️ Important sur les intervalles : chaque groupe a aussi son propre délai
minimum entre deux envois (anti-spam, 60 minutes par défaut). Si tu règles la
fréquence globale à "toutes les 5 minutes" mais qu'un groupe a un délai de 60
minutes, ce groupe ne recevra le message qu'une fois par heure, même si le bot
"tick" plus souvent — c'est volontaire, pour éviter de faire bannir le compte
de diffusion par Telegram.

---

## 15. Démarrer l'automatisation et tester

1. Appuie sur **▶️ Start Automation** pour activer l'envoi automatique selon la
   fréquence réglée à l'étape 14.
2. Pour vérifier tout de suite que ça marche sans attendre : appuie sur
   **🚀 Force Send Now**. Le bot envoie immédiatement le message à tous les
   groupes actifs (en respectant leur délai minimum — un groupe qui a reçu le
   message il y a moins d'une heure sera "skipped", c'est normal).
3. Tu reçois un résumé : nombre de succès ✅, d'échecs ❌, et d'ignorés ⏭.
4. Pour voir l'état général à tout moment : **ℹ️ System Status** (comptes
   connectés, fréquence active, dernier envoi, etc.).
5. Pour arrêter l'automatisation sans éteindre le bot : **⏹ Stop Automation**.

---

## 16. Garder le bot actif en continu

Le bot ne fonctionne que **pendant que la commande `python3 main.py` tourne**.

- **Option simple (suffisante pour commencer)** : laisse le Terminal ouvert, et
  ne ferme pas ta session Mac. Si tu éteins le Mac ou fermes le Terminal, le bot
  s'arrête — il faudra refaire les 3 commandes de l'étape 10 pour le relancer.
- **Pour arrêter proprement** : clique dans le Terminal où le bot tourne, fais
  `Ctrl + C`.
- **Option avancée (bot qui tourne 24/7 même Terminal fermé)** : c'est possible
  (ex : `nohup`, `launchd`, ou l'intégrer à un panel comme HUBMAC) mais ça sort
  du cadre de ce tuto — dis-moi si tu veux qu'on le mette en place, je peux
  m'en occuper séparément une fois que tu as confirmé que le bot marche bien en
  mode simple.

---

## 17. Dépannage — problèmes fréquents

**Le bot ne répond à rien (`/start` ne fait rien)**
→ Quasiment toujours `ADMIN_CHAT_ID` incorrect dans `.env`. Le bot ignore
*silencieusement* tout message qui ne vient pas de cet ID exact (sécurité
volontaire). Revérifie la valeur donnée par @userinfobot, sans espace ni
guillemet.

**Erreur au démarrage `python3 main.py` du type `ModuleNotFoundError`**
→ Le venv n'est pas activé, ou les dépendances ne sont pas installées. Refais :
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

**Erreur liée au token / 401 / Unauthorized**
→ `ADMIN_BOT_TOKEN` mal copié dans `.env` (espace en trop, ligne coupée).
Recopie-le intégralement depuis le message de @BotFather.

**`ChannelPrivateError` lors d'un envoi**
→ Le compte de diffusion n'est pas membre de ce groupe/canal (ou en a été
retiré). Fais-le rejoindre le groupe avec son app Telegram, puis réessaie.

**`No write permission` / `ChatWriteForbiddenError` / `UserBannedInChannelError`**
→ Le compte de diffusion est restreint, muté, ou banni dans ce groupe, ou c'est
un canal où seuls les admins peuvent poster et il n'est pas admin. Vérifie ses
droits dans le groupe.

**`FloodWait` / `PeerFlood`**
→ Telegram considère que le compte envoie trop de messages trop vite et le
limite temporairement. Augmente les délais (fréquence globale + délai minimum
par groupe), ne multiplie pas les "Force Send Now" à la suite, et évite
d'ajouter trop de groupes d'un coup avec un compte tout neuf.

**Le code de connexion n'arrive jamais pendant `setup_session.py`**
→ Vérifie le format du numéro (`+` suivi de l'indicatif pays, sans espace),
vérifie que Telegram est bien installé et connecté sur ce numéro, patiente
quelques minutes, relance le script si besoin.

**Je veux changer le compte de diffusion / le compte a été déconnecté**
→ Relance `python3 setup_session.py`, génère une nouvelle
`POSTING_SESSION_STRING`, remplace l'ancienne dans `.env`, relance le bot.

---

## 18. Rappels sécurité — à ne jamais oublier

- Le fichier `.env` contient des secrets qui donnent un accès total à tes
  comptes. **Ne le mets jamais sur GitHub, dans un message, un email, un
  Google Drive public.** Il est déjà exclu de git via `.gitignore`, ne le
  force jamais à y entrer.
- N'utilise **pas** ton compte Telegram personnel/important comme compte de
  diffusion : en cas de ban par Telegram (trop de messages, plaintes...), tu
  perdrais ce compte. Utilise un numéro dédié.
- Reste raisonnable sur la fréquence et le nombre de groupes : Telegram bannit
  les comptes qui envoient trop de messages identiques trop vite à trop
  d'endroits.

---

## Aide-mémoire — relancer le bot un autre jour

```bash
cd "/Users/lavine/Desktop/COACHING/BIBOK/TELEGRAM/active/RECRUTEMENT/bot_telegram"
source .venv/bin/activate
python3 main.py
```

Puis sur Telegram, ouvre la conversation avec ton bot et envoie `/start`.
