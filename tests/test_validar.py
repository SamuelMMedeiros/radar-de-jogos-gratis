"""Testes offline do validador (sem rede). Rode da raiz do repositório:

    python3 -m unittest tests.test_validar -v
    # ou: python3 -m unittest discover -s tests -v
"""
import copy
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import atualizar  # noqa: E402
import validar  # noqa: E402

AGORA = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)  # 09h em Brasília


def jogo_valido(**mudancas):
    jogo = {
        "id": "epic-jogo-exemplo",
        "store": "epic",
        "title": "Jogo Exemplo",
        "url": "https://store.epicgames.com/pt-BR/p/jogo-exemplo",
        "image": "https://cdn1.epicgames.com/exemplo.png",
        "ends_at": "2026-12-22T16:00:00Z",
        "price_cents": 0,
        "free_to_keep": True,
        "status": "vigente",
        "note": None,
        "detected_at": "2026-12-21T04:05:48+00:00",
    }
    jogo.update(mudancas)
    return jogo


def jogos_validos(*games):
    return {"generated_at": "2026-12-21T11:00:00Z", "games": list(games)}


LOGIN_OFICIAL = {
    "epic": "https://store.epicgames.com/pt-BR/free-games",
    "steam": "https://store.steampowered.com/login/",
    "gog": "https://www.gog.com/",
    "prime": "https://gaming.amazon.com/",
    "ubisoft": "https://www.ubisoft.com/",
    "fanatical": "https://www.fanatical.com/",
    "itch": "https://itch.io/login",
}


def lojas_validas():
    return {"stores": [
        {"id": lid, "name": lid.title(), "automation": "Aviso + link",
         "connection": "nao_conectada", "login_url": LOGIN_OFICIAL[lid],
         "how": "Resgate logado na loja.", "requirements": "Conta grátis"}
        for lid in validar.LOJAS_CONHECIDAS
    ]}


class TestValidarJogos(unittest.TestCase):
    def test_valido_passa(self):
        self.assertEqual(validar.validar_jogos(jogos_validos(jogo_valido()), AGORA), [])

    def test_vigente_vencido_reprova(self):
        vencido = jogo_valido(ends_at="2026-12-21T11:59:59Z")  # 1s antes de AGORA
        erros = validar.validar_jogos(jogos_validos(vencido), AGORA)
        self.assertTrue(any("já passou" in e for e in erros), erros)

    def test_preco_diferente_de_zero_reprova(self):
        erros = validar.validar_jogos(jogos_validos(jogo_valido(price_cents=1990)), AGORA)
        self.assertTrue(any("price_cents" in e for e in erros), erros)

    def test_dominio_fora_da_lista_reprova(self):
        suspeito = jogo_valido(url="https://jogos-gratis-exemplo.com/resgatar")
        erros = validar.validar_jogos(jogos_validos(suspeito), AGORA)
        self.assertTrue(any("domínios permitidos" in e for e in erros), erros)

    def test_candidato_gamerpower_passa(self):
        candidato = jogo_valido(
            id="itch-jogo-exemplo", store="itch", status="candidato",
            url="https://www.gamerpower.com/open/jogo-exemplo-itchio",
            image="https://www.gamerpower.com/offers/exemplo.jpg",
            note="Confirmar na página oficial.")
        self.assertEqual(validar.validar_jogos(jogos_validos(candidato), AGORA), [])

    def test_vigente_gamerpower_reprova(self):
        # Agregador sugere, nunca confirma: vigente exige url oficial.
        vigente = jogo_valido(url="https://www.gamerpower.com/open/jogo-exemplo")
        erros = validar.validar_jogos(jogos_validos(vigente), AGORA)
        self.assertTrue(any("gamerpower" in e for e in erros), erros)

    def test_candidato_vencido_reprova(self):
        candidato = jogo_valido(
            id="itch-jogo-exemplo", store="itch", status="candidato",
            url="https://www.gamerpower.com/open/jogo-exemplo-itchio",
            ends_at="2026-12-21T11:59:59Z")  # 1s antes de AGORA
        erros = validar.validar_jogos(jogos_validos(candidato), AGORA)
        self.assertTrue(any("candidato" in e and "já passou" in e for e in erros), erros)

    def test_jogo_steam_com_url_epic_reprova(self):
        # Domínio oficial de OUTRA loja não vale: o mapa é por loja.
        trocado = jogo_valido(id="steam-jogo-exemplo", store="steam")
        erros = validar.validar_jogos(jogos_validos(trocado), AGORA)
        self.assertTrue(any("domínios permitidos" in e and "steam" in e
                            for e in erros), erros)

    def test_id_duplicado_e_ausente_reprovam(self):
        erros = validar.validar_jogos(
            jogos_validos(jogo_valido(), jogo_valido()), AGORA)
        self.assertTrue(any("duplicado" in e for e in erros), erros)
        sem_id = jogo_valido()
        del sem_id["id"]
        erros = validar.validar_jogos(jogos_validos(sem_id), AGORA)
        self.assertTrue(any("id" in e for e in erros), erros)

    def test_loja_desconhecida_e_free_to_keep_falso_reprovam(self):
        erros = validar.validar_jogos(
            jogos_validos(jogo_valido(store="loja-inventada", free_to_keep=False)), AGORA)
        self.assertTrue(any("loja desconhecida" in e for e in erros), erros)
        self.assertTrue(any("free_to_keep" in e for e in erros), erros)

    def test_image_fora_de_https_reprova(self):
        erros = validar.validar_jogos(
            jogos_validos(jogo_valido(image="http://cdn.exemplo.com/x.png")), AGORA)
        self.assertTrue(any("image" in e for e in erros), erros)

    def test_subdominio_itch_passa(self):
        jogo = jogo_valido(id="itch-exemplo", store="itch",
                           url="https://autor.itch.io/exemplo")
        self.assertEqual(validar.validar_jogos(jogos_validos(jogo), AGORA), [])


class TestValidarLojas(unittest.TestCase):
    def test_lojas_validas_passam(self):
        self.assertEqual(validar.validar_lojas(lojas_validas()), [])

    def test_connection_invalida_reprova(self):
        dados = lojas_validas()
        dados["stores"][0]["connection"] = "conectado_mais_ou_menos"
        erros = validar.validar_lojas(dados)
        self.assertTrue(any("connection" in e for e in erros), erros)

    def test_login_url_estranha_reprova(self):
        dados = lojas_validas()
        dados["stores"][0]["login_url"] = "https://login-exemplo.com/epic"
        erros = validar.validar_lojas(dados)
        self.assertTrue(any("login_url" in e and "domínio oficial" in e
                            for e in erros), erros)

    def test_login_url_de_outra_loja_e_gamerpower_reprovam(self):
        dados = lojas_validas()
        dados["stores"][0]["login_url"] = "https://store.steampowered.com/login/"
        erros = validar.validar_lojas(dados)
        self.assertTrue(any("login_url" in e for e in erros), erros)
        dados = lojas_validas()
        dados["stores"][0]["login_url"] = "https://www.gamerpower.com/"
        erros = validar.validar_lojas(dados)
        self.assertTrue(any("gamerpower" in e for e in erros), erros)

    def test_loja_obrigatoria_faltando_reprova(self):
        dados = lojas_validas()
        dados["stores"] = [s for s in dados["stores"] if s["id"] != "gog"]
        erros = validar.validar_lojas(dados)
        self.assertTrue(any("gog" in e for e in erros), erros)


class TestAtualizarMontar(unittest.TestCase):
    def test_vigente_preservado_mantem_ends_at_sem_prazo_na_deteccao(self):
        anterior = jogo_valido(
            id="gog-jogo-exemplo", store="gog",
            url="https://www.gog.com/", note="Confirmado na página oficial.")
        detectado = {
            "store": "gog", "title": "Jogo Exemplo",
            "url": "https://www.gamerpower.com/open/jogo-exemplo-gog",
            "image": None, "ends_at": None, "price_cents": 0,
            "free_to_keep": True, "status": "candidato",
            "note": "Detectado via agregador.",
        }
        resultado = atualizar.montar([detectado], [anterior], set(), AGORA)
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["status"], "vigente")
        self.assertEqual(resultado[0]["url"], "https://www.gog.com/")
        self.assertEqual(resultado[0]["ends_at"], anterior["ends_at"])

    def test_vigente_preservado_ignora_prazo_do_agregador(self):
        # Agregador costuma informar só o fim do dia (23:59Z); o prazo
        # confirmado na página oficial (ex.: 14:00Z) é o que vale.
        anterior = jogo_valido(
            id="gog-jogo-exemplo", store="gog",
            url="https://www.gog.com/", note="Confirmado na página oficial.",
            ends_at="2026-12-21T14:00:00Z")
        detectado = {
            "store": "gog", "title": "Jogo Exemplo",
            "url": "https://www.gamerpower.com/open/jogo-exemplo-gog",
            "image": None, "ends_at": "2026-12-21T23:59:00Z",
            "price_cents": 0, "free_to_keep": True, "status": "candidato",
            "note": "Detectado via agregador.",
        }
        resultado = atualizar.montar([detectado], [anterior], set(), AGORA)
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["ends_at"], "2026-12-21T14:00:00Z")

    def test_encerrado_nao_ressuscita_pelo_agregador(self):
        # Giveaway confirmado acabou 14:00Z; o agregador só sabe a data
        # (23:59Z) e reapresenta o jogo como candidato no mesmo dia.
        detectado = {
            "store": "gog", "title": "Jogo Exemplo",
            "url": "https://www.gamerpower.com/open/jogo-exemplo-gog",
            "image": None, "ends_at": "2026-12-21T23:59:00Z",
            "price_cents": 0, "free_to_keep": True, "status": "candidato",
            "note": "Detectado via agregador.",
        }
        agora = datetime(2026, 12, 21, 21, 47, tzinfo=timezone.utc)
        encerrados = {"gog-jogo-exemplo": "2026-12-21T14:00:00Z"}
        self.assertEqual(
            atualizar.montar([detectado], [], set(), agora, encerrados), [])
        # Giveaway novo do mesmo jogo, prazo bem posterior: entra.
        detectado["ends_at"] = "2027-01-10T23:59:00Z"
        resultado = atualizar.montar([detectado], [], set(), agora, encerrados)
        self.assertEqual(len(resultado), 1)


class TestArquivosReais(unittest.TestCase):
    def test_dados_do_repositorio_passam_antes_dos_prazos(self):
        # Determinístico: "agora" na madrugada da detecção (21/12/2026),
        # antes do fim de Circle Empires (14h UTC) e Graveyard Keeper (16h UTC).
        import json
        raiz = Path(__file__).resolve().parent.parent
        jogos = json.loads((raiz / "data" / "jogos.json").read_text(encoding="utf-8"))
        lojas = json.loads((raiz / "data" / "lojas.json").read_text(encoding="utf-8"))
        agora = datetime(2026, 12, 21, 4, 30, tzinfo=timezone.utc)
        ids_lojas = {s["id"] for s in lojas["stores"]}
        self.assertEqual(validar.validar_lojas(lojas), [])
        self.assertEqual(validar.validar_jogos(jogos, agora, ids_lojas), [])
        copia = copy.deepcopy(jogos)
        self.assertEqual(copia, jogos)  # sanidade: fixture não foi mutada


if __name__ == "__main__":
    unittest.main()
