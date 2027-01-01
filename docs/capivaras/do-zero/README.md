# Capivara 2903 · pose parada

Abra Comparacao-5x.png no tamanho real. Cada pixel ocupa 5 × 5. As colunas da direita usam ride() e o outfit 128 montado, sem deslocamento adicional. O quadril cobre o centro da sela e deixa visível parte do arremate. Usei o mesmo deslocamento (0, 0) das seis referências.

## Construção

A primeira proposta do gerador veio em 1659 × 948, com patas verticais no oeste. Usei a proposta como estudo e redesenhei na grade exata, sem reduzir a imagem gerada. Em Folha.png (1344 × 768), o War Bear fica acima e os dois desenhos novos ficam abaixo. A altura desloca tudo para cima e para a esquerda em igual medida. O observador vê o topo e as faces sul e leste. Assim, o focinho mostra a ponta a leste e a esconde a oeste.

Execute `python verificar.py` com Pillow. O script confere a grade, o alfa, a posição do metal na borda traseira e cada pixel RGBA das duas transposições. A mesma relação foi conferida com tibia_sprites.py nas oito fases de 370, 526, 377, 571, 387 e 937 em data/things/1525.

## Avaliação cega

Na primeira rodada os três reconheceram a câmera, mas o focinho oeste parecia afilado. Dois citaram tamanduá. Encurtei e alarguei o focinho oeste e regenerei o norte. Três novos agentes sem histórico avaliaram a versão final. Primeiro viram as quatro vistas sem rótulos, depois a comparação com linhas A a D.

### Que animal é este?

| Agente | Leste | Sul | Oeste | Norte |
|---|---|---|---|---|
| 1 | Capivara | Provável capivara, lembra urso | Capivara | Provável capivara, lembra urso |
| 2 | Capivara | Capivara, dúvida pelo focinho longo | Capivara | Capivara em conjunto, ursinho se isolada |
| 3 | Capivara | Provável capivara, focinho estreito | Capivara | Capivara pelo contexto, difícil isoladamente |

### A câmera é a mesma em todas as montarias?

Os três responderam sim, com e sem cavaleiro. Nenhum reprovou uma vista por perspectiva. A identificação isolada ao norte continua incerta. O sul teve ressalvas sobre o focinho e a semelhança com urso.
