import os
import re
import pymupdf as fitz  # PyMuPDF
import openpyxl


def clean_value(val_str):
    """Clean PDF currency string to float (e.g. 'R$3.004,30 BRL' -> 3004.30)"""
    if not val_str:
        return 0.0
    val_str = val_str.replace("R$", "").replace("BRL", "").strip()
    val_str = val_str.replace(".", "").replace(",", ".")
    try:
        return float(val_str)
    except ValueError:
        return 0.0


def parse_invoices_from_pdfs(pdf_paths, progress_callback=None, warnings=None, uncategorized=None):
    """Parse all invoices from a list of compiled PDF files."""
    invoice_db = {}
    total_pdfs = len(pdf_paths)

    for idx_pdf, pdf_path in enumerate(pdf_paths, start=1):
        filename = os.path.basename(pdf_path)
        if not os.path.exists(pdf_path):
            msg = f"Arquivo PDF não encontrado: {pdf_path}"
            print(f"Aviso: {msg}")
            if warnings is not None:
                warnings.append(msg)
            continue

        msg = f"Lendo PDF ({idx_pdf}/{total_pdfs}): {filename}..."
        print(msg)
        if progress_callback:
            progress_callback(idx_pdf - 1, total_pdfs + 1, msg)

        with fitz.open(pdf_path) as doc:
            current_invoice = None

            for page in doc:
                text = page.get_text()
                if not text:
                    continue
                lines = [line.strip() for line in text.split("\n") if line.strip()]

                # Check if a new invoice starts on this page
                is_new_invoice = False
                for line in lines[:5]:
                    if line.startswith("Recibo para ") or "Recibo para " in line:
                        is_new_invoice = True
                        break

                if is_new_invoice:
                    if current_invoice and current_invoice["tx_id"]:
                        invoice_db[current_invoice["tx_id"]] = current_invoice
                    current_invoice = {
                        "tx_id": None,
                        "subtotal": 0.0,
                        "awareness": 0.0,
                        "performance": 0.0,
                        "post": 0.0,
                        "campaigns": [],
                    }

                if current_invoice is None:
                    continue

                # Extract Transaction ID and Subtotal
                for idx, line in enumerate(lines):
                    if "Identificação da transação" in line or "Identificacao da transacao" in line:
                        if idx + 1 < len(lines):
                            current_invoice["tx_id"] = lines[idx + 1]
                    elif "Subtotal:" in line:
                        match = re.search(
                            r"Subtotal:\s*(R\$\s*[\d\.,]+\s*BRL|R\$\s*[\d\.,]+|[\d\.,]+)",
                            line,
                        )
                        if match:
                            current_invoice["subtotal"] = clean_value(match.group(1))

                # Extract Campaigns and Posts
                for idx, line in enumerate(lines):
                    # Date pattern: "De [dia] de [mês] de [ano]... a [dia] de [mês] de [ano]..."
                    if re.search(
                        r"^De\s+\d+\s+de\s+\w+\s+de\s+\d+.*a\s+\d+\s+de\s+\w+\s+de\s+\d+",
                        line,
                    ):
                        campaign_name = lines[idx - 1] if idx - 1 >= 0 else ""
                        val_str = lines[idx + 1] if idx + 1 < len(lines) else ""
                        try:
                            val = clean_value(val_str)
                            current_invoice["campaigns"].append((campaign_name, val))
                        except Exception:
                            pass

            if current_invoice and current_invoice["tx_id"]:
                invoice_db[current_invoice["tx_id"]] = current_invoice

    # Aggregate values into categories
    for tx_id, inv in invoice_db.items():
        for name, val in inv["campaigns"]:
            name_upper = name.upper()
            if "AWARENESS" in name_upper or "LEADS" in name_upper:
                inv["awareness"] += val
            elif "PERFORMANCE" in name_upper:
                inv["performance"] += val
            elif "POST" in name_upper or name_upper.startswith("POST DO INSTAGRAM"):
                inv["post"] += val
            else:
                print(f"Campanha não categorizada em {tx_id}: '{name}' = R${val:.2f}")
                if uncategorized is not None:
                    uncategorized.append((tx_id, name, val))

    return invoice_db


def fill_excel_template(template_path, output_path, invoice_db, progress_callback=None, total_steps=1):
    """Fill the Excel template with parsed invoice data using openpyxl."""
    msg = f"Preenchendo planilha modelo: {os.path.basename(template_path)}..."
    print(msg)
    if progress_callback:
        progress_callback(max(total_steps - 1, 0), total_steps, msg)

    wb = openpyxl.load_workbook(template_path)
    sheet = wb.active

    # Locate header row (row 1) and determine column indexes
    headers = [cell.value for cell in sheet[1]]

    required_cols = [
        "ID da transação",
        "Fatura sem Imposto",
        "Awareness",
        "Performance",
        "Post",
    ]
    missing_cols = [c for c in required_cols if c not in headers]
    if missing_cols:
        raise ValueError(
            "Colunas obrigatórias não encontradas na linha 1 da planilha: "
            + ", ".join(missing_cols)
        )

    col_tx_id = headers.index("ID da transação") + 1
    col_subtotal = headers.index("Fatura sem Imposto") + 1
    col_awareness = headers.index("Awareness") + 1
    col_performance = headers.index("Performance") + 1
    col_post = headers.index("Post") + 1

    filled_count = 0
    not_found_in_pdfs = []

    for r in range(2, sheet.max_row + 1):
        tx_id = sheet.cell(row=r, column=col_tx_id).value

        # Skip empty rows or totals row
        if not tx_id or "Valor total cobrado" in str(tx_id):
            continue

        tx_id_str = str(tx_id).strip()
        if tx_id_str in invoice_db:
            inv = invoice_db[tx_id_str]
            sheet.cell(row=r, column=col_subtotal, value=round(inv["subtotal"], 2))
            sheet.cell(row=r, column=col_awareness, value=round(inv["awareness"], 2))
            sheet.cell(row=r, column=col_performance, value=round(inv["performance"], 2))
            sheet.cell(row=r, column=col_post, value=round(inv["post"], 2))
            filled_count += 1
        else:
            not_found_in_pdfs.append(tx_id_str)

    try:
        wb.save(output_path)
    except PermissionError as exc:
        raise PermissionError(
            f"Não foi possível salvar '{os.path.basename(output_path)}'. "
            "Feche o arquivo se ele estiver aberto no Excel e tente novamente."
        ) from exc

    print(f"Processo concluído! Planilha salva em: {os.path.basename(output_path)}")
    print(f"Total de faturas processadas na planilha: {filled_count}")

    if progress_callback:
        progress_callback(total_steps, total_steps, "Processo concluído!")

    return {
        "filled_count": filled_count,
        "not_found_in_pdfs": not_found_in_pdfs,
        "output_path": output_path,
    }


def process_invoices(pdf_paths, template_path, output_path, progress_callback=None):
    """Run the full PDF-to-Excel pipeline and return a structured summary."""
    if not pdf_paths:
        raise ValueError("Nenhum arquivo PDF selecionado.")
    if not template_path or not os.path.exists(template_path):
        raise FileNotFoundError(f"Planilha modelo não encontrada: {template_path}")

    warnings = []
    uncategorized = []
    total_steps = len(pdf_paths) + 1

    db = parse_invoices_from_pdfs(
        pdf_paths,
        progress_callback=progress_callback,
        warnings=warnings,
        uncategorized=uncategorized,
    )
    excel_result = fill_excel_template(
        template_path,
        output_path,
        db,
        progress_callback=progress_callback,
        total_steps=total_steps,
    )

    return {
        "pdfs_count": len(pdf_paths),
        "invoices_parsed": len(db),
        "filled_count": excel_result["filled_count"],
        "not_found_in_pdfs": excel_result["not_found_in_pdfs"],
        "uncategorized": uncategorized,
        "warnings": warnings,
        "output_path": excel_result["output_path"],
    }


if __name__ == "__main__":
    current_dir = (
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if "__file__" in locals()
        else "."
    )
    pdfs_dir = os.path.join(current_dir, "pdfs")

    if not os.path.exists(pdfs_dir):
        os.makedirs(pdfs_dir)
        print("Pasta 'pdfs' criada automaticamente.")
        print("Por favor, coloque os arquivos PDF das faturas dentro dela.")
        input("\nPressione Enter para fechar...")
        raise SystemExit(0)

    all_files = os.listdir(pdfs_dir)
    pdf_filenames = [
        f
        for f in all_files
        if f.lower().endswith(".pdf") and "extrair dados de pdf" not in f.lower()
    ]

    if not pdf_filenames:
        print("Erro: Nenhum arquivo PDF de fatura encontrado na pasta 'pdfs'.")
        print("Por favor, insira os PDFs das faturas na pasta 'pdfs' e tente novamente.")
        input("\nPressione Enter para fechar...")
        raise SystemExit(1)

    pdfs = [os.path.join(pdfs_dir, f) for f in pdf_filenames]
    print(f"Arquivos PDF detectados na pasta 'pdfs': {pdf_filenames}")

    template = os.path.join(current_dir, "Fatura detalhada para preencher.xlsx")
    output = os.path.join(current_dir, "Fatura detalhada preenchida resultado.xlsx")

    if not os.path.exists(template):
        print(f"Erro: Planilha modelo '{template}' nao encontrada na pasta principal.")
        input("\nPressione Enter para fechar...")
        raise SystemExit(1)

    process_invoices(pdfs, template, output)
