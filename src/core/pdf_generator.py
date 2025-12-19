import io
from reportlab.lib.pagesizes import LETTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT

def number_to_words_es(number):
   
    units = ["", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve"]
    teens = ["diez", "once", "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve"]
    tens = ["", "diez", "veinte", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
    hundreds = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos", "ochocientos", "novecientos"]

    def convert_group(n):
        if n == 0: return ""
        if n == 100: return "cien"
        
        output = ""
        c = n // 100
        d = (n % 100) // 10
        u = n % 10

        if c > 0:
            output += hundreds[c] + " "
        
        if d == 1 and u < 10: 
            output += teens[u]
        elif d > 0:
            output += tens[d]
            if u > 0:
                output += " y " + units[u]
        elif u > 0:
            output += units[u]
            
        return output.strip()

    if number == 0: return "cero"
    
 
    thousands = number // 1000
    remainder = number % 1000
    
    result = ""
    if thousands > 0:
        if thousands == 1:
            result += "mil"
        else:
            result += convert_group(thousands) + " mil"
    
    if remainder > 0:
        if result: result += " "
        result += convert_group(remainder)
        
    return result

def generate_contract_pdf_bytes(data):
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=LETTER, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=72)
    
    styles = getSampleStyleSheet()
    

    style_title = ParagraphStyle('Title', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=14, alignment=TA_CENTER)
    style_subtitle = ParagraphStyle('Subtitle', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=12, alignment=TA_CENTER)
    style_normal = ParagraphStyle('Normal_Justify', parent=styles['Normal'], fontName='Helvetica', fontSize=10, alignment=TA_JUSTIFY, leading=14)
    style_clause = ParagraphStyle('Clause', parent=styles['Normal'], fontName='Helvetica-Bold', fontSize=10, alignment=TA_JUSTIFY, spaceBefore=12, spaceAfter=6)
    style_right = ParagraphStyle('Right', parent=styles['Normal'], fontName='Helvetica', fontSize=10, alignment=TA_RIGHT)
    style_center = ParagraphStyle('Center', parent=styles['Normal'], fontName='Helvetica', fontSize=10, alignment=TA_CENTER)

    story = []

   
    story.append(Paragraph("COMUNIDAD ESTACIONAMIENTO TORRE SAN LUIS", style_title))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Email: estacsanluis@gmail.com", style_center))
    story.append(Spacer(1, 24))
    
    story.append(Paragraph("ASIGNACION DE ESTACIONAMIENTO", style_subtitle))
    story.append(Spacer(1, 12))

    
    comparecencia_text = f"""
    En Santiago, a {data['fecha_actual_str']}. Comparecen: Comunidad Estacionamientos Torre San Luis,
    representado por su Administrador Sr. {data['admin_nombre']}, RUT: {data['admin_rut']},
    domiciliados para estos efectos en Cerro La Parva 991, Las Condes, en adelante el Asignador por
    una parte y por otra el Asignado: {data['residente_nombre']} Rut: {data['residente_rut']} domiciliado en {data['residente_direccion']} celular: {data['residente_celular']} quienes exponen que han convenido la
    siguiente Asignación de estacionamiento:
    """
    story.append(Paragraph(comparecencia_text.replace('\n', ' '), style_normal))

    
    story.append(Paragraph("PRIMERO:", style_clause))
    primero_text = f"""
    PROPIEDAD Y USO: El administrador asigna al asignado, quien acepta para sí, el Box
    Estacionamiento N° {data['box_numero']} de la Comunidad Estacionamientos Torre San Luis ubicado en calle Cerro
    La Parva 991, Las Condes. El asignado se obliga a destinar el Box exclusivamente a
    Estacionamiento de su vehículo Marca: {data['vehiculo_marca']} modelo {data['vehiculo_modelo']} patente: {data['vehiculo_patente']}
    """
    story.append(Paragraph(primero_text.replace('\n', ' '), style_normal))

   
    story.append(Paragraph("SEGUNDO:", style_clause))
   
    monto_str = "{:,}".format(data['monto']).replace(',', '.')
    segundo_text = f"""
    GASTOS: El asignado se compromete a pagar la suma de $ {monto_str} ({data['monto_palabras']}) mensuales
    por los gastos comunes del estacionamiento.
    Este valor deberá ser pagado mensualmente por el asignado en la Oficina de la Comunidad
    dentro de los diez primeros días de cada mes o bien realizarla por transferencia bancaria en el
    mismo plazo a nuestra cuenta corriente del Banco Santander No. 62010851 comunicando dicha
    transferencia al correo: estacsanluis@gmail.com
    """
    story.append(Paragraph(segundo_text.replace('\n', ' '), style_normal))

    
    story.append(Paragraph("TERCERO:", style_clause))
    tercero_text = """
    REAJUSTE: El valor de los gastos comunes se reajustará cuando lo disponga el Comité de
    Administración de la Comunidad Estacionamiento Torre San Luis
    """
    story.append(Paragraph(tercero_text.replace('\n', ' '), style_normal))

    
    story.append(Paragraph("CUARTO:", style_clause))
    cuarto_text = f"""
    DURACIÓN DE LA ASIGNACION: La asignación rige desde el {data['fecha_inicio_str']}. Su plazo será 1
    año venciendo definitivamente el {data['fecha_termino_str']}. El asignador podrá poner término
    anticipadamente si el asignado no cumple con los pagos o acumule un saldo deudor equivalente a
    dos meses de gastos comunes y/o cuando corresponda según el artículo sexto del presente
    contrato. Sin embargo, de lo anterior, este contrato será renovable automáticamente por periodos
    anuales salvo notificación escrita de cualquiera de las partes, la que se enviará por correo
    certificado, y deberá hacerse con 30 días mínimo de anticipación a la fecha de término ya sea del
    periodo inicial o cualquiera de los sucesivos.
    """
    story.append(Paragraph(cuarto_text.replace('\n', ' '), style_normal))

   
    story.append(Paragraph("QUINTO:", style_clause))
    quinto_text = """
    PROHIBICIONES: Queda prohibido al asignado: 1) Sub asignar, ceder o transferir a terceros
    cualquier término de este contrato, 2) Causar molestias a los vecinos o usuarios de los otros
    estacionamientos; 3) Destinar el Box a un objeto distinto al señalado en este contrato; 4) Acopiar
    enseres u objetos tales como: bicicletas en mal estado, carros de arrastre, motos, tablas de
    windsurf; 5) acopiar cajones, cajas, repuestos de vehículos, baterías, neumáticos y/o cualquier
    otro objeto no indicado anteriormente que se considere desperdicio; 6) Imputar la garantía al
    pago de los gastos comunes u otros pagos, ni aun tratándose del último mes de asignación, 7)
    Hacer variaciones en el Box asignado. La infracción de cualquiera de estas prohibiciones importará
    una multa equivalente a dos meses de gastos comunes, a favor de la Comunidad Y EN EL CASO DE
    TRASPASO DEL BOX ESTACIONAMIENTO A UN TERCERO SE PROCEDERA A CADUCAR DE
    INMEDIATO ESTE CONTRATO.
    """
    story.append(Paragraph(quinto_text.replace('\n', ' '), style_normal))

    story.append(Paragraph("SEXTO:", style_clause))
    sexto_text = """
    MULTAS: El Comité de Administración ha establecido una multa equivalente a 0,5 U.F. por cada
    30 días de atraso del pago de los gastos comunes mensual. Estas multas serán acumulativas mes
    a mes mientras el deudor mantenga un mes pendiente; en caso de adeudar dos meses deberá
    hacer abandono del recinto de los estacionamientos dejando el Box disponible para ser
    entregado a otro usuario que se encuentre en lista de espera.
    """
    story.append(Paragraph(sexto_text.replace('\n', ' '), style_normal))

    
    story.append(Paragraph("SEPTIMO:", style_clause))
    septimo_text = """
    OBLIGACIONES VARIAS: Se obliga al asignado a : 1) Respetar el Reglamento de Copropiedad de la
    Comunidad, Título Segundo, 2) Restituir el Box inmediatamente que se dé término a este contrato,
    mediante el retiro del vehículo identificado en el artículo primero del presente contrato dejando el
    Box a disposición del asignador y entregar las llaves de acceso que tenga en su poder en la Oficina
    del Estacionamiento, firmando dicha entrega 3)Si el usuario entrega el box hasta el quinto día
    hábil del término del contrato se le devolverá el mes de garantía: a partir del sexto día del mes
    pagará el mes completo, vale decir, no se devuelve la garantía.
    """
    story.append(Paragraph(septimo_text.replace('\n', ' '), style_normal))
    
    
    story.append(Paragraph("OCTAVO:", style_clause))
    octavo_text = """
    El asignado faculta al personal del aseo para botar a la basura cualquier elemento contemplado en
    el Art. Quinto número 5.
    """
    story.append(Paragraph(octavo_text.replace('\n', ' '), style_normal))

   
    story.append(Paragraph("NOVENO:", style_clause))
    noveno_text = f"""
    GARANTÍA: A fin de garantizar el fiel cumplimiento de las estipulaciones de este contrato de
    asignación de Box y su restitución oportuna, el asignado entrega como garantía en este acto al
    asignador la cantidad de $ {monto_str} ({data['monto_palabras']}), que éste se obliga a restituirle en el
    momento de entrega del Box asignado según cláusula anterior. La garantía se reajustará en la
    misma proporción en que se reajusta los gastos comunes. -
    """
    story.append(Paragraph(noveno_text.replace('\n', ' '), style_normal))

    
    story.append(Paragraph("DECIMO:", style_clause))
    decimo_text = """
    Para todos los efectos legales que deriven del presente contrato, las partes fijan su domicilio en
    esta ciudad y se someten a la jurisdicción de sus Tribunales de Justicia.
    """
    story.append(Paragraph(decimo_text.replace('\n', ' '), style_normal))

    story.append(Spacer(1, 48))

    
    from reportlab.platypus import Table, TableStyle
    from reportlab.lib import colors

    data_firmas = [
        ["___________________", "_________________"],
        ["FIRMA ASIGNADO", f"{data['admin_nombre'][:18]}."],
        [f"Rut: {data['residente_rut']}", "ADMINISTRADOR"]
    ]
    
    t = Table(data_firmas, colWidths=[200, 200])
    t.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TEXTCOLOR', (0,0), (-1,-1), colors.black),
    ]))
    story.append(t)

    doc.build(story)
    return buffer.getvalue()
