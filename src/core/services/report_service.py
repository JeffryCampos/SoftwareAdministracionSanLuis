from io import BytesIO, StringIO
import csv
import base64
import datetime
from decimal import Decimal, InvalidOperation


from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter


from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
import os

from settings.config import BASE_DIR

class ReportService:
    @staticmethod
    def format_rut(rut_str):
        if not rut_str: return ''
        rut_str = str(rut_str).replace('.', '').replace('-', '').strip().upper()
        if len(rut_str) < 2: return rut_str
        return f"{int(rut_str[:-1]):,}".replace(",", ".") + "-" + rut_str[-1]

    @staticmethod
    def format_clp(value_str):
        if value_str is None: return '$0'
        try:
            num = Decimal(value_str)
            return f"${int(num):,}".replace(",", ".")
        except (InvalidOperation, ValueError):
            return '$0'

    def generate_excel(self, records):
        wb = Workbook()
        ws = wb.active
        ws.title = "Historial de Pagos"

        headers = ["Residente", "RUT", "Período/Detalle", "Fecha de Pago", "Monto Arriendo", "Monto Multa", "Total Pagado", "Estado", "Observaciones"]
        ws.append(headers)

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
        for cell in ws[1]:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')

        currency_format = '$ #,##0'
        date_format = 'DD-MM-YYYY'
        
        for rec in records:
            is_adjustment = rec.get('estado') == 'Ajuste'
            periodo_display = ''
            if is_adjustment:
                periodo_display = (rec.get('observaciones') or 'Ajuste').split('\n')[0]
            elif rec.get('periodo'):
                try:
                    periodo_date = datetime.datetime.strptime(rec['periodo'], '%Y-%m-%d')
                    periodo_display = periodo_date.strftime('%B %Y').capitalize()
                except (ValueError, TypeError):
                    periodo_display = rec['periodo']

            fecha_pago_val = None
            if rec.get('fecha_pago'):
                try:
                    fecha_pago_val = datetime.datetime.strptime(rec['fecha_pago'].split(' ')[0], '%Y-%m-%d')
                except (ValueError, TypeError):
                    fecha_pago_val = rec['fecha_pago']

            row_data = [
                rec.get('residente_nombre', ''),
                self.format_rut(rec.get('residente_rut', '')),
                periodo_display,
                fecha_pago_val,
                Decimal(rec.get('monto_arriendo', '0') or '0') if not is_adjustment else None,
                Decimal(rec.get('monto_multa', '0') or '0') if not is_adjustment else None,
                Decimal(rec.get('monto_pagado', '0') or '0'),
                rec.get('estado', ''),
                rec.get('observaciones', '')
            ]
            ws.append(row_data)

        
        for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
            ws.cell(row=row_idx, column=4).number_format = date_format
            ws.cell(row=row_idx, column=5).number_format = currency_format
            ws.cell(row=row_idx, column=6).number_format = currency_format
            ws.cell(row=row_idx, column=7).number_format = currency_format

        virtual_workbook = BytesIO()
        wb.save(virtual_workbook)
        return base64.b64encode(virtual_workbook.getvalue()).decode('utf-8')

    def generate_pdf(self, records, summary, logo_path=None):
        if logo_path is None:
            
            logo_path = os.path.join(BASE_DIR, 'src', 'ui', 'templates', 'car_parking_logo.png')

        buffer = BytesIO()
       
        doc = SimpleDocTemplate(buffer, pagesize=A4,
                                rightMargin=0.5*inch, leftMargin=0.5*inch,
                                topMargin=1.5*inch, bottomMargin=0.5*inch)
        
        elements = []
        styles = getSampleStyleSheet()
        
        
        style_right = ParagraphStyle(name='Right', parent=styles['Normal'], alignment=2)
        style_center = ParagraphStyle(name='Center', parent=styles['Normal'], alignment=1)
        style_header_table = ParagraphStyle(name='HeaderTable', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=9, textColor=colors.black)
        style_cell_table = ParagraphStyle(name='CellTable', parent=styles['Normal'], fontSize=9, textColor=colors.black)
        
        
        def header_footer(canvas, doc):
            canvas.saveState()
            width, height = doc.pagesize
            
          
            if logo_path and os.path.exists(logo_path):
                
                logo_img = Image(logo_path, width=1.0*inch, height=1.0*inch)
                
                try:
                    from reportlab.lib.utils import ImageReader
                    img_reader = ImageReader(logo_path)
                    img_w, img_h = img_reader.getSize()
                    aspect = img_h / float(img_w)
                    display_w = 1.0 * inch
                    display_h = display_w * aspect
                    canvas.drawImage(logo_path, doc.leftMargin, height - doc.topMargin + 0.1*inch, width=display_w, height=display_h, mask='auto')
                except Exception:
                    pass

        
            title = "Reporte de Historial de Pagos"
            date_str = f"Generado el: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}"
            
            canvas.setFont("Helvetica-Bold", 12)
            canvas.drawRightString(width - doc.rightMargin, height - doc.topMargin + 0.5*inch, title)
            
            canvas.setFont("Helvetica", 9)
            canvas.drawRightString(width - doc.rightMargin, height - doc.topMargin + 0.35*inch, date_str)
            
            
            canvas.setStrokeColor(colors.black)
            canvas.setLineWidth(1)
            canvas.line(doc.leftMargin, height - doc.topMargin, width - doc.rightMargin, height - doc.topMargin)
            
           
            page_num_text = f"Página {doc.page}"
            canvas.setFont("Helvetica", 9)
            canvas.drawCentredString(width / 2.0, doc.bottomMargin - 0.2*inch, page_num_text)
            canvas.setLineWidth(0.5)
            canvas.setStrokeColor(colors.grey)
            canvas.line(doc.leftMargin, doc.bottomMargin, width - doc.rightMargin, doc.bottomMargin)
            
            canvas.restoreState()

       
        
        total_style = ParagraphStyle(name='TotalStyle', fontSize=10, fontName='Helvetica-Bold')
        normal_style = ParagraphStyle(name='NormalSummary', fontSize=10, fontName='Helvetica')
        
       
        dict_wrapper = lambda d, k: self.format_clp(d.get(k, 0))
        
        s_arriendos = dict_wrapper(summary, 'total_arriendo')
        s_multas = dict_wrapper(summary, 'total_multas')
        s_ajustes = dict_wrapper(summary, 'total_ajustes')
        s_total = dict_wrapper(summary, 'total_general')

        summary_data = [
            ["Total Arriendos", s_arriendos],
            ["Total Multas", s_multas],
            ["Total Ajustes", s_ajustes],
            [Paragraph("<b>TOTAL GENERAL</b>", total_style), Paragraph(f"<b>{s_total}</b>", total_style)]
        ]
        
       
        t_summary = Table(summary_data, colWidths=[2.0*inch, 1.2*inch])
        t_summary.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
            ('FONTNAME', (1,0), (1,2), 'Helvetica'), 
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('ALIGN', (1,0), (-1,-1), 'RIGHT'),
            ('LINEBELOW', (0, 2), (-1, 2), 0.5, colors.grey), 
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        
        elements.append(t_summary)
        elements.append(Spacer(1, 0.3*inch))
        
       
        headers = ["Residente", "RUT", "Período", "Fecha Pago", "M. Arriendo", "M. Multa", "Total\nPagado", "Estado"]
        
        table_data = [[Paragraph(h, style_header_table) for h in headers]]
        
        for rec in records:
            is_adjustment = rec.get('estado') == 'Ajuste'
            
          
            date_val = rec.get('fecha_pago', '')
            if date_val and ' ' in date_val: date_val = date_val.split(' ')[0]
            if date_val:
                try: 
                    date_obj = datetime.datetime.strptime(date_val, '%Y-%m-%d')
                    date_val = date_obj.strftime('%d/%m/%Y')
                except: pass

            
            period_val = ""
            if is_adjustment:
                period_val = (rec.get('observaciones') or 'Ajuste').split('\n')[0]
            elif rec.get('periodo'):
                try:
                    p_date = datetime.datetime.strptime(rec['periodo'], '%Y-%m-%d')
                    period_val = p_date.strftime('%B\n%Y').capitalize() # Salto de linea para ahorrar ancho
                except: period_val = rec['periodo']

            row = [
                Paragraph(rec.get('residente_nombre', ''), style_cell_table),
                Paragraph(self.format_rut(rec.get('residente_rut', '')), style_cell_table),
                Paragraph(period_val, style_cell_table),
                Paragraph(date_val, style_center),
                Paragraph(self.format_clp(rec.get('monto_arriendo')) if not is_adjustment else '-', style_center),
                Paragraph(self.format_clp(rec.get('monto_multa')) if not is_adjustment else '-', style_center),
                Paragraph(self.format_clp(rec.get('monto_pagado')), style_center),
                Paragraph(rec.get('estado', ''), style_center),
            ]
            table_data.append(row)
            
        
        col_widths = [1.4*inch, 0.9*inch, 0.9*inch, 0.8*inch, 0.85*inch, 0.7*inch, 0.85*inch, 0.7*inch]
        
        main_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        
       
        header_blue = colors.Color(red=59/255, green=96/255, blue=148/255) 
       
        row_bg_color = colors.Color(red=255/255, green=253/255, blue=220/255) 
        
        main_table.setStyle(TableStyle([
            
            ('GRID', (0,0), (-1,-1), 1, colors.black), 
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            
           
            ('BACKGROUND', (0,0), (-1,0), header_blue),
            ('TEXTCOLOR', (0,0), (-1,0), colors.black), 
            ('ALIGN', (0,0), (-1,0), 'CENTER'),
            
           
            ('BACKGROUND', (0,1), (-1,-1), row_bg_color),
            ('TEXTCOLOR', (0,1), (-1,-1), colors.black),
            
        ]))
        
        elements.append(main_table)
        
       
        try:
            doc.build(elements, onFirstPage=header_footer, onLaterPages=header_footer)
        except Exception as e:
            
            print(f"Error generando PDF complejo: {e}")
            return None

        return base64.b64encode(buffer.getvalue()).decode('utf-8')
