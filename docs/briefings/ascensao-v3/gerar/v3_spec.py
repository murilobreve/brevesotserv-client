# -*- coding: utf-8 -*-
# Ascensao - artes v3: o que as magias refeitas em 2026-11-29 precisam de arte.
# Fonte unica do briefing (v3_build.py le daqui). As vocacoes, paletas e a
# linguagem de cada uma continuam as do briefing v2 (../ascensao-v2/gerar/asc_spec.py).

# tipo: "parada" (PNG de 1 frame, o jogo anima por curvas), "flipbook" (APNG
# curto, o jogo mistura os frames), "particula" (PNG pequeno espalhado em
# varias copias), "relogio" (APNG tocado no tempo exato do aviso)
# blend: "normal" ou "luz" (somada por cima, como brilho)
# extra: "gira" (desenhada apontando para a direita, o jogo gira para a
# direcao), "estica" (o jogo estica ao longo do caminho), "chao" (fica
# embaixo das criaturas)


def L(nome, tipo, w, h, momento, desc, frames=1, blend="normal", extra=""):
    return {"nome": nome, "tipo": tipo, "w": w, "h": h, "frames": frames, "blend": blend,
            "extra": extra, "momento": momento, "desc": desc}


def parts(prefix, n, w, momento, desc, blend="normal"):
    return [L(f"{prefix}_{i}", "particula", w, w, momento, desc if i == 1 else "↑ outra variação", blend=blend) for i in range(1, n + 1)]


# prioridade: "A" sem isso a magia fica com a arte errada; "B" melhora muito;
# "C" acabamento
SPELLS = [
    # ------------------------------------------------------------ geral
    dict(voc="geral", key="atordoado", entregue=True, resumo="Cinco magias atordoam agora e só o Estilhaço tem arte para isso.", nome="Atordoado (de todas as vocações)", caminho="efeito de estado", words="—", prio="A",
         agora="Cinco magias agora atordoam (a criatura fica parada e para de atacar por 1 a 2 s): Salto do Titã, Gancho do "
               "Carrasco, Passo Fantasma, Estilhaço de Gelo e as Raízes. Só o Estilhaço tem arte para isso (a coroa de "
               "cristais). Nas outras o jogo mostra as estrelinhas do Tibia.",
         momentos="atordoado (o servidor manda a criatura e por quantos ms: 1000, 1500 ou 2000).",
         aproveita=[],
         direcao="Um efeito NEUTRO, que sirva para knight e monk: três estrelas/faíscas girando em elipse sobre a cabeça da "
                 "criatura, com um anel fino de tontura. Lê de longe e não cobre a criatura. Entra rápido (80 ms), gira o "
                 "tempo todo e some nos últimos 200 ms.",
         camadas=[
             L("atordoado_estrelas", "flipbook", 96, 64, "atordoado", "As estrelas girando em elipse sobre a cabeça (o giro completo em loop, 8 frames).", frames=8),
             L("atordoado_anel", "parada", 96, 48, "atordoado", "Anel fino de tontura embaixo das estrelas; o jogo pulsa por curva.", blend="luz"),
         ],
         curvas="A âncora é o centro da criatura; ponha as estrelas a +0,9 sqm de altura (y_sqm). O jogo estica a duração até o "
                "`ms` do servidor: desenhe a curva para 1500 ms com entrada em 80 ms e saída nos últimos 200 ms."),
    # ------------------------------------------------------------ knight
    dict(voc="knight", key="corte", entregue=True, resumo="Sem carga: falta o gesto do golpe e a execução (alvo com pouca vida).", nome="Corte Sísmico", caminho="Reaver · alvo único", words="exori tera ico", prio="B",
         agora="NÃO tem mais carga. Um aperto: a fenda corre do knight na direção do mouse (45 ms por sqm, até 5 sqm) e "
               "estoura embaixo do PRIMEIRO monstro que encontrar — só ele leva o dano, o maior do knight. Se o alvo estiver "
               "abaixo de 30% de vida, o golpe é 50% mais forte (execução).",
         momentos="corte (um sqm por vez, 45 ms cada) → acerto (no sqm do alvo) OU execução (acerto em alvo com pouca vida).",
         aproveita=["fenda_h / fenda_v / fenda_ne / fenda_nw, fenda_brilho, rocha_1..3, poeira — continuam, só mais rápidas",
                    "acerto_nucleo, acerto_onda — o acerto normal",
                    "carga_runas, carga_brilho, carga_fagulha_1..3, cheia_flash — NÃO são mais usadas (pode aposentar)"],
         direcao="A magia agora é instantânea e precisa parecer um golpe só, seco. Falta o GESTO de saída (hoje a fenda "
                 "simplesmente começa no chão) e falta a EXECUÇÃO ler diferente do acerto comum: maior, mais vermelha, com "
                 "sensação de sentença.",
         camadas=[
             L("golpe_arco", "parada", 128, 128, "golpe", "Arco de lâmina com brasa na frente do knight no instante do aperto (apontando para a direita; dura ~120 ms).", blend="luz", extra="gira"),
             L("golpe_faisca", "parada", 64, 64, "golpe", "Faísca no chão onde a lâmina bate, de onde a fenda nasce.", blend="luz"),
             L("execucao_nucleo", "parada", 192, 192, "execução", "Estouro de magma maior e mais vermelho que o acerto_nucleo (alvo abaixo de 30% de vida).", blend="luz"),
             L("execucao_fenda", "parada", 192, 192, "execução", "Cratera/rachadura em estrela sob o alvo, com brasa que fica ~1 s e esfria pela curva.", extra="chao"),
             *parts("execucao_brasa", 2, 32, "execução", "Brasas subindo do estouro.", blend="luz"),
         ],
         curvas="`corte`: refaça a curva das fendas para 45 ms por sqm (era 60). `golpe`: 0 → 120 ms. `execução`: núcleo 0 → 400 ms, "
                "a cratera fica até 1200 ms. Tremor: médio no acerto, forte na execução."),
    dict(voc="knight", key="salto", entregue=True, resumo="Só conferir: 350 ms no ar em vez de 600.", nome="Salto do Titã", caminho="Juggernaut · área", words="exani gran ico", prio="C",
         agora="Mesma magia, mais rápida: o knight fica 350 ms no ar (eram 600), cai até 5 sqm adiante, fere e ATORDOA por "
               "1 s quem estiver a até 2 sqm. Não empurra mais ninguém.",
         momentos="salto (350 ms) → queda (5×5) → atordoado nos atingidos (efeito geral acima).",
         aproveita=["tudo: saida_poeira, saida_anel, sombra, alvo_relogio, queda_nucleo, onda, rachaduras, poeira_anel, rocha_1..3"],
         direcao="A arte serve como está. O único pedido é conferir a prévia: o relógio das runas (alvo_relogio) agora fecha "
                 "em 350 ms; se ficar corrido demais com 12 frames, mande uma versão de 8.",
         camadas=[],
         curvas="Nenhuma camada nova. O jogo já encolhe o tempo do `salto` para 350 ms (scaleTime)."),
    dict(voc="knight", key="gancho", entregue=True, resumo="Falta o escudo que o knight ganha por 6 s.", nome="Gancho do Carrasco", caminho="Bastion · utilidade", words="exori grip", prio="B",
         agora="O gancho voa mais rápido (60 ms por sqm, até 7 sqm), puxa o primeiro monstro para o lado do knight, ATORDOA "
               "por 2 s e — novo — deixa no knight um ESCUDO de 15% da vida dele por 6 s (absorve dano de monstros).",
         momentos="voo → acerto → puxão (a criatura chega ao lado, atordoada 2000 ms) → escudo no knight (6000 ms) → o escudo "
                  "absorve um golpe (pisca) → o escudo acaba; ou erro.",
         aproveita=["gancho, corrente_elo, rastro, impacto_nucleo, impacto_onda, faisca_1..3, puxao_arrasto, puxao_anel, erro_poeira — tudo continua",
                    "puxao_anel: hoje dura 600 ms; passa a ficar os 2 s do atordoamento"],
         direcao="Falta o ESCUDO. É a parte nova e a que o jogador precisa enxergar: enquanto ele dura o knight está "
                 "protegido. Uma casca de aço com runas de brasa em volta do knight, discreta parada, que acende quando "
                 "absorve um golpe e se desfaz em fagulhas quando acaba.",
         camadas=[
             L("escudo_casca", "parada", 128, 128, "escudo", "Casca/cúpula de aço translúcida em volta do knight (fica os 6 s; o jogo pulsa de leve por curva)."),
             L("escudo_runas", "parada", 128, 128, "escudo", "Runas de brasa girando devagar na casca.", blend="luz"),
             L("escudo_golpe", "parada", 128, 128, "absorve", "Clarão quando o escudo absorve um golpe (~150 ms).", blend="luz"),
             L("escudo_quebra", "flipbook", 128, 128, "fim", "A casca se partindo em placas quando o escudo acaba (6 frames).", frames=6),
             *parts("escudo_fagulha", 2, 32, "fim", "Fagulhas de brasa da quebra.", blend="luz"),
         ],
         curvas="`escudo`: entra em 150 ms, fica até 6000 ms (o jogo corta antes se o escudo for gasto). `absorve`: 0 → 150 ms. "
                "`fim`: 0 → 350 ms. `voo`: refaça para 60 ms por sqm (era 90)."),
    # ------------------------------------------------------------ monk
    dict(voc="monk", key="palma", entregue=True, resumo="O acerto virou o momento principal: curva nova e rastro.", nome="Palma Sônica", caminho="Tigerclaw · alvo único", words="exori sonic pug", prio="B",
         agora="NÃO tem mais marca nem salto. Um aperto: a onda voa (50 ms por sqm, até 7 sqm) e acerta o primeiro monstro "
               "com o golpe mais forte do monk. Gera 2 de harmonia.",
         momentos="voo → acerto (o golpe forte) ; ou erro.",
         aproveita=["onda (o crescente sônico e os ecos), erro, acerto_nucleo, acerto_onda, tinta_1..3",
                    "golpe_palma, golpe_onda — eram do salto; passam a ser o ACERTO (a palma gigante de ki no alvo)",
                    "marca, marca_brilho, avanco_pincelada — NÃO são mais usadas"],
         direcao="O acerto agora é o momento principal (antes era o salto). Quero a palma gigante de ki batendo no alvo no "
                 "instante em que a onda chega. As camadas existem (golpe_palma, golpe_onda): o pedido é uma CURVA nova de "
                 "acerto que as use, e um rastro mais comprido para a onda rápida.",
         camadas=[
             L("onda_rastro", "parada", 256, 64, "voo", "Rastro de ki atrás do crescente, para a onda rápida não parecer um ponto pulando.", blend="luz", extra="estica gira"),
         ],
         curvas="`acerto` (novo): golpe_palma entra em 40 ms no sqm do alvo (escala 0,6 → 1,2), golpe_onda abre até 2 sqm em "
                "300 ms, tinta espirra; tremor médio. `voo`: 50 ms por sqm (era 80)."),
    dict(voc="monk", key="chute", entregue=True, resumo="Virou uma faixa de 3×5 sqm: precisa do dragão correndo.", nome="Chute do Dragão", caminho="Whirlwind · área", words="exori dra pug", prio="A",
         agora="MUDOU DE VERDADE. Não chuta mais um monstro para longe. Agora um dragão de ki sai do monk e CORRE 5 sqm na "
               "direção do mouse, com 3 sqm de LARGURA, ferindo tudo no caminho (90 ms por sqm). Solta a harmonia: quanto "
               "mais harmonia (0 a 5), mais forte.",
         momentos="partida (o rugido no 1º sqm) → corrida (um sqm por vez, 5 sqm, 90 ms cada; a faixa tem 3 sqm de largura) → "
                  "batida (em cada criatura atingida) → fim (o dragão se desfaz no último sqm ou na parede).",
         aproveita=["dragao, dragao_brilho — hoje aparecem só no 1º sqm (o rugido): servem para a PARTIDA",
                    "atropelo_nucleo, atropelo_onda — a batida em cada atingido",
                    "rastro_ki (256×64) — é fino demais: cobre 1 sqm de largura e a magia agora pega 3",
                    "queda — era o monstro chutado caindo; não combina mais com o fim"],
         direcao="Hoje o jogador vê a cabeça do dragão no primeiro sqm e um risco fino no meio: não dá para ver que a magia "
                 "pega 3 sqm de largura. Preciso de um DRAGÃO DE KI CORRENDO a faixa inteira: corpo comprido de tinta e ki "
                 "dourado, largo como a faixa, que avança e se desfaz no fim. Com harmonia cheia ele deve parecer maior e "
                 "mais brilhante (o jogo aumenta escala e opacidade por código; mande o desenho no tamanho 'cheio').",
         camadas=[
             L("dragao_corrida", "flipbook", 256, 192, "corrida", "O dragão de ki correndo, visto de cima, apontando para a direita: cabeça à frente, corpo ondulando (8 frames em loop). 192 px de altura = os 3 sqm de largura da faixa.", frames=8, extra="gira"),
             L("dragao_corrida_brilho", "parada", 256, 192, "corrida", "Brilho dourado do corpo.", blend="luz", extra="gira"),
             L("faixa_ki", "parada", 256, 192, "corrida", "A faixa de ki/tinta que ele deixa no chão, com as bordas marcando os 3 sqm; o jogo estica pelos 5 sqm.", blend="luz", extra="estica gira chao"),
             L("fim_dissipa", "flipbook", 192, 192, "fim", "O dragão se desfazendo em pinceladas e ki no último sqm (8 frames).", frames=8, extra="gira"),
             *parts("ki_fagulha", 2, 32, "corrida", "Fagulhas de ki soltas pela faixa.", blend="luz"),
         ],
         curvas="`partida`: como hoje (dragao + brilho, 0 → 520 ms no 1º sqm). `corrida`: 450 ms para os 5 sqm (x_sqm 0 → 5), a "
                "faixa entra junto e some até 900 ms. `batida`: como hoje. `fim`: 0 → 400 ms no último sqm. Tremor leve na partida."),
    dict(voc="monk", key="passo", entregue=True, resumo="Falta a onda 3×3 que mostra quem fica atordoado na chegada.", nome="Passo Fantasma", caminho="Serene · utilidade", words="exani tera pug", prio="B",
         agora="NÃO atravessa mais monstro. Um aperto: o monk some e reaparece no sqm do mouse (até 4 sqm) e ATORDOA por "
               "1,5 s quem estiver colado no ponto de chegada (os 8 sqm em volta). Não tem mais sequência nem bônus.",
         momentos="passo (some em `f`, risco até `t`, chega) → atordoado nos vizinhos da chegada (efeito geral).",
         aproveita=["saida_vulto, rastro, chegada_anel, chegada_flash, fagulha_1..2 — continuam",
                    "corte (o arco no monstro atravessado), bonus_aura, bonus_chama — NÃO são mais usadas"],
         direcao="Falta mostrar a ÁREA do atordoamento: hoje a chegada é um anel de 2 sqm e o jogador não vê que quem está "
                 "colado fica tonto. Uma onda de ki jade abrindo do ponto de chegada até cobrir o 3×3.",
         camadas=[
             L("chegada_onda", "parada", 192, 192, "chegada", "Onda de choque de ki jade no chão, do centro até a borda do 3×3 (o jogo abre por escala).", extra="chao"),
             L("chegada_onda_brilho", "parada", 192, 192, "chegada", "Brilho da onda.", blend="luz"),
         ],
         curvas="`chegada`: a onda abre de 0,2 a 1,0 em 180 ms e some até 450 ms; tremor leve."),
    # ------------------------------------------------------------ druid
    dict(voc="druid", key="estilhaco", entregue=True, resumo="O orbe lento virou um projétil rápido: uma lança de gelo.", nome="Estilhaço de Gelo", caminho="Frostfang · alvo único", words="exori frigo vis", prio="B",
         agora="NÃO é mais o orbe lento que se estoura no segundo aperto. Um aperto: um estilhaço RÁPIDO (40 ms por sqm, até "
               "8 sqm) acerta o primeiro monstro com o golpe mais forte do druid, estoura ali (3×3), atordoa por 1,5 s e fere "
               "de leve os vizinhos.",
         momentos="voo (rápido) → estouro no alvo (3×3) com a coroa nos atordoados ; ou some no fim do caminho.",
         aproveita=["estilhaco_nucleo, estilhaco_onda, nevoa, lasca_1..3, cristal_1..2, atordoado (a coroa de cristais), desfazendo — continuam",
                    "orbe, orbe_brilho — o orbe redondo 'flutuando' não combina com um projétil rápido",
                    "geada — era o rastro de quem o orbe atravessava; NÃO é mais usada"],
         direcao="O projétil precisa ler como uma LANÇA de gelo disparada, não um orbe passeando: uma lasca comprida e "
                 "facetada com rastro frio. O estouro que já existe é ótimo e fica.",
         camadas=[
             L("lanca", "parada", 96, 48, "voo", "A lasca de gelo comprida e facetada, apontando para a direita. Substitui o orbe.", extra="gira"),
             L("lanca_brilho", "parada", 96, 48, "voo", "Brilho frio em volta.", blend="luz", extra="gira"),
             L("lanca_rastro", "parada", 256, 32, "voo", "Rastro de névoa e cristais atrás dela.", blend="luz", extra="estica gira"),
         ],
         curvas="`voo`: 40 ms por sqm (era 200). O `estouro` não muda."),
    dict(voc="druid", key="raizes", entregue=True, resumo="Falta a erupção do 3×3 no chão (hoje só as raízes em cada criatura).", nome="Raízes Errantes", caminho="Verdant · utilidade", words="exori tera vis", prio="A",
         agora="NÃO é mais a semente lenta. Um aperto: as raízes BROTAM NA HORA no 3×3 sob o mouse (até 7 sqm) e prendem por "
               "2,5 s todos os monstros que estiverem ali, envenenando.",
         momentos="erupção (o 3×3 inteiro, de uma vez) → preso (as raízes em cada criatura, 2500 ms) → solta ; broto nos sqm vazios.",
         aproveita=["raizes_crescendo, raizes_presas, raizes_soltando — em cada criatura presa, como hoje",
                    "broto — nos sqm sem ninguém", "acerto_nucleo, terra_1..2, bolha_1..2 — continuam",
                    "semente, folha_1..2 — o voo acabou; NÃO são mais usadas"],
         direcao="Hoje cada criatura ganha suas raízes e os sqm vazios ganham um brotinho, mas não existe o momento da ÁREA: "
                 "o jogador não vê o 3×3 se abrir. Quero o chão rachando em anel e raízes grossas saindo em espiral do "
                 "centro para as bordas do 3×3, que depois afundam.",
         camadas=[
             L("erupcao_chao", "parada", 192, 192, "erupção", "Chão do 3×3 rachado, com terra revolvida (fica os 2,5 s e some pela curva).", extra="chao"),
             L("erupcao_raizes", "flipbook", 192, 192, "erupção", "Raízes grossas brotando em espiral do centro até as bordas do 3×3 (10 frames, uma vez).", frames=10),
             L("erupcao_brilho", "parada", 192, 192, "erupção", "Brilho verde da seiva no instante em que brotam.", blend="luz"),
         ],
         curvas="`erupção`: raízes em 250 ms, o chão fica até 2500 ms e some em 300 ms; tremor leve. As camadas de `preso` não mudam "
                "(o jogo já usa 2500 ms)."),
    # ------------------------------------------------------------ sorcerer
    dict(voc="sorcerer", key="esfera", entregue=True, resumo="Falta mostrar o puxão: fios até o centro, a abertura e o lento.", nome="Esfera do Vazio", caminho="Arcanist · utilidade", words="exevo vis mort", prio="B",
         agora="NÃO voa mais. Um aperto: o vazio se abre no sqm do mouse (até 7 sqm), IMPLODE, puxa para o centro tudo que "
               "estiver a até 2 sqm e deixa lento por 3 s. Serve para juntar o bando antes do Meteoro.",
         momentos="implosão (260 ms) → puxão (cada criatura é arrastada para perto do centro) → explosão (2 sqm) → lento (3000 ms nos atingidos).",
         aproveita=["implosao, explosao_nucleo, explosao_onda, fragmento_1..3 — a implosão e a explosão servem muito bem",
                    "esfera, esfera_anel, esfera_brilho, rastro, desfazendo — eram do voo; NÃO são mais usadas"],
         direcao="A implosão já existe, mas nada mostra as criaturas sendo PUXADAS: elas simplesmente mudam de lugar. Quero "
                 "fios de vazio ligando cada criatura ao centro no instante do puxão, e um sinal nos pés de quem ficou lento.",
         camadas=[
             L("puxao_fio", "parada", 256, 32, "puxão", "Fio/tentáculo de vazio do centro até a criatura (apontando para a direita; o jogo estica e gira).", blend="luz", extra="estica gira"),
             L("abertura", "parada", 192, 192, "implosão", "Círculo rúnico do Arconte no chão onde o vazio abre, marcando os 2 sqm (aparece no aperto, gira e fecha).", extra="chao"),
             L("lento_anel", "parada", 96, 96, "lento", "Anel de vazio nos pés de quem ficou lento (3 s, pulsa e some).", extra="chao"),
         ],
         curvas="`implosão`: a abertura entra em 60 ms, gira e fecha até 260 ms. `puxão`: 260 → 420 ms, o fio encurta (estica 1 → 0). "
                "`lento`: 0 → 3000 ms."),
]

VOC_NOME = {"geral": "Todas as vocações", "knight": "Knight", "monk": "Monk", "druid": "Druid", "sorcerer": "Sorcerer"}
VOC_ORDER = ["geral", "knight", "monk", "druid", "sorcerer"]

# as previas paradas da janela da Ascensao (288x144, as do briefing v2) que
# precisam ser refeitas porque mostram a magia antiga
# as pedidas que ja chegaram e estao no jogo (a Etapa 1 em 2026-11-29, as
# Etapas 2 e 3 em 2026-11-30: todas)
PREVIAS_ENTREGUES = {"chute", "raizes", "corte", "gancho", "palma", "passo", "estilhaco", "esfera"}

PREVIAS = [
    ("corte", "Corte Sísmico", "Sem o anel de carga: o arco do golpe à esquerda, a fenda correndo e o estouro no alvo."),
    ("gancho", "Gancho do Carrasco", "O gancho acertando, a criatura puxada com o anel nos pés e o knight com o escudo."),
    ("palma", "Palma Sônica", "A onda voando e a palma gigante batendo no alvo (sem o selo e sem o salto)."),
    ("chute", "Chute do Dragão", "O dragão correndo a faixa de 3 sqm de largura, com dois ou três monstros sendo atingidos."),
    ("passo", "Passo Fantasma", "O vulto na saída, o risco, a chegada com a onda 3×3 e os vizinhos atordoados."),
    ("estilhaco", "Estilhaço de Gelo", "A lança de gelo com rastro e o estouro no alvo."),
    ("raizes", "Raízes Errantes", "A erupção do 3×3 com dois ou três monstros presos."),
    ("esfera", "Esfera do Vazio", "A implosão com os fios puxando três monstros para o centro."),
]
