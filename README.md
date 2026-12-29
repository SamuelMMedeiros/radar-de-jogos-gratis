# Radar de Jogos Grátis

Site estático que acompanha jogos **gratuitos para ficar**
(free-to-keep, preço zero de verdade) nas principais lojas de PC e
mostra, para cada um, o prazo para pegar antes que a oferta acabe.
Jogo **vigente** aponta para a página oficial de resgate na loja;
jogo **candidato** (ainda a confirmar) aponta para o agregador de
ofertas (GamerPower), não direto para a loja.

## Como funciona

1. **Detecção automática** — um script confere as fontes públicas das
   lojas/agregador e monta a base de dados do site (`data/`), só com
   ofertas de preço zero para ficar na biblioteca. Jogo grátis para
   jogar por tempo limitado (free weekend) e free-to-play permanente
   não entram como resgate.
2. **Link conforme o status** — card de jogo vigente aponta para a
   página oficial da oferta na loja; card de candidato aponta para o
   agregador (GamerPower) e a oferta precisa ser confirmada na loja
   oficial antes do resgate. O site não embute checkout, não pede
   login e não guarda senha de ninguém.
3. **Clique final de quem é dono da conta** — o resgate é concluído na
   loja, pela pessoa dona da conta, conferindo se o total está
   **R$ 0,00** antes de confirmar. Não há resgate automático total:
   nenhuma loja oferece API oficial para isso, e várias vedam
   automação de conta nos termos de uso.

## Lojas acompanhadas e nível real de cada uma

| Loja | Nível |
| --- | --- |
| Epic Games Store | Detecção automática da oferta gratuita da semana |
| Steam | Detecção automática de ofertas gratuitas para ficar |
| GOG | Detecção de giveaways via agregador de ofertas (candidato a confirmar; vigente só após conferência na página oficial) |
| Prime Gaming | Via agregador de ofertas; resgate exige assinatura Prime ativa e login na conta |
| Ubisoft Connect | Via agregador de ofertas; giveaways são esporádicos |
| Fanatical | Via agregador de ofertas; geralmente entrega chave para ativar em outra loja |
| itch.io | Via agregador de ofertas; muitos itens são de desenvolvedores independentes |

"Detecção automática" significa achar e listar a oferta — não resgatar
sozinho; onde a detecção é via agregador, o item entra como candidato
a confirmar. Em todas as lojas, o passo final é manual, no site oficial.

## Como atualizar os dados

```bash
python3 scripts/atualizar.py   # busca as ofertas atuais e regrava data/
python3 scripts/validar.py     # confere a base antes de publicar
```

Só publique com o validador verde. Se a atualização não mudar nada,
não há o que publicar. O desenho da checagem periódica (ainda não
ativada) está em `docs/atualizacao-e-avisos.md`.

## Como publicar

- O código mora no GitHub, na branch `main`.
- O Netlify faz deploy automático a cada push na `main`, publicando a
  raiz do repositório, sem etapa de build (`netlify.toml`).
- Assets CSS/JS são versionados no HTML (`?v=...`) e servidos sem
  cache longo, para o celular nunca misturar HTML novo com CSS/JS
  antigo.
- Como a raiz é publicada, `docs/` e `scripts/` também ficam
  acessíveis pela URL: nenhum segredo pode morar neste repositório.

## Contas das lojas: em aberto

As contas das lojas **ainda não foram conectadas** e isso é de
propósito por enquanto:

- Não existe campo de senha neste site, nem haverá coleta de senha,
  token ou cookie de sessão.
- Quando as contas forem ligadas, o login será feito só no site
  oficial de cada loja, com 2FA/captcha resolvidos pela pessoa dona
  da conta, presente na hora.
- O papel do Radar continua sendo detectar, avisar e apontar o link
  (oficial nos vigentes; do agregador nos candidatos a confirmar);
  o clique final de resgate é sempre manual, na loja.
- O passo a passo por loja está em `docs/atualizacao-e-avisos.md`.

## Segurança

- CSP estrita sem script/style inline; a única abertura é imagem via
  HTTPS, para as capas vindas do CDN das lojas/agregador.
- HSTS, `nosniff`, anti-iframe, `Referrer-Policy` e
  `Permissions-Policy` restritiva em `netlify.toml`.
- Nenhum segredo no repositório e nenhuma coleta de senha — ver
  `SECURITY.md`.

## Limites honestos

- **Sem resgate 100% automático.** Sem API oficial de resgate e com
  termos que vedam automação de conta, o desenho é detecção + aviso +
  link (oficial nos vigentes; do agregador nos candidatos), com o
  clique final manual na loja e pausa em captcha/2FA.
- **Fonte pública pode atrasar ou falhar.** Se uma loja mudar a página
  ou a fonte cair, a oferta pode demorar a aparecer ou sumir da lista
  antes da hora. O prazo exibido é o da fonte na última checagem;
  confira na loja antes de contar com ele.
- **Preço zero se confere na loja.** Se o total no carrinho/checkout
  não for R$ 0,00, pare e não confirme — a oferta pode ter acabado ou
  ser de outra edição.
- **Elegibilidade varia.** Região, assinatura ativa (Prime), conta
  vinculada e limite de chaves (Fanatical) podem impedir um resgate
  mesmo com a oferta listada.

## Link direto por jogo (29/12/2026)

- Padrão: `https://radar-de-jogos-gratis.netlify.app/?jogo=<id>` (o `id`
  é o campo `id` do jogo em `data/jogos.json`). Ao abrir, a página rola
  até o card daquele jogo e o destaca; candidato continua declarado
  "a confirmar" e encerrado continua encerrado.
- O botão **Compartilhar** de cada card já manda esse link direto (com
  `utm_source=compartilhar&utm_medium=share`).
- Jogo que saiu da lista: a página avisa e mostra as listas normais.
  O link nunca resgata sozinho — o clique final é manual, na loja.
