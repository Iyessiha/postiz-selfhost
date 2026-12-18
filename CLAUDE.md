# Instructions pour Claude : publier sur les réseaux de l'utilisateur

Ce dépôt sert à publier **sur les propres comptes de l'utilisateur** :
- sa Page Facebook ;
- son compte Instagram professionnel relié à cette Page.

La publication passe par l'API Graph de Meta, avec `publications/publish.py`.
Aucun serveur n'est nécessaire : ce sont des tâches programmées de Claude qui publient à l'heure prévue.
Le dossier racine contient aussi un kit Postiz auto-hébergé (`install.sh`, `GUIDE.md`), mis de côté pour plus tard.

Réponds à l'utilisateur en français.

## Comment ça marche
- `publications/posts/*.json` : posts en attente. Le format est dans `publications/posts/EXEMPLE.json.txt`.
- `publications/media/` : images des posts. Les chemins dans le JSON sont relatifs à `publications/`, ex. `media/promo.jpg`.
- `publications/published/` : posts terminés, avec `resultats`, liens et erreurs.
- `publications/config.json` : fuseau horaire de l'utilisateur, id de la Page et id Instagram. Rien de secret.
- **Le jeton de la Page n'est jamais dans le dépôt.** C'est un secret de l'environnement cloud pour
  l'hôte `graph.facebook.com`, que le proxy ajoute aux requêtes. Ne le demande jamais dans le chat.
  S'il manque (erreur 401, ou code 190), propose `request_credential`
  (hôte `graph.facebook.com`, type bearer).

## Quand l'utilisateur veut publier ou programmer un post
1. Rédige le texte (et `texte_instagram` si utile), puis **montre-le à l'utilisateur. Attends son accord avant de programmer.**
2. Pour la date : prends le fuseau de `config.json`. S'il vaut `A_DEFINIR`, demande-le et enregistre-le.
   Écris toujours `publier_le` en ISO 8601 **avec décalage**, ex. `2026-12-20T09:00:00+01:00`.
3. Mets les images dans `publications/media/`. Instagram exige au moins une image, 10 au maximum.
   Le script convertit les PNG en JPEG. Pour Instagram, garde un format d'image entre 4:5 et 1.91:1.
4. Crée le fichier `publications/posts/AAAA-MM-JJ-HHMM-sujet.json`, puis lance
   `python3 publications/publish.py validate`.
5. Commit, puis `git push`.
6. **Programme la publication** avec `create_trigger` :
   - `run_once_at` = la date du post ;
   - `create_new_session_on_fire: true` ;
   - `initiation: human_request` ;
   - nom : `Publier : <titre>` ;
   - prompt : le « Prompt de publication » ci-dessous, mot pour mot.

   Si une tâche existe déjà à la même heure (`list_triggers`), n'en crée pas une deuxième : elle publiera tous les posts dus.
7. Pour publier **tout de suite** : `python3 publications/publish.py run --post publications/posts/<fichier>`,
   puis commit et push du résultat.

## Prompt de publication (pour les tâches programmées)
```
Publie les posts programmés de l'utilisateur sur sa Page Facebook et son Instagram.
1. Ajoute le dépôt GitHub Iyessiha/postiz-selfhost à la session (add_repo), clone-le, puis va dans le dossier.
2. Lance : python3 publications/publish.py run
3. Commit et push les changements de publications/ (message : "publication : résultats du <date>").
   Si le push est refusé, fais git pull --rebase puis push à nouveau.
4. Résume en français ce qui a été publié (avec les liens) et les erreurs éventuelles.
Ne publie rien d'autre que ce que le script publie. Ne modifie pas le texte des posts.
```

## Autres commandes utiles
- `python3 publications/publish.py check` : vérifie le jeton, trouve la Page et l'Instagram, puis remplit `config.json`.
- `python3 publications/publish.py list` : liste les posts en attente.
- `python3 publications/publish.py run --dry-run` : montre ce qui serait publié, sans rien publier.
- Annuler un post programmé : supprime son fichier, puis commit et push. Si plus aucun post n'est prévu à cette heure-là,
  supprime aussi la tâche programmée correspondante (`delete_trigger`).
