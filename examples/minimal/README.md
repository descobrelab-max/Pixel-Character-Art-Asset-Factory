# minimal — exemplo mínimo sintético

O menor exemplo possível do Pixel Character Art Asset Factory: 100% sintético, sem
serviço externo, sem arte baixada e sem modelo de imagem. Tudo aqui é
desenhado por um script Python com Pillow puro.

## O que o exemplo contém

| Arquivo | Conteúdo | Dimensões |
| --- | --- | --- |
| `make_fixtures.py` | Script que desenha todos os arquivos abaixo | — |
| `raw/walk-right.webp` | Slime "Blob" caminhando para a direita, 4 frames | 800×200 (células 200×200) |
| `raw/walk-front.webp` | Slime "Blob" caminhando em direção à câmera, 4 frames | 800×200 (células 200×200) |
| `raw/card.png` | Retrato do slime + nome "Blob" apenas | 800×700 |

O personagem é um slime verde com olhos e sorriso. O ciclo de
caminhada é o clássico de 4 frames (passo / intermediária / passo
oposto / intermediária oposta), com um leve "squash" nos frames
intermediários e os pezinhos alternando. Os 4 frames de cada folha
são todos diferentes entre si. O fundo de tudo é magenta puro
`#FF00FF`, a cor de chave de recorte do pipeline.

## Regenerando os arquivos

A partir da raiz do repositório:

```bash
python examples/minimal/make_fixtures.py
```

O script recria os três arquivos em `examples/minimal/raw/`. Ele só
precisa de Python 3 e Pillow instalados — nada mais.

## Configuração

O arquivo `minimal.json` (configuração do personagem no schema do
projeto) acompanha o exemplo.

## Comandos

A partir da raiz do repositório:

```bash
# Processa o personagem e valida o resultado
paf process --character minimal --validate

# Apenas valida os assets já processados
paf validate

# Gera as imagens de overview (por personagem e geral)
paf overviews
```

## O que esperar como resultado

Por ser o exemplo mais simples, o `minimal` é o primeiro a rodar
quando se está testando o CLI ou o pipeline: se ele passa, a cadeia
básica (leitura das folhas, recorte do magenta, validação, overview)
está funcionando. O processamento deve produzir os frames com
transparência real, os GIFs de caminhada e as imagens de overview,
e a validação deve confirmar que não há resíduo de magenta.

> Nota: os comandos acima são a interface documentada do CLI. As
> mensagens exatas que o CLI imprime podem variar conforme a versão —
> em caso de divergência, vale a saída real do comando e o `paf --help`.
