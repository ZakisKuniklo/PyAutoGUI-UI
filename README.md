# PyAutoGUI-UI

Interface gráfica desktop multiplataforma (**Windows e Linux X11**) em **Python + Tkinter puro (tema escuro)** para criar, editar, salvar (`.json`), exportar (`.py`) e executar automações visuais por blocos com `pyautogui`, incluindo integração com planilhas **Excel (`.xlsx`)** e **CSV (`.csv`)**.

![Interface principal do PyAutoGUI-UI](docs/screenshot.png)

## Recursos Principais

- **7 blocos de ação visuais:**
  - **Mouse:** Clique do Mouse (esquerdo, direito, duplo), Mover Mouse (`moveTo`), Arrastar e Soltar (`dragTo`) e Rolagem (`scroll`).
  - **Teclado:** Digitar Texto (UTF-8 com suporte a acentos/ç via área de transferência ou ASCII tecla a tecla + placeholders `{Coluna}`) e Tecla / Atalho (`hotkey` / `press`).
  - **Controle:** Esperar (`ms` ou `s`) com espera fracionada interrompível.
- **Edição rápida da sequência:** reordenação, edição por duplo clique, duplicação (`Ctrl+D`) e exclusão (`Del`).
- **Captura interativa de coordenadas `(X, Y)`:** popup flutuante (`-topmost`) com atualização em tempo real (`30 ms`), confirmação por `Espaço`/`Enter` e cancelamento por `Esc`.
- **Planilhas `.xlsx` e `.csv`:** seleção de aba, opção "1ª linha é cabeçalho", normalização de cabeçalhos vazios/duplicados, prévia compacta, **intervalo parcial de linhas** e **filtros condicionais (AND)**.
- **Execução segura:** thread dedicada (interface não trava), destaque em tempo real do bloco em execução, modos **1x (Única)**, **Loop Fixo** e **Planilha**, **delay padrão entre comandos (`pyautogui.PAUSE`)** configurável na UI (padrão `0.1 s`), minimização automática opcional com contagem regressiva configurável (`1s` a `10s`), restauração garantida da janela e parada de emergência pelo **failsafe padrão do PyAutoGUI** (mover o cursor para o canto da tela) + botão **Parar** (`Esc` na janela).
- **Persistência e Exportação:** projetos estruturados em `.json` (`schema_version = 1`, com suporte a caminhos relativos de planilha e compatibilidade retroativa) e exportação para scripts `.py` standalone multiplataforma.

## Requisitos e Instalação

- Python `3.10+` (no Linux, garanta o pacote de sistema `python3-tk` e sessão gráfica **X11**).
- Instale as dependências mínimas:

```bash
pip install -r requirements.txt
```

## Como Executar

### Lançadores prontos (duplo clique)

- **Windows (sem janela de terminal):** duplo clique em `PyAutoGUI-UI.vbs` (ou `PyAutoGUI-UI.bat`, que também aceita `--console` para exibir logs no terminal e `--dry-run`).
- **Linux:** dê permissão de execução na primeira vez (se necessário) e execute `PyAutoGUI-UI.sh` ou clique em `PyAutoGUI-UI.desktop`:

```bash
chmod +x PyAutoGUI-UI.sh PyAutoGUI-UI.desktop
./PyAutoGUI-UI.sh
```

> Os lançadores localizam automaticamente o Python `3.10+` (priorizando `.venv`/`venv` local), verificam `tkinter`/`pyautogui`/`openpyxl` e instalam `requirements.txt` se faltar alguma dependência Python.

### Linha de comando (direto)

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

## Estrutura do Projeto

```text
PyAutoGUI-UI/
├── main.py                  # Ponto de entrada da aplicação (CLI e inicialização da UI)
├── pyautogui_ui/
│   ├── models/              # Modelos de blocos e configuração do projeto
│   ├── services/            # Execução, planilhas (.xlsx/.csv), persistência (.json) e exportação (.py)
│   └── ui/                  # Interface Tkinter em tema escuro, diálogos e captura de coordenadas
├── tests/                   # Testes automatizados (unittest)
├── docs/screenshot.png      # Captura de tela exibida neste README
├── PyAutoGUI-UI.vbs / .bat  # Lançadores para Windows
├── PyAutoGUI-UI.sh / .desktop # Lançadores para Linux
└── requirements.txt         # Dependências Python
```

## Testes Automatizados

```bash
python -m unittest discover -s tests -v
```

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE) para mais detalhes.
