# -*- coding: utf-8 -*-
# Monta o pacote do designer: "Ascensao - artes v3 - briefing v3" (v2: com a
# pasta arte_v2_no_jogo e as previas por etapa, a pedido do designer; v3: a
# Etapa 1 entregue e no jogo, o retorno dela e o que falta)
#   python3 v3_build.py <pasta de saida>
# A fonte unica e v3_spec.py; as paletas das vocacoes e o CSS vem dos
# briefings anteriores (../../ascensao-v2/gerar, ../../magias-do-renascimento/gerar).
import csv
import html
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(HERE, "..", "..", "ascensao-v2", "gerar")
SHARED = os.path.join(HERE, "..", "..", "magias-do-renascimento", "gerar")
sys.path.insert(0, HERE)
sys.path.insert(1, V2)

from PIL import Image, ImageDraw  # noqa: E402

from asc_spec import VOCATIONS  # noqa: E402  (as paletas e a linguagem de cada vocacao)
from v3_spec import SPELLS, PREVIAS, PREVIAS_ENTREGUES, VOC_NOME, VOC_ORDER  # noqa: E402

# o que ainda falta: so isto entra na lista de camadas e na pasta entrega/
PENDING = [s for s in SPELLS if not s.get("entregue")]
PREVIAS_PENDING = [p for p in PREVIAS if p[0] not in PREVIAS_ENTREGUES]
DONE = ("✔ entregue · no jogo", "#2e7d4f")

ROOT_NAME = "Ascensao - artes v3 - briefing v3"
OUT = sys.argv[1]
ROOT = os.path.join(OUT, ROOT_NAME)
MODULES = os.path.join(HERE, "..", "..", "..", "..", "modules")
PREVIAS_DIR = os.path.join(MODULES, "game_ascensao", "images", "previas")
SKILLSHOT_IMAGES = os.path.join(MODULES, "game_skillshot", "images")
e = html.escape
CSS = open(os.path.join(SHARED, "build.py"), encoding="utf-8").read().split('CSS = """', 1)[1].split('"""', 1)[0]

TIPO = {"parada": "parada (1 frame)", "flipbook": "flipbook", "particula": "partícula", "relogio": "relógio"}
PRIO = {"A": ("A · necessária", "#c0392b"), "B": ("B · melhora muito", "#b9770e"), "C": ("C · acabamento", "#5d6d7e")}
VOC_COLOR = {v["key"]: v["paleta"][2][1] for v in VOCATIONS}
VOC_COLOR["geral"] = "#6b6870"


def rich(text):
    """escapa e troca `nome` por <code>nome</code>"""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", e(text))


def cost(spell):
    return len(spell["camadas"]), sum(c["w"] * c["h"] * 4 * c["frames"] for c in spell["camadas"])


def mb(b):
    return f"{b / 1048576:.1f}".replace(".", ",")


def write_models(base):
    rows = [
        ["momento", "camada", "t_ms", "escala", "opacidade", "x_sqm", "y_sqm", "rotacao_graus", "luz", "suavizacao"],
        ["chegada", "chegada_onda", 0, 0.2, 0, 0, 0, 0, "", "-"],
        ["chegada", "chegada_onda", 40, 0.35, 0.9, 0, 0, 0, "", "saida"],
        ["chegada", "chegada_onda", 180, 1, 0.9, 0, 0, 0, "", "saida_forte"],
        ["chegada", "chegada_onda", 450, 1.08, 0, 0, 0, 0, "", "entrada"],
        ["chegada", "chegada_onda_brilho", 0, 0.2, 0, 0, 0, 0, "", "-"],
        ["chegada", "chegada_onda_brilho", 60, 0.6, 0.8, 0, 0, 0, "", "saida"],
        ["chegada", "chegada_onda_brilho", 300, 1.05, 0, 0, 0, 0, "", "entrada"],
        ["chegada", "(luz do mapa)", 0, "", "", "", "", "", 0, "-"],
        ["chegada", "(luz do mapa)", 50, "", "", "", "", "", 5, "saida"],
        ["chegada", "(luz do mapa)", 500, "", "", "", "", "", 0, "saida"],
        ["chegada", "(tremor)", 0, "", "", "", "", "", "", "leve 120 ms"],
    ]
    with open(os.path.join(base, "curvas_modelo.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(rows)
    prow = [
        ["momento", "imagem", "quantidade", "atraso_ms", "vida_ms", "velocidade_sqm_s", "espalhamento_graus", "subida_sqm_s", "gravidade_sqm_s2", "tamanho", "gira", "luz"],
        ["fim", "escudo_fagulha_1..2", 14, 0, "300-600", "3-7", 360, "2-5", 10, "0.5-1", "não", "sim"],
        ["corrida", "ki_fagulha_1..2", 10, 60, "350-700", "1-2", 360, "1-2", 6, "0.45-0.8", "sim", "sim"],
    ]
    with open(os.path.join(base, "particulas_modelo.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        csv.writer(fh, delimiter=";").writerows(prow)


def write_list(path):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["prioridade", "vocacao", "magia", "pasta", "arquivo", "tipo", "largura_px", "altura_px", "frames", "blend", "o_jogo", "momento", "descricao"])
        for s in PENDING:
            for c in s["camadas"]:
                w.writerow([s["prio"], VOC_NOME[s["voc"]], s["nome"], f"{s['voc']}/{s['key']}", c["nome"] + ".png", TIPO[c["tipo"]],
                            c["w"], c["h"], c["frames"], c["blend"], c["extra"], c["momento"], c["desc"]])
        for key, nome, _ in PREVIAS_PENDING:
            prio = next((sp["prio"] for sp in SPELLS if sp["key"] == key), "B")
            w.writerow([prio, "janela da Ascensão", nome, "previas", key + ".png", "parada (1 frame)", 288, 144, 1, "normal", "", "prévia", "Prévia parada da janela da Ascensão"])


def write_skeleton(base):
    for s in PENDING:
        d = os.path.join(base, s["voc"], s["key"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "_ARQUIVOS_ESPERADOS.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"{s['nome']} (prioridade {s['prio']})\n")
            if not s["camadas"]:
                fh.write("Nenhuma camada nova: só conferir a prévia (veja o LEIA-ME).\n")
                continue
            fh.write("Camadas NOVAS (PNG/APNG 2x) com exatamente estes nomes, mais as linhas novas de curvas.csv e particulas.csv\n"
                     "(mande os dois arquivos completos da magia: os que já estão no jogo + o que mudou):\n\n")
            for c in s["camadas"]:
                fh.write(f"  {c['nome']}.png   {c['w']}x{c['h']}  {TIPO[c['tipo']]}{' ' + str(c['frames']) + ' frames' if c['frames'] > 1 else ''}  {c['blend']}  {c['extra']}\n")
            fh.write("  curvas.csv\n  particulas.csv\n  previa_60fps.mp4\n\nApague este arquivo quando a pasta estiver completa.\n")
    d = os.path.join(base, "previas")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "_ARQUIVOS_ESPERADOS.txt"), "w", encoding="utf-8") as fh:
        fh.write("Prévias paradas da janela da Ascensão, 288x144, PNG sem transparência, fundo de chão de teste escuro\ncomo as atuais (estão em referencias/previas_de_hoje/):\n\n")
        for key, nome, desc in PREVIAS_PENDING:
            fh.write(f"  {key}.png   {nome}: {desc}\n")


def copy_previews(outdir):
    """as previas de hoje, para o designer ver de onde parte, e uma folha com todas"""
    d = os.path.join(outdir, "previas_de_hoje")
    os.makedirs(d, exist_ok=True)
    tiles = []
    for key, nome, _ in PREVIAS:
        src = os.path.join(PREVIAS_DIR, key + ".png")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(d, key + ".png"))
            tiles.append((nome, Image.open(src).convert("RGB")))
    if not tiles:
        return False
    cols, pad, label = 4, 10, 22
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (288 + pad) + pad, rows * (144 + label + pad) + pad), (24, 23, 27))
    draw = ImageDraw.Draw(sheet)
    for i, (nome, im) in enumerate(tiles):
        x, y = pad + (i % cols) * (288 + pad), pad + (i // cols) * (144 + label + pad)
        sheet.paste(im, (x, y + label))
        draw.text((x + 2, y + 4), nome, fill=(232, 230, 226))
    sheet.save(os.path.join(outdir, "previas_de_hoje.png"), optimize=True)
    return True


def copy_v2_art(outdir):
    """a arte v2 como esta no jogo (camadas, curvas.csv e particulas.csv) das
    magias do briefing: o designer parte dela para mandar os csv completos"""
    count = 0
    for s in SPELLS:
        src = os.path.join(SKILLSHOT_IMAGES, s["key"])
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(outdir, s["key"]))
            count += 1
    with open(os.path.join(outdir, "LEIA.txt"), "w", encoding="utf-8") as fh:
        fh.write("A arte como está no jogo hoje (modules/game_skillshot/images/<magia>/): as camadas em 2x, o curvas.csv e o\n"
                 "particulas.csv de cada magia deste briefing. Atordoado, Chute e Raízes já estão com a sua Etapa 1 (v3).\n"
                 "Parta destes csv para mandar os arquivos completos: mantenha as\n"
                 "linhas que continuam em uso, acrescente as novas e pode apagar as dos momentos que a ficha diz que não são mais usados.\n")
    return count


def layer_table(spell):
    if not spell["camadas"]:
        return "<p><b>Nenhuma camada nova.</b></p>"
    rows = []
    for c in spell["camadas"]:
        kind = TIPO[c["tipo"]] + (f" · {c['frames']} frames" if c["frames"] > 1 else "")
        rows.append(f"<tr><td class='fn'>{e(c['nome'])}.png</td><td>{c['w']}×{c['h']}</td><td>{e(kind)}</td><td>{e(c['blend'])}</td>"
                    f"<td>{e(c['extra'] or '—')}</td><td>{e(c['momento'])}</td><td class='desc'>{e(c['desc'])}</td></tr>")
    return ("<table class='files'><thead><tr><th>camada nova</th><th>tamanho</th><th>tipo</th><th>blend</th><th>o jogo</th><th>momento</th>"
            "<th>o que é</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>")


def build():
    if os.path.exists(ROOT):
        shutil.rmtree(ROOT)
    for sub in ["referencias", "entrega"]:
        os.makedirs(os.path.join(ROOT, sub), exist_ok=True)
    has_previews = copy_previews(os.path.join(ROOT, "referencias"))
    os.makedirs(os.path.join(ROOT, "arte_v2_no_jogo"), exist_ok=True)
    copy_v2_art(os.path.join(ROOT, "arte_v2_no_jogo"))
    write_models(ROOT)
    write_list(os.path.join(ROOT, "lista_de_camadas.csv"))
    write_skeleton(os.path.join(ROOT, "entrega"))

    total_files = sum(cost(s)[0] for s in PENDING)
    total_mem = sum(cost(s)[1] for s in PENDING)
    by_prio = {p: sum(cost(s)[0] for s in PENDING if s["prio"] == p) for p in "ABC"}

    summary = []
    for s in SPELLS:
        files, mem = cost(s)
        label, color = DONE if s.get("entregue") else PRIO[s["prio"]]
        summary.append(f"<tr><td><span class='dot' style='background:{color}'></span>{e(label)}</td><td>{e(VOC_NOME[s['voc']])}</td>"
                       f"<td><a href='#m-{s['key']}'>{e(s['nome'])}</a></td><td class='r'>{files}</td><td class='r'>{mb(mem)} MB</td>"
                       f"<td>{e(s['resumo'])}</td></tr>")

    spell_html = []
    section = 0
    for voc in VOC_ORDER:
        own = [s for s in SPELLS if s["voc"] == voc]
        if not own:
            continue
        section += 1
        spell_html.append(f"<h2 id='v-{voc}'>4.{section} {e(VOC_NOME[voc])}</h2>")
        for s in own:
            files, mem = cost(s)
            label, color = DONE if s.get("entregue") else PRIO[s["prio"]]
            done_box = ("<div class='box' style='border-color:#2e7d4f'><b>Entregue na Etapa 1 e já no jogo.</b> Não precisa refazer nada "
                        "desta ficha; ela fica aqui só como registro do que foi pedido.</div>") if s.get("entregue") else ""
            keep = "".join(f"<li>{e(x)}</li>" for x in s["aproveita"]) or "<li>Nada: é um efeito novo.</li>"
            spell_html.append(f"""<div class="spell" id="m-{s['key']}" style="--c:{VOC_COLOR[voc]}">
  <h3><span class="tag" style="background:{color}">{e(label)}</span>{e(s['nome'])} <small>· {e(s['caminho'])} · <code>{e(s['words'])}</code></small></h3>
  {done_box}
  <div class='box'><b>O que a magia faz agora:</b> {e(s['agora'])}</div>
  <p class="lead">{e(s['direcao'])}</p>
  <div class="grid2"><div><h4>Momentos (vêm do servidor)</h4><p>{rich(s['momentos'])}</p></div>
  <div><h4>Da arte v2 que já está no jogo</h4><ul>{keep}</ul></div></div>
  <h4>Camadas novas — pasta <code>entrega/{s['voc']}/{s['key']}/</code> · {files} arquivos · ~{mb(mem)} MB</h4>
  {layer_table(s)}
  <h4>Curvas e tempos</h4><p>{rich(s['curvas'])}</p></div>""")

    previas_rows = "".join(
        f"<tr><td class='fn'>{e(key)}.png</td><td>{e(nome)}</td><td class='desc'>{'✔ entregue, já na janela.' if key in PREVIAS_ENTREGUES else e(desc)}</td></tr>"
        for key, nome, desc in PREVIAS)
    previas_fig = "<figure><img src='referencias/previas_de_hoje.png' alt='As prévias de hoje'><figcaption>As prévias que estão na janela hoje: a do Chute e a das Raízes já são as novas; as outras seis ainda mostram a magia ANTIGA.</figcaption></figure>" if has_previews else ""
    voc_cards = "".join(
        f"""<div class="tier" style="--c:{v['paleta'][2][1]}"><h3>{e(v['nome'])} — {e(v['tema'])}</h3>
  <dl><dt>Paleta</dt><dd><span class="sw">{''.join(f"<i style='background:{hx}' title='{e(n)}'></i>" for n, hx in v['paleta'])}</span>
  <small>{' · '.join(f"{e(n)} {hx}" for n, hx in v['paleta'])}</small></dd>
  <dt>Assinatura</dt><dd>{e(v['assinatura'])}</dd><dt>Movimento</dt><dd>{e(v['movimento'])}</dd><dt>Luz no mapa</dt><dd>{e(v['luz'])}</dd></dl></div>"""
        for v in VOCATIONS if v["key"] in ("knight", "monk", "druid", "sorcerer"))

    page = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ascensão artes v3</title>
<style>{CSS}
.cover{{border-image:linear-gradient(#FF7A2A,#FFC86B,#4F7BFF,#8FD3FF,#5FD1B0) 1}}
.big{{font-size:22px;font-weight:700;margin:10px 0}}
</style></head>
<body><main>

<div class="cover">
  <small>Mythos · briefing de arte · Ascensão v3</small>
  <h1>Magias da Ascensão — artes v3</h1>
  <p class="lead">Nove magias da Ascensão foram refeitas no jogo para ficarem <b>simples e rápidas: um aperto só</b>, sem
  carga, sem segundo aperto, sem projétil lento. A arte v2 continua valendo em quase tudo; este briefing pede só o que
  <b>falta ou não combina mais</b> com a magia nova.</p>
  <p class="lead"><b>Atualizado em 29/11/2026:</b> a Etapa 1 (Atordoado, Chute do Dragão, Raízes Errantes e as duas prévias)
  foi entregue e <b>já está no jogo</b>. Falta a Etapa 2 (seis magias, com as suas prévias) e a conferência do Salto.</p>
</div>

<div class="kpis">
  <div class="kpi"><b>{len(PENDING)} de {len(SPELLS)}</b><span>pedidos ainda em aberto (3 já entregues)</span></div>
  <div class="kpi"><b>{total_files}</b><span>camadas novas que faltam (~{mb(total_mem)} MB de vídeo)</span></div>
  <div class="kpi"><b>{by_prio['A']} · {by_prio['B']} · {by_prio['C']}</b><span>camadas por prioridade A · B · C</span></div>
  <div class="kpi"><b>{len(PREVIAS_PENDING)}</b><span>prévias da janela que faltam (288×144)</span></div>
</div>

<p class="big">O formato é o mesmo da v2: camadas 2x, curvas.csv, particulas.csv e uma prévia a 60 fps.</p>
<p>Nada muda na forma de trabalhar. A pasta <code>entrega/</code> já tem uma pasta por magia com os nomes esperados;
<code>lista_de_camadas.csv</code> é a mesma lista em planilha; <code>curvas_modelo.csv</code> e
<code>particulas_modelo.csv</code> têm um exemplo novo (a onda de chegada do Passo Fantasma). As magias que não
aparecem aqui (as três do Paladin, Meteoro, Raio Arcano, Muralha Glacial, Translocação) <b>não mudam</b>.</p>
<p>A pasta <code>arte_v2_no_jogo/</code> traz a arte das magias deste briefing <b>como está no jogo hoje</b> (a v2, e a
sua Etapa 1 no Atordoado, no Chute e nas Raízes): as camadas, o <code>curvas.csv</code> e o <code>particulas.csv</code> de
cada uma. É dela que você parte para mandar os csv completos.</p>

<ol class="toc"><li><a href="#s1">O que mudou no jogo e por quê</a></li><li><a href="#s2">Resumo dos pedidos</a></li>
<li><a href="#s3">Regras de sempre (lembrete)</a></li><li><a href="#s4">As fichas, magia por magia</a></li>
<li><a href="#s5">Prévias da janela da Ascensão</a></li><li><a href="#s6">Entrega e checklist</a></li>
<li><a href="#s7">Retorno da Etapa 1</a></li></ol>

<h2 id="s1">1. O que mudou no jogo e por quê</h2>
<p>O dono do servidor jogou as 15 magias e separou: Meteoro, as três do Paladin, Muralha Glacial e Raio Arcano estão
ótimas; as do Knight e do Monk, o alvo único e a utilidade do Druid e a utilidade do Sorcerer estavam complicadas demais
("o Knight não vai ficar carregando magia"). Elas foram refeitas com três regras:</p>
<ol class="rules">
  <li><b>Um aperto só.</b> Mirou com o mouse, apertou, a magia acontece na hora. Acabaram a carga do Corte Sísmico, o
      segundo aperto da Palma, do Estilhaço e da Esfera, e os projéteis lentos (a semente, o orbe).</li>
  <li><b>Alvo único bate mais forte que a área.</b> O Corte, a Palma e o Estilhaço são agora o golpe mais forte da
      vocação: o acerto deles tem que ser o momento mais pesado da magia.</li>
  <li><b>Cada magia faz uma coisa clara.</b> Puxar e proteger (Gancho), prender uma área (Raízes), juntar o bando (Esfera),
      aparecer e atordoar (Passo). A arte precisa mostrar essa coisa: a área, o puxão, o escudo, o atordoamento.</li>
</ol>
<div class="box"><b>Importante:</b> a arte v2 continua tocando no jogo hoje — o código já usa os momentos que ainda servem
(a fenda do Corte, a implosão da Esfera, as raízes em cada criatura). O que falta são os pedaços abaixo. Enquanto eles não
chegam, o jogo completa com os efeitos do próprio Tibia.</div>

<h2 id="s2">2. Resumo dos pedidos</h2>
<table><thead><tr><th>prioridade</th><th>vocação</th><th>magia</th><th>camadas novas</th><th>memória</th><th>em uma frase</th></tr></thead>
<tbody>{''.join(summary)}</tbody></table>
<p><b>A</b> = sem isso a magia está com a arte errada no jogo (comece por aqui). <b>B</b> = a magia funciona, mas falta o
momento principal. <b>C</b> = só conferência.</p>

<h2 id="s3">3. Regras de sempre (lembrete)</h2>
<ul>
  <li>Camadas em <b>2x</b> (1 sqm = 64×64 px), fundo transparente. Paradas e partículas em PNG; flipbooks em APNG com
      frames de tempo igual (os que rodam em loop fecham sem pulo).</li>
  <li><b>Âncora:</b> o centro do arquivo é o centro do sqm (ou da criatura). O que <b>gira</b> é desenhado apontando para a
      direita, com o centro do giro no centro do arquivo; o que <b>estica</b> é esticado pelo jogo ao longo do caminho
      (desenhe 4 sqm de comprimento); <b>chão</b> fica embaixo das criaturas.</li>
  <li><b>luz</b> = camada somada por cima (brilho): desenhe sobre preto transparente, sem contorno escuro.</li>
  <li><b>curvas.csv</b>, uma linha por ponto-chave: <code>momento; camada; t_ms; escala; opacidade; x_sqm; y_sqm;
      rotacao_graus; luz; suavizacao</code> (<code>linear</code>, <code>entrada</code>, <code>saida</code>,
      <code>entrada_saida</code>, <code>saida_forte</code>, <code>estouro</code>). Linhas especiais:
      <code>(luz do mapa)</code> de 0 a 10 e <code>(tremor)</code> leve, médio ou forte.</li>
  <li><b>particulas.csv</b>: <code>momento; imagem; quantidade; atraso_ms; vida_ms; velocidade_sqm_s; espalhamento_graus;
      subida_sqm_s; gravidade_sqm_s2; tamanho; gira; luz</code>.</li>
  <li><b>Orçamento:</b> flipbook até 12 frames e 256×256; no máximo 2 camadas grandes (≥ 256 px) no mesmo momento; até ~24
      partículas. Tudo deste briefing soma ~{mb(total_mem)} MB de memória de vídeo.</li>
  <li>Mande <b>os arquivos completos</b> de <code>curvas.csv</code> e <code>particulas.csv</code> de cada magia (as linhas
      que já existem + as novas), para a pasta do jogo ser trocada inteira.</li>
</ul>
<h3>A identidade das quatro vocações (a mesma da v2)</h3>
{voc_cards}

<h2 id="s4">4. As fichas, magia por magia</h2>
<p>Cada ficha diz o que a magia faz agora, o que da v2 continua em uso, o que deixou de ser usado e as camadas novas.</p>
{''.join(spell_html)}

<h2 id="s5">5. Prévias da janela da Ascensão</h2>
<p>A janela da Ascensão mostra uma imagem parada de cada magia quando o jogador passa o mouse. Oito delas mostravam a
magia antiga (o anel de carga, o orbe voando, o monstro chutado); duas já chegaram, <b>faltam seis</b>, <b>288×144, PNG</b>, sobre o
mesmo chão de teste escuro das atuais. Os ícones 64×64 (<code>game_ascensao/images/magias</code>) continuam valendo.</p>
{previas_fig}
<table class="files"><thead><tr><th>arquivo</th><th>magia</th><th>o que mostrar</th></tr></thead><tbody>{previas_rows}</tbody></table>

<h2 id="s6">6. Entrega e checklist</h2>
<ol class="rules">
  <li><b>Etapa 1 (prioridade A) — ✔ entregue e no jogo:</b> Atordoado, Chute do Dragão e Raízes Errantes, com as prévias
      da janela do Chute e das Raízes.</li>
  <li><b>Etapa 2 (prioridade B) — é a próxima:</b> Corte Sísmico (golpe e execução), Gancho (escudo), Palma (rastro e curva do acerto),
      Passo (onda de chegada), Estilhaço (lança), Esfera (fios, abertura, lento), cada uma com a sua prévia da janela
      (a prévia mostra a arte nova, então sai junto com a magia).</li>
  <li><b>Etapa 3 (prioridade C):</b> conferir o Salto do Titã com 350 ms no ar.</li>
</ol>
<ul>
  <li>Em cada pasta de <code>entrega/</code>: as camadas novas com os nomes exatos, <code>curvas.csv</code> e
      <code>particulas.csv</code> completos e <code>previa_60fps.mp4</code> (a magia inteira, a 60 fps, sobre o chão de teste).</li>
  <li>Em <code>entrega/previas/</code>: as prévias, cada uma na etapa da sua magia.</li>
  <li>Os <code>curvas.csv</code> e <code>particulas.csv</code> que o jogo usa hoje estão em <code>arte_v2_no_jogo/</code>.</li>
  <li>Dúvida de tempo ou de tamanho de área: os números das fichas ("45 ms por sqm", "3×3", "2 sqm") são os do
      servidor; se a arte pedir outro ritmo, avise — dá para ajustar no jogo.</li>
</ul>

<h2 id="s7">7. Retorno da Etapa 1</h2>
<p>As 11 camadas, os csv e as duas prévias entraram no jogo <b>como vieram</b>, sem retoque. Como o jogo usa cada uma, para
você saber o que esperar nas próximas:</p>
<ul>
  <li><b>Atordoado:</b> as estrelas e o anel ficam presos à criatura e acompanham se ela for puxada. A curva de 1500 ms é
      esticada inteira até o tempo do servidor (1000, 1500 ou 2000 ms). Toca no Salto do Titã, no Gancho e no Passo
      Fantasma; o Estilhaço continua com a coroa de cristais.</li>
  <li><b>Chute do Dragão:</b> a <code>partida</code> toca no 1º sqm e a <code>corrida</code> sai do sqm do monk (x 0) até o
      último sqm da faixa (x 5). Quando uma parede corta a faixa, o jogo encurta o x e o tempo na mesma proporção
      (90 ms por sqm) e a <code>faixa_ki</code> é esticada só até ali. Na diagonal tudo gira 45°; indo para a esquerda o
      desenho é espelhado para o dragão não ficar de cabeça para baixo. Sem harmonia o dragão sai a 80% do tamanho e com
      o brilho mais fraco; com 5 de harmonia, no tamanho e brilho que você desenhou.</li>
  <li><b>Raízes Errantes:</b> a <code>erupção</code> toca uma vez no centro do 3×3; o chão rachado fica o tempo do servidor
      (2500 ms) e some em 300 ms. As raízes de cada criatura (<code>prende</code>, <code>preso</code>, <code>solta</code>) e o
      <code>broto</code> nos sqm vazios tocam junto, como antes.</li>
  <li><b>Saíram do jogo</b> (a magia não usa mais): <code>rastro_ki</code>, <code>queda</code> e <code>poeira_1..2</code> do
      Chute; <code>semente</code> e <code>folha_1..2</code> das Raízes. O momento <code>chute</code> do csv ficou sem uso (o
      jogo toca <code>partida</code>).</li>
</ul>
<p>Dois detalhes de csv, só para alinhar (os dois jeitos já funcionam, não precisa reenviar nada):</p>
<ul>
  <li><b><code>(tremor)</code>:</b> o jogo aceita a força na coluna <code>luz</code> (como veio: <code>leve</code>) ou na
      coluna <code>suavizacao</code> com a duração (<code>leve 120 ms</code>, como na v2). Sem duração, ele usa 120 ms.</li>
  <li><b>suavização:</b> a de cada linha vale para o trecho que <b>chega</b> naquele ponto; por isso o <code>-</code> na
      primeira linha de cada camada está certo.</li>
</ul>

</main></body></html>"""
    with open(os.path.join(ROOT, "LEIA-ME.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    print(ROOT)
    print(f"{len(SPELLS)} pedidos, {total_files} camadas, {mb(total_mem)} MB; A/B/C = {by_prio}")


build()
