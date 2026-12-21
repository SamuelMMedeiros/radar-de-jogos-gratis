# Segurança

- **Nenhum segredo neste repositório.** O site é publicado a partir da
  raiz, então todo arquivo versionado fica acessível pela URL pública —
  inclusive `docs/` e `scripts/`. Senha, chave, token, cookie de sessão
  e dado pessoal nunca entram aqui (ver `.gitignore`).
- **Sem coleta de senha.** O Radar de Jogos Grátis não tem campo de
  senha, não pede login das lojas e não guarda credencial de ninguém.
  Login, 2FA e captcha acontecem só no site oficial de cada loja, com a
  pessoa dona da conta presente.
- **Sem promessa de resgate automático total.** O site detecta ofertas
  gratuitas para ficar (free-to-keep) e aponta para a página oficial
  nos vigentes e para o agregador nos candidatos a confirmar;
  o clique final de resgate é sempre de quem é dono da conta.

## Como reportar um problema

Abra uma issue no repositório do projeto descrevendo o problema, a
página afetada e como reproduzir — sem colar senha, token ou dado
pessoal na issue. Se o problema envolver uma conta de loja, troque a
senha e revise as sessões direto no site oficial daquela loja.
