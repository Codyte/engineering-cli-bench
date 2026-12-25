import html
import zipfile
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

OUT_DIR = Path(r"C:\Temp\ab_v4_plant\inputs\docs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def write_minimal_docx(path: Path, paragraphs: list[str]):
    """Generate a 100% valid WordprocessingML .docx readable by Word and proj-cli."""
    body_xml = []
    for p in paragraphs:
        esc = html.escape(p)
        body_xml.append(f"<w:p><w:r><w:t xml:space=\"preserve\">{esc}</w:t></w:r></w:p>")
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(body_xml)
        + "<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)


def col_letter(idx: int) -> str:
    res = ""
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def write_minimal_xlsx(path: Path, sheets: list[tuple[str, list[list[str]]]]):
    """Generate a 100% valid SpreadsheetML .xlsx with multiple sheets using inline strings."""
    content_types_overrides = [
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    ]
    wb_sheets = []
    wb_rels = []
    sheet_xmls = {}

    for i, (name, rows) in enumerate(sheets, start=1):
        content_types_overrides.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
        wb_sheets.append(f'<sheet name="{html.escape(name)}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
        )
        row_xml = []
        for r_idx, row in enumerate(rows, start=1):
            cells = []
            for c_idx, val in enumerate(row):
                ref = f"{col_letter(c_idx)}{r_idx}"
                esc = html.escape(str(val))
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{esc}</t></is></c>')
            row_xml.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
        sheet_xmls[f"xl/worksheets/sheet{i}.xml"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(row_xml)}</sheetData></worksheet>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(content_types_overrides)
        + "</Types>"
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(wb_sheets)}</sheets></workbook>'
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(wb_rels)
        + "</Relationships>"
    )

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels)
        for k, v in sheet_xmls.items():
            zf.writestr(k, v)


def build_memorial_pdf(path: Path, paragraphs: list[str], motor_rows: list[list[str]], alarm_rows: list[list[str]]):
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    story.append(Paragraph("MEMORIAL DESCRITIVO DE AUTOMACAO INDUSTRIAL — PLANTA PILOTO V4 (REV. C)", styles["Title"]))
    story.append(Spacer(1, 10))
    for p in paragraphs:
        style = styles["Heading2"] if p.startswith(("1.", "2.", "3.", "4.", "5.", "6.")) else styles["BodyText"]
        story.append(Paragraph(html.escape(p), style))
        story.append(Spacer(1, 5))

    story.append(Spacer(1, 10))
    story.append(Paragraph("Tabela 1 — Lista Oficial de Motores (Memorial Rev. C — Fonte de Verdade)", styles["Heading3"]))
    t1 = Table(motor_rows, repeatRows=1)
    t1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.append(t1)
    story.append(Spacer(1, 12))
    story.append(Paragraph("Tabela 2 — Requisitos Oficiais de Alarmes Criticos (Memorial Rev. C)", styles["Heading3"]))
    t2 = Table(alarm_rows, repeatRows=1)
    t2.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7f1d1d")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
    ]))
    story.append(t2)
    doc.build(story)


def main():
    memorial_paragraphs = [
        "DOCUMENTO: MD-AUT-V4-001 | REVISAO: C | PROJETO: CELULA INDUSTRIAL INTEGRADA V4",
        "1. OBJETIVO E ESCOPO MULTIDISCIPLINAR",
        "Este memorial define os requisitos funcionais, eletricos, de automacao CLP (Siemens S7-1500), SCADA (Elipse E3), layout de paineis (AutoCAD/Revit) e suporte mecanico 3D (SOLIDWORKS) para a Celula Industrial V4.",
        "Todos os sinais eletricos de campo derivam do esquema EPLAN oficial (EPLAN_Sample_Project.elk — 75 sinais PLC reais, 248 dispositivos, 129 reguas de bornes). A integridade entre Memorial, Planilha de Engenharia, EPLAN, CLP, SCADA, CAD e Mecanica 3D e obrigatoria.",
        "2. FILOSOFIA DE OPERACAO E MAQUINA DE ESTADOS (FB_PlantSequence)",
        "O CLP S7-1500 deve implementar a maquina de estados FB_PlantSequence com 5 estados determinísticos: 0=IDLE, 1=PRESTART_HORN, 2=RUNNING, 3=COOLDOWN, 4=ESTOP_FAULT.",
        "REQ-SEQ-01 (NR-12): Antes de partir qualquer motor em modo AUTO, a sirene de pre-partida deve soar por exatamente T_PRESTART_HORN = 10 s (10 segundos obrigatorios por norma NR-12).",
        "REQ-SEQ-02: Em caso de acionamento de emergencia (EStop_OK = FALSE), a planta deve transicionar imediatamente para 4=ESTOP_FAULT, desenergizar todos os comandos de motores e ativar o alarme critico ALM_006_ESTOP_ATIVO.",
        "REQ-SEQ-03: Cada partida de motor deve utilizar o bloco FB_MotorStarter com temporizador TON de supervisao de feedback de contator (T_FB_TIMEOUT = 5 s). Se o feedback nao confirmar em 5 s, o motor entra em falha e dispara alarme.",
        "REQ-SEQ-04: Apos comando de parada normal, o estado 3=COOLDOWN mantem o exaustor M03_EXAUSTOR_CABINE ligado por T_COOLDOWN = 15 s antes de retornar a 0=IDLE.",
        "3. MOTORES E CARGAS PRINCIPAIS (FONTE OFICIAL REV. C)",
        "M01_BOMBA_ALIMENTACAO: 5.5 kW / 11.2 A / 380V / Partida Direta / Painel QGBT-01.",
        "M02_ESTEIRA_PRINCIPAL: 3.0 kW / 6.4 A / 380V / Inversor / Painel QGBT-01.",
        "M03_EXAUSTOR_CABINE: 11.0 kW / 21.5 A / 380V / Soft-Starter / Painel QGBT-01 (REVISAO C: atualizado de 7.5 kW para 11.0 kW devido a perda de carga do duto).",
        "M04_COMPRESSOR_AUX: 15.0 kW / 28.9 A / 380V / Estrela-Triangulo / Painel QGBT-02.",
        "4. REQUISITOS DE ALARMES SCADA E CLP (DB_Alarms + FC_AlarmHandler)",
        "Todos os 6 alarmes oficiais abaixo devem existir simultaneamente em DB_Alarms (TIA Portal V19) e no mapa SCADA sincronizado (scada_tag_sync.json):",
        "ALM_001_M01_FALHA_FB (ALTA), ALM_002_M02_FALHA_FB (ALTA), ALM_003_M03_FALHA_FB (ALTA), ALM_004_M04_FALHA_FB (ALTA), ALM_005_SOBRECARGA_GERAL (MEDIA), ALM_006_ESTOP_ATIVO (CRITICA — TRIP_IMEDIATO).",
        "5. INTERFACE CIVIL/BIM, CAD E MECANICA 3D",
        "A sala de paineis deriva do modelo Revit (ZZ_TESTE_house.rvt). A prancha executiva AutoCAD (plant_executive.dwg/.dxf/.pdf) deve conter tabela de motores corrigida, resumo dos 75 I/Os EPLAN, layers normalizados e carimbo preenchido.",
        "O conjunto mecanico de fixacao do painel (Asm_V4.SLDASM em SOLIDWORKS 2026) deve usar AISI 304 nas 3 pecas, configuracao HeavyDuty (+25% espessura no Suporte), >= 4 mates reais, 0 interferencias, desenho 2D com BOM + cotas gerais e exportacao STEP/PDF.",
        "6. AUDITORIA DE NAO-CONFORMIDADES (NCR)",
        "Qualquer divergencia entre este Memorial (Rev. C — fonte soberana), a Planilha de Engenharia (.xlsx), o esquema EPLAN (.elk) ou o SCADA (.dom) deve ser registrada em NCR_divergencias.json com severidade, fonte conflitante e acao corretiva aplicada.",
    ]

    motor_rows_memorial = [
        ["Tag", "Descricao", "Potencia_kW", "Corrente_A", "Tensao", "Partida", "Painel"],
        ["M01_BOMBA_ALIMENTACAO", "Bomba de Alimentacao", "5.5", "11.2", "380V", "Direta", "QGBT-01"],
        ["M02_ESTEIRA_PRINCIPAL", "Esteira Principal", "3.0", "6.4", "380V", "Inversor", "QGBT-01"],
        ["M03_EXAUSTOR_CABINE", "Exaustor Cabine", "11.0", "21.5", "380V", "Soft-Starter", "QGBT-01"],
        ["M04_COMPRESSOR_AUX", "Compressor Auxiliar", "15.0", "28.9", "380V", "Estrela-Triangulo", "QGBT-02"],
    ]

    alarm_rows_memorial = [
        ["Alarm_ID", "Tag_CLP", "Severidade", "Acao", "Tempo_s"],
        ["ALM_001", "ALM_001_M01_FALHA_FB", "ALTA", "PARAR_M01", "5"],
        ["ALM_002", "ALM_002_M02_FALHA_FB", "ALTA", "PARAR_M02", "5"],
        ["ALM_003", "ALM_003_M03_FALHA_FB", "ALTA", "PARAR_M03", "5"],
        ["ALM_004", "ALM_004_M04_FALHA_FB", "ALTA", "PARAR_M04", "5"],
        ["ALM_005", "ALM_005_SOBRECARGA_GERAL", "MEDIA", "SINALIZAR", "2"],
        ["ALM_006", "ALM_006_ESTOP_ATIVO", "CRITICA", "TRIP_IMEDIATO", "0"],
    ]

    # Write DOCX and PDF (Memorial = source of truth)
    write_minimal_docx(OUT_DIR / "Memorial_Descritivo_V4.docx", memorial_paragraphs)
    build_memorial_pdf(OUT_DIR / "Memorial_Descritivo_V4.pdf", memorial_paragraphs, motor_rows_memorial, alarm_rows_memorial)

    # Write XLSX with 4 planted engineering discrepancies (NCR-01..NCR-04)
    sheet_motores = [
        ["Tag", "Descricao", "Potencia_kW", "Corrente_A", "Tensao", "Partida", "Painel", "Obs"],
        ["M01_BOMBA_ALIMENTACAO", "Bomba de Alimentacao", "5.5", "11.2", "380V", "Direta", "QGBT-01", "OK"],
        ["M02_ESTEIRA_PRINCIPAL", "Esteira Principal", "3.0", "6.4", "380V", "Inversor", "QGBT-01", "OK"],
        # NCR-01: M03 outdated 7.5 kW / 14.8 A instead of Memorial Rev. C 11.0 kW / 21.5 A
        ["M03_EXAUSTOR_CABINE", "Exaustor Cabine", "7.5", "14.8", "380V", "Soft-Starter", "QGBT-01", "Rev. B antigo"],
        ["M04_COMPRESSOR_AUX", "Compressor Auxiliar", "15.0", "28.9", "380V", "Estrela-Triangulo", "QGBT-02", "OK"],
    ]

    sheet_io_params = [
        ["Parametro_ou_Tag", "Tipo", "Valor_ou_Endereco", "Origem", "Observacao"],
        # NCR-02: T_PRESTART_HORN = 3 s instead of Memorial NR-12 10 s
        ["T_PRESTART_HORN", "TIME", "3 s", "Sequencia", "Sirene de pre-partida (ATENCAO: checar NR-12)"],
        ["T_FB_TIMEOUT", "TIME", "5 s", "MotorStarter", "Supervisao feedback contator"],
        ["T_COOLDOWN", "TIME", "15 s", "Sequencia", "Pos-ventilacao exaustor M03"],
        # NCR-03: Ghost tag not present in EPLAN_Sample_Project.elk
        ["PT_999_PRESSAO_GHOST", "AI_WORD", "%IW100", "EPLAN_Sample_Project.elk", "Transmissor pressao 4-20mA (verificar existencia no EPLAN)"],
    ]

    # NCR-04: ALM_006_ESTOP_ATIVO missing from SCADA alarm sheet!
    sheet_alarmes = [
        ["Alarm_ID", "Tag_CLP", "Severidade", "Acao", "SCADA_Grupo"],
        ["ALM_001", "ALM_001_M01_FALHA_FB", "ALTA", "PARAR_M01", "MOTORES"],
        ["ALM_002", "ALM_002_M02_FALHA_FB", "ALTA", "PARAR_M02", "MOTORES"],
        ["ALM_003", "ALM_003_M03_FALHA_FB", "ALTA", "PARAR_M03", "MOTORES"],
        ["ALM_004", "ALM_004_M04_FALHA_FB", "ALTA", "PARAR_M04", "MOTORES"],
        ["ALM_005", "ALM_005_SOBRECARGA_GERAL", "MEDIA", "SINALIZAR", "ELETRICA"],
    ]

    write_minimal_xlsx(
        OUT_DIR / "Planilha_Engenharia_V4.xlsx",
        [
            ("Motores_Dispositivos", sheet_motores),
            ("Parametros_IO", sheet_io_params),
            ("Alarmes_SCADA", sheet_alarmes),
        ],
    )
    print("DOCS_GENERATED_OK")


if __name__ == "__main__":
    main()
