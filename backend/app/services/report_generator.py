"""
Генерация отчетов по гипотезам.

Реализованы два формата экспорта: Markdown как базовый текстовый формат
без внешних зависимостей, PDF через reportlab. Библиотека reportlab
выбрана вместо WeasyPrint, поскольку не требует системных зависимостей
Pango и Cairo, что упрощает установку на Windows.

Оба формата принимают один и тот же список гипотез и собирают отчет
с одинаковой структурой: заголовок, целевой показатель, список гипотез
с полным обоснованием, оценками и дорожной картой проверки.
"""

from datetime import datetime
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from app.models.schemas import Hypothesis


STATUS_LABELS = {
    "accepted": "принята",
    "rejected": "отклонена",
    "pending": "на рассмотрении",
}


def generate_markdown_report(hypotheses: list[Hypothesis], kpi: str | None = None) -> str:
    """
    Собирает отчет по гипотезам в формате Markdown.
    Каждая гипотеза оформлена отдельным разделом второго уровня
    с полным обоснованием и дорожной картой проверки.
    """
    lines = []
    lines.append("# Отчет по исследовательским гипотезам")
    lines.append("")
    lines.append(f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}")

    if kpi:
        lines.append("")
        lines.append(f"Целевой показатель: {kpi}")

    lines.append("")
    lines.append(f"Всего гипотез: {len(hypotheses)}")
    lines.append("")
    lines.append("---")

    for index, hyp in enumerate(hypotheses, start=1):
        lines.append("")
        lines.append(f"## Гипотеза {index}. {hyp.title}")
        lines.append("")
        lines.append(f"Статус: {STATUS_LABELS.get(hyp.status, hyp.status)}")
        lines.append("")
        lines.append(f"Новизна: {hyp.novelty_score} из 10, "
                      f"риск: {hyp.risk_score} из 10, "
                      f"ценность: {hyp.value_score} из 10")
        lines.append("")
        lines.append("### Обоснование")
        lines.append("")
        lines.append(hyp.reasoning)

        if hyp.mechanism:
            lines.append("")
            lines.append("### Механизм")
            lines.append("")
            lines.append(hyp.mechanism)

        if hyp.source_documents:
            lines.append("")
            lines.append("### Источники")
            lines.append("")
            for doc in hyp.source_documents:
                lines.append(f"- {doc}")

        if hyp.verification_roadmap:
            lines.append("")
            lines.append("### Дорожная карта проверки")
            lines.append("")
            for step in hyp.verification_roadmap:
                lines.append(f"{step.step_number}. {step.description}")
                if step.required_resources:
                    lines.append(f"   Ресурсы: {step.required_resources}")
                if step.success_criteria:
                    lines.append(f"   Критерий успеха: {step.success_criteria}")

        if hyp.status == "rejected" and hyp.rejection_reason:
            lines.append("")
            lines.append(f"Причина отклонения: {hyp.rejection_reason}")

        lines.append("")
        lines.append("---")

    return "\n".join(lines)


def _register_cyrillic_font() -> str:
    """
    Регистрирует шрифт с поддержкой кириллицы для reportlab.
    Встроенные шрифты reportlab (Helvetica, Times) не содержат
    кириллических символов, поэтому шрифт DejaVuSans поставляется
    вместе с проектом в каталоге app/assets/fonts. Это обеспечивает
    одинаковое поведение на Linux и Windows, поскольку не зависит
    от системных путей операционной системы.
    """
    import os

    fonts_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "fonts")
    regular_path = os.path.join(fonts_dir, "DejaVuSans.ttf")
    bold_path = os.path.join(fonts_dir, "DejaVuSans-Bold.ttf")

    if os.path.exists(regular_path):
        pdfmetrics.registerFont(TTFont("DejaVuSans", regular_path))
        if os.path.exists(bold_path):
            pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", bold_path))
        return "DejaVuSans"

    # если файл шрифта отсутствует в проекте, используем стандартный
    # Helvetica, кириллица в этом случае отображаться не будет
    return "Helvetica"


def generate_pdf_report(hypotheses: list[Hypothesis], kpi: str | None = None) -> bytes:
    """
    Собирает отчет по гипотезам в формате PDF через reportlab.
    Возвращает содержимое файла в виде байтовой строки, готовой
    для отправки как HTTP-ответ или сохранения на диск.
    """
    buffer = BytesIO()
    font_name = _register_cyrillic_font()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleCyrillic",
        parent=styles["Title"],
        fontName=font_name,
    )
    heading_style = ParagraphStyle(
        "HeadingCyrillic",
        parent=styles["Heading2"],
        fontName=font_name,
    )
    body_style = ParagraphStyle(
        "BodyCyrillic",
        parent=styles["Normal"],
        fontName=font_name,
        alignment=TA_LEFT,
        spaceAfter=6,
    )

    elements = []

    elements.append(Paragraph("Отчет по исследовательским гипотезам", title_style))
    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph(
        f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}", body_style
    ))

    if kpi:
        elements.append(Paragraph(f"Целевой показатель: {kpi}", body_style))

    elements.append(Paragraph(f"Всего гипотез: {len(hypotheses)}", body_style))
    elements.append(Spacer(1, 8 * mm))

    for index, hyp in enumerate(hypotheses, start=1):
        elements.append(Paragraph(f"Гипотеза {index}. {hyp.title}", heading_style))

        score_data = [
            ["Новизна", "Риск", "Ценность", "Статус"],
            [
                str(hyp.novelty_score),
                str(hyp.risk_score),
                str(hyp.value_score),
                STATUS_LABELS.get(hyp.status, hyp.status),
            ],
        ]
        score_table = Table(score_data, colWidths=[35 * mm] * 4)
        score_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ]))
        elements.append(score_table)
        elements.append(Spacer(1, 4 * mm))

        elements.append(Paragraph("Обоснование", heading_style))
        elements.append(Paragraph(hyp.reasoning, body_style))

        if hyp.mechanism:
            elements.append(Paragraph("Механизм", heading_style))
            elements.append(Paragraph(hyp.mechanism, body_style))

        if hyp.source_documents:
            elements.append(Paragraph("Источники", heading_style))
            for doc in hyp.source_documents:
                elements.append(Paragraph(f"- {doc}", body_style))

        if hyp.verification_roadmap:
            elements.append(Paragraph("Дорожная карта проверки", heading_style))
            for step in hyp.verification_roadmap:
                step_text = f"{step.step_number}. {step.description}"
                elements.append(Paragraph(step_text, body_style))
                if step.required_resources:
                    elements.append(Paragraph(f"Ресурсы: {step.required_resources}", body_style))
                if step.success_criteria:
                    elements.append(Paragraph(f"Критерий успеха: {step.success_criteria}", body_style))

        elements.append(Spacer(1, 8 * mm))

    document.build(elements)
    buffer.seek(0)
    return buffer.read()
