import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from processar_faturas import process_invoices

APP_TITLE = "Processador de Faturas"
APP_VERSION = "1.0"


class FaturasApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")

        if getattr(sys, "frozen", False):
            self.base_dir = os.path.dirname(sys.executable)
        else:
            self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.pdf_paths = []
        self.last_output_path = None
        self.is_processing = False

        self.title(f"{APP_TITLE} v{APP_VERSION}")
        self.geometry("760x700")
        self.minsize(680, 620)
        self._apply_icon()
        self._center_window(760, 700)

        self.template_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Pronto para processar.")

        self._build_ui()
        self._load_defaults()

    def _apply_icon(self):
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            icon_path = os.path.join(sys._MEIPASS, "assets", "app_icon.ico")
        else:
            icon_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "assets", "app_icon.ico"
            )
        if os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
                self.after(200, lambda: self.iconbitmap(icon_path))
            except Exception:
                pass

    def _center_window(self, width, height):
        self.update_idletasks()
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        x = max((screen_w - width) // 2, 0)
        y = max((screen_h - height) // 2 - 20, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=22, pady=(18, 8), sticky="ew")
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="Processador de Faturas",
            font=ctk.CTkFont(size=22, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Extrai os dados dos PDFs e preenche automaticamente a planilha Excel.",
            font=ctk.CTkFont(size=13),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        # Section 1: PDFs
        pdf_card = ctk.CTkFrame(self, corner_radius=12)
        pdf_card.grid(row=1, column=0, padx=22, pady=8, sticky="ew")
        pdf_card.grid_columnconfigure(0, weight=1)

        pdf_top = ctk.CTkFrame(pdf_card, fg_color="transparent")
        pdf_top.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
        pdf_top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            pdf_top,
            text="1. Arquivos PDF das faturas",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.pdf_count_label = ctk.CTkLabel(
            pdf_top,
            text="0 arquivos selecionados",
            font=ctk.CTkFont(size=12),
            text_color=("gray35", "gray70"),
        )
        self.pdf_count_label.grid(row=0, column=1, sticky="e")

        pdf_btns = ctk.CTkFrame(pdf_card, fg_color="transparent")
        pdf_btns.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="ew")

        self.btn_add_pdfs = ctk.CTkButton(
            pdf_btns, text="+ Selecionar PDFs", width=145, command=self._select_pdfs
        )
        self.btn_add_pdfs.pack(side="left", padx=(0, 8))

        self.btn_add_folder = ctk.CTkButton(
            pdf_btns,
            text="Selecionar Pasta",
            width=140,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self._select_pdf_folder,
        )
        self.btn_add_folder.pack(side="left", padx=(0, 8))

        self.btn_clear_pdfs = ctk.CTkButton(
            pdf_btns,
            text="Limpar",
            width=85,
            fg_color="transparent",
            border_width=1,
            text_color=("gray20", "gray85"),
            hover_color=("gray85", "gray25"),
            command=self._clear_pdfs,
        )
        self.btn_clear_pdfs.pack(side="left")

        self.pdf_list_box = ctk.CTkTextbox(pdf_card, height=82, font=ctk.CTkFont(size=12))
        self.pdf_list_box.grid(row=2, column=0, padx=14, pady=(0, 12), sticky="ew")
        self.pdf_list_box.configure(state="disabled")

        # Section 2: Excel files
        excel_card = ctk.CTkFrame(self, corner_radius=12)
        excel_card.grid(row=2, column=0, padx=22, pady=8, sticky="ew")
        excel_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            excel_card,
            text="2. Planilha modelo (.xlsx)",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, columnspan=2, padx=14, pady=(12, 4), sticky="w")

        self.template_entry = ctk.CTkEntry(
            excel_card, textvariable=self.template_var, state="readonly"
        )
        self.template_entry.grid(row=1, column=0, padx=(14, 8), pady=(0, 10), sticky="ew")

        self.btn_template = ctk.CTkButton(
            excel_card,
            text="Alterar...",
            width=100,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self._select_template,
        )
        self.btn_template.grid(row=1, column=1, padx=(0, 14), pady=(0, 10))

        ctk.CTkLabel(
            excel_card,
            text="3. Salvar resultado em (.xlsx)",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor="w",
        ).grid(row=2, column=0, columnspan=2, padx=14, pady=(2, 4), sticky="w")

        self.output_entry = ctk.CTkEntry(
            excel_card, textvariable=self.output_var, state="readonly"
        )
        self.output_entry.grid(row=3, column=0, padx=(14, 8), pady=(0, 14), sticky="ew")

        self.btn_output = ctk.CTkButton(
            excel_card,
            text="Alterar...",
            width=100,
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self._select_output,
        )
        self.btn_output.grid(row=3, column=1, padx=(0, 14), pady=(0, 14))

        # Section 3: Main action button
        action_frame = ctk.CTkFrame(self, fg_color="transparent")
        action_frame.grid(row=3, column=0, padx=22, pady=(8, 6), sticky="ew")
        action_frame.grid_columnconfigure(0, weight=1)

        self.btn_process = ctk.CTkButton(
            action_frame,
            text="Processar Faturas",
            height=42,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start_processing,
        )
        self.btn_process.grid(row=0, column=0, sticky="ew")

        # Section 4: Progress & Log
        log_card = ctk.CTkFrame(self, corner_radius=12)
        log_card.grid(row=4, column=0, padx=22, pady=(6, 18), sticky="nsew")
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(2, weight=1)

        status_row = ctk.CTkFrame(log_card, fg_color="transparent")
        status_row.grid(row=0, column=0, padx=14, pady=(12, 4), sticky="ew")
        status_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            status_row,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="w")

        self.progress_bar = ctk.CTkProgressBar(log_card)
        self.progress_bar.grid(row=1, column=0, padx=14, pady=(0, 8), sticky="ew")
        self.progress_bar.set(0)

        self.log_box = ctk.CTkTextbox(log_card, font=ctk.CTkFont(family="Consolas", size=12))
        self.log_box.grid(row=2, column=0, padx=14, pady=(0, 10), sticky="nsew")
        self.log_box.configure(state="disabled")

        footer_btns = ctk.CTkFrame(log_card, fg_color="transparent")
        footer_btns.grid(row=3, column=0, padx=14, pady=(0, 12), sticky="ew")

        self.btn_open_excel = ctk.CTkButton(
            footer_btns,
            text="Abrir Excel Gerado",
            width=165,
            state="disabled",
            fg_color="#1f8b4c",
            hover_color="#176e3b",
            command=self._open_generated_excel,
        )
        self.btn_open_excel.pack(side="right")

        self.btn_open_folder = ctk.CTkButton(
            footer_btns,
            text="Abrir Pasta",
            width=120,
            state="disabled",
            fg_color=("gray75", "gray30"),
            hover_color=("gray65", "gray40"),
            text_color=("gray10", "gray95"),
            command=self._open_output_folder,
        )
        self.btn_open_folder.pack(side="right", padx=(0, 8))

    def _load_defaults(self):
        # Pre-load template if present in base folder
        default_template = os.path.join(self.base_dir, "Fatura detalhada para preencher.xlsx")
        if os.path.exists(default_template):
            self.template_var.set(default_template)

        default_output = os.path.join(self.base_dir, "Fatura detalhada preenchida resultado.xlsx")
        self.output_var.set(default_output)

        # Pre-load PDFs from ./pdfs folder if any exist
        default_pdfs_dir = os.path.join(self.base_dir, "pdfs")
        if os.path.isdir(default_pdfs_dir):
            found = [
                os.path.join(default_pdfs_dir, f)
                for f in sorted(os.listdir(default_pdfs_dir))
                if f.lower().endswith(".pdf") and "extrair dados de pdf" not in f.lower()
            ]
            if found:
                self.pdf_paths = found

        self._refresh_pdf_list()

    def _refresh_pdf_list(self):
        count = len(self.pdf_paths)
        label = "1 arquivo selecionado" if count == 1 else f"{count} arquivos selecionados"
        self.pdf_count_label.configure(text=label)

        self.pdf_list_box.configure(state="normal")
        self.pdf_list_box.delete("1.0", "end")
        if not self.pdf_paths:
            self.pdf_list_box.insert(
                "end",
                "Nenhum PDF selecionado. Clique em '+ Selecionar PDFs' ou 'Selecionar Pasta'.",
            )
        else:
            for p in self.pdf_paths:
                self.pdf_list_box.insert("end", f"• {os.path.basename(p)}\n")
        self.pdf_list_box.configure(state="disabled")

    def _select_pdfs(self):
        files = filedialog.askopenfilenames(
            title="Selecione os arquivos PDF das faturas",
            initialdir=self._initial_pdf_dir(),
            filetypes=[("Arquivos PDF", "*.pdf")],
        )
        if not files:
            return

        existing = set(os.path.normcase(p) for p in self.pdf_paths)
        for f in files:
            if os.path.normcase(f) not in existing and "extrair dados de pdf" not in os.path.basename(f).lower():
                self.pdf_paths.append(f)
                existing.add(os.path.normcase(f))
        self._refresh_pdf_list()

    def _select_pdf_folder(self):
        folder = filedialog.askdirectory(
            title="Selecione a pasta com os PDFs das faturas",
            initialdir=self._initial_pdf_dir(),
        )
        if not folder:
            return

        found = [
            os.path.join(folder, f)
            for f in sorted(os.listdir(folder))
            if f.lower().endswith(".pdf") and "extrair dados de pdf" not in f.lower()
        ]
        if not found:
            messagebox.showinfo(
                APP_TITLE,
                "Nenhum arquivo PDF de fatura foi encontrado na pasta selecionada.",
            )
            return

        self.pdf_paths = found
        self._refresh_pdf_list()

    def _clear_pdfs(self):
        self.pdf_paths = []
        self._refresh_pdf_list()

    def _initial_pdf_dir(self):
        default_pdfs_dir = os.path.join(self.base_dir, "pdfs")
        return default_pdfs_dir if os.path.isdir(default_pdfs_dir) else self.base_dir

    def _select_template(self):
        path = filedialog.askopenfilename(
            title="Selecione a planilha modelo (.xlsx)",
            initialdir=self.base_dir,
            filetypes=[("Planilha Excel", "*.xlsx")],
        )
        if path:
            self.template_var.set(path)

    def _select_output(self):
        current = self.output_var.get().strip()
        initial_dir = os.path.dirname(current) if current else self.base_dir
        initial_file = os.path.basename(current) if current else "Fatura detalhada preenchida resultado.xlsx"
        path = filedialog.asksaveasfilename(
            title="Salvar planilha preenchida como",
            initialdir=initial_dir,
            initialfile=initial_file,
            defaultextension=".xlsx",
            filetypes=[("Planilha Excel", "*.xlsx")],
        )
        if path:
            self.output_var.set(path)

    def _append_log(self, text):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _clear_log(self):
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")

    def _set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.btn_add_pdfs.configure(state=state)
        self.btn_add_folder.configure(state=state)
        self.btn_clear_pdfs.configure(state=state)
        self.btn_template.configure(state=state)
        self.btn_output.configure(state=state)
        self.btn_process.configure(state=state)

    def _start_processing(self):
        if self.is_processing:
            return

        if not self.pdf_paths:
            messagebox.showwarning(
                APP_TITLE, "Selecione pelo menos um arquivo PDF antes de processar."
            )
            return

        template_path = self.template_var.get().strip()
        if not template_path or not os.path.exists(template_path):
            messagebox.showwarning(
                APP_TITLE, "Selecione uma planilha modelo (.xlsx) válida."
            )
            return

        output_path = self.output_var.get().strip()
        if not output_path:
            messagebox.showwarning(
                APP_TITLE, "Escolha onde salvar a planilha de resultado."
            )
            return

        self.is_processing = True
        self.last_output_path = None
        self._set_controls_enabled(False)
        self.btn_open_excel.configure(state="disabled")
        self.btn_open_folder.configure(state="disabled")
        self._clear_log()
        self.progress_bar.set(0)
        self.status_var.set("Iniciando processamento...")
        self._append_log(f"Iniciando leitura de {len(self.pdf_paths)} arquivo(s) PDF...")

        worker = threading.Thread(
            target=self._run_worker,
            args=(list(self.pdf_paths), template_path, output_path),
            daemon=True,
        )
        worker.start()

    def _run_worker(self, pdf_paths, template_path, output_path):
        def on_progress(current, total, message):
            ratio = (current / total) if total > 0 else 0
            self.after(0, self._on_progress_ui, ratio, message)

        try:
            result = process_invoices(
                pdf_paths=pdf_paths,
                template_path=template_path,
                output_path=output_path,
                progress_callback=on_progress,
            )
            self.after(0, self._on_success_ui, result)
        except Exception as exc:
            self.after(0, self._on_error_ui, exc)

    def _on_progress_ui(self, ratio, message):
        self.progress_bar.set(max(0.0, min(1.0, ratio)))
        self.status_var.set(message)
        self._append_log(message)

    def _on_success_ui(self, result):
        self.is_processing = False
        self._set_controls_enabled(True)
        self.progress_bar.set(1.0)
        self.last_output_path = result["output_path"]

        filled = result["filled_count"]
        parsed = result["invoices_parsed"]
        uncat = result["uncategorized"]
        not_found = result["not_found_in_pdfs"]

        self.status_var.set(f"Concluído! {filled} fatura(s) preenchida(s) na planilha.")
        self._append_log("-" * 56)
        self._append_log(f"PDFs lidos: {result['pdfs_count']}")
        self._append_log(f"Faturas identificadas nos PDFs: {parsed}")
        self._append_log(f"Linhas preenchidas na planilha: {filled}")
        self._append_log(f"Arquivo salvo em: {result['output_path']}")

        if not_found:
            self._append_log("")
            self._append_log(
                f"Aviso: {len(not_found)} ID(s) da planilha não foram encontrados nos PDFs:"
            )
            for tx_id in not_found[:15]:
                self._append_log(f"  - {tx_id}")
            if len(not_found) > 15:
                self._append_log(f"  ... e mais {len(not_found) - 15} ID(s).")

        if uncat:
            self._append_log("")
            self._append_log(f"Aviso: {len(uncat)} campanha(s) não categorizada(s):")
            for tx_id, name, val in uncat:
                self._append_log(f"  - [{tx_id}] '{name}' = R$ {val:.2f}")

        self.btn_open_excel.configure(state="normal")
        self.btn_open_folder.configure(state="normal")

    def _on_error_ui(self, exc):
        self.is_processing = False
        self._set_controls_enabled(True)
        self.progress_bar.set(0)
        self.status_var.set("Erro durante o processamento.")
        self._append_log(f"[ERRO] {exc}")
        messagebox.showerror(APP_TITLE, f"Não foi possível concluir o processamento:\n\n{exc}")

    def _open_generated_excel(self):
        if self.last_output_path and os.path.exists(self.last_output_path):
            os.startfile(self.last_output_path)

    def _open_output_folder(self):
        if self.last_output_path:
            folder = os.path.dirname(self.last_output_path)
            if os.path.isdir(folder):
                os.startfile(folder)


if __name__ == "__main__":
    app = FaturasApp()
    app.mainloop()
