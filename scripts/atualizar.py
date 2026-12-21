#!/usr/bin/env python3
"""Atualiza data/jogos.json com detecção pública, sem login e sem resgate.

Uso:
    python3 scripts/atualizar.py [--saida data/jogos.json] [--dry-run]

O que faz (reaproveita a lógica de detecção do app local
resgate-jogos-gratis/app/detectors.py, código nosso, copiada e adaptada
para este repositório ser autossuficiente):

- Epic: listagem pública de promoções (locale pt-BR/country BR); só entra
  desconto de 100% vigente agora -> status "vigente", url oficial.
- Steam: destaques públicos filtrando -100%/R$ 0 (DLC filtrada pelo
  nome) -> status "vigente", url oficial, ends_at null (a fonte não
  informa o prazo; confirmar na página oficial).
- GOG/Prime/Ubisoft/Fanatical/itch.io: agregador público GamerPower
  (type=game) -> status "candidato", url do agregador, com nota para
  confirmar grátis/prazo/elegibilidade no Brasil na página oficial.
  Exceção: se o jogo já existia em jogos.json como "vigente" confirmado
  (ex.: giveaway GOG conferido na página oficial), o status, a url
  oficial e a nota existentes são preservados.

Regras:
- Nenhuma loja tem API oficial de resgate: isto é só detecção + aviso +
  link oficial de 1 clique. Sem conta, sem login, sem resgate, sem
  contornar captcha/2FA/bloqueio. O clique final é sempre do dono.
- ids estáveis no formato slug "loja-titulo"; detected_at original é
  preservado quando o jogo já existia.
- Jogo vencido (ends_at no passado) é REMOVIDO da lista — decisão
  documentada: o schema só tem status vigente|candidato, então não
  existe status "expirado" no arquivo publicado.
- Nunca entra preço != 0 nem free_to_keep != true.
- Se TODAS as fontes falharem (rede fora etc.), o JSON atual é mantido
  intacto e o script sai com erro claro (código != 0). Se só parte
  falhar, os itens atuais das lojas da fonte que falhou são mantidos
  (se não vencidos) e o aviso vai para stderr.
- Ritmo baixo, User-Agent identificado, timeout curto; rate limit ou
  bloqueio = erro registrado, nunca contorno.

Depois de atualizar, rode: python3 scripts/validar.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

UA = "RadarDeJogosGratis/0.1 (site publico; deteccao sem login)"
TIMEOUT = 20

EPIC_URL = ("https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
            "?locale=pt-BR&country=BR&allowCountries=BR")
STEAM_FEATURED_URL = "https://store.steampowered.com/api/featuredcategories?cc=br&l=portuguese"
GAMERPOWER_URL = "https://www.gamerpower.com/api/giveaways?platform=pc&type=game"

NOTA_CANDIDATO = ("Detectado via GamerPower (agregador): confirmar grátis, prazo e "
                  "elegibilidade no Brasil na página oficial antes de resgatar.")

# Fonte -> lojas que ela cobre (para preservar itens quando a fonte falha).
FONTES = {"epic": {"epic"}, "steam": {"steam"},
          "gamerpower": {"gog", "prime", "ubisoft", "fanatical", "itch"}}


def _fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # URLs fixas acima
        return json.loads(resp.read(2_000_000).decode("utf-8", "replace"))


def slug(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "jogo"


def limpar_titulo(titulo: str) -> str:
    """Tira sufixos do agregador: 'X (GOG) Giveaway' -> 'X'."""
    titulo = re.sub(r"\s*\([^)]*\)\s*Giveaway\s*$", "", titulo, flags=re.I)
    titulo = re.sub(r"\s+Giveaway\s*$", "", titulo, flags=re.I)
    return titulo.strip() or "Jogo gratuito"


def parse_epic(payload: dict, agora: datetime) -> list[dict]:
    games = []
    elements = (payload.get("data", {}).get("Catalog", {})
                .get("searchStore", {}).get("elements", []))
    for el in elements:
        promos = (el.get("promotions") or {}).get("promotionalOffers") or []
        for group in promos:
            for offer in group.get("promotionalOffers", []):
                try:
                    start = datetime.fromisoformat(
                        offer.get("startDate", "").replace("Z", "+00:00"))
                    end = datetime.fromisoformat(
                        offer.get("endDate", "").replace("Z", "+00:00"))
                except ValueError:
                    continue
                discount = (offer.get("discountSetting") or {}).get("discountPercentage")
                if discount != 0 or not (start <= agora <= end):
                    continue  # só 100% grátis e vigente agora
                mappings = ((el.get("catalogNs") or {}).get("mappings") or [])
                page_slug = (mappings[0].get("pageSlug") if mappings else None) \
                    or el.get("productSlug") or el.get("urlSlug")
                image = next((img.get("url") for img in el.get("keyImages") or []
                              if img.get("type") in ("OfferImageWide", "Thumbnail",
                                                     "DieselStoreFrontWide")), None)
                games.append({
                    "store": "epic", "title": el.get("title", "Jogo Epic"),
                    "url": (f"https://store.epicgames.com/pt-BR/p/{page_slug}"
                            if page_slug else "https://store.epicgames.com/pt-BR/free-games"),
                    "image": image, "ends_at": offer.get("endDate"),
                    "price_cents": 0, "free_to_keep": True,
                    "status": "vigente", "note": None,
                })
    return games


def parse_steam_featured(payload: dict) -> list[dict]:
    games, vistos = [], set()
    for category in payload.values():
        if not isinstance(category, dict):
            continue
        for item in category.get("items", []) or []:
            if item.get("discount_percent") == 100 and item.get("final_price") == 0 \
                    and "dlc" not in str(item.get("name", "")).lower() \
                    and item.get("id") not in vistos:
                vistos.add(item.get("id"))
                app_id = item.get("id")
                games.append({
                    "store": "steam", "title": item.get("name", "Jogo Steam"),
                    "url": f"https://store.steampowered.com/app/{app_id}/",
                    "image": item.get("header_image"), "ends_at": None,
                    "price_cents": 0, "free_to_keep": True, "status": "vigente",
                    "note": "Prazo não informado pela listagem pública: "
                            "confirmar na página oficial antes de resgatar.",
                })
    return games


_PLATFORM_MAP = {"gog": "gog", "ubisoft": "ubisoft", "itch.io": "itch",
                 "prime gaming": "prime", "amazon prime": "prime",
                 "fanatical": "fanatical"}
# Epic e Steam ficam fora do agregador: têm detector próprio e o
# agregador duplicava itens / trazia chave de terceiro como "Steam".


def parse_gamerpower(payload) -> list[dict]:
    games = []
    if not isinstance(payload, list):
        return games
    for item in payload:
        if str(item.get("type", "")).lower() != "game":
            continue
        platforms = str(item.get("platforms", "")).lower()
        store = next((sid for name, sid in _PLATFORM_MAP.items() if name in platforms), None)
        if store is None:
            continue
        end = item.get("end_date")
        games.append({
            "store": store, "title": limpar_titulo(item.get("title", "Jogo gratuito")),
            "url": item.get("open_giveaway_url") or item.get("gamerpower_url"),
            "image": item.get("image") or item.get("thumbnail"),
            "ends_at": None if end in (None, "N/A") else end.replace(" ", "T") + "Z",
            "price_cents": 0, "free_to_keep": True,
            "status": "candidato", "note": NOTA_CANDIDATO,
        })
    return games


def detectar(agora: datetime) -> tuple[list[dict], list[str], set[str]]:
    """Retorna (jogos, erros, fontes_que_falharam)."""
    detectores = (
        ("epic", lambda: parse_epic(_fetch_json(EPIC_URL), agora)),
        ("steam", lambda: parse_steam_featured(_fetch_json(STEAM_FEATURED_URL))),
        ("gamerpower", lambda: parse_gamerpower(_fetch_json(GAMERPOWER_URL))),
    )
    jogos, erros, falhas = [], [], set()
    for nome, detector in detectores:
        try:
            jogos.extend(detector())
        except Exception as exc:  # fonte fora/mudou: avisar, não contornar
            erros.append(f"{nome}: {type(exc).__name__}: {exc}")
            falhas.add(nome)
    return jogos, erros, falhas


def _parse_iso(valor):
    if not isinstance(valor, str):
        return None
    try:
        dt = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def montar(detectados, atuais, falhas, agora: datetime,
           encerrados: dict | None = None) -> list[dict]:
    """Mescla detecção com o arquivo atual: ids/detected_at estáveis,
    vigente confirmado preservado, vencido removido, preço != 0 fora.

    ``encerrados`` (id -> ends_at confirmado) é o estado local de jogos
    já vencidos: o agregador costuma informar só a data (fim do dia em
    UTC), então um giveaway que acabou às 14:00Z reapareceria como
    candidato até 23:59Z. Candidato cujo prazo cai até 24h depois do
    encerramento confirmado é a mesma oferta vencida e fica fora;
    giveaway novo do mesmo jogo (prazo bem posterior) entra normalmente,
    e detecção oficial "vigente" sempre vence o registro local."""
    encerrados = encerrados or {}
    atuais_por_id = {g["id"]: g for g in atuais if isinstance(g, dict) and g.get("id")}
    resultado: dict[str, dict] = {}

    def aceitar(jogo: dict) -> None:
        if jogo.get("price_cents") != 0 or jogo.get("free_to_keep") is not True:
            return
        fim = _parse_iso(jogo.get("ends_at"))
        if fim is not None and fim <= agora:
            return  # vencido: sai da lista (sem status "expirado" no schema)
        resultado[jogo["id"]] = jogo

    for det in detectados:
        if not det.get("url"):
            continue
        if det.get("price_cents") != 0 or det.get("free_to_keep") is not True:
            continue  # nunca entra pago nem temporário, mesmo se a fonte errar
        jid = f"{det['store']}-{slug(det['title'])}"
        anterior = atuais_por_id.get(jid, {})
        jogo = {
            "id": jid, "store": det["store"], "title": det["title"],
            "url": det["url"], "image": det.get("image"),
            "ends_at": det.get("ends_at"), "price_cents": 0,
            "free_to_keep": True, "status": det["status"],
            "note": det.get("note"),
            "detected_at": anterior.get("detected_at") or agora.isoformat(),
        }
        if det["status"] == "candidato" and jid in encerrados:
            fim_confirmado = _parse_iso(encerrados[jid])
            fim_detectado = _parse_iso(det.get("ends_at"))
            if fim_confirmado is not None and fim_confirmado <= agora and (
                    fim_detectado is None
                    or (fim_detectado - fim_confirmado).total_seconds() <= 86400):
                continue  # mesma oferta já encerrada; prazo do agregador é impreciso
        if anterior.get("status") == "vigente" and det["status"] == "candidato":
            # Já confirmado na página oficial: não rebaixa para candidato.
            # O prazo do agregador (ex.: fim do dia em UTC) nunca sobrescreve
            # o ends_at anterior confirmado; sem prazo anterior, usa o da
            # detecção (se já venceu, aceitar() remove o jogo da lista).
            jogo.update(status="vigente", url=anterior["url"],
                        note=anterior.get("note"),
                        ends_at=anterior.get("ends_at") or det.get("ends_at"))
        aceitar(jogo)

    # Fonte que falhou: mantém os itens atuais das lojas dela.
    lojas_preservadas = set().union(*(FONTES[f] for f in falhas)) if falhas else set()
    for jogo in atuais:
        if isinstance(jogo, dict) and jogo.get("store") in lojas_preservadas \
                and jogo.get("id") not in resultado:
            aceitar(dict(jogo))

    return sorted(resultado.values(),
                  key=lambda g: (g.get("ends_at") is None, g.get("ends_at") or "",
                                 g["title"].lower()))


def main(argv=None) -> int:
    raiz = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Atualiza data/jogos.json (sem login/resgate)")
    parser.add_argument("--saida", default=str(raiz / "data" / "jogos.json"))
    parser.add_argument("--dry-run", action="store_true",
                        help="mostra o resultado sem gravar")
    args = parser.parse_args(argv)
    agora = datetime.now(timezone.utc)

    atuais = []
    caminho = Path(args.saida)
    if caminho.exists():
        try:
            atuais = json.loads(caminho.read_text(encoding="utf-8")).get("games", [])
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERRO: {caminho} atual ilegível ({exc}); nada foi alterado.",
                  file=sys.stderr)
            return 1

    detectados, erros, falhas = detectar(agora)
    for erro in erros:
        print(f"AVISO: fonte falhou: {erro}", file=sys.stderr)
    if len(falhas) == len(FONTES):
        print("ERRO: todas as fontes falharam (rede?); jogos.json atual mantido.",
              file=sys.stderr)
        return 1

    # Estado local (fora do repositório, *.local.json no .gitignore):
    # jogos já encerrados, para o agregador não ressuscitar oferta vencida.
    caminho_encerrados = caminho.parent / "encerrados.local.json"
    encerrados = {}
    if caminho_encerrados.exists():
        try:
            encerrados = json.loads(
                caminho_encerrados.read_text(encoding="utf-8"))
            if not isinstance(encerrados, dict):
                encerrados = {}
        except (OSError, json.JSONDecodeError):
            encerrados = {}  # estado local ilegível não trava a atualização
    for jogo in atuais:
        if isinstance(jogo, dict) and jogo.get("id"):
            fim = _parse_iso(jogo.get("ends_at"))
            if fim is not None and fim <= agora:
                encerrados[jogo["id"]] = jogo["ends_at"]
    encerrados = {jid: fim for jid, fim in encerrados.items()
                   if (_parse_iso(fim) is not None
                       and (agora - _parse_iso(fim)).days <= 30)}

    games = montar(detectados, atuais, falhas, agora, encerrados)
    saida = {"generated_at": agora.strftime("%Y-%m-%dT%H:%M:%SZ"), "games": games}
    texto = json.dumps(saida, ensure_ascii=False, indent=2) + "\n"
    if args.dry_run:
        print(texto)
        return 0
    tmp = caminho.with_suffix(".json.tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, caminho)  # troca atômica: nunca deixa JSON pela metade
    caminho_encerrados.write_text(
        json.dumps(encerrados, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8")
    vigentes = sum(1 for g in games if g["status"] == "vigente")
    print(f"OK: {len(games)} jogo(s) ({vigentes} vigente(s), "
          f"{len(games) - vigentes} candidato(s)) em {caminho}")
    print("Confira com: python3 scripts/validar.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
