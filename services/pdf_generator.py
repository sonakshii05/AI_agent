import io
from datetime import datetime
import pandas as pd
import numpy as np

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from services.profiler import get_dataset_profile
from services.quality import get_data_quality
from services.insights import generate_automated_insights
from services.analytics_engine import (
    detect_anomalies, calculate_correlation_matrix, analyze_time_series, analyze_geography
)

def generate_pdf_report(df, filename="dataset.csv"):
    """
    Generates a professional PDF report summarizing dataset profile, quality, analytics, and insights.
    Returns bytes buffer of the PDF file.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=22,
        leading=26,
        textColor=colors.HexColor('#0f172a'),
        alignment=TA_LEFT,
        spaceAfter=4
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#64748b'),
        spaceAfter=15
    )

    h2_style = ParagraphStyle(
        'SectionH2',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        textColor=colors.HexColor('#0284c7'),
        spaceBefore=14,
        spaceAfter=8
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=13,
        textColor=colors.HexColor('#334155'),
        spaceAfter=6
    )

    bullet_style = ParagraphStyle(
        'BulletCustom',
        parent=body_style,
        leftIndent=12,
        spaceAfter=4
    )

    story = []

    # 1. Header & Title Block
    story.append(Paragraph("🤖 AI Data Analyst Agent — Executive Report", title_style))
    now_str = datetime.now().strftime("%B %d, %Y at %H:%M")
    story.append(Paragraph(f"<b>Dataset:</b> {filename} &nbsp;|&nbsp; <b>Generated:</b> {now_str}", subtitle_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0284c7'), spaceAfter=15))

    # Calculate Data Analyses
    profile = get_dataset_profile(df)
    quality = get_data_quality(df)
    insights = generate_automated_insights(df, profile)
    corr_res = calculate_correlation_matrix(df)
    anomaly_res = detect_anomalies(df)
    ts_res = analyze_time_series(df)
    geo_res = analyze_geography(df)

    # 2. Executive Overview Table
    story.append(Paragraph("1. Dataset Overview & Data Quality Audit", h2_style))
    
    overview_data = [
        [
            Paragraph("<b>Total Rows:</b>", body_style), Paragraph(f"{profile['rows']:,}", body_style),
            Paragraph("<b>Total Columns:</b>", body_style), Paragraph(f"{profile['columns']}", body_style)
        ],
        [
            Paragraph("<b>Numeric Columns:</b>", body_style), Paragraph(f"{len(profile.get('numeric_measures', []))}", body_style),
            Paragraph("<b>Categorical Columns:</b>", body_style), Paragraph(f"{len(profile.get('categorical_columns', []))}", body_style)
        ],
        [
            Paragraph("<b>Missing Cells:</b>", body_style), Paragraph(f"{quality['missing_values']:,} ({quality['missing_percentage']}%)", body_style),
            Paragraph("<b>Duplicate Rows:</b>", body_style), Paragraph(f"{quality['duplicate_rows']:,} ({quality['duplicate_percentage']}%)", body_style)
        ],
        [
            Paragraph("<b>Quality Health Score:</b>", body_style), Paragraph(f"<b>{quality['health_score']}%</b> ({quality['health_rating']})", body_style),
            Paragraph("<b>Quality Grade:</b>", body_style), Paragraph(f"<b>Grade {quality['quality_grade']}</b>", body_style)
        ]
    ]

    t_overview = Table(overview_data, colWidths=[110, 150, 110, 150])
    t_overview.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#f8fafc')),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor('#e2e8f0')),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor('#f1f5f9')),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_overview)
    story.append(Spacer(1, 12))

    # 3. Numeric Column Statistics Table
    story.append(Paragraph("2. Dataset Profile & Statistical Breakdown", h2_style))
    num_stats = profile.get("numeric_stats", {})
    if num_stats:
        stat_rows = [["Column", "Mean", "Median", "Std Dev", "Min", "Max"]]
        for col, st in list(num_stats.items())[:8]:
            stat_rows.append([
                str(col)[:18],
                f"{st.get('mean', 0):,.2f}",
                f"{st.get('median', 0):,.2f}",
                f"{st.get('std', 0):,.2f}",
                f"{st.get('min', 0):,.2f}",
                f"{st.get('max', 0):,.2f}"
            ])

        t_stats = Table(stat_rows, colWidths=[140, 75, 75, 75, 75, 75])
        t_stats.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0284c7')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 8),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#cbd5e1')),
            ('PADDING', (0,0), (-1,-1), 4),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8fafc')])
        ]))
        story.append(t_stats)
    else:
        story.append(Paragraph("No numeric columns available in dataset.", body_style))
    story.append(Spacer(1, 12))

    # 4. Correlation Highlights
    story.append(Paragraph("3. Correlation Analysis", h2_style))
    if corr_res.get("success"):
        pos_pairs = corr_res.get("strongest_positive", [])
        neg_pairs = corr_res.get("strongest_negative", [])
        corr_text = []
        if pos_pairs:
            p = pos_pairs[0]
            corr_text.append(f"• <b>Strongest Positive Correlation:</b> {p['column_a']} & {p['column_b']} (r = {p['correlation']})")
        if neg_pairs:
            p = neg_pairs[0]
            corr_text.append(f"• <b>Strongest Negative Correlation:</b> {p['column_a']} & {p['column_b']} (r = {p['correlation']})")
        
        for t in corr_text:
            story.append(Paragraph(t, bullet_style))
    else:
        story.append(Paragraph(corr_res.get("error", "No correlation analysis available."), body_style))
    story.append(Spacer(1, 12))

    # 5. Anomaly Detection Summary
    story.append(Paragraph("4. Statistical Outliers & Anomaly Detection", h2_style))
    if anomaly_res.get("success"):
        a_text = (
            f"• <b>Target Measure:</b> {anomaly_res['column']}<br/>"
            f"• <b>Method:</b> {anomaly_res['method']}<br/>"
            f"• <b>Detected Outliers:</b> {anomaly_res['anomaly_count']} records ({anomaly_res['anomaly_percentage']}% of non-null values)<br/>"
            f"• <b>Statistical Bounds:</b> [{anomaly_res['lower_bound']} to {anomaly_res['upper_bound']}]"
        )
        story.append(Paragraph(a_text, bullet_style))
    else:
        story.append(Paragraph(anomaly_res.get("error", "No anomaly analysis available."), body_style))
    story.append(Spacer(1, 12))

    # 6. Time Series Analysis
    story.append(Paragraph("5. Time-Series Trends", h2_style))
    if ts_res.get("has_time_series"):
        ts_text = (
            f"• <b>Date Column:</b> {ts_res['date_column']} &nbsp;|&nbsp; <b>Measure:</b> {ts_res['measure_column']}<br/>"
            f"• <b>Trend Summary:</b> {ts_res['trend_summary']}<br/>"
            f"• <b>Period Performance:</b> First = {ts_res['first_value']:,}, Last = {ts_res['last_value']:,} (Absolute Change = {ts_res['absolute_change']:,})<br/>"
            f"• <b>Peak Performance:</b> {ts_res['max_value']:,} on {ts_res['max_date']}"
        )
        story.append(Paragraph(ts_text, bullet_style))
    else:
        story.append(Paragraph("No date/time column detected in this dataset.", body_style))
    story.append(Spacer(1, 12))

    # 7. Geographic Summary
    story.append(Paragraph("6. Geographic Distribution", h2_style))
    if geo_res.get("success"):
        story.append(Paragraph(f"• {geo_res['summary']}", bullet_style))
    else:
        story.append(Paragraph("No geographic attributes detected in this dataset.", body_style))
    story.append(Spacer(1, 12))

    # 8. Data Pattern Insights
    story.append(Paragraph("7. Automated Insights", h2_style))
    if insights:
        for ins in insights[:5]:
            ins_item = f"• <b>[{ins.get('type', 'Insight')}] {ins.get('title')}:</b> {ins.get('description')}"
            story.append(Paragraph(ins_item, bullet_style))
    else:
        story.append(Paragraph("No automated pattern insights generated.", body_style))

    # Footer notice
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor('#cbd5e1'), spaceAfter=10))
    story.append(Paragraph("Generated by AI Data Analyst Agent — All calculations derived deterministically via Pandas.", ParagraphStyle('Footer', parent=subtitle_style, alignment=TA_CENTER)))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
