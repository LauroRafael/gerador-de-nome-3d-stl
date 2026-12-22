<div align="center">

# 🏷️ TagName

### Gerador de Nome 3D (STL) — chaveiros/tags de nome para impressão 3D: nome em alto relevo, furo para argola e exportação em 2 cores

[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](#-créditos)
[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Tkinter](https://img.shields.io/badge/GUI-Tkinter-3776AB?logoColor=white)](https://docs.python.org/3/library/tkinter.html)
[![Shapely](https://img.shields.io/badge/Shapely-Geometria-00C853?logoColor=white)](https://shapely.readthedocs.io/)
[![Trimesh](https://img.shields.io/badge/Trimesh-STL-FF6F00?logoColor=white)](https://trimesh.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

<br />

**[🐛 Report Bug](../../issues)** · **[💡 Request Feature](../../issues)**

</div>

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 👁️ **Preview em tempo real** | Fundo escuro + nome em vermelho, com dimensões finais em mm |
| 🔤 **Qualquer fonte** | `.ttf` / `.otf` da pasta `fonts/` (★) + fontes do sistema + arquivo avulso |
| 📝 **Multilinha** | Enter cria outra linha, centralizada automaticamente |
| 📐 **Fundo contornado** | Margem, suavização de vãos e preenchimento de miolos (ex.: dentro do "a") |
| ✨ **Chanfro ajustável** | No **nome** e no **fundo**, tipo `arredondado` (filete) ou `reto 45°`, com tamanho em mm |
| 🔘 **Furo chaveiro/fita** | Diâmetro + parede configuráveis, posicionável por arrasto, X/Y ou botões (Esq./Topo/Dir./Base) |
| 🌉 **Ponte automática** | Se o furo ficar ilhado longe do texto, cria a ligação sozinho |
| 📁 **Organização em pastas** | Salva em `/Gerados/<Nome>/` — a pasta é criada automaticamente |
| 🖨️ **3 STLs por nome** | Conjunto + `_fundo` + `_texto`, já alinhados para impressão em 2 cores |

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.9+** (com Tkinter)
- **Linux:** `python3-tk` + `python3-venv` · **Windows:** marque *Add python.exe to PATH* + *tcl/tk* · **macOS:** `brew install python-tk`
- Internet na primeira execução (para instalar as dependências)

### Installation

```bash
# Clone o repositório
git clone https://github.com/LauroRafael/gerador-de-nome-3d-stl.git
cd gerador-de-nome-3d-stl

# Linux / macOS (cria o venv e instala tudo sozinho)
./iniciar.sh

# Windows: dois cliques em iniciar.bat
# ou, manualmente:
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python nametag_app.py
```

> Em distros recentes (Ubuntu 23.04+, Debian 12+) o `pip install` direto no sistema é bloqueado (`externally-managed-environment`) — por isso o projeto usa ambiente virtual (`iniciar.sh` / `iniciar.bat`).

---

## ⚙️ Configuração

### 1. Texto e fonte

Digite o nome (Enter = nova linha). Escolha a fonte na lista ou use **Escolher arquivo .ttf/.otf…**. Fontes colocadas na pasta `fonts/` aparecem com ★.

| Campo | Descrição |
|-------|-----------|
| Tamanho da fonte | Escala do texto (mm) |
| Margem do fundo | Quanto o fundo sobra ao redor das letras |
| Suavizar vãos | Fecha espaços entre letras para o fundo ficar contínuo |
| Altura do fundo / do nome | Espessura de cada camada (mm) |
| Preencher miolos | Fundo sólido sob buracos das letras (ex.: dentro do "a") |

### 2. Chanfro / acabamento (topo)

| Campo | Descrição |
|-------|-----------|
| Chanfro no nome | Liga/desliga o chanfro no topo das letras |
| Tam. chanfro nome (mm) | Quanto o topo encolhe — ex: `0.5` (também é o raio no modo arredondado) |
| Tipo chanfro nome | `arredondado` (filete suave) ou `reto (45°)` (chanfro quadrado) |
| Chanfro no fundo | Mesmo esquema, para a borda de cima da base (embaixo continua plano) |
| Tam. / Tipo chanfro fundo | Ex: `0.6` + `arredondado` |

> O chanfro faz parte da altura já definida (`text_h` / `base_h`), não aumenta a peça. No preview, o topo menor aparece como **contorno tracejado** (rosa no nome, cinza no fundo). Recomendado: 0,4–0,6 mm com bico 0,4.

### 3. Furo

Ligue **Furo para chaveiro/fita** e defina diâmetro e parede. Para posicionar: arraste o círculo no preview (clicar em outro ponto leva o furo até lá), digite X/Y (mm, relativo ao centro) ou use os botões de posição.

### 4. Gerar STL

- **Gerar STL…** — abre o "Salvar como" já sugerindo `/Gerados/<Nome>/<Nome>.stl`. Se o diálogo não tiver botão "Criar pasta", basta digitar a pasta nova no caminho que ela é criada sozinha. Salvou direto em `/Gerados/`? Ele embrulha em `/Gerados/<Nome>/` automaticamente.
- **Salvar direto em /Gerados/Nome** — 1 clique, sem janela: cria a pasta e salva os 3 arquivos.

| Arquivo | Conteúdo |
|---------|----------|
| `nome.stl` | Fundo + nome juntos (1 cor) |
| `nome_fundo.stl` | Só o fundo (furo vazado) |
| `nome_texto.stl` | Só o nome em alto relevo |

Unidades em milímetros. O fundo ocupa Z de 0 até a altura do fundo; o nome começa onde o fundo termina.

### Impressão em duas cores

Importe `nome_fundo.stl` e `nome_texto.stl` **juntos** no fatiador (Bambu Studio, OrcaSlicer, PrusaSlicer). Eles já estão alinhados; atribua uma cor ao fundo e outra ao nome. Se o fatiador perguntar se são partes de um único objeto, responda que sim.

---

## 🛠️ Tech Stack

- **Linguagem:** Python 3.9+ + Tkinter (interface desktop)
- **Texto → polígono:** Matplotlib `TextPath` + regra de enrolamento non-zero
- **Geometria 2D:** Shapely (buffer, unary_union, furo, ponte do furo)
- **Malha 3D:** Trimesh `extrude_polygon` + chanfro em fatias empilhadas (`_extrude_beveled`)
- **Fontes inclusas:** Pacifico + Lobster (licença SIL OFL) na pasta `fonts/`

---

## 📁 Project Structure

```
.
├── app_info.py        # Nome, versão e créditos da aplicação (TagName)
├── nametag_app.py     # Interface (Tkinter): preview, parâmetros, exportação
├── nametag_core.py    # Geometria + STL: Params, build, chanfro, make_meshes, export_all
├── fonts/             # Pacifico + Lobster (OFL) — coloque suas .ttf aqui
├── Gerados/           # Saída padrão: <Nome>/<Nome>.stl (+ _fundo, _texto) — ignorado pelo git
├── requirements.txt   # numpy, shapely, trimesh, mapbox-earcut, matplotlib
├── iniciar.sh         # Linux/macOS: cria venv + instala + abre o app
├── iniciar.bat        # Windows: idem
└── LICENSE            # MIT
```

---

## 🏗️ Build

```bash
# Ambiente + dependências
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Checagem rápida
python -m py_compile app_info.py nametag_app.py nametag_core.py preview3d.py

# Abrir o app
python nametag_app.py
```

---

## 🤝 Contributing

Contribuições são bem-vindas! Sinta-se à vontade para abrir uma issue ou enviar um pull request.

1. Fork o projeto
2. Crie sua feature branch (`git checkout -b feature/minha-feature`)
3. Commit suas mudanças (`git commit -m 'Add minha feature'`)
4. Push para a branch (`git push origin feature/minha-feature`)
5. Abra um Pull Request

---

## 💖 Support the Project

If you enjoy this project and want to support its development, consider buying me a coffee!

<div align="center">

[![Ko-fi](https://img.shields.io/badge/Ko--fi-Support%20Me-FF5E5B?logo=ko-fi&logoColor=white&style=for-the-badge)](https://ko-fi.com/laurorafael)

<a href="https://ko-fi.com/laurorafael">
  <img src="https://storage.ko-fi.com/cdn/kofi2.png?v=3" alt="Buy Me a Coffee at ko-fi.com" height="50" />
</a>

</div>

---

## 📄 License

This project is open source and available under the [MIT License](LICENSE).

Fontes inclusas (Pacifico, Lobster) sob a [SIL Open Font License](https://openfontlicense.org/).

---

## 🏷️ Créditos

**TagName** — Gerador de Nome 3D (STL) · versão **1.0.0**

- Desenvolvido por **Lauro Rafael — LAR Tecnologia** ([lartecnologia.com.br](https://lartecnologia.com.br))
- Licença [MIT](LICENSE)
- No app, a versão e os créditos aparecem no rodapé da área de preview e no botão **Sobre…**

---

<div align="center">

Made with ❤️ by [Lauro Rafael](https://lartecnologia.com.br) — **LAR Tecnologia**

[![GitHub](https://img.shields.io/badge/GitHub-LauroRafael-181717?logo=github&logoColor=white)](https://github.com/LauroRafael)

</div>
