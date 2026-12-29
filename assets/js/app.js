"use strict";

/* Radar de Jogos Grátis — front estático.
   Todos os dados externos entram via textContent/createElement (sem innerHTML),
   e só links https são aceitos. Histórico fica só neste aparelho (localStorage). */

const CHAVE_ACOES = "radar-de-jogos-gratis:acoes:v1";
const FUSO = "America/Sao_Paulo";
const UM_DIA_MS = 24 * 60 * 60 * 1000;

const NOMES_LOJAS = {
  epic: "Epic Games Store",
  steam: "Steam",
  gog: "GOG",
  prime: "Prime Gaming",
  ubisoft: "Ubisoft Connect",
  fanatical: "Fanatical",
  itch: "itch.io",
};

const ROTULOS_ACAO = {
  resgatado: "Resgatado",
  "ja-tinha": "Já tinha",
  ignorado: "Ignorado",
};

const estado = {
  jogos: [],
  lojas: [],
  filtroLoja: "todas",
  busca: "",
  acoes: carregarAcoes(),
  dadosOk: false,
  lojasOk: false,
};

const el = {
  heroMeta: document.getElementById("hero-meta"),
  busca: document.getElementById("busca"),
  filtros: document.getElementById("filtros-loja"),
  contagem: document.getElementById("resultado-contagem"),
  anuncio: document.getElementById("anuncio"),
  statusBox: document.getElementById("status-box"),
  vigentes: document.getElementById("lista-vigentes"),
  candidatos: document.getElementById("lista-candidatos"),
  encerrados: document.getElementById("lista-encerrados"),
  historico: document.getElementById("lista-historico"),
  lojas: document.getElementById("lista-lojas"),
  contas: document.getElementById("lista-contas"),
  rodapeAtualizacao: document.getElementById("rodape-atualizacao"),
};

/* ---------- Utilidades ---------- */

function criar(tag, classe, texto) {
  const elemento = document.createElement(tag);
  if (classe) elemento.className = classe;
  if (texto != null) elemento.textContent = String(texto);
  return elemento;
}

function textoSeguro(valor) {
  if (typeof valor === "string") return valor.trim();
  if (typeof valor === "number" && Number.isFinite(valor)) return String(valor);
  return "";
}

function urlHttpsSegura(valor) {
  const texto = textoSeguro(valor);
  if (!texto) return null;
  try {
    const url = new URL(texto);
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function normalizar(texto) {
  return String(texto || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

function nomeLoja(id) {
  const loja = estado.lojas.find((item) => item.id === id);
  if (loja && textoSeguro(loja.name)) return textoSeguro(loja.name);
  return NOMES_LOJAS[id] || textoSeguro(id) || "Loja";
}

const formatoData = new Intl.DateTimeFormat("pt-BR", {
  timeZone: FUSO,
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

function formatarData(iso) {
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return "";
  return formatoData.format(data).replace(",", " às");
}

function formatarPreco(centavos) {
  if (typeof centavos !== "number" || !Number.isFinite(centavos)) return "";
  return (centavos / 100).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
}

function textoContagem(fimMs, agoraMs) {
  const restante = fimMs - agoraMs;
  if (restante <= 0) return "prazo encerrado";
  const totalSegundos = Math.floor(restante / 1000);
  const dias = Math.floor(totalSegundos / 86400);
  const horas = Math.floor((totalSegundos % 86400) / 3600);
  const minutos = Math.floor((totalSegundos % 3600) / 60);
  const segundos = totalSegundos % 60;
  const dois = (n) => String(n).padStart(2, "0");
  if (dias >= 1) return `faltam ${dias}d ${dois(horas)}h ${dois(minutos)}m`;
  if (horas >= 1) return `faltam ${horas}h ${dois(minutos)}m ${dois(segundos)}s`;
  if (minutos >= 1) return `faltam ${minutos}m ${dois(segundos)}s`;
  return `faltam ${segundos}s`;
}

/* ---------- Histórico no aparelho ---------- */

function carregarAcoes() {
  try {
    const bruto = window.localStorage.getItem(CHAVE_ACOES);
    if (!bruto) return {};
    const dados = JSON.parse(bruto);
    if (!dados || typeof dados !== "object" || Array.isArray(dados)) return {};
    const limpo = {};
    for (const [id, registro] of Object.entries(dados)) {
      if (registro && typeof registro === "object" && ROTULOS_ACAO[registro.acao]) {
        limpo[id] = {
          acao: registro.acao,
          titulo: textoSeguro(registro.titulo),
          loja: textoSeguro(registro.loja),
          em: textoSeguro(registro.em),
        };
      }
    }
    return limpo;
  } catch {
    return {};
  }
}

function salvarAcoes() {
  try {
    window.localStorage.setItem(CHAVE_ACOES, JSON.stringify(estado.acoes));
  } catch {
    /* Sem armazenamento disponível: a marcação vale só nesta visita. */
  }
}

function focarTitulo(id) {
  const titulo = document.getElementById(id);
  if (titulo) titulo.focus({ preventScroll: false });
}

function marcarJogo(jogo, acao) {
  estado.acoes[jogo.id] = {
    acao,
    titulo: textoSeguro(jogo.title) || "Jogo sem título",
    loja: nomeLoja(jogo.store),
    em: new Date().toISOString(),
  };
  salvarAcoes();
  renderizarListas();
  renderizarHistorico();
  anunciar(`"${estado.acoes[jogo.id].titulo}" marcado como ${ROTULOS_ACAO[acao].toLowerCase()} e movido para o seu histórico.`);
  focarTitulo("titulo-historico");
}

function desfazerMarcacao(id) {
  const registro = estado.acoes[id];
  const jogo = estado.jogos.find((item) => item.id === id);
  delete estado.acoes[id];
  salvarAcoes();
  renderizarListas();
  renderizarHistorico();
  if (registro) anunciar(`Marcação de "${registro.titulo}" desfeita. O jogo voltou para a lista.`);
  // Destino conforme o status/prazo atual do jogo (se ainda estiver nos dados).
  if (!jogo) focarTitulo("titulo-historico");
  else if (estaEncerrado(jogo, Date.now())) focarTitulo("titulo-encerrados");
  else if (jogo.status === "candidato") focarTitulo("titulo-candidatos");
  else focarTitulo("titulo-vigentes");
}

function anunciar(mensagem) {
  // Região aria própria, separada da contagem de resultados.
  if (el.anuncio) el.anuncio.textContent = mensagem;
}

function estaEncerrado(jogo, agoraMs) {
  const fimMs = jogo.ends_at ? new Date(jogo.ends_at).getTime() : NaN;
  return Number.isFinite(fimMs) && fimMs <= agoraMs;
}

/* ---------- Lembrete de calendário (antes de vencer) ----------
   Tudo no navegador: o botão baixa um arquivo .ics com alarme 2h antes
   do fim da oferta e o link ao lado abre o Google Agenda já preenchido.
   Sem conta, sem servidor e sem dado pessoal saindo daqui. */

const DUAS_HORAS_MS = 2 * 60 * 60 * 1000;

function dataUtcIcs(ms) {
  return new Date(ms).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

function escaparIcs(texto) {
  return String(texto || "")
    .replace(/\\/g, "\\\\")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,")
    .replace(/\r\n|\r|\n/g, "\\n");
}

// Linhas do .ics têm no máximo 75 octetos; continuação começa com espaço.
function dobrarLinhaIcs(linha) {
  const codificador = new TextEncoder();
  if (codificador.encode(linha).length <= 75) return linha;
  const partes = [];
  let atual = "";
  let bytesAtual = 0;
  for (const caractere of linha) {
    const bytes = codificador.encode(caractere).length;
    const limite = partes.length === 0 ? 75 : 74;
    if (bytesAtual + bytes > limite) {
      partes.push(atual);
      atual = caractere;
      bytesAtual = bytes;
    } else {
      atual += caractere;
      bytesAtual += bytes;
    }
  }
  partes.push(atual);
  return partes.join("\r\n ");
}

function montarIcs(jogo, fimMs, agoraMs) {
  const titulo = textoSeguro(jogo.title) || "Jogo sem título";
  const loja = nomeLoja(jogo.store);
  const link = urlHttpsSegura(jogo.url) || "";
  const candidato = jogo.status === "candidato";
  // Alarme 2h antes; se faltar menos que isso, avisa quase já.
  const minutosRestantes = Math.floor((fimMs - agoraMs) / 60000);
  const alarmeMin = Math.max(1, Math.min(120, minutosRestantes - 1));
  const descricao = [
    candidato
      ? `"${titulo}" é candidato a jogo grátis na ${loja} (a confirmar): confira se está R$ 0,00 e se fica na sua conta antes de concluir.`
      : `Resgatar "${titulo}" grátis na ${loja} antes de vencer. Confira se está R$ 0,00 antes de concluir.`,
    `Prazo final: ${formatarData(jogo.ends_at)} (horário de Brasília).`,
    link ? `Link: ${link}` : "",
    "Lembrete criado pelo Radar de Jogos Grátis.",
  ]
    .filter(Boolean)
    .join("\n");
  const linhas = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Radar de Jogos Gratis//Lembrete//PT-BR",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `UID:${textoSeguro(jogo.id) || "jogo"}-${fimMs}@radar-de-jogos-gratis`,
    `DTSTAMP:${dataUtcIcs(agoraMs)}`,
    `DTSTART:${dataUtcIcs(fimMs)}`,
    `DTEND:${dataUtcIcs(fimMs + 15 * 60 * 1000)}`,
    `SUMMARY:${escaparIcs(`Resgatar ${titulo} grátis — vence em 2h (${loja})`)}`,
    `DESCRIPTION:${escaparIcs(descricao)}`,
    ...(link ? [`URL:${link}`] : []),
    "BEGIN:VALARM",
    "ACTION:DISPLAY",
    `DESCRIPTION:${escaparIcs(`"${titulo}" grátis na ${loja} vence em 2h. Resgate agora para ficar na sua conta.`)}`,
    `TRIGGER:-PT${alarmeMin}M`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  return linhas.map(dobrarLinhaIcs).join("\r\n") + "\r\n";
}

function baixarIcs(jogo, fimMs) {
  const agoraMs = Date.now();
  const conteudo = montarIcs(jogo, fimMs, agoraMs);
  const blob = new Blob([conteudo], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const nomeArquivo =
    normalizar(textoSeguro(jogo.title)).replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "jogo";
  link.href = url;
  link.download = `lembrete-${nomeArquivo}.ics`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 4000);
  anunciar(
    `Lembrete de "${textoSeguro(jogo.title) || "jogo"}" baixado. Abra o arquivo para adicionar ao seu calendário; o alarme toca 2h antes do prazo.`
  );
}

function urlGoogleAgenda(jogo, fimMs, agoraMs) {
  const titulo = textoSeguro(jogo.title) || "Jogo sem título";
  const loja = nomeLoja(jogo.store);
  const link = urlHttpsSegura(jogo.url) || "";
  // Bloco visível nas 2h finais (ou a partir de agora, se já estiver nelas).
  const inicioMs = Math.max(fimMs - DUAS_HORAS_MS, agoraMs + 60 * 1000);
  const detalhes = [
    jogo.status === "candidato"
      ? `Candidato a jogo grátis na ${loja} (a confirmar): confira se está R$ 0,00 e se fica na sua conta.`
      : `Resgatar grátis na ${loja} antes de vencer. Confira se está R$ 0,00 antes de concluir.`,
    `Prazo final: ${formatarData(jogo.ends_at)} (horário de Brasília).`,
    link,
    "Lembrete criado pelo Radar de Jogos Grátis.",
  ]
    .filter(Boolean)
    .join("\n");
  const parametros = new URLSearchParams({
    action: "TEMPLATE",
    text: `Resgatar ${titulo} grátis — vence em 2h (${loja})`,
    dates: `${dataUtcIcs(inicioMs)}/${dataUtcIcs(fimMs)}`,
    details: detalhes,
  });
  return `https://calendar.google.com/calendar/render?${parametros.toString()}`;
}

function montarLembrete(jogo, fimMs, agoraMs) {
  const bloco = criar("div", "lembrete");
  const titulo = textoSeguro(jogo.title) || "jogo";

  const botao = criar("button", "botao-lembrete", "🔔 Lembrar antes de vencer");
  botao.type = "button";
  botao.setAttribute(
    "aria-label",
    `Baixar lembrete de calendário para resgatar ${titulo}, com alarme 2 horas antes do prazo`
  );
  botao.addEventListener("click", () => baixarIcs(jogo, fimMs));
  bloco.appendChild(botao);

  const google = criar("a", "link-google-agenda", "ou adicionar no Google Agenda");
  google.href = urlGoogleAgenda(jogo, fimMs, agoraMs);
  google.target = "_blank";
  google.rel = "noopener noreferrer";
  google.setAttribute(
    "aria-label",
    `Adicionar lembrete de ${titulo} no Google Agenda, nas 2 horas finais do prazo (abre em nova aba)`
  );
  bloco.appendChild(google);
  return bloco;
}

/* ---------- Cards de jogo ---------- */

function capaFallback(titulo) {
  const capa = criar("div", "capa-fallback");
  capa.setAttribute("aria-hidden", "true");
  const inicial = (textoSeguro(titulo).charAt(0) || "J").toUpperCase();
  capa.appendChild(criar("span", null, inicial));
  return capa;
}

function montarCapa(jogo) {
  const capa = criar("div", "capa");
  const imagemUrl = urlHttpsSegura(jogo.image);
  if (!imagemUrl) {
    capa.appendChild(capaFallback(jogo.title));
    return capa;
  }
  const img = document.createElement("img");
  img.src = imagemUrl;
  img.alt = `Capa de ${textoSeguro(jogo.title) || "jogo"}`;
  img.loading = "lazy";
  img.referrerPolicy = "no-referrer";
  img.addEventListener("error", () => {
    img.replaceWith(capaFallback(jogo.title));
  });
  capa.appendChild(img);
  return capa;
}

function montarCardJogo(jogo, agoraMs) {
  const candidato = jogo.status === "candidato";
  const fimMs = jogo.ends_at ? new Date(jogo.ends_at).getTime() : NaN;
  const temPrazo = Number.isFinite(fimMs);
  const encerrado = temPrazo && fimMs <= agoraMs;
  const urgente = temPrazo && !encerrado && fimMs - agoraMs < UM_DIA_MS;

  const card = criar("article", candidato ? "card card-candidato" : "card");
  // Link direto ?jogo=<id> encontra e destaca este card (ver aplicarLinkDireto).
  card.dataset.jogoId = textoSeguro(jogo.id);
  card.tabIndex = -1;
  card.appendChild(montarCapa(jogo));

  const corpo = criar("div", "card-corpo");

  const selos = criar("div", "selos");
  selos.appendChild(criar("span", "selo selo-loja", nomeLoja(jogo.store)));
  if (jogo.free_to_keep === true) {
    selos.appendChild(criar("span", "selo selo-gratis", "Fica na sua conta"));
  }
  if (candidato) {
    selos.appendChild(criar("span", "selo selo-candidato", "A confirmar"));
  }
  if (urgente) {
    selos.appendChild(criar("span", "selo selo-urgente", "Termina em menos de 24h"));
  }
  if (encerrado) {
    selos.appendChild(criar("span", "selo selo-encerrado", "Prazo encerrado"));
  }
  corpo.appendChild(selos);

  corpo.appendChild(criar("h3", "card-titulo", textoSeguro(jogo.title) || "Jogo sem título"));

  if (temPrazo) {
    const meta = criar("p", "card-meta");
    meta.appendChild(document.createTextNode(`Até ${formatarData(jogo.ends_at)} (horário de Brasília) · `));
    const contagem = criar("span", urgente ? "contagem contagem-urgente" : "contagem", textoContagem(fimMs, agoraMs));
    contagem.dataset.fim = String(fimMs);
    contagem.setAttribute("aria-label", `Tempo restante: ${textoContagem(fimMs, agoraMs)}`);
    meta.appendChild(contagem);
    corpo.appendChild(meta);
  } else {
    corpo.appendChild(criar("p", "card-meta", "Prazo não informado pela fonte — confira na loja."));
  }

  const preco = formatarPreco(jogo.price_cents);
  if (preco) {
    const linhaPreco = criar("p", "card-preco");
    if (jogo.price_cents === 0) {
      const zero = criar("span", "preco-zero", "Grátis — R$ 0,00");
      linhaPreco.appendChild(zero);
      linhaPreco.appendChild(document.createTextNode(" na detecção"));
    } else {
      linhaPreco.textContent = `Preço detectado: ${preco}`;
    }
    corpo.appendChild(linhaPreco);
  }

  if (candidato) {
    corpo.appendChild(criar("p", "card-nota", "Candidato ainda não confirmado: o botão leva ao agregador de ofertas, não direto à loja oficial. Só conclua se a loja mostrar R$ 0,00 e que o jogo fica na sua conta."));
  }

  const nota = textoSeguro(jogo.note);
  if (nota) corpo.appendChild(criar("p", "card-nota", nota));

  const detectado = formatarData(jogo.detected_at);
  if (detectado) {
    corpo.appendChild(criar("p", "card-detectado", `Detectado em ${detectado}.`));
  }

  const acoes = criar("div", "card-acoes");
  const linkLoja = urlHttpsSegura(jogo.url);
  if (linkLoja) {
    // Candidato aponta para o agregador (ex.: GamerPower): nunca prometer
    // loja oficial. Vigente aponta para a loja oficial.
    const rotulo = candidato
      ? "Ver candidato (a confirmar)"
      : encerrado
        ? "Ver na loja"
        : "Resgatar na loja";
    const botao = criar("a", "botao-resgatar", rotulo);
    botao.href = linkLoja;
    botao.target = "_blank";
    botao.rel = "noopener noreferrer";
    botao.setAttribute(
      "aria-label",
      candidato
        ? `Ver candidato ${textoSeguro(jogo.title) || "jogo"} no agregador de ofertas, ainda a confirmar na loja oficial ${nomeLoja(jogo.store)} (abre em nova aba)`
        : `${encerrado ? "Ver" : "Resgatar"} ${textoSeguro(jogo.title) || "jogo"} na loja oficial ${nomeLoja(jogo.store)} (abre em nova aba)`
    );
    acoes.appendChild(botao);
  } else {
    acoes.appendChild(
      criar("p", "card-nota", candidato ? "Link do candidato indisponível nos dados atuais." : "Link oficial indisponível nos dados atuais.")
    );
  }

  // Lembrete só faz sentido com prazo futuro conhecido.
  if (temPrazo && !encerrado && fimMs - agoraMs > 5 * 60 * 1000) {
    acoes.appendChild(montarLembrete(jogo, fimMs, agoraMs));
  }

  const acoesAparelho = criar("div", "acoes-aparelho");
  const botoes = [
    ["resgatado", "Resgatado"],
    ["ja-tinha", "Já tinha"],
    ["ignorado", "Ignorar"],
  ];
  for (const [acao, rotulo] of botoes) {
    const botao = criar("button", "botao-acao", rotulo);
    botao.type = "button";
    botao.setAttribute("aria-label", `Marcar ${textoSeguro(jogo.title) || "jogo"} como ${rotulo.toLowerCase()} neste aparelho`);
    botao.addEventListener("click", () => marcarJogo(jogo, acao));
    acoesAparelho.appendChild(botao);
  }
  const compartilhar = criar("button", "botao-acao", "Compartilhar");
  compartilhar.type = "button";
  compartilhar.setAttribute(
    "aria-label",
    `Compartilhar ${textoSeguro(jogo.title) || "jogo"} com alguém antes do prazo`
  );
  compartilhar.addEventListener("click", async () => {
    const titulo = textoSeguro(jogo.title) || "Jogo";
    const prazo = temPrazo ? ` até ${formatarData(jogo.ends_at)} (horário de Brasília)` : "";
    const texto = candidato
      ? `${titulo} é candidato a jogo grátis que fica na conta na ${nomeLoja(jogo.store)}${prazo} — a confirmar na loja, confira se está R$ 0,00:`
      : `${titulo} grátis para ficar na sua conta na ${nomeLoja(jogo.store)}${prazo}. Resgate no link oficial antes de vencer:`;
    // Compartilhar manda o link direto do jogo: quem abre cai no card dele.
    const url = linkDiretoJogo(jogo);
    try {
      if (navigator.share) {
        await navigator.share({ title: "Radar de Jogos Grátis", text: texto, url });
      } else if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(`${texto} ${url}`);
        anunciar(`Link de "${titulo}" copiado. É só colar e enviar.`);
      }
    } catch (e) { /* pessoa desistiu de compartilhar: nada a fazer */ }
  });
  acoesAparelho.appendChild(compartilhar);
  acoes.appendChild(acoesAparelho);
  corpo.appendChild(acoes);

  card.appendChild(corpo);
  return card;
}

/* ---------- Link direto por jogo (?jogo=<id>) ----------
   Compartilhar e divulgar usam ?jogo=<id>: ao abrir, a página rola até o
   card daquele jogo e o destaca. Candidato continua declarado candidato e
   encerrado continua encerrado — o link só aponta, nunca resgata sozinho. */

function linkDiretoJogo(jogo) {
  return (
    `${window.location.origin}${window.location.pathname}` +
    `?jogo=${encodeURIComponent(textoSeguro(jogo.id))}` +
    `&utm_source=compartilhar&utm_medium=share`
  );
}

let linkDiretoAplicado = false;
function aplicarLinkDireto() {
  if (linkDiretoAplicado || !estado.dadosOk) return;
  const id = new URLSearchParams(window.location.search).get("jogo");
  if (!id) return;
  linkDiretoAplicado = true;
  const jogo = estado.jogos.find((item) => item.id === id);
  if (!jogo) {
    anunciar("O jogo desse link não está mais na lista atual do radar. Veja os vigentes e candidatos abaixo.");
    return;
  }
  const titulo = textoSeguro(jogo.title) || "Jogo sem título";
  if (estado.acoes[jogo.id]) {
    anunciar(`"${titulo}" já está marcado no seu histórico neste aparelho.`);
    const historico = document.getElementById("titulo-historico");
    if (historico) historico.scrollIntoView({ block: "start" });
    return;
  }
  const card = document.querySelector(`[data-jogo-id="${CSS.escape(id)}"]`);
  if (!card) return;
  card.classList.add("card-destaque-link");
  card.scrollIntoView({ block: "center" });
  card.focus({ preventScroll: true });
  const situacao = estaEncerrado(jogo, Date.now())
    ? "o prazo dele já encerrou"
    : jogo.status === "candidato"
      ? "ele é candidato a confirmar, ainda não confirmado na loja oficial"
      : "ele está vigente";
  anunciar(`Jogo do link: "${titulo}" na ${nomeLoja(jogo.store)} — ${situacao}. O resgate é manual, no botão do card.`);
}

/* ---------- Listas de jogos ---------- */

function jogoVisivel(jogo) {
  if (estado.acoes[jogo.id]) return false;
  if (estado.filtroLoja !== "todas" && jogo.store !== estado.filtroLoja) return false;
  if (estado.busca) {
    const alvo = normalizar(`${textoSeguro(jogo.title)} ${nomeLoja(jogo.store)}`);
    if (!alvo.includes(estado.busca)) return false;
  }
  return true;
}

function ordenarPorPrazo(a, b) {
  const fimA = a.ends_at ? new Date(a.ends_at).getTime() : NaN;
  const fimB = b.ends_at ? new Date(b.ends_at).getTime() : NaN;
  const validoA = Number.isFinite(fimA);
  const validoB = Number.isFinite(fimB);
  if (validoA && validoB) return fimA - fimB;
  if (validoA) return -1;
  if (validoB) return 1;
  return textoSeguro(a.title).localeCompare(textoSeguro(b.title), "pt-BR");
}

function preencherLista(container, jogos, mensagemVazia, agoraMs) {
  container.replaceChildren();
  if (jogos.length === 0) {
    container.appendChild(criar("p", "estado", mensagemVazia));
    return;
  }
  for (const jogo of jogos) {
    container.appendChild(montarCardJogo(jogo, agoraMs));
  }
}

function renderizarListas() {
  const agoraMs = Date.now();
  const filtrando = estado.busca !== "" || estado.filtroLoja !== "todas";

  // Prazo vencido não conta como vigente nem como candidato: vai para
  // "Encerrados recentemente", fora das contagens.
  const vigentes = estado.jogos
    .filter((jogo) => jogo.status !== "candidato" && !estaEncerrado(jogo, agoraMs) && jogoVisivel(jogo))
    .sort(ordenarPorPrazo);
  const candidatos = estado.jogos
    .filter((jogo) => jogo.status === "candidato" && !estaEncerrado(jogo, agoraMs) && jogoVisivel(jogo))
    .sort(ordenarPorPrazo);
  const encerrados = estado.jogos
    .filter((jogo) => estaEncerrado(jogo, agoraMs) && jogoVisivel(jogo))
    .sort(ordenarPorPrazo);

  preencherLista(
    el.vigentes,
    vigentes,
    filtrando
      ? "Nenhum jogo vigente encontrado com essa busca/filtro. Limpe a busca ou escolha outra loja."
      : "Nenhum jogo gratuito vigente detectado agora. Volte mais tarde — o radar continua de olho.",
    agoraMs
  );
  preencherLista(
    el.candidatos,
    candidatos,
    filtrando
      ? "Nenhum candidato encontrado com essa busca/filtro."
      : "Nenhum candidato a confirmar no momento.",
    agoraMs
  );
  if (el.encerrados) {
    preencherLista(
      el.encerrados,
      encerrados,
      filtrando
        ? "Nenhum jogo encerrado encontrado com essa busca/filtro."
        : "Nenhum prazo encerrado na lista atual.",
      agoraMs
    );
  }

  if (estado.dadosOk) {
    const partes = [];
    partes.push(`${vigentes.length} ${vigentes.length === 1 ? "jogo vigente" : "jogos vigentes"}`);
    partes.push(`${candidatos.length} ${candidatos.length === 1 ? "candidato" : "candidatos"} a confirmar`);
    el.contagem.textContent = partes.join(" · ") + (filtrando ? " (com o filtro atual)" : "");
  }
}

function renderizarHistorico() {
  const registros = Object.entries(estado.acoes)
    .map(([id, registro]) => ({ id, ...registro }))
    .sort((a, b) => String(b.em).localeCompare(String(a.em)));

  el.historico.replaceChildren();
  if (registros.length === 0) {
    el.historico.appendChild(
      criar("p", "estado", "Nada marcado ainda. Use os botões em um jogo para ele sair da lista principal e aparecer aqui.")
    );
    return;
  }

  for (const registro of registros) {
    const item = criar("div", "historico-item");
    const info = criar("div", "historico-info");
    info.appendChild(criar("p", "historico-titulo", registro.titulo || "Jogo sem título"));
    const quando = formatarData(registro.em);
    const meta = [ROTULOS_ACAO[registro.acao], registro.loja, quando ? `marcado em ${quando}` : ""]
      .filter(Boolean)
      .join(" · ");
    info.appendChild(criar("p", "historico-meta", meta));
    item.appendChild(info);

    const desfazer = criar("button", "botao-desfazer", "Desfazer");
    desfazer.type = "button";
    desfazer.setAttribute("aria-label", `Desfazer marcação de ${registro.titulo || "jogo"}`);
    desfazer.addEventListener("click", () => desfazerMarcacao(registro.id));
    item.appendChild(desfazer);
    el.historico.appendChild(item);
  }
}

/* ---------- Filtros por loja ---------- */

function renderizarFiltros() {
  const ids = new Set(Object.keys(NOMES_LOJAS));
  for (const loja of estado.lojas) if (textoSeguro(loja.id)) ids.add(loja.id);
  for (const jogo of estado.jogos) if (textoSeguro(jogo.store)) ids.add(jogo.store);

  el.filtros.replaceChildren();
  const opcoes = [["todas", "Todas as lojas"], ...[...ids].map((id) => [id, nomeLoja(id)])];
  for (const [id, rotulo] of opcoes) {
    const chip = criar("button", "chip", rotulo);
    chip.type = "button";
    chip.dataset.loja = id;
    chip.setAttribute("aria-pressed", String(estado.filtroLoja === id));
    chip.setAttribute("aria-label", `Filtrar por ${rotulo}`);
    chip.addEventListener("click", () => {
      estado.filtroLoja = id;
      for (const outro of el.filtros.querySelectorAll(".chip")) {
        outro.setAttribute("aria-pressed", String(outro.dataset.loja === id));
      }
      renderizarListas();
    });
    el.filtros.appendChild(chip);
  }
}

/* ---------- Lojas cobertas e contas ---------- */

function lojasParaExibir() {
  if (estado.lojas.length > 0) return estado.lojas;
  return Object.keys(NOMES_LOJAS).map((id) => ({ id, name: NOMES_LOJAS[id], connection: "nao_conectada" }));
}

function linhaDetalhe(rotulo, valor) {
  const texto = textoSeguro(valor);
  if (!texto) return null;
  const p = criar("p", "loja-detalhe");
  p.appendChild(criar("strong", null, `${rotulo}: `));
  p.appendChild(document.createTextNode(texto));
  return p;
}

function blocoRequisitos(requisitos) {
  if (Array.isArray(requisitos)) {
    const itens = requisitos.map(textoSeguro).filter(Boolean);
    if (itens.length === 0) return null;
    const lista = criar("ul", "loja-requisitos");
    for (const item of itens) lista.appendChild(criar("li", null, item));
    return lista;
  }
  return linhaDetalhe("Requisitos", requisitos);
}

function rotuloConexao(conexao) {
  const valor = normalizar(conexao).replace(/[\s-]+/g, "_");
  if (valor === "nao_conectada" || valor === "" ) return "Não conectada";
  if (valor === "conectada") return "Conectada";
  return textoSeguro(conexao).replace(/_/g, " ");
}

function renderizarLojas() {
  const lojas = lojasParaExibir();

  el.lojas.replaceChildren();
  for (const loja of lojas) {
    const card = criar("article", "card card-loja");
    const corpo = criar("div", "card-corpo");
    corpo.appendChild(criar("h3", "loja-nome", textoSeguro(loja.name) || nomeLoja(loja.id)));

    const automacao = linhaDetalhe("Automação", loja.automation);
    corpo.appendChild(
      automacao || criar("p", "loja-detalhe", "Nível de automação ainda não informado nos dados — trate como detecção com resgate manual na loja.")
    );

    const como = linhaDetalhe("Como funciona", loja.how);
    if (como) corpo.appendChild(como);

    const requisitos = blocoRequisitos(loja.requirements);
    if (requisitos) corpo.appendChild(requisitos);

    card.appendChild(corpo);
    el.lojas.appendChild(card);
  }

  el.contas.replaceChildren();
  for (const loja of lojas) {
    const card = criar("article", "card card-loja");
    const corpo = criar("div", "card-corpo");

    const cabecalho = criar("div", "loja-cabecalho");
    cabecalho.appendChild(criar("h3", "loja-nome", textoSeguro(loja.name) || nomeLoja(loja.id)));
    cabecalho.appendChild(criar("span", "status-conta", rotuloConexao(loja.connection)));
    corpo.appendChild(cabecalho);

    corpo.appendChild(
      criar("p", "loja-detalhe", "Login somente no site oficial da loja. Este site não pede, não recebe e não guarda senha.")
    );

    const requisitos = blocoRequisitos(loja.requirements);
    if (requisitos) corpo.appendChild(requisitos);

    const loginUrl = urlHttpsSegura(loja.login_url);
    if (loginUrl) {
      const botao = criar("a", "botao-loja", `Entrar no site oficial — ${textoSeguro(loja.name) || nomeLoja(loja.id)}`);
      botao.href = loginUrl;
      botao.target = "_blank";
      botao.rel = "noopener noreferrer";
      botao.setAttribute("aria-label", `Abrir login oficial de ${textoSeguro(loja.name) || nomeLoja(loja.id)} em nova aba`);
      corpo.appendChild(botao);
    } else {
      corpo.appendChild(criar("p", "loja-detalhe", "Link oficial de login ainda não informado nos dados."));
    }

    card.appendChild(corpo);
    el.contas.appendChild(card);
  }
}

/* ---------- Carregamento dos dados ---------- */

function mostrarErro(mensagem) {
  el.statusBox.replaceChildren();
  el.statusBox.appendChild(criar("p", null, mensagem));
  const tentar = criar("button", "botao-tentar", "Tentar carregar de novo");
  tentar.type = "button";
  tentar.addEventListener("click", () => {
    el.statusBox.hidden = true;
    carregarDados();
  });
  el.statusBox.appendChild(tentar);
  el.statusBox.hidden = false;
}

async function buscarJson(caminho) {
  const resposta = await fetch(caminho, { cache: "no-cache" });
  if (!resposta.ok) throw new Error(`HTTP ${resposta.status}`);
  return resposta.json();
}

async function carregarDados() {
  el.heroMeta.textContent = "Carregando os dados mais recentes…";
  const [resultadoJogos, resultadoLojas] = await Promise.allSettled([
    buscarJson("data/jogos.json"),
    buscarJson("data/lojas.json"),
  ]);

  if (resultadoLojas.status === "fulfilled" && Array.isArray(resultadoLojas.value?.stores)) {
    estado.lojas = resultadoLojas.value.stores.filter(
      (loja) => loja && typeof loja === "object" && textoSeguro(loja.id)
    );
    estado.lojasOk = true;
  } else {
    estado.lojas = [];
    estado.lojasOk = false;
  }

  if (resultadoJogos.status === "fulfilled" && Array.isArray(resultadoJogos.value?.games)) {
    estado.jogos = resultadoJogos.value.games.filter(
      (jogo) => jogo && typeof jogo === "object" && textoSeguro(jogo.id)
    );
    estado.dadosOk = true;

    const geradoEm = formatarData(resultadoJogos.value.generated_at);
    const agoraMs = Date.now();
    const vigentes = estado.jogos.filter(
      (jogo) => jogo.status !== "candidato" && !estaEncerrado(jogo, agoraMs)
    ).length;
    const candidatos = estado.jogos.filter(
      (jogo) => jogo.status === "candidato" && !estaEncerrado(jogo, agoraMs)
    ).length;
    el.heroMeta.textContent =
      `${vigentes} ${vigentes === 1 ? "jogo vigente" : "jogos vigentes"} · ` +
      `${candidatos} ${candidatos === 1 ? "candidato" : "candidatos"} a confirmar` +
      (geradoEm ? ` · dados de ${geradoEm}` : "");
    el.rodapeAtualizacao.textContent = geradoEm
      ? `Última atualização dos dados: ${geradoEm} (horário de Brasília). Prazos e preços podem mudar na loja.`
      : "Última atualização dos dados: não informada pela fonte. Prazos e preços podem mudar na loja.";
  } else {
    estado.jogos = [];
    estado.dadosOk = false;
    el.heroMeta.textContent = "Não foi possível carregar os jogos agora.";
    el.rodapeAtualizacao.textContent = "Dados indisponíveis no momento. Tente recarregar a página.";
  }

  renderizarFiltros();
  renderizarListas();
  renderizarHistorico();
  renderizarLojas();
  aplicarLinkDireto();

  if (!estado.dadosOk && !estado.lojasOk) {
    mostrarErro("Não foi possível carregar os dados de jogos e lojas. Verifique sua conexão e tente de novo.");
  } else if (!estado.dadosOk) {
    mostrarErro("Não foi possível carregar a lista de jogos agora. As lojas e instruções abaixo continuam disponíveis.");
  } else if (!estado.lojasOk) {
    mostrarErro("A lista de jogos carregou, mas os detalhes das lojas não. Mostrando as lojas cobertas sem os detalhes de automação e login.");
  } else {
    el.statusBox.hidden = true;
  }
}

/* ---------- Contagem regressiva viva ---------- */

function atualizarContagens() {
  const agoraMs = Date.now();
  for (const elemento of document.querySelectorAll("[data-fim]")) {
    const fimMs = Number(elemento.dataset.fim);
    if (!Number.isFinite(fimMs)) continue;
    const texto = textoContagem(fimMs, agoraMs);
    if (elemento.textContent !== texto) {
      elemento.textContent = texto;
      elemento.setAttribute("aria-label", `Tempo restante: ${texto}`);
    }
    elemento.classList.toggle("contagem-urgente", fimMs > agoraMs && fimMs - agoraMs < UM_DIA_MS);
  }
}

/* ---------- Início ---------- */

el.busca.addEventListener("input", () => {
  estado.busca = normalizar(el.busca.value);
  renderizarListas();
});

renderizarFiltros();
renderizarHistorico();
renderizarLojas();
carregarDados();
window.setInterval(atualizarContagens, 1000);
