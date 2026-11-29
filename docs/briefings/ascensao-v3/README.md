# Ascensão — artes v3 · briefing

Em 2026-11-29 nove magias da Ascensão foram refeitas no servidor para serem de
um aperto só (`scripts/skillshot`; o porquê e os números estão no `AGENTS.md`
do servidor, "Skillshots of the Ascensão"). A arte v2 continua em uso: o jogo
manda os momentos dela que ainda servem. Este briefing pede ao designer só o
que falta ou não combina mais: o atordoado de todas as vocações, o dragão
correndo do Chute, a erupção das Raízes, o escudo do Gancho, o golpe e a
execução do Corte, a lança do Estilhaço, os fios da Esfera, a onda do Passo, a
curva de acerto da Palma e as 8 prévias da janela.

`gerar/v3_spec.py` é a fonte única (uma ficha por magia: o que ela faz agora,
os momentos que o servidor manda, o que da v2 continua, as camadas novas e os
tempos). `gerar/v3_build.py` monta o pacote (`Ascensao - artes v3 - briefing
v2`, que não fica no repositório): o `LEIA-ME.html`, a lista de camadas em
CSV, os modelos de curvas e partículas, a pasta `entrega/` com os nomes
esperados, as prévias de hoje como referência e `arte_v2_no_jogo/` (as camadas,
o `curvas.csv` e o `particulas.csv` das nove magias como estão em
`modules/game_skillshot/images/`, de onde o designer parte para mandar os csv
completos). As paletas e o CSS vêm dos
briefings anteriores.

    python3 gerar/v3_build.py <pasta de saída>
    node ../magias-do-renascimento/gerar/pdf.js "<pasta de saída>/Ascensao - artes v3 - briefing v2"
    cd <pasta de saída> && zip -qr "Ascensao - artes v3 - briefing v2.zip" "Ascensao - artes v3 - briefing v2"

## Quando a entrega chegar

As camadas novas entram na pasta da magia em
`modules/game_skillshot/images/<magia>/`, com o `curvas.csv` e o
`particulas.csv` completos do designer. Cada pedido precisa de um momento novo
no cliente (`modules/game_skillshot/<magia>.lua`) e, quando o servidor ainda
não o manda, do evento no servidor: o `atordoado` (hoje só o efeito do Tibia),
o `escudo` do Gancho, a `execução` do Corte, a `erupção` das Raízes, o `puxão`
da Esfera e a `corrida` do Chute. As prévias vão para
`modules/game_ascensao/images/previas/`.
