# Pixel Character Art Asset Factory

> **Pós-processamento determinístico, validação e entrega de personagens pixel-art para jogos.**
> A arte vem das suas ferramentas. Esta fábrica a deixa pronta para uso.

O Pixel Character Art Asset Factory recebe folhas de sprites pixel-art geradas externamente —
produzidas por um gerador de imagens, por um pixel artist ou por qualquer outra
ferramenta de arte — e as transforma em uma biblioteca de personagens
consistente, validada e pronta para o motor do jogo: remoção de fundo (keying),
padronização das folhas, composição de cena em camadas, validação técnica
automatizada, manifests, overviews e prévias animadas.

## O que esta ferramenta NÃO é

Isto é importante, por isso está dito com clareza:

- **O Pixel Character Art Asset Factory NÃO gera imagens.** Não contém modelo de geração de
  imagens, pipeline de difusão nem prompt de arte. A arte sempre vem de uma
  ferramenta externa à sua escolha (um gerador de imagens, um pixel artist
  humano ou qualquer outra fonte).
- Ele **não julga qualidade artística**. A validação automatizada verifica
  dimensões, transparência, distinção entre frames, âncoras e estabilidade —
  não consegue dizer se um personagem ficou bonito. A inspeção visual é uma
  etapa obrigatória e separada (veja [docs/limitations.md](docs/limitations.md)).
- Ele **não inventa arte que falta**. Se uma direção, uma pose ou um acessório
  não existe nas folhas de origem, a ferramenta reporta a ausência; ela não
  vai desenhar o que falta.
- Ele **não é um motor de jogo**. Ele produz assets (folhas PNG, cards, GIFs
  de prévia, manifests) que motores como Godot ou Unity podem consumir.

O pipeline é dividido deliberadamente em quatro camadas
(veja [docs/architecture.md](docs/architecture.md)):

1. **Geração artística externa** — fora desta ferramenta.
2. **Processamento determinístico** — keying, padronização, composição.
3. **Validação técnica automatizada** — verificações mensuráveis e repetíveis.
4. **Validação visual / artística** — um checklist humano, nunca automatizado.

## O problema que ele resolve

Gerar personagens pixel-art com uma ferramenta externa é fácil. Entregar 28
deles como uma biblioteca coerente, não é. Na prática, as folhas geradas
variam:

- os fundos não são perfeitamente uniformes, então o keying deixa franjas;
- as folhas chegam em tamanhos diferentes e precisam de preenchimento ou
  corte sem reamostragem;
- uma cena (mesa, monitor, planta, caderno) desliza alguns pixels entre as
  poses, então compor por pose produz um resultado tremido;
- direções espelhadas (esquerda = espelho da direita) precisam se manter
  consistentes célula a célula, incluindo acessórios assimétricos;
- "parece bom" não é uma verificação — sem âncoras fixas, limites de
  diferença entre frames e medições de estabilidade, regressões passam
  despercebidas.

O Pixel Character Art Asset Factory codifica as correções para tudo isso em um pipeline
repetível e orientado por configuração, de modo que cada personagem de uma
biblioteca seja processado, medido e entregue da mesma forma.

## Funcionalidades

- **Keying de fundo** — remove uma cor de fundo sólida (com tolerância) e
  produz sprites com transparência alfa real. Inclui despill e erosão de 1 px
  para reduzir franjas de cor.
- **Padronização de folhas** — folhas de caminhada (4 direções × 4 frames) e
  folhas de mesa/cena (4 estados) normalizadas para tamanhos fixos de célula e
  de folha, com preenchimento ou corte sem reamostragem e âncora de pé fixa.
- **Direções espelhadas** — uma direção pode ser declarada espelho de outra
  (`mirror_of`), validada célula a célula, com regras para acessórios
  assimétricos.
- **Composição de cena em camadas** — uma camada fixa de cenário (mesa,
  monitor, planta, caderno) é construída uma vez a partir da primeira pose e
  reutilizada em todos os estados, de modo que a cena seja pixel-idêntica
  entre estados; só a zona do personagem muda. A camada de cenário também é
  salva separadamente para inspeção.
- **Validação automatizada** — presença de arquivos e dimensões exatas,
  transparência real, frames vazios ou duplicados, diferenças entre frames
  consecutivos, ordem do espelhamento, estabilidade da âncora dos pés,
  estabilidade da caminhada (cabeça/pé/altura), estabilidade das regiões fixas
  da cena, integridade de overviews e GIFs, consistência manifest ↔ arquivos
  entregues. Código de saída `1` em falha de validação, `2` em erro de uso
  ou de configuração.
- **Manifests e relatórios** — cada personagem processado recebe um
  `manifest.json` e um `validation.json` escritos a partir dos arquivos
  efetivamente entregues.
- **Comparação antes/depois** — o `paf compare` gera uma página HTML
  autocontida comparando duas versões de um personagem lado a lado, em
  resolução ampliada e em escala real, com um resumo das diferenças —
  para que uma correção seja aprovada a partir da comparação, não da
  memória.
- **Medição de geometria** — o `paf measure` informa os marcos de
  geometria por estado (topo da cabeça, topo do monitor, linha da mesa,
  posição das mãos) e, com `--reference`, os desvios em relação a outro
  personagem que já atende ao padrão.
- **Validação de buracos/fendas** — transparência presa dentro da cena
  (um buraco ou fenda onde o fundo aparece numa região que deveria ser
  sólida) é uma falha de validação em `validate` e `validate-library`.
- **Reaproveitamento de cena** — a opção de cena `scenario_source`
  reaproveita a camada de cenário de outro personagem
  (`<nome-da-cena>-scenery.png` em `out/<referência>/`) em vez de
  construir uma nova, para que um personagem com uma boa cena nunca
  precise de uma cena remendada.
- **Overviews e entregáveis** — overviews por personagem, overview de toda a
  biblioteca e prévias animadas em GIF (por direção mais uma prévia
  consolidada por personagem). (Uma página HTML de demonstração **não** é
  entregue na 0.1.0 — veja [docs/limitations.md](docs/limitations.md) §11.)
- **Orientado por configuração, por personagem** — nenhuma regra específica de
  um personagem vive no código compartilhado. Tudo o que é específico de um
  personagem (cor de fundo, tamanhos de célula, âncora, geometria da cena)
  vive no arquivo de configuração daquele personagem.
- **Servidor MCP** — expõe o pipeline a assistentes de IA de programação
  através do Model Context Protocol. Veja [MCP](#mcp) abaixo e `docs/mcp.md`.
- **Skill** — uma skill pronta para assistentes de IA de programação em
  `skills/pixel-character-art-asset-factory/`.

## Origem (provenance)

O Pixel Character Art Asset Factory foi extraído de um pipeline interno validado em
produção em uma biblioteca completa de personagens: **28 personagens, 168
assets principais, 448 frames de caminhada, 588 elementos visuais, 140 GIFs,
346 testes automatizados passando, 0 px de cor residual de keying nos arquivos
finais**. A extração generaliza o pipeline — nenhum personagem, projeto ou
nome interno daquela biblioteca foi carregado. O personagem de demonstração
deste repositório (`examples/demo-knight/`) é um exemplo novo e genérico,
criado para este projeto.

## Requisitos

- Python **3.10** ou superior.
- Pillow, NumPy, SciPy (instalados automaticamente com o pacote).
- O servidor MCP requer adicionalmente o MCP Python SDK (pacote `mcp`) —
  instale com `pip install "pixel-character-art-asset-factory[mcp]"`; veja
  [docs/mcp.md](docs/mcp.md).

## Instalação

A partir de um checkout (instalação de desenvolvimento):

```bash
git clone https://github.com/<org>/pixel-character-art-asset-factory.git
cd pixel-character-art-asset-factory
pip install -e .
```

Quando publicado no PyPI (planejado, ainda não disponível — veja
[docs/roadmap.md](docs/roadmap.md)):

```bash
pip install pixel-character-art-asset-factory
```

Verifique a instalação:

```bash
paf version
python -m pixel_character_art_asset_factory version
```

## Início rápido

O repositório traz um personagem de demonstração, `demo-knight`, em
`examples/demo-knight/`. É um cavaleiro genérico usado para exercitar o
pipeline completo de ponta a ponta.

```bash
# 1. Criar um esqueleto de projeto (config + diretórios)
paf init

# 2. Processar o personagem de demonstração (folhas raw -> assets padronizados + validação)
paf process --character demo-knight --validate

# 3. Validar um personagem que já existe (sem reprocessar)
paf validate --character demo-knight

# 4. Regenerar overviews e prévias animadas
paf overviews
paf deliverables --character demo-knight

# 5. Validar a biblioteca inteira de uma vez
paf validate-library
```

> **Nota:** a seleção de personagem usa `--character` (obrigatória em
> `paf process` e `paf deliverables`; opcional em `paf validate` — sem
> ela, a biblioteca inteira é validada). O `paf process` aceita ainda
> `--asset` (por exemplo, `walk-front.png`) para processar um único
> asset e `--validate` para validar após o processamento. O `paf init`
> aceita `--name <personagem>` para também escrever uma config inicial.
> Execute `paf <subcomando> --help` para ver as opções da versão
> instalada. Os nomes dos subcomandos e os códigos de saída documentados
> aqui são estáveis; `compare` e `measure` são novos na 0.2.0 (o restante
> foi verificado na versão 0.1.0).

O fluxo padrão para um personagem novo é:

1. Gere a arte com uma ferramenta externa (folhas de caminhada, folha de
   mesa/cena, imagem do card) e coloque os arquivos raw no diretório `raw/`
   do personagem.
2. Escreva o arquivo de configuração do personagem (veja
   [docs/configuration.md](docs/configuration.md)) — cor de fundo, tamanhos de
   célula, âncora dos pés, geometria da cena.
3. Execute `paf process --character <nome> --validate`.
4. Execute o **checklist visual** em [docs/limitations.md](docs/limitations.md)
   — passar na validação automatizada é necessário, mas não suficiente.
5. Execute `paf deliverables --character <nome>` e `paf overviews` para regenerar as prévias.

## Regenerando a arte

Quando um personagem sai errado, o caminho correto geralmente é
regenerar a arte de origem, e não remendar os arquivos entregues. O
[guia de regeneração](docs/regeneration.md) cobre as quatro lições que
regem as correções — nunca usar a versão defeituosa como referência de
geração, revalidar **todos** os estados após qualquer edição, a
aprovação automatizada nunca substitui a inspeção visual, e regenerar
em vez de compensar com recortes e máscaras — além do fluxo recomendado
(gerar → processar → validar → medir → inspecionar visualmente →
comparar antes/depois → entregar) e das ferramentas `compare`,
`measure` e `scenario_source` que o apoiam.

## Referência da CLI

| Subcomando | Finalidade |
|---|---|
| `paf init` | Criar um esqueleto de projeto: `configs/`, `characters/`, `out/`, `logs/`. Com `--name <personagem>` também escreve uma config inicial `configs/<personagem>.json` e `characters/<personagem>/raw/`. `--force` sobrescreve uma config inicial existente. |
| `paf process` | Processar as folhas raw em assets padronizados, com validação opcional. |
| `paf validate` | Validar um personagem já processado, sem reprocessar. |
| `paf validate-library` | Validar todos os personagens da biblioteca de saída. |
| `paf overviews` | Regenerar os overviews de toda a biblioteca. |
| `paf compare --character <nome> --before <dir> --after <dir> --output <arquivo.html>` | Gerar uma página HTML autocontida comparando duas versões de um personagem lado a lado, em resolução ampliada e em escala real, com um resumo das diferenças. |
| `paf measure --character <nome> [--reference <outro>] [--json]` | Medir os marcos de geometria por estado (topo da cabeça, topo do monitor, linha da mesa, posição das mãos); com `--reference`, mostrar os desvios em relação a outro personagem. `--json` imprime a saída em formato legível por máquina. |
| `paf deliverables` | Regenerar as prévias por personagem (overviews, GIFs). |
| `paf version` | Exibir a versão instalada. |

O pacote também funciona como módulo: `python -m pixel_character_art_asset_factory <subcomando>`.

**Códigos de saída:** `0` — sucesso / todas as verificações passaram;
`1` — falha de validação (detalhes no log / relatório de validação);
`2` — erro de uso ou de configuração. Os logs vão para stdout e para um
arquivo de log em `logs/` (`logs/paf-AAAA-MM-DD.log`).

### O que a validação verifica

- Todos os arquivos esperados presentes, com dimensões exatas.
- Transparência real (alfa) nos sprites; cards são isentos.
- 4 frames por folha, sem frames vazios, sem frames duplicados.
- Diferenças entre frames consecutivos acima de um limite mínimo (sem pares
  quase idênticos).
- Ordem do espelhamento: a direção espelhada é igual à direção de origem,
  célula a célula.
- Âncora dos pés estável (variação ≤ 1 px) e estabilidade da caminhada
  (cabeça ≤ 2 px, pé ≤ 1 px, altura ≤ 2 px).
- Regiões fixas da cena estáveis entre os estados (frente da mesa, monitor,
  planta, caderno, teclado) e posição da borda superior do monitor por estado
  (≤ 2 px).
- Sem transparência presa: pixels totalmente transparentes dentro da cena
  são uma falha (buracos/fendas).
- Overviews e GIFs íntegros (número correto de frames, loop).
- Manifest consistente com os arquivos efetivamente entregues.

As verificações que não podem ser automatizadas — direção da caminhada em
cada frame, alternância real das pernas, preservação da identidade, fechamento
do loop — estão no checklist visual em
[docs/limitations.md](docs/limitations.md) e **não** contam como aprovação
automatizada.

## MCP

O Pixel Character Art Asset Factory inclui um servidor MCP (Model Context Protocol) que
expõe o pipeline — processamento, validação, overviews, entregáveis — como
ferramentas que um assistente de IA de programação pode chamar. O servidor é
documentado integralmente em `docs/mcp.md` (mantido separadamente); em resumo,
ele permite que um assistente execute o mesmo pipeline determinístico em um
diretório de personagem sem digitar comandos de CLI, e leia de volta o
relatório de validação.

Como iniciá-lo:

```bash
python -m pixel_character_art_asset_factory.mcp_server --root /path/to/project
```

O servidor fala MCP por stdio e expõe seis ferramentas:
`list_characters`, `process_character`, `validate_character`,
`validate_library`, `get_manifest` e `get_validation_report`.
A documentação completa, incluindo os limites de segurança e exemplos
de registro em clientes, está em [docs/mcp.md](docs/mcp.md). Os limites de segurança do servidor são fixos e
documentados em [SECURITY.md](SECURITY.md): raiz de trabalho configurável, sem
travessia de diretórios (path traversal), sem execução de shell, escrita
somente dentro do diretório de saída autorizado.

## Skill

Uma skill para assistentes de IA de programação está incluída em
`skills/pixel-character-art-asset-factory/`. Ela descreve o fluxo de trabalho (gerar a arte
externamente → configurar → processar → validar → inspecionar visualmente →
entregar) para que um assistente conduza o pipeline corretamente sem reler
este README. Veja `skills/pixel-character-art-asset-factory/SKILL.md`.

## Arquitetura

O pacote é organizado em módulos focados — `keying`, `sheets`, `scenery`,
`validation`, `manifests`, `deliverables`, `config`, `cli` — em quatro
camadas: (1) geração artística externa, (2) processamento determinístico,
(3) validação técnica automatizada, (4) validação visual/artística. Detalhes
completos: [docs/architecture.md](docs/architecture.md).

## Limitações conhecidas

Esta ferramenta herda limitações conhecidas do pipeline validado do qual foi
extraída — o cenário gerado deriva entre as poses, uma franja magenta sutil
pode aparecer em escala ampliada, o teclado vem das poses e não é
pixel-idêntico, e a validação automatizada nunca substitui a inspeção visual.
Elas estão documentadas com honestidade, não escondidas, em
[docs/limitations.md](docs/limitations.md).

## Roadmap

A versão 0.1.0 é a release de extração: CLI, config, validação, entregáveis,
servidor MCP, skill. A 0.2.0 adiciona as ferramentas de correção: `paf compare`
e `paf measure`, validação de buracos/fendas em `validate`/`validate-library`,
a opção de cena `scenario_source` e o guia de regeneração
([docs/regeneration.md](docs/regeneration.md)). Planejado (não implementado):
publicação no PyPI, listagem em registros MCP, distribuição da skill,
exportadores Godot/Unity, um actor Apify e um serviço hospedado. Veja
[docs/roadmap.md](docs/roadmap.md).

## Contribuindo

Veja [CONTRIBUTING.md](CONTRIBUTING.md). Os testes rodam com:

```bash
python -m pytest tests/ -q
```

## Licença

Este projeto está licenciado sob a Licença MIT — veja [LICENSE](LICENSE).
A comparação que levou a essa escolha (MIT vs Apache 2.0 vs AGPL 3.0) está
documentada em [docs/licensing.md](docs/licensing.md).
