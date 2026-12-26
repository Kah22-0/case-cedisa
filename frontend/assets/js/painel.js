const el = id => document.getElementById(id);
let relatorio;

function limpar() {
  relatorio = null;
  el("grupo").replaceChildren();
  el("resultados").replaceChildren();
  el("filtro").hidden = true;
  el("demonstracao").hidden = true;
}

function mostrarGrupo() {
  const indice = Number(el("grupo").value);
  const grupo = indice === 0 ? relatorio.todos : relatorio.grupos[indice - 1];
  const area = el("resultados");
  area.replaceChildren();
  const resumo = document.createElement("p");
  resumo.textContent = grupo.participantes + " participações em " + grupo.nome;
  area.append(resumo);
  for (const p of grupo.perguntas) {
    const secao = document.createElement("section");
    const titulo = document.createElement("h2"); titulo.textContent = p.texto; secao.append(titulo);
    if (p.media !== undefined) {
      const media = document.createElement("p");
      media.textContent = "Média: " + p.media.toLocaleString("pt-BR") + " de 5"; secao.append(media);
    }
    for (const [alternativa, quantidade] of Object.entries(p.distribuicao)) {
      const linha = document.createElement("div"); linha.className = "linha";
      const rotulo = document.createElement("span"); rotulo.textContent = alternativa;
      const barra = document.createElement("progress");
      barra.setAttribute("aria-label", alternativa); barra.max = grupo.participantes; barra.value = quantidade;
      linha.append(rotulo, barra, String(quantidade)); secao.append(linha);
    }
    area.append(secao);
  }
  if (indice === 0 && relatorio.comentarios.length > 0) {
    const secao = document.createElement("section");
    const titulo = document.createElement("h2");
    titulo.textContent = "Comentários";
    secao.append(titulo);
    for (const texto of relatorio.comentarios) {
      const comentario = document.createElement("p");
      comentario.textContent = texto;
      secao.append(comentario);
    }
    area.append(secao);
  }
}

async function consultar() {
  limpar();
  el("atualizar").disabled = true;
  el("sair").disabled = true;
  try {
    const r = await fetch("/api/rh/resultados", {cache:"no-store"});
    const dados = await r.json();
    if (r.status === 401) {
      el("acesso").hidden = false; el("painel").hidden = true;
      el("aviso").textContent = dados.detail; return;
    }
    el("acesso").hidden = true; el("painel").hidden = false;
    if (!r.ok) { el("aviso").textContent = dados.detail; return; }
    relatorio = dados;
    el("demonstracao").hidden = !dados.demonstracao;
    if (dados.grupos.length === 0) {
      el("resultados").textContent = "Nenhuma participação foi registrada.";
      el("aviso").textContent = dados.estado === "ABERTA"
        ? "A coleta está aberta; os resultados serão atualizados conforme novas respostas forem registradas."
        : "Coleta encerrada.";
      return;
    }
    el("grupo").add(new Option(dados.todos.nome, "0"));
    dados.grupos.forEach((grupo, indice) => {
      el("grupo").add(new Option(grupo.nome, String(indice + 1)));
    });
    el("filtro").hidden = false;
    el("grupo").selectedIndex = 0;
    mostrarGrupo();
    el("aviso").textContent = dados.estado === "ABERTA"
      ? "Resultados parciais; a coleta está em andamento."
      : "Coleta encerrada.";
  } catch {
    el("aviso").textContent = "Não foi possível carregar os resultados. Tente novamente.";
  } finally {
    el("atualizar").disabled = el("sair").disabled = false;
  }
}

el("login").onsubmit = async e => {
  e.preventDefault();
  const botao = el("login").querySelector("button");
  botao.disabled = true;
  try {
    const r = await fetch("/api/rh/login", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({matricula:el("matricula").value, email:el("email").value})});
    if (!r.ok) {
      const dados = await r.json();
      el("aviso").textContent = typeof dados.detail === "string" ? dados.detail : "Revise suas credenciais.";
      return;
    }
    el("login").reset(); await consultar();
  } catch { el("aviso").textContent = "Não foi possível entrar. Tente novamente."; }
  finally { botao.disabled = false; }
};
el("atualizar").onclick = consultar;
el("grupo").onchange = mostrarGrupo;
el("sair").onclick = async () => {
  limpar();
  try {
    const r = await fetch("/api/rh/logout", {method:"POST"});
    if (!r.ok) throw new Error();
    el("painel").hidden = true; el("acesso").hidden = false;
    el("aviso").textContent = "Sessão encerrada."; el("matricula").focus();
  } catch { el("aviso").textContent = "Não foi possível encerrar a sessão. Tente sair novamente."; }
};
el("baixar").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(relatorio, null, 2)], {type:"application/json"}));
  const link = document.createElement("a"); link.href = url; link.download = "resultados-clima.json"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
consultar();
