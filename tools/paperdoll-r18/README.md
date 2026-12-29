# Mythos OT · R18 · Somente armaduras

[Baixar Armaduras-R18.zip](./Armaduras-R18.zip) · [Índice das 170 armaduras](./armaduras.csv)

O pacote está isolado para copiar somente a arte de torso. A troca de branch, por si só, mantém os dados ativos do cliente intactos. Para testar, extraia o ZIP em uma pasta temporária e use a pasta `data` conforme as instruções abaixo.

Pacote opcional para o cliente `murilobreve/brevesotserv-client`, baseado no `main` da revisão `913b8caa8d6a91a3269f662e1d6ef7937a8ffa7a`. Contém os 170 visuais de torso de 174 itens. Os outros 1.181 visuais foram preservados. Nenhum dos 65 novos vínculos da R18 completa é de torso, então este pacote dispensa mudanças em Lua e no servidor.

Feche o cliente e faça uma cópia de segurança de `data/things/custom`. Confira os hashes SHA-256 dos arquivos da instalação de origem antes de usar o pacote.

| Arquivo de origem | SHA-256 |
| --- | --- |
| appearances-custom.dat | `7331ed668ba164f087cb59b3a70cf09f487ad58d56217bf4536dde9adcfc2cc9` |
| catalog-content.json | `17b5e4b0c228e32ae0dab86324dd441caac01bd989f4a7fb5cf895542d0a4326` |

Se os hashes coincidirem, mescle a pasta `data` com a do cliente. Substitua o DAT e o catálogo juntos e adicione as 239 folhas de sprites, mantendo todas as folhas originais. Se houver divergência, é necessário integrar os dados com a versão da instalação antes de substituir esses arquivos. Use este pacote separadamente da R18 completa, pois as duas versões atribuem IDs de sprites diferentes à mesma faixa.

A arte, as quatro direções e os passos funcionam com a estrutura original. Apenas a reprodução independente dos efeitos das sete armaduras animadas exige o patch C++ da R18 e a recompilação do cliente. O pacote inclui todas as fases desses efeitos. Foram validados 16.920 quadros e 8.577 sprites distintos por leitura dos dados exportados. Ainda é necessário conferir a exibição no cliente do jogo.

Para desfazer, restaure a cópia de segurança da pasta `data/things/custom`.

SHA-256 do pacote `39d6b382b87826c4738da0e83ee734c6551957569d4b78291a9b1c75794cfee5`.
