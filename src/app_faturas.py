import ctypes
from ctypes import wintypes
import os
import sys
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox

import customtkinter as ctk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAS_TKDND = True
    _DnDBase = TkinterDnD.DnDWrapper
except Exception:
    DND_FILES = None
    TkinterDnD = None
    HAS_TKDND = False

    class _DnDBase:
        pass

from processar_faturas import process_invoices
from updater import (
    RELEASES_PAGE_URL,
    apply_exe_update_and_restart,
    apply_lightweight_files_update,
    check_for_updates,
    download_update,
    format_size,
    is_frozen_exe,
    restart_script_app,
)

APP_TITLE = "Processador de Faturas"
APP_VERSION = "1.0"


class FaturasApp(ctk.CTk, _DnDBase):
    def __init__(self):
        super().__init__()
        self._tkdnd_ready = False
        if HAS_TKDND:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
                self._tkdnd_ready = True
            except Exception:
                self._tkdnd_ready = False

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
        if self._tkdnd_ready:
            self._enable_tkdnd()
        else:
            self.after(150, self._enable_windows_drag_and_drop)
        self.after(1200, self._check_updates_silently)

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

        self.btn_updates = ctk.CTkButton(
            header,
            text="Atualizações",
            width=120,
            height=32,
            fg_color=("gray78", "gray28"),
            hover_color=("gray68", "gray38"),
            text_color=("gray10", "gray95"),
            command=self._open_updates_window,
        )
        self.btn_updates.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0))

        ctk.CTkLabel(
            header,
            text="Extrai os dados dos PDFs e preenche automaticamente a planilha Excel.",
            font=ctk.CTkFont(size=13),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        # Section 1: PDFs
        self.pdf_card = ctk.CTkFrame(self, corner_radius=12, border_width=0)
        self.pdf_card.grid(row=1, column=0, padx=22, pady=8, sticky="ew")
        self.pdf_card.grid_columnconfigure(0, weight=1)
        pdf_card = self.pdf_card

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

        self.drop_overlay = ctk.CTkFrame(
            pdf_card,
            corner_radius=10,
            fg_color=("#dbeafe", "#1e3a5f"),
            border_width=2,
            border_color="#2563EB",
        )
        ctk.CTkLabel(
            self.drop_overlay,
            text="Solte os arquivos PDF, pastas ou planilha (.xlsx) aqui",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#1d4ed8", "#93c5fd"),
        ).pack(expand=True)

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
                "Nenhum PDF selecionado. Arraste arquivos/pastas aqui ou clique em '+ Selecionar PDFs'.",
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

        self.status_var.set(f"Concluído! {filled} fatura(s) processada(s) na planilha.")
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

    def _enable_tkdnd(self):
        """Enable full OLE drag-and-drop with hover highlight and drop overlay."""
        try:
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<DropEnter>>", self._on_dnd_enter)
            self.dnd_bind("<<DropLeave>>", self._on_dnd_leave)
            self.dnd_bind("<<Drop>>", self._on_dnd_drop)
        except Exception:
            self.after(150, self._enable_windows_drag_and_drop)

    def _set_drop_highlight(self, active):
        if active:
            self.pdf_card.configure(border_width=2, border_color="#2563EB")
            self.drop_overlay.place(in_=self.pdf_list_box, relx=0, rely=0, relwidth=1, relheight=1)
            self.drop_overlay.lift()
        else:
            self.drop_overlay.place_forget()
            self.pdf_card.configure(border_width=0)

    def _flash_drop_success(self):
        self.pdf_card.configure(border_width=2, border_color="#1f8b4c")
        self.after(650, lambda: self.pdf_card.configure(border_width=0) if self.winfo_exists() else None)

    def _on_dnd_enter(self, event):
        if not self.is_processing:
            self._set_drop_highlight(True)
        return event.action

    def _on_dnd_leave(self, event):
        self._set_drop_highlight(False)
        return event.action

    def _on_dnd_drop(self, event):
        self._set_drop_highlight(False)
        if self.is_processing or not event.data:
            return event.action
        try:
            paths = list(self.tk.splitlist(event.data))
        except Exception:
            paths = [event.data]
        self._handle_dropped_paths(paths)
        return event.action

    def _enable_windows_drag_and_drop(self):
        """Enable native Win32 file/folder drag-and-drop with zero external dependencies."""
        if sys.platform != "win32":
            return
        try:
            self.update_idletasks()
            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32

            is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
            LONG_PTR = ctypes.c_longlong if is_64 else ctypes.c_long
            LRESULT = ctypes.c_longlong if is_64 else ctypes.c_long
            WNDPROC = ctypes.WINFUNCTYPE(
                LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
            )

            GWL_WNDPROC = -4
            WM_DROPFILES = 0x0233
            WM_DESTROY = 0x0002

            user32.GetParent.argtypes = [wintypes.HWND]
            user32.GetParent.restype = wintypes.HWND

            set_wnd_long = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
            set_wnd_long.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
            set_wnd_long.restype = LONG_PTR

            user32.CallWindowProcW.argtypes = [
                LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
            ]
            user32.CallWindowProcW.restype = LRESULT

            shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
            shell32.DragAcceptFiles.restype = None

            shell32.DragQueryFileW.argtypes = [
                wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT
            ]
            shell32.DragQueryFileW.restype = wintypes.UINT

            shell32.DragFinish.argtypes = [wintypes.HANDLE]
            shell32.DragFinish.restype = None

            inner_hwnd = self.winfo_id()
            top_hwnd = user32.GetParent(inner_hwnd) or inner_hwnd

            shell32.DragAcceptFiles(top_hwnd, True)

            old_proc_holder = [0]

            def wnd_proc(hwnd, msg, wparam, lparam):
                if msg == WM_DROPFILES:
                    hdrop = wintypes.HANDLE(wparam)
                    try:
                        count = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                        dropped = []
                        for i in range(count):
                            length = shell32.DragQueryFileW(hdrop, i, None, 0)
                            if length > 0:
                                buf = ctypes.create_unicode_buffer(length + 1)
                                shell32.DragQueryFileW(hdrop, i, buf, length + 1)
                                dropped.append(buf.value)
                        if dropped:
                            self.after(0, self._handle_dropped_paths, dropped)
                    finally:
                        shell32.DragFinish(hdrop)
                    return 0
                if msg == WM_DESTROY and old_proc_holder[0]:
                    set_wnd_long(hwnd, GWL_WNDPROC, old_proc_holder[0])
                return user32.CallWindowProcW(old_proc_holder[0], hwnd, msg, wparam, lparam)

            self._dnd_wndproc_ref = WNDPROC(wnd_proc)
            proc_ptr = ctypes.cast(self._dnd_wndproc_ref, ctypes.c_void_p).value
            old_proc_holder[0] = set_wnd_long(top_hwnd, GWL_WNDPROC, proc_ptr)
            self._dnd_hwnd = top_hwnd
        except Exception:
            pass

    def _handle_dropped_paths(self, paths):
        if self.is_processing:
            return

        added_pdfs = 0
        updated_template = False
        existing = set(os.path.normcase(p) for p in self.pdf_paths)

        for raw_path in paths:
            if not raw_path or not os.path.exists(raw_path):
                continue

            if os.path.isdir(raw_path):
                for fname in sorted(os.listdir(raw_path)):
                    if fname.lower().endswith(".pdf") and "extrair dados de pdf" not in fname.lower():
                        full = os.path.join(raw_path, fname)
                        norm = os.path.normcase(full)
                        if norm not in existing:
                            self.pdf_paths.append(full)
                            existing.add(norm)
                            added_pdfs += 1
            else:
                lower = raw_path.lower()
                if lower.endswith(".pdf") and "extrair dados de pdf" not in os.path.basename(lower):
                    norm = os.path.normcase(raw_path)
                    if norm not in existing:
                        self.pdf_paths.append(raw_path)
                        existing.add(norm)
                        added_pdfs += 1
                elif lower.endswith(".xlsx") and not updated_template:
                    self.template_var.set(raw_path)
                    updated_template = True

        if added_pdfs > 0:
            self._refresh_pdf_list()
            self._flash_drop_success()
            plural = "PDF adicionado" if added_pdfs == 1 else "PDFs adicionados"
            self.status_var.set(f"{added_pdfs} {plural} via arrastar e soltar.")
        elif updated_template:
            self._flash_drop_success()
            self.status_var.set(
                f"Planilha modelo atualizada: {os.path.basename(self.template_var.get())}"
            )
        else:
            self.status_var.set(
                "Nenhum arquivo PDF ou planilha (.xlsx) novo foi detectado."
            )

    def _open_updates_window(self, preloaded_info=None, auto_start_update=False):
        if hasattr(self, "_updates_win") and self._updates_win and self._updates_win.winfo_exists():
            self._updates_win.focus()
            return
        self._updates_win = UpdatesDialog(
            self,
            preloaded_info=preloaded_info,
            auto_start_update=auto_start_update,
        )

    def _check_updates_silently(self):
        def worker():
            try:
                info = check_for_updates(APP_VERSION)
                if info.get("update_available") and info.get("can_self_update"):
                    self.after(0, self._prompt_startup_update, info)
            except Exception:
                pass

        threading.Thread(target=worker, daemon=True).start()

    def _prompt_startup_update(self, info):
        if not self.winfo_exists():
            return
        size_txt = format_size(info.get("size_bytes") or 0)
        extra = ""
        if info.get("mode") == "files":
            n = len(info.get("changed_files") or [])
            plural = "arquivo modificado" if n == 1 else "arquivos modificados"
            extra = f"Modificações: {n} {plural} ({size_txt})\n"
        else:
            extra = f"Tamanho do download: {size_txt}\n"

        msg = (
            "Uma nova versão do Processador de Faturas está disponível!\n\n"
            f"Release: {info['release_name']} ({info['tag_name']})\n"
            f"Publicada em: {info['updated_at']}\n"
            f"{extra}\n"
            "Deseja baixar e atualizar agora?"
        )
        if messagebox.askyesno("Atualização disponível", msg, parent=self):
            self._open_updates_window(preloaded_info=info, auto_start_update=True)


class UpdatesDialog(ctk.CTkToplevel):
    def __init__(self, parent, preloaded_info=None, auto_start_update=False):
        super().__init__(parent)
        self.parent = parent
        self.update_info = None
        self.is_busy = False

        self.title("Atualizações")
        self.geometry("480x320")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self._center_over_parent(480, 320)

        self.status_var = tk.StringVar(
            value="Clique em 'Verificar atualizações' para checar novas versões."
        )
        self.detail_var = tk.StringVar(value="")
        self.progress_text_var = tk.StringVar(value="")

        self._build_ui()

        if preloaded_info:
            self._on_check_done(preloaded_info)
            if auto_start_update and preloaded_info.get("update_available"):
                self.after(150, self._start_update)

    def _center_over_parent(self, width, height):
        self.update_idletasks()
        px = self.parent.winfo_rootx()
        py = self.parent.winfo_rooty()
        pw = self.parent.winfo_width()
        ph = self.parent.winfo_height()
        x = max(px + (pw - width) // 2, 0)
        y = max(py + (ph - height) // 2, 0)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)

        mode_label = (
            "Executável único (.exe)"
            if is_frozen_exe()
            else "App Instalado (atualização leve)"
        )
        ctk.CTkLabel(
            self,
            text="Atualizações do Aplicativo",
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        ).grid(row=0, column=0, padx=20, pady=(18, 2), sticky="w")

        ctk.CTkLabel(
            self,
            text=f"Versão instalada: v{APP_VERSION}  •  {mode_label}",
            font=ctk.CTkFont(size=12),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=1, column=0, padx=20, pady=(0, 12), sticky="w")

        info_card = ctk.CTkFrame(self, corner_radius=10)
        info_card.grid(row=2, column=0, padx=20, pady=(0, 12), sticky="ew")
        info_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            info_card,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=13, weight="bold"),
            wraplength=410,
            justify="left",
            anchor="w",
        ).grid(row=0, column=0, padx=14, pady=(12, 4), sticky="w")

        ctk.CTkLabel(
            info_card,
            textvariable=self.detail_var,
            font=ctk.CTkFont(size=12),
            text_color=("gray35", "gray70"),
            wraplength=410,
            justify="left",
            anchor="w",
        ).grid(row=1, column=0, padx=14, pady=(0, 12), sticky="w")

        self.progress_bar = ctk.CTkProgressBar(self)
        self.progress_bar.grid(row=3, column=0, padx=20, pady=(2, 4), sticky="ew")
        self.progress_bar.set(0)

        ctk.CTkLabel(
            self,
            textvariable=self.progress_text_var,
            font=ctk.CTkFont(size=11),
            text_color=("gray35", "gray70"),
            anchor="w",
        ).grid(row=4, column=0, padx=20, pady=(0, 14), sticky="w")

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.grid(row=5, column=0, padx=20, pady=(0, 16), sticky="ew")

        self.btn_check = ctk.CTkButton(
            btn_row,
            text="Verificar atualizações",
            width=180,
            command=self._start_check,
        )
        self.btn_check.pack(side="left")

        self.btn_update = ctk.CTkButton(
            btn_row,
            text="Atualizar",
            width=130,
            state="disabled",
            fg_color="#1f8b4c",
            hover_color="#176e3b",
            command=self._start_update,
        )
        self.btn_update.pack(side="left", padx=(10, 0))

        self.btn_close = ctk.CTkButton(
            btn_row,
            text="Fechar",
            width=90,
            fg_color="transparent",
            border_width=1,
            text_color=("gray20", "gray85"),
            hover_color=("gray85", "gray25"),
            command=self._on_close,
        )
        self.btn_close.pack(side="right")

    def _set_busy(self, busy):
        self.is_busy = busy
        state = "disabled" if busy else "normal"
        self.btn_check.configure(state=state)
        self.btn_close.configure(state=state)
        if busy:
            self.btn_update.configure(state="disabled")

    def _start_check(self):
        if self.is_busy:
            return
        self._set_busy(True)
        self.update_info = None
        self.progress_bar.set(0)
        self.progress_text_var.set("")
        self.status_var.set("Verificando atualizações no GitHub...")
        self.detail_var.set("Aguarde um instante...")

        threading.Thread(target=self._check_worker, daemon=True).start()

    def _check_worker(self):
        try:
            info = check_for_updates(APP_VERSION)
            self.after(0, self._on_check_done, info)
        except Exception as exc:
            self.after(0, self._on_check_error, exc)

    def _on_check_done(self, info):
        self._set_busy(False)
        self.update_info = info
        size_txt = format_size(info.get("size_bytes") or 0)
        commit_txt = f"  •  Commit: {info['remote_commit'][:7]}" if info.get("remote_commit") else ""

        if info.get("mode") == "files" and info.get("update_available"):
            n = len(info.get("changed_files") or [])
            plural = "arquivo modificado" if n == 1 else "arquivos modificados"
            size_line = f"Atualização: {n} {plural} ({size_txt}){commit_txt}"
        elif info.get("mode") == "files":
            size_line = f"Publicada em: {info['updated_at']}{commit_txt}"
        else:
            size_line = f"Publicada em: {info['updated_at']}  •  Download: {size_txt}{commit_txt}"

        details = f"Release: {info['release_name']} ({info['tag_name']})\n{size_line}"

        if info["update_available"] and info["can_self_update"]:
            self.status_var.set("Nova atualização disponível!")
            self.detail_var.set(details)
            self.btn_update.configure(state="normal")
        else:
            self.status_var.set("Você já está na versão mais recente!")
            self.detail_var.set(details)
            self.btn_update.configure(state="disabled")

    def _on_check_error(self, exc):
        self._set_busy(False)
        self.status_var.set("Não foi possível verificar atualizações.")
        self.detail_var.set(str(exc))
        self.btn_update.configure(state="disabled")

    def _start_update(self):
        if self.is_busy or not self.update_info:
            return

        self._set_busy(True)
        self.progress_bar.set(0)
        self.status_var.set("Baixando atualização...")
        self.progress_text_var.set("Iniciando download...")

        if self.update_info.get("mode") == "files":
            changed = list(self.update_info.get("changed_files") or [])
            threading.Thread(
                target=self._lightweight_update_worker, args=(changed,), daemon=True
            ).start()
        elif is_frozen_exe():
            url = self.update_info["download_url"]
            sha = self.update_info.get("remote_sha256")
            threading.Thread(
                target=self._download_worker, args=(url, sha), daemon=True
            ).start()
        else:
            self._set_busy(False)
            webbrowser.open(RELEASES_PAGE_URL)

    def _lightweight_update_worker(self, changed_files):
        def on_progress(downloaded, total):
            self.after(0, self._on_download_progress, downloaded, total)

        try:
            apply_lightweight_files_update(
                changed_files=changed_files,
                progress_callback=on_progress,
            )
            self.after(0, self._on_lightweight_done)
        except Exception as exc:
            self.after(0, self._on_download_error, exc)

    def _on_lightweight_done(self):
        self.progress_bar.set(1.0)
        self.status_var.set("Atualização aplicada! Reiniciando...")
        self.progress_text_var.set("O aplicativo será reaberto automaticamente.")
        try:
            restart_script_app()
        except Exception as exc:
            self._set_busy(False)
            self.status_var.set("Atualizado! Feche e abra o app novamente.")
            self.detail_var.set(str(exc))
            return
        self.after(300, self.parent.destroy)

    def _download_worker(self, url, expected_sha256):
        def on_progress(downloaded, total):
            self.after(0, self._on_download_progress, downloaded, total)

        try:
            new_exe = download_update(
                download_url=url,
                expected_sha256=expected_sha256,
                progress_callback=on_progress,
            )
            self.after(0, self._on_download_done, new_exe)
        except Exception as exc:
            self.after(0, self._on_download_error, exc)

    def _on_download_progress(self, downloaded, total):
        dl_txt = format_size(downloaded)
        if total > 0:
            ratio = min(1.0, downloaded / total)
            tot_txt = format_size(total)
            self.progress_bar.set(ratio)
            self.progress_text_var.set(f"{dl_txt} / {tot_txt} ({int(ratio * 100)}%)")
        else:
            self.progress_text_var.set(f"{dl_txt} baixados...")

    def _on_download_done(self, new_exe_path):
        self.progress_bar.set(1.0)
        self.status_var.set("Download concluído! Aplicando atualização...")
        self.progress_text_var.set("O aplicativo será reiniciado automaticamente.")
        try:
            apply_exe_update_and_restart(new_exe_path)
        except Exception as exc:
            self._set_busy(False)
            self.status_var.set("Erro ao aplicar a atualização.")
            self.detail_var.set(str(exc))
            messagebox.showerror("Atualizações", f"Erro ao substituir o executável:\n\n{exc}")
            return

        self.after(400, self.parent.destroy)

    def _on_download_error(self, exc):
        self._set_busy(False)
        self.progress_bar.set(0)
        self.status_var.set("Erro ao baixar a atualização.")
        self.detail_var.set(str(exc))
        self.progress_text_var.set("")
        self.btn_update.configure(state="normal")
        messagebox.showerror("Atualizações", str(exc))

    def _on_close(self):
        if not self.is_busy:
            self.destroy()


if __name__ == "__main__":
    app = FaturasApp()
    app.mainloop()
