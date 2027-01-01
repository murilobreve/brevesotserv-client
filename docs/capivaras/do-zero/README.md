# Capivara 2903 · pose revisada e andar leste/sul

[Pose nas quatro vistas, 5×](Comparacao-5x.png) · [Oito fases do leste, 5×](Andar-5x.png)

Os GIFs comparam a Capivara e o War Bear com o outfit 128 em movimento. A primeira linha mostra o leste e a segunda o sul.

| 80 ms | 50 ms | 30 ms |
|---|---|---|
| [Ver ciclo](Andar-80ms.gif) | [Ver ciclo](Andar-50ms.gif) | [Ver ciclo](Andar-30ms.gif) |

## Ajustes da pose

Mantive a posição, a câmera e o corpo de 53e7dd4. A máscara alfa do oeste permaneceu idêntica e a do leste mudou em sete pixels na ponta do focinho. A borda traseira continua em x=20 e x=50. Encurtei a frente da sela para separar as orelhas do couro. A folha de pintura usa células de 7 × 7.

A métrica usa pares horizontais e verticais de pixels opacos, sem preto puro e com a sela e a tira excluídas por máscaras retangulares. A luminância é 0,2126 R + 0,7152 G + 0,0722 B em escala de 0 a 255. Com esse recorte, a proporção com diferença absoluta menor que 4 passou de 52,2% para 21,0% no leste e de 54,1% para 24,0% no oeste. O recorte pode diferir da medição inicial de 57%.

## Andar

Os arquivos em andar/ são RGBA 64 × 64. Cada sul vem da troca de x e y do leste correspondente. O chão avança dois pixels por quadro no sentido contrário ao deslocamento. As patas distantes são mais escuras e passam atrás das próximas, ficando parcialmente ou totalmente ocultas conforme a fase.

| Quadro | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Balanço vertical | 0 | 1 | 2 | 1 | 0 | 1 | 2 | 1 |
| Pé dianteiro próximo, x | 45 | 47 | 49 | 51 | 53 | 51 | 49 | 47 |
| Pé dianteiro próximo, y | 62 | 61 | 60 | 61 | 62 | 62 | 62 | 62 |
| Pé traseiro próximo, x | 35 | 33 | 31 | 29 | 27 | 29 | 31 | 33 |
| Pé traseiro próximo, y | 62 | 62 | 62 | 62 | 62 | 61 | 60 | 61 |

Execute `python verificar.py` com Pillow para validar os PNGs, a grade, o contorno, a textura das poses, a sela, a transposição, o balanço, os apoios próximos e a duração dos GIFs.

## Avaliação cega da pose anterior (53e7dd4)

Na primeira rodada os três reconheceram a câmera, mas o focinho oeste parecia afilado. Dois citaram tamanduá. Encurtei e alarguei o focinho oeste e regenerei o norte. Três novos agentes sem histórico avaliaram a versão final. Primeiro viram as quatro vistas sem rótulos, depois a comparação com linhas A a D.

### Que animal é este?

| Agente | Leste | Sul | Oeste | Norte |
|---|---|---|---|---|
| 1 | Capivara | Provável capivara, lembra urso | Capivara | Provável capivara, lembra urso |
| 2 | Capivara | Capivara, dúvida pelo focinho longo | Capivara | Capivara em conjunto, ursinho se isolada |
| 3 | Capivara | Provável capivara, focinho estreito | Capivara | Capivara pelo contexto, difícil isoladamente |

### A câmera é a mesma em todas as montarias?

Os três responderam sim, com e sem cavaleiro. Nenhum reprovou uma vista por perspectiva. A identificação isolada ao norte continua incerta. O sul teve ressalvas sobre o focinho e a semelhança com urso.
