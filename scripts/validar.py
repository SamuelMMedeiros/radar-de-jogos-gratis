#!/usr/bin/env python3
"""Valida data/jogos.json e data/lojas.json do Radar de Jogos Grátis.

Uso:
    python3 scripts/validar.py [--agora 2026-12-21T12:00:00Z]
                               [--jogos data/jogos.json] [--lojas data/lojas.json]

Sem rede, só biblioteca padrão. Sai com código != 0 e mensagens claras
quando reprova. Regras que reprovam:

- jogo "vigente" OU "candidato" com ends_at no passado (comparado a
  agora em UTC; --agora permite teste determinístico);
- price_cents != 0 ou free_to_keep != true (só entra grátis para manter);
- url fora dos domínios oficiais DA PRÓPRIA loja (mapa loja->domínios:
  jogo steam com URL da epic reprova; www.gamerpower.com, o agregador,
  só é aceito na url de status "candidato", nunca em vigente);
- login_url fora dos domínios oficiais da própria loja (gamerpower
  nunca vale como login);
- id ausente ou duplicado (jogos e lojas);
- loja desconhecida (fora de epic/steam/gog/prime/ubisoft/fanatical/itch
  ou ausente em lojas.json) e loja obrigatória faltando em lojas.json;
- image fora de https (ou não-nula inválida);
- connection fora de nao_conectada/conectada/sessao_expirada;
- campos obrigatórios ausentes/com tipo errado, status fora de
  vigente|candidato, datas ISO inválidas, login_url fora de https ou
  fora do domínio oficial da própria loja.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

LOJAS_CONHECIDAS = ("epic", "steam", "gog", "prime", "ubisoft", "fanatical", "itch")
STATUS_VALIDOS = ("vigente", "candidato")
CONNECTIONS_VALIDAS = ("nao_conectada", "conectada", "sessao_expirada")

# Mapa loja -> domínios oficiais da PRÓPRIA loja. Vale para a url do
# jogo e para o login_url da loja: domínio de outra loja reprova.
DOMINIOS_POR_LOJA = {
    "epic": {"store.epicgames.com"},
    "steam": {"store.steampowered.com"},
    "gog": {"www.gog.com", "gog.com"},
    "prime": {"gaming.amazon.com", "www.amazon.com.br"},
    "ubisoft": {"store.ubisoft.com", "www.ubisoft.com"},
    "fanatical": {"www.fanatical.com"},
    "itch": {"itch.io"},
}
DOMINIO_AGREGADOR = "www.gamerpower.com"  # só url de candidato; nunca login/vigente

CAMPOS_JOGO = ("id", "store", "title", "url", "image", "ends_at",
               "price_cents", "free_to_keep", "status", "note", "detected_at")
CAMPOS_LOJA = ("id", "name", "automation", "connection", "login_url",
               "how", "requirements")


def parse_iso(valor):
    """ISO 8601 -> datetime ciente de fuso (UTC se não vier fuso). None se inválido."""
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        dt = datetime.fromisoformat(valor.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _host_da_loja(host: str, store, *, login: bool = False) -> bool:
    """Host é domínio oficial da própria loja? Para a url do jogo itch,
    páginas autor.itch.io/jogo também valem; login itch, só itch.io."""
    if host in DOMINIOS_POR_LOJA.get(store, set()):
        return True
    if store == "itch" and not login and host.endswith(".itch.io"):
        return True
    return False


def _host_permitido(host: str, store, status) -> bool:
    if _host_da_loja(host, store):
        return True
    if host == DOMINIO_AGREGADOR and status == "candidato":
        return True
    return False


def validar_jogos(dados, agora: datetime, ids_lojas=None) -> list[str]:
    erros: list[str] = []
    if not isinstance(dados, dict):
        return ["jogos.json: raiz deve ser um objeto {generated_at, games}"]
    if parse_iso(dados.get("generated_at")) is None:
        erros.append("jogos.json: generated_at ausente ou não é ISO 8601 válido")
    games = dados.get("games")
    if not isinstance(games, list):
        return erros + ["jogos.json: 'games' deve ser uma lista"]

    vistos: set[str] = set()
    for i, jogo in enumerate(games):
        rotulo = f"games[{i}]"
        if not isinstance(jogo, dict):
            erros.append(f"{rotulo}: deve ser um objeto")
            continue
        if isinstance(jogo.get("id"), str) and jogo["id"].strip():
            rotulo = f"jogo '{jogo['id']}'"
        for campo in CAMPOS_JOGO:
            if campo not in jogo:
                erros.append(f"{rotulo}: campo obrigatório ausente: {campo}")

        jid = jogo.get("id")
        if not isinstance(jid, str) or not jid.strip():
            erros.append(f"{rotulo}: id ausente ou vazio")
        elif jid in vistos:
            erros.append(f"{rotulo}: id duplicado: {jid}")
        else:
            vistos.add(jid)

        store = jogo.get("store")
        if store not in LOJAS_CONHECIDAS:
            erros.append(f"{rotulo}: loja desconhecida: {store!r}")
        elif ids_lojas is not None and store not in ids_lojas:
            erros.append(f"{rotulo}: loja '{store}' não está em lojas.json")

        if not isinstance(jogo.get("title"), str) or not jogo["title"].strip():
            erros.append(f"{rotulo}: title ausente ou vazio")

        status = jogo.get("status")
        if status not in STATUS_VALIDOS:
            erros.append(f"{rotulo}: status inválido: {status!r} "
                         f"(esperado {'|'.join(STATUS_VALIDOS)})")

        if jogo.get("price_cents") != 0 or isinstance(jogo.get("price_cents"), bool):
            erros.append(f"{rotulo}: price_cents deve ser 0, veio {jogo.get('price_cents')!r}")
        if jogo.get("free_to_keep") is not True:
            erros.append(f"{rotulo}: free_to_keep deve ser true, veio {jogo.get('free_to_keep')!r}")

        url = jogo.get("url")
        parsed = urlparse(url) if isinstance(url, str) else None
        if parsed is None or parsed.scheme != "https" or not parsed.hostname:
            erros.append(f"{rotulo}: url deve ser https válida, veio {url!r}")
        elif not _host_permitido(parsed.hostname.lower(), store, status):
            extra = (" (gamerpower.com só vale para candidato)"
                     if parsed.hostname.lower() == DOMINIO_AGREGADOR else "")
            erros.append(f"{rotulo}: url fora dos domínios permitidos "
                         f"para a loja {store!r}: {parsed.hostname}{extra}")

        image = jogo.get("image")
        if image is not None:
            img = urlparse(image) if isinstance(image, str) else None
            if img is None or img.scheme != "https" or not img.hostname:
                erros.append(f"{rotulo}: image deve ser null ou URL https, veio {image!r}")

        ends_at = jogo.get("ends_at")
        if ends_at is not None:
            fim = parse_iso(ends_at)
            if fim is None:
                erros.append(f"{rotulo}: ends_at não é ISO 8601 válido: {ends_at!r}")
            elif status in STATUS_VALIDOS and fim <= agora:
                erros.append(f"{rotulo}: {status} mas ends_at {ends_at} já passou "
                             f"(agora {agora.isoformat()}) — remova o jogo da lista")

        if parse_iso(jogo.get("detected_at")) is None:
            erros.append(f"{rotulo}: detected_at ausente ou não é ISO 8601 válido")
        if jogo.get("note") is not None and not isinstance(jogo.get("note"), str):
            erros.append(f"{rotulo}: note deve ser texto ou null")
    return erros


def validar_lojas(dados) -> list[str]:
    erros: list[str] = []
    if not isinstance(dados, dict) or not isinstance(dados.get("stores"), list):
        return ["lojas.json: raiz deve ser um objeto {stores: [...]}"]
    vistos: set[str] = set()
    for i, loja in enumerate(dados["stores"]):
        rotulo = f"stores[{i}]"
        if not isinstance(loja, dict):
            erros.append(f"{rotulo}: deve ser um objeto")
            continue
        if isinstance(loja.get("id"), str) and loja["id"].strip():
            rotulo = f"loja '{loja['id']}'"
        for campo in CAMPOS_LOJA:
            if campo not in loja:
                erros.append(f"{rotulo}: campo obrigatório ausente: {campo}")
        lid = loja.get("id")
        if not isinstance(lid, str) or not lid.strip():
            erros.append(f"{rotulo}: id ausente ou vazio")
        elif lid in vistos:
            erros.append(f"{rotulo}: id duplicado: {lid}")
        else:
            vistos.add(lid)
            if lid not in LOJAS_CONHECIDAS:
                erros.append(f"{rotulo}: loja desconhecida: {lid!r}")
        for campo in ("name", "automation", "how", "requirements"):
            if not isinstance(loja.get(campo), str) or not loja[campo].strip():
                erros.append(f"{rotulo}: {campo} ausente ou vazio")
        if loja.get("connection") not in CONNECTIONS_VALIDAS:
            erros.append(f"{rotulo}: connection inválida: {loja.get('connection')!r} "
                         f"(esperado {'|'.join(CONNECTIONS_VALIDAS)})")
        login_url = loja.get("login_url")
        if login_url is not None:
            parsed = urlparse(login_url) if isinstance(login_url, str) else None
            if parsed is None or parsed.scheme != "https" or not parsed.hostname:
                erros.append(f"{rotulo}: login_url deve ser null ou URL https, "
                             f"veio {login_url!r}")
            elif not _host_da_loja(parsed.hostname.lower(), lid, login=True):
                extra = (" (gamerpower.com é agregador, nunca login)"
                         if parsed.hostname.lower() == DOMINIO_AGREGADOR else "")
                erros.append(f"{rotulo}: login_url fora do domínio oficial "
                             f"da própria loja: {parsed.hostname}{extra}")
    for obrigatoria in LOJAS_CONHECIDAS:
        if obrigatoria not in vistos:
            erros.append(f"lojas.json: loja obrigatória faltando: {obrigatoria}")
    return erros


def main(argv=None) -> int:
    raiz = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Valida data/jogos.json e data/lojas.json")
    parser.add_argument("--agora", help="ISO 8601 para comparar ends_at (padrão: agora UTC)")
    parser.add_argument("--jogos", default=str(raiz / "data" / "jogos.json"))
    parser.add_argument("--lojas", default=str(raiz / "data" / "lojas.json"))
    args = parser.parse_args(argv)

    agora = parse_iso(args.agora) if args.agora else datetime.now(timezone.utc)
    if agora is None:
        print(f"ERRO: --agora não é ISO 8601 válido: {args.agora!r}", file=sys.stderr)
        return 2

    erros: list[str] = []
    dados_jogos = dados_lojas = None
    for caminho, nome in ((args.jogos, "jogos"), (args.lojas, "lojas")):
        try:
            with open(caminho, encoding="utf-8") as fh:
                if nome == "jogos":
                    dados_jogos = json.load(fh)
                else:
                    dados_lojas = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            erros.append(f"{caminho}: não deu para ler/parsear JSON: {exc}")

    ids_lojas = None
    if dados_lojas is not None:
        erros += validar_lojas(dados_lojas)
        if isinstance(dados_lojas, dict) and isinstance(dados_lojas.get("stores"), list):
            ids_lojas = {s.get("id") for s in dados_lojas["stores"] if isinstance(s, dict)}
    if dados_jogos is not None:
        erros += validar_jogos(dados_jogos, agora, ids_lojas)

    if erros:
        print(f"REPROVADO ({len(erros)} problema(s)):", file=sys.stderr)
        for erro in erros:
            print(f"  - {erro}", file=sys.stderr)
        return 1
    total = len(dados_jogos.get("games", [])) if isinstance(dados_jogos, dict) else 0
    print(f"OK: jogos.json ({total} jogo(s)) e lojas.json válidos "
          f"(agora={agora.isoformat()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
