# PyAutoGUI-UI `v0.2`

[English](#english) · [Português](#portugues)

![PyAutoGUI-UI main interface](docs/screenshot.png)

---

<a id="english"></a>
## English

Cross-platform desktop GUI (**Windows and Linux X11**) built with **Python + pure Tkinter (dark theme)** to create, edit, save (`.json`), export (`.py`), and run visual block-based automations powered by `pyautogui`, with built-in **Excel (`.xlsx`)** and **CSV (`.csv`)** spreadsheet integration.

### What's New in v0.2

- **Preferences & Languages menu (`Ctrl+,`):** configure all global PyAutoGUI parameters (`PAUSE`, `FAILSAFE` with safety confirmation when disabling, `MINIMUM_DURATION`, `MINIMUM_SLEEP`, `DARWIN_CATCH_UP_TIME`, `LOG_SCREENSHOTS`, `LOG_SCREENSHOTS_LIMIT`), clipboard paste settle delay, and defaults for new projects — saved per user in `preferences.json`.
- **Live bilingual interface (`pt-BR` / `en-US`):** switch between Portuguese and English immediately without restarting or losing the open project.
- **Preferences-aware `.py` export & execution:** both the built-in runner and exported standalone `.py` scripts honor your global PyAutoGUI preferences while allowing per-project overrides.
- **Expanded automated test suite:** 44 `unittest` tests covering models, spreadsheets, storage/export, execution, UI state, preferences, and i18n parity.

### Key Features

- **7 visual action blocks:**
  - **Mouse:** Mouse Click (left, right, double), Move Mouse (`moveTo`), Drag and Drop (`dragTo`), and Scroll (`scroll`).
  - **Keyboard:** Type Text (UTF-8 with accent/special character support via clipboard or key-by-key ASCII + `{Column}` placeholders) and Key / Shortcut (`hotkey` / `press`).
  - **Control:** Wait (`ms` or `s`) with interruptible fractional sleep.
- **Fast sequence editing:** reorder blocks, double-click to edit, duplicate (`Ctrl+D`), and delete (`Del`).
- **Interactive `(X, Y)` coordinate capture:** floating always-on-top (`-topmost`) popup with real-time cursor updates (`30 ms`), confirm with `Space`/`Enter`, and cancel with `Esc`.
- **`.xlsx` and `.csv` spreadsheets:** sheet selector, "1st row is header" toggle, automatic normalization of empty/duplicate headers, compact preview, **partial row range**, and **conditional filters (AND)**.
- **Safe execution:** dedicated worker thread (non-blocking UI), live highlighting of the active block, **1x (Single)**, **Fixed Loop**, and **Spreadsheet** execution modes, configurable **delay between commands (`pyautogui.PAUSE`)** in the UI (default `0.1 s`), optional auto-minimize with configurable countdown (`1s` to `10s`), guaranteed window restoration, and emergency stop via **PyAutoGUI's failsafe** (move cursor to a screen corner) + **Stop** button (`Esc` in the app window).
- **Preferences & Languages menu (`Ctrl+,`):** configure all global PyAutoGUI parameters (`PAUSE`, `FAILSAFE` with confirmation warning when disabling, `MINIMUM_DURATION`, `MINIMUM_SLEEP`, `DARWIN_CATCH_UP_TIME`, `LOG_SCREENSHOTS`, and `LOG_SCREENSHOTS_LIMIT`), clipboard paste settle delay, defaults for new projects, and instant switching between **Portuguese (`pt-BR`)** and **English (`en-US`)** without restarting, saved per user (`%APPDATA%\PyAutoGUI-UI\preferences.json` on Windows / `~/.config/pyautogui-ui/preferences.json` on Linux).
- **Persistence & Export:** structured `.json` project files (`schema_version = 1`, supporting relative spreadsheet paths and backward compatibility) and export to standalone cross-platform `.py` scripts that reflect your configured PyAutoGUI preferences.

### Requirements & Installation

- Python `3.10+` (on Linux, make sure the `python3-tk` system package is installed and you are running an **X11** graphical session).
- Install the minimal dependencies:

```bash
pip install -r requirements.txt
```

### How to Run

#### Ready-to-use launchers (double-click)

- **Windows (no terminal window):** double-click `PyAutoGUI-UI.vbs` (or `PyAutoGUI-UI.bat`, which also supports `--console` to view terminal logs and `--dry-run`).
- **Linux:** grant execute permission on first use (if needed) and run `PyAutoGUI-UI.sh` or launch `PyAutoGUI-UI.desktop`:

```bash
chmod +x PyAutoGUI-UI.sh PyAutoGUI-UI.desktop
./PyAutoGUI-UI.sh
```

> The launchers automatically detect Python `3.10+` (prioritizing a local `.venv`/`venv`), check `tkinter`/`pyautogui`/`openpyxl`, and install `requirements.txt` if any Python dependency is missing.

#### Command line (direct)

```bash
python main.py
```

Dry-run mode (simulates execution without moving the mouse or sending real keystrokes):

```bash
python main.py --dry-run
```

Automatically open a `.json` project on startup (add `--auto-run` to start execution automatically after loading):

```bash
python main.py --project "path/to/project.json"
python main.py --project "path/to/project.json" --auto-run
```

### Project Structure

```text
PyAutoGUI-UI/
├── main.py                    # Application entry point (CLI and UI startup)
├── pyautogui_ui/
│   ├── i18n/                  # Translation catalogs (pt_BR.json and en_US.json)
│   ├── models/                # Block, project, and preference models
│   ├── services/              # Executor, spreadsheets (.xlsx/.csv), preferences, i18n, storage (.json), and export (.py)
│   └── ui/                    # Dark-theme Tkinter UI, dialogs, preferences, and coordinate capture
├── tests/                     # Automated tests (unittest)
├── docs/screenshot.png        # Screenshot displayed in this README
├── PyAutoGUI-UI.vbs / .bat    # Windows launchers
├── PyAutoGUI-UI.sh / .desktop # Linux launchers
└── requirements.txt           # Python dependencies
```

### Automated Tests

```bash
python -m unittest discover -s tests -v
```

### License

Distributed under the MIT License. See [LICENSE](LICENSE) for details.

---

<a id="portugues"></a>
## Português

Interface gráfica desktop multiplataforma (**Windows e Linux X11**) em **Python + Tkinter puro (tema escuro)** para criar, editar, salvar (`.json`), exportar (`.py`) e executar automações visuais por blocos com `pyautogui`, incluindo integração com planilhas **Excel (`.xlsx`)** e **CSV (`.csv`)**.

### Novidades na v0.2

- **Menu de Preferências e Idiomas (`Ctrl+,`):** ajuste de todos os parâmetros globais do PyAutoGUI (`PAUSE`, `FAILSAFE` com confirmação de segurança ao desativar, `MINIMUM_DURATION`, `MINIMUM_SLEEP`, `DARWIN_CATCH_UP_TIME`, `LOG_SCREENSHOTS`, `LOG_SCREENSHOTS_LIMIT`), pausa de acomodação do clipboard e padrões para novos projetos — salvos por usuário em `preferences.json`.
- **Interface bilíngue em tempo real (`pt-BR` / `en-US`):** alternância imediata entre Português e Inglês sem reiniciar e sem perder o projeto aberto.
- **Execução e exportação `.py` integradas às preferências:** tanto o executor quanto os scripts `.py` standalone exportados respeitam as preferências globais do PyAutoGUI, mantendo precedência de ajustes por projeto.
- **Suíte de testes ampliada:** 44 testes automatizados em `unittest` cobrindo modelos, planilhas, persistência/exportação, execução, estado da UI, preferências e paridade de traduções (`i18n`).

### Recursos Principais

- **7 blocos de ação visuais:**
  - **Mouse:** Clique do Mouse (esquerdo, direito, duplo), Mover Mouse (`moveTo`), Arrastar e Soltar (`dragTo`) e Rolagem (`scroll`).
  - **Teclado:** Digitar Texto (UTF-8 com suporte a acentos/ç via área de transferência ou ASCII tecla a tecla + placeholders `{Coluna}`) e Tecla / Atalho (`hotkey` / `press`).
  - **Controle:** Esperar (`ms` ou `s`) com espera fracionada interrompível.
- **Edição rápida da sequência:** reordenação, edição por duplo clique, duplicação (`Ctrl+D`) e exclusão (`Del`).
- **Captura interativa de coordenadas `(X, Y)`:** popup flutuante (`-topmost`) com atualização em tempo real (`30 ms`), confirmação por `Espaço`/`Enter` e cancelamento por `Esc`.
- **Planilhas `.xlsx` e `.csv`:** seleção de aba, opção "1ª linha é cabeçalho", normalização de cabeçalhos vazios/duplicados, prévia compacta, **intervalo parcial de linhas** e **filtros condicionais (AND)**.
- **Execução segura:** thread dedicada (interface não trava), destaque em tempo real do bloco em execução, modos **1x (Única)**, **Loop Fixo** e **Planilha**, **delay padrão entre comandos (`pyautogui.PAUSE`)** configurável na UI (padrão `0.1 s`), minimização automática opcional com contagem regressiva configurável (`1s` a `10s`), restauração garantida da janela e parada de emergência pelo **failsafe padrão do PyAutoGUI** (mover o cursor para o canto da tela) + botão **Parar** (`Esc` na janela).
- **Menu de Preferências e Idiomas (`Ctrl+,`):** ajuste de todos os parâmetros globais do PyAutoGUI (`PAUSE`, `FAILSAFE` com alerta de confirmação ao desativar, `MINIMUM_DURATION`, `MINIMUM_SLEEP`, `DARWIN_CATCH_UP_TIME`, `LOG_SCREENSHOTS` e `LOG_SCREENSHOTS_LIMIT`), pausa de acomodação do clipboard, padrões para novos projetos e alternância imediata entre **Português (`pt-BR`)** e **Inglês (`en-US`)** sem reiniciar, persistidos por usuário (`%APPDATA%\PyAutoGUI-UI\preferences.json` no Windows / `~/.config/pyautogui-ui/preferences.json` no Linux).
- **Persistência e Exportação:** projetos estruturados em `.json` (`schema_version = 1`, com suporte a caminhos relativos de planilha e compatibilidade retroativa) e exportação para scripts `.py` standalone multiplataforma que respeitam as preferências globais configuradas do PyAutoGUI.

### Requisitos e Instalação

- Python `3.10+` (no Linux, garanta o pacote de sistema `python3-tk` e sessão gráfica **X11**).
- Instale as dependências mínimas:

```bash
pip install -r requirements.txt
```

### Como Executar

#### Lançadores prontos (duplo clique)

- **Windows (sem janela de terminal):** duplo clique em `PyAutoGUI-UI.vbs` (ou `PyAutoGUI-UI.bat`, que também aceita `--console` para exibir logs no terminal e `--dry-run`).
- **Linux:** dê permissão de execução na primeira vez (se necessário) e execute `PyAutoGUI-UI.sh` ou clique em `PyAutoGUI-UI.desktop`:

```bash
chmod +x PyAutoGUI-UI.sh PyAutoGUI-UI.desktop
./PyAutoGUI-UI.sh
```

> Os lançadores localizam automaticamente o Python `3.10+` (priorizando `.venv`/`venv` local), verificam `tkinter`/`pyautogui`/`openpyxl` e instalam `requirements.txt` se faltar alguma dependência Python.

#### Linha de comando (direto)

```bash
python main.py
```

Modo simulado (sem movimentar o mouse ou enviar teclas reais):

```bash
python main.py --dry-run
```

Abrir automaticamente um projeto `.json` (adicione `--auto-run` para iniciar a execução automaticamente após o carregamento):

```bash
python main.py --project "caminho/para/projeto.json"
python main.py --project "caminho/para/projeto.json" --auto-run
```

### Estrutura do Projeto

```text
PyAutoGUI-UI/
├── main.py                    # Ponto de entrada da aplicação (CLI e inicialização da UI)
├── pyautogui_ui/
│   ├── i18n/                  # Catálogos de tradução (pt_BR.json e en_US.json)
│   ├── models/                # Modelos de blocos, projeto e preferências
│   ├── services/              # Execução, planilhas (.xlsx/.csv), preferências, i18n, persistência (.json) e exportação (.py)
│   └── ui/                    # Interface Tkinter em tema escuro, diálogos, preferências e captura de coordenadas
├── tests/                     # Testes automatizados (unittest)
├── docs/screenshot.png        # Captura de tela exibida neste README
├── PyAutoGUI-UI.vbs / .bat    # Lançadores para Windows
├── PyAutoGUI-UI.sh / .desktop # Lançadores para Linux
└── requirements.txt           # Dependências Python
```

### Testes Automatizados

```bash
python -m unittest discover -s tests -v
```

### Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE) para mais detalhes.
