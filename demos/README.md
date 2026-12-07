# demos

Esta pasta guarda as demonstrações visuais geradas pelo pipeline a
partir das artes de `examples/` — ou seja, o resultado, não a entrada.

## Arquivos gerados (validação final, 2026-12-07)

Gerados com o CLI do projeto (`paf process --character demo-knight
--validate` e `paf deliverables --character demo-knight`) a partir das
folhas em `examples/demo-knight/raw/`, em ambiente limpo
(venv novo, `pip install -e .[dev,mcp]`):

- `preview-walk-right.gif` — caminhada para a direita, 4 frames, 200×200, 31 KB
- `preview-walk-left.gif` — caminhada para a esquerda (espelho da direita), 4 frames, 200×200, 31 KB
- `preview-walk-front.gif` — caminhada de frente, 4 frames, 200×200, 38 KB
- `preview-walk-back.gif` — caminhada de costas, 4 frames, 200×200, 20 KB
- `preview-consolidated.gif` — prévia consolidada do personagem, 4 frames, 800×200, 107 KB
- `demo-knight-before-after.png` — comparação lado a lado (2420×360):
  à esquerda a folha original `walk-right.webp` com fundo magenta;
  à direita a folha processada `walk-right.png` com transparência real,
  exibida sobre fundo xadrez.

## Como são gerados

Nada nesta pasta é feito à mão. Os GIFs são produzidos por
`paf deliverables` e a comparação antes/depois é montada a partir da
folha original e da folha processada. Se as artes de entrada mudarem,
os arquivos daqui devem ser regenerados — não editados.
