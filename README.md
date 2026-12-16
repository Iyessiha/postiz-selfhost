# Postiz auto-hébergé : guide d'installation

Postiz est un outil open source pour planifier et publier sur plus de 28 réseaux sociaux.
Ce kit l'installe sur **ton propre serveur**, avec HTTPS automatique.
Le logiciel est gratuit, tu ne paies que le serveur, voire rien du tout avec Oracle.

Kit testé le 16/12/2026 avec Postiz v1.47.0.

---

## 1. Choisir un serveur (au moins 4 Go de RAM)

Postiz fait tourner 7 services : l'application, deux bases PostgreSQL, Redis, Temporal,
Elasticsearch et Caddy. Il lui faut **au moins 4 Go de RAM** et **30 Go de disque**.

| Option | Prix | Remarque |
|---|---|---|
| **Oracle Cloud « Always Free »** (ARM Ampere, jusqu'à 4 cœurs / 24 Go) | **0 €** | Gratuit à vie, mais une carte bancaire est demandée à l'inscription et les machines gratuites sont parfois indisponibles selon la région. Postiz fonctionne sur ARM. |
| Hetzner CAX21 / CX32 (4 cœurs, 8 Go) | environ 7 € par mois | Le plus simple et le plus fiable. |
| OVH, Contabo, autre VPS 4 Go ou plus | environ 5 à 10 € par mois | Tout VPS Ubuntu 22.04 ou 24.04 convient. |

Système conseillé : **Ubuntu 24.04**. Ouvre les ports **22, 80 et 443**.
Sur Oracle, il faut aussi ajouter des « Ingress Rules » 80 et 443 dans le réseau (VCN)
**et** ouvrir ces ports dans le pare-feu du serveur.

## 2. Installer (5 minutes)

Connecte-toi au serveur en SSH, puis :

```bash
git clone <URL-DE-CE-DEPOT> postiz-selfhost   # ou copie le dossier avec scp
cd postiz-selfhost
sudo ./install.sh                    # adresse gratuite automatique : 1-2-3-4.sslip.io
# ou
sudo ./install.sh postiz.mondomaine.com   # si tu as un domaine qui pointe vers le serveur
```

Le script fait quatre choses :
1. il installe Docker si besoin ;
2. il génère des mots de passe aléatoires dans `.env` ;
3. il ouvre les ports dans le pare-feu ;
4. il démarre Postiz.

Le premier démarrage prend 2 à 3 minutes. Le téléchargement fait environ 10 Go.

**Adresse sans domaine** : `sslip.io` transforme l'adresse IP du serveur en nom de domaine
(`51-15-20-30.sslip.io`). Le certificat HTTPS est donc obtenu automatiquement et gratuitement.
Plus tard, tu pourras passer à ton propre domaine : change `SITE_ADDRESS` et `PUBLIC_URL`
dans `.env`, puis lance `docker compose up -d`. Il faudra alors mettre à jour les adresses de retour (callback)
chez chaque réseau social.

## 3. Créer ton compte puis fermer les inscriptions

1. Ouvre `https://TON-ADRESSE` et crée ton compte avec ton e-mail et un mot de passe.
2. **Important** : bloque ensuite les inscriptions pour que personne d'autre ne puisse en créer.
   ```bash
   sed -i 's/DISABLE_REGISTRATION=false/DISABLE_REGISTRATION=true/' .env
   docker compose up -d
   ```

## 4. Connecter tes réseaux sociaux

En auto-hébergé, il faut créer **ta propre application développeur** chez chaque réseau.
C'est gratuit. Ensuite, tu reportes ses clés dans `social.env`, puis tu lances `docker compose up -d`.

Adresse de retour (callback / redirect URI) à déclarer chez chaque réseau :

```
https://TON-ADRESSE/integrations/social/<reseau>
```

| Réseau | Où créer l'application | `<reseau>` dans l'adresse de retour | Clés dans social.env |
|---|---|---|---|
| Facebook + Instagram | developers.facebook.com → Créer une app (type Business) | `facebook` et `instagram` | FACEBOOK_APP_ID / SECRET |
| Threads | même app Meta, produit « Threads » | `threads` | THREADS_APP_ID / SECRET |
| TikTok | developers.tiktok.com → Manage apps | `tiktok` | TIKTOK_CLIENT_ID / SECRET |
| LinkedIn | linkedin.com/developers/apps | `linkedin` et `linkedin-page` | LINKEDIN_CLIENT_ID / SECRET |
| YouTube | console.cloud.google.com → API YouTube Data v3 + identifiants OAuth | `youtube` | YOUTUBE_CLIENT_ID / SECRET |
| X / Twitter | developer.x.com | `x` | X_API_KEY / SECRET |
| Pinterest | developers.pinterest.com | `pinterest` | PINTEREST_CLIENT_ID / SECRET |

Quelques points importants :
- **Publier sur tes propres comptes seulement** : l'app peut rester en mode « développement ».
  Ajoute ton propre compte comme administrateur ou testeur de l'app. Aucune validation
  (« App Review ») n'est nécessaire.
- Instagram doit être un compte **Professionnel** (Business ou Créateur) relié à une page Facebook.
- Documentation officielle de chaque réseau : https://docs.postiz.com/providers

Ensuite, dans Postiz, clique sur **« Add Channel »** et choisis le réseau.

## 5. Piloter Postiz depuis Claude (outil `postiz`)

Dans Postiz : **Settings → Public API**, puis copie la clé API.
L'outil se configure avec deux variables :

```bash
export POSTIZ_API_URL=https://TON-ADRESSE/api
export POSTIZ_API_KEY=ta-cle-api
postiz auth:status
postiz integrations:list
```

Ne colle jamais la clé dans une conversation. Enregistre-la plutôt comme secret
de ton environnement cloud Claude.

## 6. Entretien

```bash
cd postiz-selfhost
docker compose ps                 # état des services
docker compose logs -f postiz     # journaux
docker compose pull && docker compose up -d   # mise à jour de Postiz
```

**Sauvegarde de la base** (à programmer, par exemple chaque nuit avec cron) :
```bash
docker exec postiz-postgres pg_dump -U postiz postiz | gzip > backup-$(date +%F).sql.gz
```
Les fichiers envoyés (images, vidéos) sont dans le volume Docker `postiz-selfhost_postiz-uploads`.

## Fichiers du kit

| Fichier | Rôle |
|---|---|
| `install.sh` | installation en une commande |
| `docker-compose.yml` | les 7 services (Postiz + bases + Temporal + Caddy) |
| `Caddyfile` | HTTPS automatique |
| `social.env.example` | modèle des clés des réseaux sociaux (copié en `social.env`) |
| `dynamicconfig/` | configuration de Temporal |
| `.env` | créé par install.sh, contient les mots de passe, **ne jamais le partager** |
