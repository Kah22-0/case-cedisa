const el = id => document.getElementById(id);
const form = el("formulario");
const validacao = el("validacao");
const palavras = ["Discordo totalmente", "Discordo", "Neutro", "Concordo", "Concordo totalmente"];
let perguntas = [];
let matriculaValidada = "";

function montar(p) {
  const campo = document.createElement("fieldset");
  const titulo = document.createElement("legend");
  titulo.textContent = p.texto;
  campo.append(titulo);
  if (p.tipo === "escolha") {
    const select = document.createElement("select");
    select.name = p.id; select.required = true;
    select.setAttribute("aria-label", p.texto);
    select.add(new Option("Selecione uma opção", ""));
    p.opcoes.forEach(o => select.add(new Option(o, o)));
    campo.append(select);
  } else if (p.tipo === "texto") {
    const comentario = document.createElement("textarea");
    comentario.name = p.id;
    comentario.maxLength = 1000;
    comentario.rows = 4;
    comentario.setAttribute("aria-label", p.texto);
    campo.append(comentario);
  } else {
    const dica = document.createElement("p");
    dica.className = "nota"; dica.textContent = "1 = Discordo totalmente · 5 = Concordo totalmente";
    const escala = document.createElement("div"); escala.className = "escala";
    for (let n = p.min; n <= p.max; n++) {
      const label = document.createElement("label");
      const radio = document.createElement("input");
      radio.type = "radio"; radio.name = p.id; radio.value = n; radio.required = true;
      radio.setAttribute("aria-label", n + ": " + palavras[n-1]);
      label.append(radio, " " + n); escala.append(label);
    }
    campo.append(dica, escala);
  }
  el("perguntas").append(campo);
}

async function carregar() {
  try {
    const r = await fetch("/api/pesquisa", {cache:"no-store"});
    if (!r.ok) throw new Error();
    const dados = await r.json();
    if (dados.estado !== "ABERTA") {
      el("aviso").textContent = "A pesquisa está encerrada."; return;
    }
    perguntas = dados.perguntas;
    dados.setores.forEach(setor => el("setor").add(new Option(setor, setor)));
    perguntas.forEach(montar);
    el("aviso").textContent = "";
    validacao.hidden = false;
    el("matricula").focus();
  } catch {
    el("aviso").textContent = "Pesquisa indisponível no momento. Atualize a página para tentar novamente.";
  }
}

validacao.onsubmit = async e => {
  e.preventDefault();
  const botao = el("consultar-matricula");
  botao.disabled = true;
  el("resultado-matricula").textContent = "Consultando matrícula…";
  try {
    const r = await fetch("/api/pesquisa/validar-matricula", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({matricula: el("matricula").value.trim()})
    });
    const dados = await r.json();
    if (!r.ok) {
      el("resultado-matricula").textContent =
        typeof dados.detail === "string" ? dados.detail : "Não foi possível validar a matrícula.";
      return;
    }
    el("resultado-matricula").textContent = dados.mensagem;
    if (!dados.pode_responder) return;
    matriculaValidada = el("matricula").value.trim();
    el("aviso").textContent = dados.mensagem;
    validacao.hidden = true;
    form.hidden = false;
    form.querySelector("select, input").focus();
  } catch {
    el("resultado-matricula").textContent = "Não foi possível validar a matrícula. Tente novamente.";
  } finally {
    botao.disabled = false;
  }
};

function respostas() {
  const dados = new FormData(form);
  return Object.fromEntries(perguntas.map(p =>
    [p.id, p.tipo === "escala" ? Number(dados.get(p.id)) : dados.get(p.id)]));
}

form.onsubmit = e => {
  e.preventDefault();
  const valores = respostas();
  el("resumo").replaceChildren();
  const setorTermo = document.createElement("dt"); setorTermo.textContent = "Setor";
  const setorValor = document.createElement("dd"); setorValor.textContent = el("setor").value;
  el("resumo").append(setorTermo, setorValor);
  for (const p of perguntas) {
    const dt = document.createElement("dt"); dt.textContent = p.texto;
    const dd = document.createElement("dd"); dd.textContent = valores[p.id];
    el("resumo").append(dt, dd);
  }
  form.hidden = true; el("revisao").hidden = false; el("erro").textContent = "";
  el("editar").focus();
};
el("editar").onclick = () => {
  form.hidden = false; el("revisao").hidden = true;
  form.querySelector("select, input").focus();
};
el("trocar-matricula").onclick = () => {
  form.hidden = true;
  validacao.hidden = false;
  el("aviso").textContent = "";
  el("resultado-matricula").textContent = "";
  el("matricula").focus();
};
el("enviar").onclick = async () => {
  el("enviar").disabled = el("editar").disabled = true;
  el("erro").textContent = "Enviando…";
  try {
    const r = await fetch("/api/respostas", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({
        matricula: matriculaValidada,
        setor: el("setor").value,
        respostas: respostas()
      })});
    const dados = await r.json();
    if (!r.ok && r.status !== 409) {
      el("erro").textContent =
        typeof dados.detail === "string" ? dados.detail : "Revise a matrícula, o setor e as respostas.";
      return;
    }
    el("revisao").hidden = true; form.reset(); el("resumo").replaceChildren();
    el("aviso").textContent = r.ok ? "Participação registrada. Obrigado por responder!" : "A coleta foi encerrada antes do envio.";
    matriculaValidada = "";
    validacao.hidden = false;
    el("resultado-matricula").textContent = "";
    window.scrollTo(0, 0);
  } catch {
    el("erro").textContent = "A conexão falhou. O envio pode ter sido registrado. Nenhuma tentativa será repetida automaticamente.";
  } finally {
    el("enviar").disabled = el("editar").disabled = false;
  }
};
carregar();
