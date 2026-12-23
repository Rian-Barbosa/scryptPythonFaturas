<div align="center">

![Processador de Faturas](docs/images/banner.jpg)

# Processador de Faturas

Extrai dados de faturas em PDF (recibos Meta Ads em português) e preenche planilhas Excel (`.xlsx`).

[![Download](https://img.shields.io/github/v/release/Rian-Barbosa/scryptPythonFaturas?include_prereleases&label=Download&color=2563EB&style=for-the-badge)](https://github.com/Rian-Barbosa/scryptPythonFaturas/releases/latest)
[![Build](https://img.shields.io/github/actions/workflow/status/Rian-Barbosa/scryptPythonFaturas/release-exe.yml?label=Build&style=for-the-badge)](https://github.com/Rian-Barbosa/scryptPythonFaturas/actions/workflows/release-exe.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)

</div>

---

## Preview

<div align="center">

![Interface do Processador de Faturas](docs/images/app_preview.jpg)

</div>

* Leitura de múltiplos PDFs ou pasta inteira.
* Preenchimento por `ID da transação`, preservando o formato da planilha modelo.
* Agrupamento de campanhas em `Awareness`, `Performance` e `Post`.
* Atualização integrada via GitHub Releases.

---

## Como usar

### Instalador *(recomendado)*
1. Baixe `Instalar_ProcessadorDeFaturas.exe` em [Releases](https://github.com/Rian-Barbosa/scryptPythonFaturas/releases/latest).
2. Execute o instalador e abra pelo atalho **Processador de Faturas**.

### Executável portátil
1. Baixe `ProcessadorDeFaturas.exe` em [Releases](https://github.com/Rian-Barbosa/scryptPythonFaturas/releases/latest).
2. Execute diretamente, selecione os PDFs e a planilha modelo (`.xlsx`).

### Via script (terminal)
1. Execute `versao_script/instalar_requisitos.bat`.
2. Coloque os PDFs em `pdfs/`.
3. Execute `versao_script/rodar_automacao.bat`.

---

## Planilha modelo e regras

Cabeçalhos esperados na linha 1 da planilha `.xlsx`:

| Coluna | Origem |
| :--- | :--- |
| `ID da transação` | Chave de vínculo com `Identificação da transação` no PDF |
| `Fatura sem Imposto` | `Subtotal:` do PDF |
| `Awareness` | Campanhas contendo `AWARENESS` ou `LEADS` |
| `Performance` | Campanhas contendo `PERFORMANCE` |
| `Post` | Campanhas contendo `POST` ou iniciadas por `POST DO INSTAGRAM` |

---

## Estrutura

```text
scryptPythonFaturas/
├── Fatura detalhada para preencher.xlsx
├── .github/workflows/release-exe.yml
├── docs/images/
│   ├── banner.jpg
│   └── app_preview.jpg
├── pdfs/
├── src/
│   ├── processar_faturas.py
│   ├── app_faturas.py
│   ├── updater.py
│   └── assets/app_icon.ico
├── versao_app/
│   ├── instalador.iss
│   ├── preparar_app_portatil.bat
│   ├── abrir_app.bat
│   ├── criar_atalho_desktop.bat
│   └── montar_runtime_embeddable.ps1
├── versao_exe/
│   └── gerar_exe.bat
└── versao_script/
    ├── instalar_requisitos.bat
    ├── rodar_automacao.bat
    └── LEIA-ME.txt
```

---

## Tecnologias

* Python 3.11+
* [PyMuPDF](https://pymupdf.readthedocs.io/)
* [openpyxl](https://openpyxl.readthedocs.io/)
* [CustomTkinter](https://customtkinter.tomschimansky.com/)
* [PyInstaller](https://pyinstaller.org/) / Inno Setup
