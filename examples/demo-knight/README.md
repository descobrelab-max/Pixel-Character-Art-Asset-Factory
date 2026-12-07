# demo-knight — exemplo completo

Exemplo de ponta a ponta do Pixel Character Art Asset Factory: um personagem original
com caminhada em três direções, cena de mesa em quatro estados e card.

## O personagem

**Aldric** é um personagem de armadura prateada criado do zero para
demonstração —
cabelo castanho, armadura prateada, capa vermelha, escudo azul liso nas
costas e espada embainhada. Não tem nenhuma relação com personagens de
jogos, filmes ou qualquer outra obra de terceiros, nem com personagens
de outros projetos. A identidade (rosto, cabelo, armadura, escudo) é a
mesma em todas as folhas.

## O que o exemplo contém

Tudo em `raw/` é arte de entrada, com fundo magenta puro `#FF00FF`
(o fundo que o pipeline usa como chave de recorte):

| Arquivo | Conteúdo | Dimensões |
| --- | --- | --- |
| `raw/walk-right.webp` | Caminhada para a direita, 4 frames | 3200×800 (células 800×800) |
| `raw/walk-front.webp` | Caminhada em direção à câmera, 4 frames | 3200×800 (células 800×800) |
| `raw/walk-back.webp` | Caminhada de costas, 4 frames | 3200×800 (células 800×800) |
| `raw/desk.webp` | Mesa de trabalho, 4 estados | 2640×864 (células 660×864) |
| `raw/card.png` | Retrato + nome "Aldric" apenas | 800×700 |

A caminhada segue o ciclo clássico de 4 frames: passo / intermediária /
passo oposto / intermediária oposta. A cena de mesa tem os estados
trabalhando / pensando / alerta / comemorando, com o mesmo cenário em
todos os estados (monitor com código, planta, caderno, teclado e o
escudo azul apoiado na mesa).

## Configuração

O arquivo `demo-knight.json` (configuração do personagem no schema do
projeto) acompanha o exemplo. Ele descreve as folhas acima: direções,
tamanho das células, estados da mesa e o card.

## Comandos

A partir da raiz do repositório:

```bash
# Processa o personagem e valida o resultado
paf process --character demo-knight --validate

# Apenas valida os assets já processados
paf validate

# Gera as imagens de overview (por personagem e geral)
paf overviews
```

## O que esperar como resultado

O processamento deve produzir, para o Aldric, os assets com o fundo
magenta removido (transparência real), os GIFs de caminhada das três
direções e da cena de mesa, o card e as imagens de overview. A
validação deve confirmar que nenhuma folha tem resíduo de magenta e
que todos os frames diferem entre si.

> Nota: os comandos acima são a interface documentada do CLI. As
> mensagens exatas que o CLI imprime podem variar conforme a versão —
> em caso de divergência, vale a saída real do comando e o `paf --help`.

## Limitações conhecidas da arte

- `walk-back.webp`, frame 3: a cabeça aparece levemente virada para o
  lado (um pouco do rosto fica visível), enquanto os outros frames são
  vista de costas limpa. É um defeito visual pequeno, visível só
  ampliando a folha; o ciclo continua usável como demonstração.
- `walk-front.webp`: visto de frente, o escudo aparece como duas
  formas azuis atrás dos ombros (ele está nas costas do personagem).
- `desk.webp`, estado "alerta": a expressão é de surpresa (olhos
  arregalados, boca aberta), sem o símbolo "!" que existe em outras
  versões da cena.
- As folhas foram geradas por modelo de imagem e depois normalizadas
  para magenta puro `#FF00FF` — o fundo é uniforme, mas as bordas do
  personagem podem ter um leve halo de 1 px vindo do anti-aliasing
  original.
