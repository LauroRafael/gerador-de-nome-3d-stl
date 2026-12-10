# Gerador de Nome 3D (STL)

App desktop para criar chaveiros/tags de nome para impressão 3D: o nome em alto relevo sobre um fundo que acompanha o contorno das letras, com um furo para argola ou fita que pode ser movido para qualquer lugar.

## Recursos

- Preview em tempo real (fundo escuro + nome em vermelho)
- Qualquer fonte `.ttf` / `.otf` (já inclui Pacifico e Lobster)
- Texto com várias linhas
- Margem do fundo, suavização dos vãos e altura do fundo/nome ajustáveis (mm)
- Furo com diâmetro e parede configuráveis, posicionável por arraste, por X/Y ou por botões (Esq., Topo, Dir., Base)
- Exporta 3 STLs: conjunto, só o fundo e só o nome (para impressão em 2 cores)

## Requisitos

- Python 3.9 ou superior (com Tkinter)
- Bibliotecas: `numpy`, `shapely`, `trimesh`, `mapbox-earcut`, `matplotlib` (instaladas automaticamente pelos scripts)

## Instalação e execução

### Windows

1. Instale o Python em <https://www.python.org/downloads/>. **Na primeira tela do instalador, marque "Add python.exe to PATH".** O Tkinter já vem junto.
2. Extraia o zip.
3. Dê dois cliques em `iniciar.bat`. Na primeira vez ele cria o ambiente virtual e instala as dependências (precisa de internet); nas próximas abre direto.

Ou, pelo Prompt de Comando, dentro da pasta extraída:

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python nametag_app.py
```

### Linux

```bash
unzip gerador_nome_3d.zip
cd nametag
sudo apt install python3-tk python3-venv   # Debian/Ubuntu
./iniciar.sh
```

Outras distros: Fedora `sudo dnf install python3-tkinter`, Arch `sudo pacman -S tk`.

Manualmente:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python nametag_app.py
```

> O ambiente virtual é necessário em distros recentes (Ubuntu 23.04+, Debian 12+), que bloqueiam `pip install` direto no sistema (`externally-managed-environment`).

### macOS

```bash
brew install python-tk
./iniciar.sh
```

## Como usar

1. **Texto:** digite o nome. Enter cria outra linha.
2. **Fonte:** escolha na lista ou use *Escolher arquivo .ttf/.otf…*. Fontes colocadas na pasta `fonts/` aparecem na lista com ★.
3. **Ajustes:**

   | Campo | O que faz |
   |---|---|
   | Tamanho da fonte | Escala do texto (mm) |
   | Margem do fundo | Quanto o fundo sobra ao redor das letras |
   | Suavizar vãos | Fecha espaços entre letras para o fundo ficar contínuo |
   | Altura do fundo / do nome | Espessura de cada camada (mm) |
   | Preencher miolos | Fundo sólido sob buracos das letras (ex.: dentro do "a") |

4. **Furo:** ligue *Furo para chaveiro/fita* e defina diâmetro e parede. Para posicionar, arraste o círculo no preview (clique em outro ponto para levá-lo até lá), digite X/Y (mm, relativo ao centro do texto) ou use os botões de posição. Se o furo ficar longe das letras, uma ponte é criada automaticamente.
5. **Gerar STL…:** escolha onde salvar.

## Arquivos gerados

| Arquivo | Conteúdo |
|---|---|
| `nome.stl` | Fundo + nome juntos |
| `nome_fundo.stl` | Só o fundo (furo vazado) |
| `nome_texto.stl` | Só o nome em alto relevo |

Unidades em milímetros. O fundo ocupa Z de 0 até a altura do fundo; o nome começa onde o fundo termina.

### Impressão em duas cores

Importe `nome_fundo.stl` e `nome_texto.stl` **juntos** no fatiador (Bambu Studio, OrcaSlicer, PrusaSlicer). Eles já estão alinhados; atribua preto ao fundo e vermelho ao nome. Se o fatiador perguntar se são partes de um único objeto, responda que sim.

Para uma cor só, use `nome.stl`.

## Dicas

- Fontes cursivas e grossas (Pacifico, Lobster) imprimem melhor. Traços muito finos podem falhar com bico de 0,4 mm.
- Fundo recomendado: 2 mm. Nome: 1 a 1,5 mm.
- Parede do furo de pelo menos 2 mm para não quebrar.
- Novas fontes: baixe em <https://fonts.google.com> e coloque o `.ttf` na pasta `fonts/`.

## Solução de problemas

| Problema | Solução |
|---|---|
| `No module named 'tkinter'` | Linux: instale `python3-tk`. Windows: reinstale o Python marcando *tcl/tk*. |
| `externally-managed-environment` | Use o ambiente virtual (`iniciar.sh` / `iniciar.bat`). |
| `python` não é reconhecido (Windows) | Reinstale o Python marcando *Add to PATH*, ou use `py` no lugar de `python`. |
| Fundo com pedaços soltos | Aumente *Margem do fundo* ou *Suavizar vãos*. |
| Fonte não aparece | Coloque o arquivo em `fonts/` e reabra o app, ou use *Escolher arquivo*. |

## Estrutura

```
nametag/
├── nametag_app.py     # interface (Tkinter)
├── nametag_core.py    # geração da geometria e STL
├── fonts/             # fontes (Pacifico, Lobster – licença OFL)
├── requirements.txt
├── iniciar.bat        # Windows
├── iniciar.sh         # Linux/macOS
└── README.md
```
