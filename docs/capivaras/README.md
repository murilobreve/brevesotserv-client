# Capivara em revisão

A pose está em parada/ como quatro PNGs RGBA de 64 × 64. O pacote do cliente permanece intacto. O arquivo inicial.zip guarda a versão reprovada anterior a estes ajustes.

## Encaixe do outfit 128

![Comparação ampliada](Final-6x.png)

A linha ciano passa pelo centro do pixel da borda dourada traseira. Cada coluna mostra a fase 0, ampliada 6× sem interpolação. Sela-6x registra o ajuste anterior ao pelo. Final-6x traz a nova pintura. Os CSVs incluem todas as fases. Em Encaixe-32.png cada grupo de três linhas mostra War Bear, main e candidata, em ordem norte, leste, sul e oeste. As colunas são as fases 0 a 7.

A composição usa ride() do cliente, sem deslocar o cavaleiro. A candidata é a pose estática nas oito alturas da sela, sem novo ciclo de patas. O quadril é um marco visual estimado no outfit, pois o sprite não fornece uma articulação. No eixo longitudinal, medimos a partir do início opaco da caixa do cavaleiro, somando 15 px em leste/sul ou 16 em oeste/norte. O mesmo marco vale para as três montarias. O erro relativo entre as bordas independe dessa escolha. Para localizar a borda, procuramos a maior concentração transversal de dourado na região traseira da sela. No main a borda é curva e o ponto medido pode variar.

| Vista | Eixo | Quadril | Borda inicial do estudo | Borda final | War Bear |
|---|---|---:|---:|---:|---:|
| Norte | y | 40 | 38 | 50 | 50 |
| Oeste | x | 40 | 38 | 50 | 50 |
| Leste | x | 30 | 24 | 20 | 20 |
| Sul | y | 30 | 24 | 20 | 20 |

A borda final está a 10 px do marco nas 32 combinações. A vista sul é a transposta de leste e a norte é a transposta de oeste.

## Pelo

Para comparar com a mesma régua, usamos as laterais na fase 0 do War Bear e a pose parada da candidata. A máscara aproxima o pelo por cor, excluindo transparência, borda externa, dourado e regiões da sela e correia. O contraste é a diferença absoluta média de luminância entre vizinhos horizontais e verticais da máscara. Um pixel é liso se nenhum desses vizinhos difere mais de 9 em 255. Sem o algoritmo da foto, os valores são estimativas próprias.

| Sprite | Liso | Contraste |
|---|---:|---:|
| War Bear | 9,7% | 17,85 |
| Estudo inicial | 22,2% | 10,28 |
| Revisão | 12,0% | 15,33 |

## Avaliação cega da pose

Três avaliadores de IA independentes por rodada, sem histórico, receberam cada um uma folha sorteada com sete montarias em quatro direções. Julgaram o traço, sem considerar o catálogo. Em cada rodada os três identificaram a candidata.

| Rodada | Letras da candidata e escolhas | Confiança | Notas |
|---|---|---|---|
| 1 | E, F, F | 65%, 85%, 75% | 7, 7, 7 |
| 2 | F, E, E | 60%, 45%, 65% | 7, 6,5, 7 |
| 3 | D, E, A | 65%, 65%, 55% | 7,5, 7, 8 |

Continuam visíveis o peso do contorno nas patas, brilhos isolados e regularidade da sela. A pose segue reprovada. A caminhada não foi retomada.
