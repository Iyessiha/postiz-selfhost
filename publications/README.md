# Mes publications : Facebook + Instagram, sans serveur

Tu demandes à Claude, par exemple : « Programme un post pour mon SaaS lundi à 9 h, avec cette image. »
Claude fait alors ceci :
1. il rédige le post et te le montre ;
2. après ton accord, il l'enregistre ici, dans `posts/` ;
3. il confie la partie **Facebook** à Facebook, qui la publiera **tout seul à l'heure prévue**.

La partie **Instagram** part la prochaine fois que tu ouvres Claude après l'heure prévue
(dis « publie ce qui est en attente ») : l'API d'Instagram ne permet pas de programmer.
Les résultats et les liens des posts sont rangés dans `published/`.

## Mise en place (une seule fois)

### 1. Prérequis
- Une **Page Facebook**. La publication se fait sur une Page, pas sur un profil personnel.
- Un compte **Instagram professionnel** (Business ou Créateur) **relié à cette Page**.
  Pour le relier : Instagram → Paramètres → Compte → Partage vers d'autres apps, ou depuis la Page dans Meta Business Suite.

### 2. Créer ton application Meta (gratuit, environ 10 minutes)
1. Va sur https://developers.facebook.com → **Mes apps** → **Créer une app**.
2. Choisis le cas d'usage « Gérer tout sur votre Page » et le type **Business**.
3. Ajoute les produits **Facebook Login for Business** et **Instagram** (API Instagram « avec connexion Facebook »).
4. L'app peut rester en **mode développement** : tu publies seulement sur tes propres comptes, et tu en es l'administrateur.
   Aucune validation par Meta (« App Review ») n'est nécessaire.

### 3. Obtenir un jeton de Page qui n'expire pas
1. Ouvre l'**Explorateur de l'API Graph** : https://developers.facebook.com/tools/explorer
2. Choisis ton app et demande un **User Token** avec ces autorisations :
   `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic`,
   `instagram_content_publish`, `business_management`.
3. Ouvre l'**outil de débogage des jetons** (https://developers.facebook.com/tools/debug/accesstoken),
   puis clique sur **« Étendre le jeton d'accès »**. Tu obtiens un jeton utilisateur longue durée (60 jours).
4. Retourne dans l'Explorateur avec ce jeton longue durée et appelle `me/accounts`.
   Copie le `access_token` de ta Page. Ce jeton de Page **n'expire pas**.
5. **Ne colle pas ce jeton dans le chat.** Claude t'ouvrira un formulaire sécurisé pour l'enregistrer.
   Il sera gardé comme secret de ton environnement cloud et ne sera jamais écrit dans ce dépôt.

### 4. Vérification
Claude lance `python3 publications/publish.py check` : le script affiche le nom de ta Page et ton @Instagram.

## Limites
- **Instagram** : au moins une image (10 au maximum pour un carrousel), légende de 2 200 caractères au maximum,
  100 publications par 24 h via l'API.
- **Vidéos et Reels** : pas encore pris en charge par ce script (texte et images seulement pour l'instant).
- La publication part à l'heure prévue, à une ou deux minutes près.
