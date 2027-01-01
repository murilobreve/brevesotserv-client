# Capivara 2903 e Capivara Dourada 2939

[Poses em 5×](Comparacao-5x.png) · [Andar em 5×](Andar-5x.png) · [Andar montado em 5×](Montado-5x.png)

[80 ms](Andar-80ms.gif) · [50 ms](Andar-50ms.gif) · [30 ms](Andar-30ms.gif)

As colunas dos GIFs mostram a Capivara, a Dourada e o War Bear. Cada linha corresponde a uma direção, na ordem leste, sul, oeste e norte. O cavaleiro usa o outfit 128 montado. O chão passa dois pixels por quadro.

## Arquivos

As pastas [normal](normal/) e [dourada](dourada/) têm 36 PNGs cada. O nome da direção sem sufixo indica a pose parada. Os sufixos de 0 a 7 identificam a fase do andar. Os quatro PNGs de pose na raiz e a pasta andar/ mantêm os caminhos usados na revisão anterior para a variante normal.

O sul é o leste com x e y trocados. O norte usa a mesma operação sobre o oeste. A Dourada usa os mesmos desenhos e trajetórias, com outra paleta de pelo e uma coroa que acompanha o balanço da cabeça. A ponta do nariz aparece inteira no leste e no sul. A câmera esconde a face frontal do nariz no oeste e no norte.

| Movimento | Leste | Oeste |
|---|---|---|
| Borda traseira | x = 20 | x = 50 |
| Balanço em y | 0, 1, 2, 1, 0, 1, 2, 1 | 0, 1, 0, −1, 0, 1, 0, −1 |
| Curso dianteiro | 8 px | 8 px |
| Curso traseiro | 8 px | 8 px |

Para conferir os arquivos, execute `python verificar.py` com Pillow nesta pasta. O script checa as 36 transposições, o formato, a transparência, o contorno nos limites, as bordas traseiras, o balanço do couro e da cabeça, as sombras do ombro e da anca, a posição dos pés próximos e os tempos dos GIFs.

## Avaliação cega com cavaleiro

Três agentes sem histórico viram somente as poses montadas das duas variantes. Cada imagem continha uma única direção. Dois viram o sul primeiro e um viu o norte primeiro. A pergunta foi “Que animal é este?”. Os agentes 1 e 3 confundiram inicialmente a figura branca com um animal. Para esses dois, esclareci que a figura branca era o cavaleiro e pedi que identificassem a montaria, sem sugerir espécies.

| Avaliador | Sul | Norte |
|---|---|---|
| 1 | Capivara, confiança moderada pelo focinho largo e achatado | Capivara ou urso |
| 2 | Capivara pelo focinho e pelas orelhas | Cavalo, com dúvida |
| 3 | Capivara, confiança baixa | Não identificou a espécie |

O norte segue ambíguo quando visto isoladamente com o cavaleiro. Ele encobre parte das orelhas e da cabeça, inclusive parte da coroa na Dourada. O encaixe foi mantido.
