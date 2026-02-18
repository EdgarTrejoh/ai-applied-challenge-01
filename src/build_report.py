from __future__ import annotations

import os
import csv
from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from typing import List, Dict, Tuple
from openai import OpenAI
from dotenv import load_dotenv

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# -----------------------------
# Config
# -----------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "data", "macro_sample.csv")
PROMPTS_DIR = os.path.join(ROOT, "prompts")
OUTPUT_DIR = os.path.join(ROOT, "outputs")
OUTPUT_PDF = os.path.join(OUTPUT_DIR, "report_ai_challenge_01.pdf")

load_dotenv()

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

@dataclass
class MacroRow:
    date: str
    inflation_yoy: float
    banxico_rate: float
    shf_hpi_yoy: float

def read_csv(path: str) -> List[MacroRow]:
    rows: List[MacroRow] = []
    with open(path, "r", encoding="utf-8-sig") as f:  
        reader = csv.DictReader(f)

        # normaliza nombres de columnas (lower + strip)
        reader.fieldnames = [h.strip().lower() for h in reader.fieldnames]

        for r in reader:
            # normaliza keys por si vienen con espacios raros
            r = {k.strip().lower(): v for k, v in r.items()}

            rows.append(
                MacroRow(
                    date=r["date"],
                    inflation_yoy=float(r["inflation_yoy"]),
                    banxico_rate=float(r["banxico_rate"]),
                    shf_hpi_yoy=float(r["shf_hpi_yoy"]),
                )
            )

    if not rows:
        raise ValueError("CSV vacío. Agrega datos en data/macro_sample.csv")
    return rows


def load_prompt(name: str) -> str:
    p = os.path.join(PROMPTS_DIR, name)
    with open(p, "r", encoding="utf-8") as f:
        return f.read().strip()


def ai_iterate_chain(prompts: list[str], data_table_preview: str, model: str = "gpt-4o-mini") -> list[str]:
    """
    3 iteraciones encadenadas usando previous_response_id.
    Devuelve una lista de respuestas (texto) por iteración.
    """
    supervisor_guardrails = f"""
Eres analista macro senior para un comité de crédito (México).
Reglas:
- NO inventes números ni supongas fuentes.
- Usa SOLO estos datos (últimos registros):
{data_table_preview}
- Si falta info, dilo.
- Lenguaje ejecutivo, conciso, accionable.
"""

    answers = []
    prev_id = None

    for i, p in enumerate(prompts, start=1):
        kwargs = dict(
            model=model,
            input=[
                {"role": "system", "content": supervisor_guardrails.strip()},
                {"role": "user", "content": f"{p}\n\nEntrega en español."}
            ],
            temperature=0.3,
        )
        if prev_id:
            kwargs["previous_response_id"] = prev_id  # encadenado

        resp = client.responses.create(**kwargs)
        prev_id = resp.id
        answers.append(resp.output_text.strip())  # output_text recomendado como atajo :contentReference[oaicite:1]{index=1}

    return answers

def compute_summary(rows: List[MacroRow]) -> Dict[str, float]:
    last = rows[-1]
    inf_avg = mean([r.inflation_yoy for r in rows])
    rate_avg = mean([r.banxico_rate for r in rows])
    hpi_avg = mean([r.shf_hpi_yoy for r in rows])

    return {
        "last_inflation": last.inflation_yoy,
        "last_rate": last.banxico_rate,
        "last_hpi": last.shf_hpi_yoy,
        "avg_inflation": inf_avg,
        "avg_rate": rate_avg,
        "avg_hpi": hpi_avg,
        "delta_inflation_vs_avg": last.inflation_yoy - inf_avg,
        "delta_rate_vs_avg": last.banxico_rate - rate_avg,
        "delta_hpi_vs_avg": last.shf_hpi_yoy - hpi_avg,
    }


# -----------------------------
# Supervisor checks (humano + reglas)
# -----------------------------
def supervisor_dictamen(summary: Dict[str, float]) -> Tuple[str, List[str]]:
    """
    Regla simple (básica pero defendible):
    - Si tasa muy arriba de promedio y inflación arriba de promedio: ROJO
    - Si una arriba y otra no: AMARILLO
    - Si ambas <= promedio: VERDE
    """
    rate_up = summary["delta_rate_vs_avg"] > 0.75
    infl_up = summary["delta_inflation_vs_avg"] > 0.75

    if rate_up and infl_up:
        return "ROJO", [
            "Tasa e inflación por encima del promedio histórico del periodo.",
            "Riesgo de costo financiero alto y menor demanda de crédito.",
            "Mayor probabilidad de deterioro en capacidad de pago.",
        ]
    if rate_up or infl_up:
        return "AMARILLO", [
            "Entorno mixto: presión en tasa o inflación frente a su promedio.",
            "Expandir de forma selectiva con control de pricing y originación.",
            "Monitoreo cercano de indicadores y morosidad temprana.",
        ]
    return "VERDE", [
        "Tasa e inflación no muestran presión relevante vs promedio del periodo.",
        "Entorno relativamente favorable para expansión prudente.",
        "Mantener disciplina de originación y seguimiento.",
    ]


# -----------------------------
# IA placeholder (iteración)
# -----------------------------
def ai_generate(stage_name: str, prompt: str, data_table_preview: str) -> str:
    """
    Llamada REAL a OpenAI (Responses API).
    """
    # “Supervisor” en el prompt: amarras a la IA a tus datos + formato
    supervisor_guardrails = f"""
Eres un analista macro senior. Reglas:
- NO inventes números ni fuentes.
- Usa SOLO estos datos (últimos registros):
{data_table_preview}
- Si falta info, dilo explícitamente.
- Mantén lenguaje ejecutivo y claro.
"""

    response = client.responses.create(
        model="gpt-4.1-mini",
        input=[
            {"role": "system", "content": supervisor_guardrails.strip()},
            {"role": "user", "content": f"{prompt}\n\nEntrega el resultado en español."}
        ],
        # Opcional: baja temperatura para consistencia ejecutiva
        temperature=0.3,
    )

    return f"[{stage_name}] Respuesta IA\n" + (response.output_text or "").strip()

def build_table_preview(rows: List[MacroRow], n: int = 4) -> str:
    tail = rows[-n:]
    parts = []
    for r in tail:
        parts.append(f"{r.date}: inf={r.inflation_yoy:.2f}%, tasa={r.banxico_rate:.2f}%, shf={r.shf_hpi_yoy:.2f}%")
    return " | ".join(parts)


# -----------------------------
# PDF building
# -----------------------------
def ensure_output_dir():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

def register_fonts():
    # Opcional: si tienes fuentes corporativas TTF, regístralas aquí.
    # pdfmetrics.registerFont(TTFont("Inter", "/path/to/Inter-Regular.ttf"))
    pass


def add_page_number(canvas, doc):
    page_num = canvas.getPageNumber()
    canvas.setFont("Helvetica", 9)
    canvas.drawRightString(LETTER[0] - 0.75 * inch, 0.5 * inch, f"Página {page_num}")


def make_pdf(rows: List[MacroRow]) -> None:
    ensure_output_dir()
    register_fonts()

    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "Title",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        spaceAfter=12,
    )
    h2 = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        spaceBefore=10,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
    )
    mono = ParagraphStyle(
        "Mono",
        parent=styles["BodyText"],
        fontName="Courier",
        fontSize=9,
        leading=12,
    )

    doc = SimpleDocTemplate(
        OUTPUT_PDF,
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title="AI Challenge 01 - Reporte Ejecutivo",
        author="Edgar Trejo",
    )

    summary = compute_summary(rows)
    dictamen, dictamen_notes = supervisor_dictamen(summary)

    # Build table for PDF
    table_data = [["Fecha", "Inflación YoY (%)", "Tasa Banxico (%)", "SHF HPI YoY (%)"]]
    for r in rows:
        table_data.append([r.date, f"{r.inflation_yoy:.2f}", f"{r.banxico_rate:.2f}", f"{r.shf_hpi_yoy:.2f}"])

    t = Table(table_data, colWidths=[1.2*inch, 1.55*inch, 1.55*inch, 1.55*inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
        ("FONTSIZE", (0, 1), (-1, -1), 9.5),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.Color(0.98, 0.98, 0.98)]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]))

    # Prompts + “IA responses”
    p1 = load_prompt("v1_base.txt")
    p2 = load_prompt("v2_shock.txt")
    p3 = load_prompt("v3_board.txt")
    preview = build_table_preview(rows, n=4)

    answers = ai_iterate_chain([p1, p2, p3], preview, model="gpt-4o-mini")
    ai1, ai2, ai3 = answers

    story = []

    # Cover / header
    story.append(Paragraph("AI Applied Challenge #1", title))
    story.append(Paragraph("Reporte ejecutivo: comité de crédito simulado (macro + escenarios + supervisor)", body))
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Fecha de generación: {datetime.now().strftime('%Y-%m-%d %H:%M')}", body))
    story.append(Paragraph("Autor: Edgar Trejo", body))
    story.append(Spacer(1, 14))

    # Executive summary
    story.append(Paragraph("1) Resumen ejecutivo", h2))
    story.append(Paragraph(
        f"Último dato disponible: inflación {summary['last_inflation']:.2f}%, "
        f"tasa Banxico {summary['last_rate']:.2f}%, SHF HPI {summary['last_hpi']:.2f}%. "
        f"Promedios del periodo: inflación {summary['avg_inflation']:.2f}%, tasa {summary['avg_rate']:.2f}%, SHF {summary['avg_hpi']:.2f}%.",
        body
    ))
    story.append(Spacer(1, 8))

    # Supervisor decision
    story.append(Paragraph("2) Dictamen del supervisor (humano + reglas)", h2))
    story.append(Paragraph(f"<b>Dictamen:</b> {dictamen}", body))
    for note in dictamen_notes:
        story.append(Paragraph(f"• {note}", body))
    story.append(Paragraph(
        "<b>Condición de control sugerida:</b> expansión selectiva con ajustes de pricing, límites por segmento y monitoreo temprano.",
        body
    ))
    story.append(Spacer(1, 12))

    # Data table
    story.append(Paragraph("3) Datos utilizados (tabla)", h2))
    story.append(t)
    story.append(Spacer(1, 12))

    # IA section
    story.append(PageBreak())
    story.append(Paragraph("4) IA aplicada con iteración (prompts + respuestas)", h2))
    story.append(Paragraph(
        "Objetivo: acelerar hipótesis y redacción ejecutiva sin sustituir criterio. "
        "La IA propone; el supervisor valida, corrige supuestos y decide.",
        body
    ))
    story.append(Spacer(1, 10))

    def prompt_block(label: str, prompt: str, response: str):
        story.append(Paragraph(f"<b>{label} – Prompt</b>", body))
        story.append(Paragraph(prompt.replace("\n", "<br/>"), mono))
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>{label} – Respuesta IA</b>", body))
        story.append(Paragraph(response.replace("\n", "<br/>"), mono))
        story.append(Spacer(1, 10))

    prompt_block("Iteración 1", p1, ai1)
    prompt_block("Iteración 2", p2, ai2)
    prompt_block("Iteración 3", p3, ai3)
    
    # --- BONUS TRACK PAGE ---
    story.append(PageBreak())

    bonus_title = ParagraphStyle(
        "BonusTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.black,
        spaceAfter=12,
    )

    bonus_section = ParagraphStyle(
        "BonusSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=colors.black,
        spaceBefore=12,
        spaceAfter=6,
    )

    bonus_body = ParagraphStyle(
        "BonusBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=11,
        leading=15,
    )

    # Title
    story.append(Paragraph("🎁 BONUS", bonus_title))
    story.append(Paragraph("Iteración + Supervisión en Acción", styles["Heading1"]))
    story.append(Spacer(1, 15))

    # Objetivo
    story.append(Paragraph("🎯 OBJETIVO", bonus_section))
    story.append(Paragraph(
        "Comparar SHF YoY, Inflación YoY y Tasa Banxico.<br/>"
        "Dataset ya expresado en porcentaje (%).",
        bonus_body
    ))

    # IA Proposal
    story.append(Paragraph("🤖 PROPUESTA IA", bonus_section))
    story.append(Paragraph(
        "“Indexemos base 100 para comparabilidad.”<br/>"
        "✔ Gráfico visualmente correcto.<br/>"
        "❌ Normalización innecesaria.",
        bonus_body
    ))

    # Supervisor
    story.append(Paragraph("🧐 INTERVENCIÓN DEL SUPERVISOR", bonus_section))
    story.append(Paragraph(
        "“Las cifras ya vienen en porcentaje.”<br/>"
        "⚠ Doble normalización detectada.<br/>"
        "🧠 Riesgo metodológico evitado.",
        bonus_body
    ))

    # Corrección
    story.append(Paragraph("🛠 CORRECCIÓN", bonus_section))
    story.append(Paragraph(
        "🚫 Se elimina indexación.<br/>"
        "📊 Se grafican porcentajes reales.<br/>"
        "✅ Coherencia técnica restaurada.",
        bonus_body
    ))

    # Learning
    story.append(Paragraph("🧠 APRENDIZAJE CLAVE", bonus_section))
    story.append(Paragraph(
        "La IA optimiza.<br/>"
        "El humano valida.<br/>"
        "El supervisor decide.",
        bonus_body
    ))

    story.append(Spacer(1, 20))

    # Closing punch
    story.append(Paragraph(
        "<b>La diferencia entre un gráfico bonito y un análisis profesional no es la herramienta. Es la supervisión.</b>",
        bonus_body
    ))

    # Closing
    story.append(Paragraph("5) Cierre", h2))
    story.append(Paragraph(
        "La diferencia no es la IA: es la disciplina de iterar y supervisar.",
        body
    ))

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)


def main():
    rows = read_csv(DATA_PATH)
    make_pdf(rows)
    print(f"OK: PDF generado en {OUTPUT_PDF}")


if __name__ == "__main__":
    main()
