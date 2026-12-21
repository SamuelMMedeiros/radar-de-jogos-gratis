# Atualização periódica, avisos e conexão das contas

Documento de desenho. **Nada aqui está ativado**: o cron descrito é uma
proposta para aprovação, e as contas das lojas seguem em aberto até a
sessão de conexão com a pessoa dona das contas presente.

## Cron proposto (não ativar sem aprovação)

- **Frequência:** checagem a cada 6 horas.
- **O que roda:** `scripts/atualizar.py` e, em seguida,
  `scripts/validar.py`. Se o validador falhar, nada é publicado e o
  erro fica registrado para revisão — nunca publicar base quebrada.
- **Publicação:** push na `main` **só se os dados mudarem** e **só com
  aprovação no cartão** a cada publicação. Sem mudança, sem push e sem
  aviso. O Netlify faz o deploy automático a partir da `main`.
- **Aviso no WhatsApp:** só em dois casos —
  1. jogo novo entrou na lista;
  2. jogo da lista vence em menos de 24 horas.
- **Sem repetição:** cada jogo gera no máximo um aviso de novidade e
  um de vencimento. O estado do que já foi avisado fica fora do
  repositório público (arquivo local de estado, coberto pelo
  `.gitignore`), para a mesma oferta não avisar de novo a cada rodada.
- **Silêncio é o padrão:** rodada sem novidade e sem vencimento
  próximo não manda mensagem nenhuma.

### O que ainda falta decidir

- [ ] Aprovar a frequência de 6 horas (ou ajustar: mais espaçado à
      noite? mais frequente em dia de troca de oferta da Epic?).
- [ ] Confirmar o canal e o formato do aviso no WhatsApp (um jogo por
      mensagem ou resumo da rodada?).
- [ ] Definir onde fica o estado local de "já avisado" e por quanto
      tempo ele é guardado.
- [ ] Definir o que fazer se uma fonte falhar várias rodadas seguidas
      (avisar da falha ou só registrar?).
- [ ] Confirmar que toda publicação continua pedindo aprovação no
      cartão, mesmo sendo só atualização de dados.

## Conexão das contas — passo a passo (na sessão de conexão das contas)

Regras que valem para **todas** as lojas, sem exceção:

1. **Login só no site oficial da loja**, digitando o endereço ou pelo
   aplicativo oficial — nunca por link recebido em mensagem, e nunca
   em página deste site (aqui não existe campo de senha).
2. **2FA e captcha com a pessoa dona da conta presente.** Ninguém
   digita código de verificação por ela, e nenhum código é guardado.
3. **Nenhuma senha, token ou cookie é copiado** para este
   repositório, para arquivo de estado ou para conversa.
4. **Na hora de resgatar, conferir o total:** se não estiver
   **R$ 0,00**, parar e não confirmar.
5. **Depois de cada loja, marcar o status** (conectada / pendente /
   pulada e por quê) no registro local — sem dado de login junto.

### Epic Games Store

1. Entrar no site oficial da Epic e fazer login na conta.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Abrir a oferta gratuita atual a partir do link do Radar e conferir
   se é a mesma edição e se o total está R$ 0,00.
4. Confirmar o resgate e verificar se o jogo entrou na biblioteca.
5. Marcar o status da Epic no registro local.

### Steam

1. Entrar no site oficial da Steam (ou no cliente oficial) e fazer
   login.
2. Resolver Steam Guard/2FA com a pessoa dona presente.
3. Se houver oferta gratuita para ficar, abrir pelo link do Radar e
   conferir preço R$ 0,00 antes de adicionar à conta — atenção para
   não confundir com free weekend (grátis só por alguns dias).
4. Confirmar e verificar na biblioteca.
5. Marcar o status da Steam no registro local.

### GOG

1. Entrar no site oficial da GOG e fazer login.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Se houver giveaway ativo, abrir pelo link do Radar, conferir
   R$ 0,00 e resgatar para a biblioteca da conta.
4. Marcar o status da GOG no registro local.

### Prime Gaming

1. Entrar no site oficial do Prime Gaming e fazer login com a conta
   que tem a assinatura Prime ativa.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Conferir quais resgates estão disponíveis e o prazo de cada um;
   alguns entregam código para ativar em outra loja — guardar o
   código só na conta, nunca neste repositório.
4. Resgatar só o que estiver incluído na assinatura, sem compra
   adicional; se pedir pagamento, parar.
5. Marcar o status do Prime Gaming no registro local (incluindo se a
   assinatura está ativa ou não).

### Ubisoft Connect

1. Entrar no site oficial da Ubisoft e fazer login.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Giveaway aqui é esporádico: se houver um ativo, abrir pelo link do
   Radar, conferir R$ 0,00 e resgatar para a conta.
4. Marcar o status da Ubisoft no registro local.

### Fanatical

1. Entrar no site oficial da Fanatical e fazer login.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Ofertas gratuitas aqui costumam ser chave para ativar em outra
   loja e podem exigir conta vinculada ou ter estoque limitado.
   Conferir as condições na página oficial antes de pegar a chave.
4. Se o total não estiver R$ 0,00, parar. Chave resgatada fica só na
   conta — nunca neste repositório.
5. Marcar o status da Fanatical no registro local.

### itch.io

1. Entrar no site oficial do itch.io e fazer login.
2. Resolver 2FA/captcha se aparecer, com a pessoa dona presente.
3. Itens gratuitos aqui são de desenvolvedores independentes: abrir
   pelo link do Radar, conferir se é gratuito para ficar (e não só
   "pague quanto quiser" com preço sugerido) e adicionar à conta.
4. Se pedir pagamento, parar — ou decidir na hora, como compra
   consciente, fora do fluxo de resgate gratuito.
5. Marcar o status do itch.io no registro local.

## Depois da sessão

- Atualizar o registro local com o status de cada loja.
- Se alguma loja ficou pendente, anotar o motivo (2FA, assinatura,
  captcha, conta a recuperar) e combinar a retomada — sem tentar
  contornar verificação nenhuma.
- O Radar segue igual: detecta, avisa e aponta o link (oficial nos
  vigentes; do agregador nos candidatos a confirmar); o
  clique final de resgate continua manual, com total R$ 0,00
  conferido na loja.
