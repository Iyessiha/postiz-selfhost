#!/bin/bash
# Installe Postiz auto-hébergé sur un serveur Ubuntu/Debian.
# Usage : sudo ./install.sh            (domaine gratuit <ip>.sslip.io)
#         sudo ./install.sh mon.domaine.com
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(id -u)" -ne 0 ]; then echo "Lance-le avec sudo : sudo ./install.sh"; exit 1; fi

# 1. Docker
if ! command -v docker >/dev/null 2>&1; then
  echo "==> Installation de Docker"
  curl -fsSL https://get.docker.com | sh
fi

# 2. Adresse publique
DOMAIN="${1:-}"
if [ -z "$DOMAIN" ]; then
  IP=$(curl -fsS4 https://api.ipify.org)
  DOMAIN="${IP//./-}.sslip.io"
fi
echo "==> Adresse de Postiz : https://$DOMAIN"

# 3. Fichier .env avec des secrets aléatoires (créé une seule fois)
if [ ! -f .env ]; then
  rnd() { openssl rand -hex "$1"; }
  cat > .env <<ENV
SITE_ADDRESS=$DOMAIN
PUBLIC_URL=https://$DOMAIN
JWT_SECRET=$(rnd 32)
POSTGRES_PASSWORD=$(rnd 16)
TEMPORAL_DB_PASSWORD=$(rnd 16)
DISABLE_REGISTRATION=false
POSTIZ_VERSION=latest
ENV
  chmod 600 .env
else
  echo "==> .env existe déjà, je le garde"
fi
[ -f social.env ] || { cp social.env.example social.env; chmod 600 social.env; }

# 4. Pare-feu (si ufw est présent)
if command -v ufw >/dev/null 2>&1; then
  ufw allow 22/tcp >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
fi

# 5. Démarrage
docker compose pull
docker compose up -d
echo
echo "Postiz démarre (2 à 3 minutes la première fois)."
echo "Ouvre https://$DOMAIN et crée ton compte."
echo "Ensuite, bloque les inscriptions : mets DISABLE_REGISTRATION=true dans .env puis 'docker compose up -d'."
