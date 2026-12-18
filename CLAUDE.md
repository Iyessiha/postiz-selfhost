# Instructions pour Claude : publier sur les réseaux de l'utilisateur

Ce dépôt sert à publier **sur les propres comptes de l'utilisateur** :
- sa Page Facebook ;
- son compte Instagram professionnel relié à cette Page.

La publication passe par l'API Graph de Meta, avec `publications/publish.py`.
Aucun serveur n'est nécessaire :
- **Facebook** : le post est confié à Facebook avec sa date (`schedule`), et Facebook le publie seul à l'heure prévue.
- **Instagram** : son API ne permet pas de programmer. Les posts Instagram sont publiés par `run`
  dès que l'utilisateur ouvre Claude après l'heure prévue.
  Les tâches programmées ne sont pas utilisées : l'abonnement de l'utilisateur n'a pas de crédits pour elles.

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

## Au début de chaque utilisation (après le clone)
Lance `python3 publications/publish.py run --dry-run`. Si des posts sont arrivés à échéance (le plus souvent
des posts Instagram), dis-le à l'utilisateur et publie-les avec `python3 publications/publish.py run`. Ils ont déjà
été validés par l'utilisateur au moment de leur programmation. Ensuite, commit et push.

## Quand l'utilisateur veut publier ou programmer un post
1. Rédige le texte (et `texte_instagram` si utile), puis **montre-le à l'utilisateur. Attends son accord avant de programmer.**
2. Pour la date : prends le fuseau de `config.json`. S'il vaut `A_DEFINIR`, demande-le et enregistre-le.
   Écris toujours `publier_le` en ISO 8601 **avec décalage**, ex. `2026-12-20T09:00:00+01:00`.
3. Mets les images dans `publications/media/`. Instagram exige au moins une image, 10 au maximum.
   Le script convertit les PNG en JPEG. Pour Instagram, garde un format d'image entre 4:5 et 1.91:1.
4. Crée le fichier `publications/posts/AAAA-MM-JJ-HHMM-sujet.json`, puis lance
   `python3 publications/publish.py validate`.
5. Lance `python3 publications/publish.py schedule` : la partie Facebook est confiée à Facebook. Il faut
   entre 10 minutes et 30 jours d'avance. Sinon, elle partira avec `run`.
6. Commit, puis `git push`.
7. Dis à l'utilisateur que Facebook publiera seul à l'heure prévue, et que la partie Instagram partira
   la prochaine fois qu'il ouvrira Claude après cette heure (« publie ce qui est en attente »).
8. Pour publier **tout de suite** : `python3 publications/publish.py run --post publications/posts/<fichier>`,
   puis commit et push du résultat.

## Autres commandes utiles
- `python3 publications/publish.py check` : vérifie le jeton, trouve la Page et l'Instagram, puis remplit `config.json`.
- `python3 publications/publish.py list` : liste les posts en attente.
- `python3 publications/publish.py run --dry-run` : montre ce qui serait publié, sans rien publier.
- Annuler un post : si `resultats.facebook.statut` vaut `programmé`, supprime d'abord le post chez Facebook
  avec un `DELETE` sur `https://graph.facebook.com/v24.0/<id>`. Supprime ensuite son fichier, puis commit et push.
