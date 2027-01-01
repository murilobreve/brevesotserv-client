# Capivaras • revisão 4

![Poses](Poses.png)

[Sprites.zip](Sprites.zip) contém 36 PNGs RGBA de 64 × 64 por variante. Os nomes sem sufixo indicam a pose parada. Os sufixos de 0 a 7 são as fases da caminhada. Este é um estudo para revisão, sem alteração no pacote ativo nem nos quadros de respiração do cliente.

## Pose

A comparação usa interseção sobre união das máscaras opacas, sem recentrar as imagens. A referência é a pose parada do War Bear 370 no pacote 15.25. Esta definição não reproduz exatamente os números estimados na foto.

| Direção | Revisão anterior | Atual | Rapid Boar |
|---|---:|---:|---:|
| Norte | 78,68% | 70,63% | 72,99% |
| Leste | 80,67% | 70,02% | 70,39% |
| Sul | 80,67% | 74,10% | 70,39% |
| Oeste | 78,68% | 79,29% | 72,99% |

Três avaliadores de IA sem histórico viram os sprites sem cavaleiro, um por vez. Os três responderam capivara primeiro em leste, oeste e sul. O norte recebeu três respostas de urso. Após repintar a cabeça, três novos avaliadores receberam apenas a vista norte e responderam capivara. O oeste também foi retestado isoladamente após a limpeza da mandíbula, com três respostas de capivara.

No teste cego de traço, cada avaliador recebeu uma ordem sorteada com seis oficiais e a candidata. Os três localizaram a nova, com ressalvas sobre simetria, inclinação da sela e volume nas vistas verticais. A média da pose foi 8,27. Essas notas não avaliam o andar nem a dourada.

| Folha | Coluna escolhida e correta | Nota |
|---|---|---:|
| [1](Teste1.png) | C | 8,4 |
| [2](Teste2.png) | B | 8,2 |
| [3](Teste3.png) | A | 8,2 |

## Movimento

![Comparação a 50 ms](Dupla-50ms.gif)

As colunas mostram leste, oeste, sul e norte. Para cada cor há uma linha com o outfit 128 montado e outra sem cavaleiro. O piso se desloca 4 pixels por fase, totalizando 32. Os outros ritmos são [80 ms](Dupla-80ms.gif) e [30 ms](Dupla-30ms.gif).

A leitura das folhas de 1344 × 768 usa a moda de cor no centro 5 × 5 de cada quadrado de 7 × 7, após ajuste da grade por vizinho mais próximo. As pernas laterais pintadas fornecem o ciclo e os apoios transpostos. As folhas verticais orientam o volume, com cabeças específicas por direção. O deslocamento usa RIDER de nod_head.py e moved de mount_bob.py sem atraso da cabeça. A dourada reutiliza o corpo de cada fase, com transferência de paleta e coroa da folha pintada.

[Passos.csv](Passos.csv) registra os centros dos apoios pela linha opaca mais baixa de cada pata, o deslocamento da sela no eixo transversal, a coordenada longitudinal da borda traseira e a fração de pixels alterados entre quadros sobre a união das áreas opacas. Medições na castanha. Os apoios da dourada têm máscaras idênticas. A borda manteve a posição do 370 nas 32 combinações. A conferência foi feita nos arquivos renderizados fora do jogo.
