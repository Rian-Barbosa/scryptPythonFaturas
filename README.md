# Automação de Faturas em Python

Este projeto automatiza a extração de dados de faturas em formato PDF e o preenchimento dessas informações em uma planilha do Excel (`.xlsx`), eliminando a digitação manual de identificadores e valores de transação.

---

## 🛠️ Tecnologias Utilizadas

* **Python 3.11+**
* **[PyMuPDF](https://pymupdf.readthedocs.io/)** — Extração rápida de textos dos arquivos PDF.
* **[openpyxl](https://openpyxl.readthedocs.io/)** — Manipulação e preenchimento da planilha Excel modelo.
* **[CustomTkinter](https://customtkinter.tomschimansky.com/)** — Interface desktop moderna (versão app).

---

## 📁 Estrutura do Projeto

```text
scryptPythonFaturas/
├── README.md
├── Fatura detalhada para preencher.xlsx   # Planilha modelo (template)
├── pdfs/                                  # Pasta padrão para os PDFs das faturas
├── src/                                   # Código-fonte Python
│   ├── processar_faturas.py               # Lógica principal de extração e preenchimento
│   └── app_faturas.py                     # Interface gráfica desktop
├── versao_app/                            # Versão Aplicativo Desktop (Python Embeddable)
│   ├── preparar_app_portatil.bat          # Monta o runtime portátil (rodar 1 vez)
│   ├── abrir_app.bat                      # Abre a janela do aplicativo
│   ├── criar_atalho_desktop.bat           # Cria atalho na Área de Trabalho (sem tela preta)
│   └── montar_runtime_embeddable.ps1      # Script de montagem do runtime oficial
├── versao_exe/                            # Versão Executável (.exe único via PyInstaller)
│   └── gerar_exe.bat                      # Gera versao_exe/dist/ProcessadorDeFaturas.exe
└── versao_script/                         # Versão tradicional via terminal (CMD)
    ├── instalar_requisitos.bat            # Instala Python (se necessário) e dependências
    ├── rodar_automacao.bat                # Executa a automação pelo terminal
    └── LEIA-ME.txt
```

---

## 🚀 Como Usar

### Opção 1: Versão Aplicativo Desktop (`versao_app/`) — *Recomendada*
Não exige instalar Python nem configurar `PATH` no Windows (usa o Python Embeddable oficial da Python.org, evitando falsos-positivos do Windows Defender):

1. Na primeira vez, abra `versao_app/preparar_app_portatil.bat` para montar o runtime portátil.
2. *(Opcional)* Execute `versao_app/criar_atalho_desktop.bat` para criar o ícone **Processador de Faturas** na Área de Trabalho.
3. Abra o aplicativo pelo atalho ou por `versao_app/abrir_app.bat`, selecione os PDFs, confirme a planilha modelo e clique em **Processar Faturas**.

### Opção 2: Versão Script via Terminal (`versao_script/`)
1. Execute `versao_script/instalar_requisitos.bat` (instala o Python se necessário e as bibliotecas `pymupdf` e `openpyxl`).
2. Coloque os PDFs das faturas dentro da pasta `pdfs/`.
3. Execute `versao_script/rodar_automacao.bat`. O resultado será salvo em `Fatura detalhada preenchida resultado.xlsx` na raiz do projeto.
