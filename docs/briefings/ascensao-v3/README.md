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
    node ../magias-do-renascimento/gerar/pdf.js "<pasta de saída>/Ascensao - artes v3 - briefing v3"
    cd <pasta de saída> && zip -qr "Ascensao - artes v3 - briefing v3.zip" "Ascensao - artes v3 - briefing v3"

## Quando a entrega chegar

As camadas novas entram na pasta da magia em
`modules/game_skillshot/images/<magia>/`, com o `curvas.csv` e o
`particulas.csv` completos do designer. Cada pedido precisa de um momento novo
no cliente (`modules/game_skillshot/<magia>.lua`) e, quando o servidor ainda
não o manda, do evento no servidor: o `atordoado` (hoje só o efeito do Tibia),
o `escudo` do Gancho, a `execução` do Corte, a `erupção` das Raízes, o `puxão`
da Esfera e a `corrida` do Chute. As prévias vão para
`modules/game_ascensao/images/previas/`.

## Etapa 1 no jogo (2026-11-29)

O designer entregou os três pedidos de prioridade A ("Mythos Ascensão v3 —
Etapa 1": as camadas da v2 que continuam, as novas, os csv já mesclados e as
prévias do Chute e das Raízes). Estão no jogo:

- **Atordoado** (`images/atordoado`, `stun.lua`, fx `stun`): o servidor chama
  `Skillshot.stunned(alvo, ms)` no Salto do Titã, no Gancho do Carrasco e no
  Passo Fantasma; a curva de 1500 ms é esticada até o `ms`.
- **Chute do Dragão** (`images/chute`, `kick.lua`): `run` (o dragão corre os
  `n` sqm livres da faixa, 90 ms cada, maior e mais brilhante com a harmonia
  `h`) e `end` (se desfaz no último sqm), para o cliente que avisa `kick2`. O
  x da curva vai do sqm do monk (0) ao último (5) e é encolhido quando uma
  parede corta a faixa. Saíram `rastro_ki`, `queda` e `poeira_1..2`.
- **Raízes Errantes** (`images/raizes`, `seed.lua`): `erupt` no 3×3, para o
  cliente que avisa `seed2`; o chão rachado fica o `ms` do servidor. Saíram
  `semente` e `folha_1..2`.

Faltam as etapas B e C do briefing e as outras seis prévias da janela. O
pacote passou a `briefing v3`: as três fichas entregues ficam marcadas
(`entregue=True` em `v3_spec.py`, `PREVIAS_ENTREGUES`), a lista de camadas e a
pasta `entrega/` trazem só o que falta, e o LEIA-ME ganhou o "Retorno da
Etapa 1" (como o jogo usa cada camada). Os briefings antigos (Renascimento 1 e
2, ET de Varginha, Ascensão v2) usam de referência a arte v1 que saiu do
repositório: para gerá-los de novo, aponte `CLIENT_MODULES` para um `modules/`
do commit anterior a `16486c55` (o ET também procura `tools/` ao lado dele).

## Etapas 2 e 3 no jogo (2026-11-30)

O designer entregou o resto ("Mythos Ascensão v3 — Etapas 2 e 3": seis magias
com as camadas da v2 que continuam, as novas, os csv mesclados e as seis
prévias; do Salto só o vídeo de conferência, sem arquivo novo). O briefing está
completo: todas as fichas ficam `entregue=True`.

- **Corte Sísmico** (`crack.lua`): `swing` (o arco do golpe na frente do
  knight, virado para a mira) e `x` no `cut` que acerta um alvo abaixo de 30%
  (a `execução` no lugar do `acerto`). Saíram as camadas da carga.
- **Gancho do Carrasco** (`hook.lua`, cliente que avisa `hook2`): `shield`
  (casca e runas presas ao knight pelo `ms`), `absorb` (o clarão a cada golpe
  absorvido) e `shieldEnd` (gasto antes do tempo; no fim do tempo o cliente
  quebra sozinho). O anel de `preso` passou a 2000 ms na curva.
- **Palma Sônica** (`palm.lua`): o `onda_rastro` atrás da onda e o `acerto`
  com a palma (virada para o lado de onde a onda veio), a onda no chão, a
  tinta e o tremor. Saíram o selo e o avanço.
- **Passo Fantasma** (`step.lua`): a `chegada_onda` e o brilho no 3×3 da
  chegada, com tremor. Saíram o corte e o bônus.
- **Estilhaço de Gelo** (`shard.lua`): a `lanca`, o brilho e o `lanca_rastro`
  no lugar do orbe. Saiu a geada.
- **Esfera do Vazio** (`orb.lua`): a `abertura` no aperto; `pull` (um fio do
  centro até onde cada puxado estava, `w`, e o `lento_anel` nos pés dos lentos,
  `ids`, pelo `ms`). Saíram o orbe voando e o seu fim.
