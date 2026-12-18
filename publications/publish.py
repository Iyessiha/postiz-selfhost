#!/usr/bin/env python3
"""Publie les posts programmés sur ma Page Facebook et mon compte Instagram.

Les posts sont des fichiers JSON dans publications/posts/. Quand un post est
arrivé à échéance, il est publié via l'API Graph de Meta puis déplacé dans
publications/published/ avec le résultat.

Le jeton de la Page n'est jamais dans ce dépôt : le proxy de l'environnement
cloud de Claude l'ajoute aux requêtes vers graph.facebook.com. Hors de ce
cloud, on peut le donner dans la variable FB_PAGE_TOKEN.

Commandes :
  python3 publications/publish.py check              vérifie l'accès et trouve la Page et l'Instagram
  python3 publications/publish.py list               liste les posts en attente
  python3 publications/publish.py validate           vérifie les fichiers des posts
  python3 publications/publish.py schedule           confie à Facebook les posts Facebook à venir
  python3 publications/publish.py run [--dry-run]    publie les posts arrivés à échéance
  python3 publications/publish.py run --post FICHIER publie ce post tout de suite
"""

import argparse
import datetime as dt
import io
import json
import os
import shutil
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
POSTS = ROOT / "posts"
PUBLISHED = ROOT / "published"
CONFIG = ROOT / "config.json"

NETWORKS = ("facebook", "instagram")
MAX_ATTEMPTS = 3
IG_MAX_CAPTION = 2200
IG_MAX_IMAGES = 10
FB_SCHEDULE_MIN = dt.timedelta(minutes=12)   # Facebook exige au moins 10 min d'avance
FB_SCHEDULE_MAX = dt.timedelta(days=29)      # et au plus 30 jours


# ---------------------------------------------------------------- outils

def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    return {}


def save_config(cfg):
    CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def parse_when(value):
    """Date ISO 8601 avec fuseau obligatoire, ex. 2026-12-20T09:00:00+01:00."""
    when = dt.datetime.fromisoformat(value)
    if when.tzinfo is None:
        raise ValueError(f"'publier_le' doit avoir un fuseau horaire (ex. +01:00) : {value}")
    return when


def load_post(path):
    post = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    try:
        parse_when(post.get("publier_le", ""))
    except ValueError as e:
        problems.append(str(e) or "date 'publier_le' invalide")
    reseaux = post.get("reseaux") or []
    if not reseaux or any(r not in NETWORKS for r in reseaux):
        problems.append(f"'reseaux' doit contenir {NETWORKS}")
    images = post.get("images") or []
    for img in images:
        if not (ROOT / img).is_file():
            problems.append(f"image introuvable : publications/{img}")
    if "instagram" in reseaux:
        if not images:
            problems.append("Instagram exige au moins une image")
        if len(images) > IG_MAX_IMAGES:
            problems.append(f"Instagram : {IG_MAX_IMAGES} images au maximum")
        if len(caption_for(post, "instagram")) > IG_MAX_CAPTION:
            problems.append(f"Instagram : légende de plus de {IG_MAX_CAPTION} caractères")
    if not images and not post.get("texte"):
        problems.append("un post a besoin d'un texte ou d'une image")
    return post, problems


def caption_for(post, network):
    return post.get(f"texte_{network}") or post.get("texte") or ""


def pending_posts():
    return sorted(p for p in POSTS.glob("*.json"))


# ---------------------------------------------------------------- API Graph

class Graph:
    def __init__(self, cfg):
        self.base = (os.environ.get("GRAPH_BASE")  # pour les tests uniquement
                     or f"https://graph.facebook.com/{cfg.get('graph_version', 'v24.0')}")
        token = os.environ.get("FB_PAGE_TOKEN", "proxy-injected")
        self.s = requests.Session()
        self.s.headers["Authorization"] = f"Bearer {token}"

    def _call(self, method, path, **kw):
        for attempt in range(4):
            r = self.s.request(method, f"{self.base}/{path.lstrip('/')}", timeout=120, **kw)
            if r.status_code in (429, 500, 502, 503) and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            try:
                data = r.json()
            except ValueError:
                data = {"error": {"message": r.text[:300]}}
            if r.status_code >= 400 or "error" in data:
                err = data.get("error", {})
                raise RuntimeError(f"{method} {path} -> {r.status_code} : "
                                   f"{err.get('message', data)} (code {err.get('code')})")
            return data
        raise RuntimeError(f"{method} {path} : échec après plusieurs essais")

    def get(self, path, **params):
        return self._call("GET", path, params=params)

    def post(self, path, data=None, files=None):
        return self._call("POST", path, data=data, files=files)


def image_bytes(path):
    """Instagram n'accepte que le JPEG : on convertit les autres formats."""
    raw = path.read_bytes()
    if path.suffix.lower() in (".jpg", ".jpeg"):
        return raw, "image/jpeg", path.name
    try:
        from PIL import Image
    except ImportError:
        return raw, "application/octet-stream", path.name
    img = Image.open(io.BytesIO(raw)).convert("RGB")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92)
    return out.getvalue(), "image/jpeg", path.stem + ".jpg"


class Publisher:
    def __init__(self, graph, cfg):
        self.g = graph
        self.page = cfg.get("facebook_page_id")
        self.ig = cfg.get("instagram_user_id")
        self._uploaded = {}

    def upload_unpublished(self, rel, temporary=False):
        """Envoie l'image sur la Page sans la publier ; renvoie (id, URL publique)."""
        key = (rel, temporary)
        if key not in self._uploaded:
            data, mime, name = image_bytes(ROOT / rel)
            fields = {"published": "false"}
            if temporary:  # obligatoire pour une photo jointe à un post programmé
                fields["temporary"] = "true"
            res = self.g.post(f"{self.page}/photos", data=fields,
                              files={"source": (name, data, mime)})
            photo_id = res["id"]
            info = self.g.get(photo_id, fields="images")
            url = max(info["images"], key=lambda i: i.get("width", 0))["source"]
            self._uploaded[key] = (photo_id, url)
        return self._uploaded[key]

    def facebook(self, post, schedule_at=None):
        if not self.page:
            raise RuntimeError("facebook_page_id manquant dans config.json (lance 'check')")
        data = {"message": caption_for(post, "facebook")}
        if post.get("lien"):
            data["link"] = post["lien"]
        for i, rel in enumerate(post.get("images") or []):
            photo_id, _ = self.upload_unpublished(rel, temporary=schedule_at is not None)
            data[f"attached_media[{i}]"] = json.dumps({"media_fbid": photo_id})
        if schedule_at is not None:
            data["published"] = "false"
            data["scheduled_publish_time"] = str(int(schedule_at.timestamp()))
        res = self.g.post(f"{self.page}/feed", data=data)
        return {"id": res["id"], "url": f"https://www.facebook.com/{res['id']}"}

    def facebook_is_published(self, post_id):
        info = self.g.get(post_id, fields="is_published,permalink_url")
        return bool(info.get("is_published")), info.get("permalink_url")

    def _wait_container(self, cid):
        for _ in range(30):
            status = self.g.get(cid, fields="status_code").get("status_code")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram a refusé le média ({status})")
            time.sleep(4)
        raise RuntimeError("Instagram : média toujours en traitement après 2 minutes")

    def instagram(self, post):
        if not self.ig:
            raise RuntimeError("instagram_user_id manquant dans config.json (lance 'check')")
        images = post.get("images") or []
        caption = caption_for(post, "instagram")
        urls = [self.upload_unpublished(rel)[1] for rel in images]
        if len(urls) == 1:
            cid = self.g.post(f"{self.ig}/media", data={"image_url": urls[0], "caption": caption})["id"]
        else:
            children = []
            for url in urls:
                child = self.g.post(f"{self.ig}/media", data={"image_url": url, "is_carousel_item": "true"})["id"]
                self._wait_container(child)
                children.append(child)
            cid = self.g.post(f"{self.ig}/media", data={
                "media_type": "CAROUSEL", "children": ",".join(children), "caption": caption})["id"]
        self._wait_container(cid)
        media_id = self.g.post(f"{self.ig}/media_publish", data={"creation_id": cid})["id"]
        link = self.g.get(media_id, fields="permalink").get("permalink")
        return {"id": media_id, "url": link}


# ---------------------------------------------------------------- commandes

def cmd_check(args):
    cfg = load_config()
    g = Graph(cfg)
    me = g.get("me", fields="id,name,instagram_business_account{id,username}")
    cfg["facebook_page_id"] = me["id"]
    print(f"Page Facebook : {me.get('name')} (id {me['id']})")
    ig = me.get("instagram_business_account")
    if ig:
        cfg["instagram_user_id"] = ig["id"]
        print(f"Instagram : @{ig.get('username')} (id {ig['id']})")
    else:
        print("Instagram : aucun compte professionnel relié à cette Page")
    save_config(cfg)
    print("config.json mis à jour.")


def cmd_list(args):
    for path in pending_posts():
        post, problems = load_post(path)
        flag = "  ⚠ " + " ; ".join(problems) if problems else ""
        print(f"{post.get('publier_le')}  {','.join(post.get('reseaux') or [])}  {path.name}{flag}")


def cmd_validate(args):
    bad = 0
    for path in pending_posts():
        _, problems = load_post(path)
        for p in problems:
            print(f"{path.name} : {p}")
            bad += 1
    print("Tout est valide." if not bad else f"{bad} problème(s).")
    return 1 if bad else 0


def cmd_schedule(args):
    """Confie à Facebook les posts Facebook à venir : Facebook les publiera seul à l'heure prévue."""
    cfg = load_config()
    pub = Publisher(Graph(cfg), cfg)
    done = 0
    for path in pending_posts():
        post, problems = load_post(path)
        if problems or "facebook" not in post["reseaux"]:
            continue
        res = post.setdefault("resultats", {}).setdefault("facebook", {})
        if res.get("statut") in ("programmé", "publié"):
            continue
        when = parse_when(post["publier_le"])
        delay = when - now_utc()
        if not FB_SCHEDULE_MIN <= delay <= FB_SCHEDULE_MAX:
            print(f"{path.name} : trop proche ou trop lointain pour la programmation Facebook, "
                  f"il partira avec 'run'")
            continue
        if args.dry_run:
            print(f"[essai] programmerait {path.name} sur Facebook pour {when.isoformat()}")
            continue
        try:
            out = pub.facebook(post, schedule_at=when)
            res.update(statut="programmé", programme_le=now_utc().isoformat(timespec="seconds"), **out)
            res.pop("erreur", None)
            print(f"PROGRAMMÉ {path.name} -> Facebook publiera le {when.isoformat()}")
            done += 1
        except Exception as e:
            res.update(statut="erreur", erreur=str(e)[:500])
            print(f"ERREUR {path.name} -> programmation Facebook : {e}")
        path.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{done} post(s) programmé(s) chez Facebook.")
    return 0


def cmd_run(args):
    cfg = load_config()
    paths = [Path(args.post).resolve()] if args.post else pending_posts()
    due = []
    for path in paths:
        post, problems = load_post(path)
        if problems:
            print(f"IGNORÉ {path.name} : {' ; '.join(problems)}")
            continue
        if args.post or parse_when(post["publier_le"]) <= now_utc():
            due.append((path, post))
    if not due:
        print("Aucun post à publier maintenant.")
        return 0
    if args.dry_run:
        for path, post in due:
            print(f"[essai] publierait {path.name} sur {', '.join(post['reseaux'])}")
        return 0

    pub = Publisher(Graph(cfg), cfg)
    failures = 0
    for path, post in due:
        results = post.setdefault("resultats", {})
        for net in post["reseaux"]:
            res = results.setdefault(net, {})
            if res.get("statut") == "publié" or res.get("essais", 0) >= MAX_ATTEMPTS:
                continue
            if res.get("statut") == "programmé":  # Facebook s'en charge : on vérifie seulement
                try:
                    ok, link = pub.facebook_is_published(res["id"])
                except Exception as e:
                    print(f"ATTENTION {path.name} -> facebook : vérification impossible ({e})")
                    continue
                if ok:
                    res.update(statut="publié", url=link or res.get("url"))
                    print(f"OK {path.name} -> facebook (publié par Facebook) : {res['url']}")
                else:
                    print(f"EN COURS {path.name} -> facebook : pas encore publié par Facebook")
                continue
            res["essais"] = res.get("essais", 0) + 1
            try:
                out = getattr(pub, net)(post)
                res.update(statut="publié", le=now_utc().isoformat(timespec="seconds"), **out)
                res.pop("erreur", None)
                print(f"OK {path.name} -> {net} : {out.get('url')}")
            except Exception as e:  # on garde l'erreur dans le fichier du post
                res.update(statut="erreur", erreur=str(e)[:500])
                print(f"ERREUR {path.name} -> {net} : {e}")
                failures += 1
        finished = all(results.get(n, {}).get("statut") == "publié"
                       or results.get(n, {}).get("essais", 0) >= MAX_ATTEMPTS
                       for n in post["reseaux"])
        post["statut"] = "publié" if all(results[n].get("statut") == "publié"
                                         for n in post["reseaux"]) else ("échec" if finished else "en_attente")
        path.write_text(json.dumps(post, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if finished:
            PUBLISHED.mkdir(exist_ok=True)
            shutil.move(str(path), PUBLISHED / path.name)
    return 1 if failures else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    sub.add_parser("validate")
    run = sub.add_parser("run")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--post", help="publier ce fichier tout de suite, quelle que soit sa date")
    sch = sub.add_parser("schedule")
    sch.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    return {"check": cmd_check, "list": cmd_list, "validate": cmd_validate, "run": cmd_run,
            "schedule": cmd_schedule}[args.cmd](args) or 0


if __name__ == "__main__":
    sys.exit(main())
