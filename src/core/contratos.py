import base64
import os
from datetime import datetime
from decimal import Decimal, InvalidOperation
from src.core.repositories.contrato_repository import ContratoRepository
from src.core.repositories.residente_repository import ResidenteRepository
from src.core import pdf_generator

def get_list(db_manager):
    repo = ContratoRepository(db_manager)
    return repo.get_contract_templates()

def get_details(db_manager, template_id):
    repo = ContratoRepository(db_manager)
    details = repo.get_contract_template_details(template_id)
    if details and 'datos_archivo' in details:
        del details['datos_archivo']
    return details

def save(db_manager, data, template_id=None):
    pdf_data = None

    if not template_id:
        file_content_b64 = data.get('file_content_b64')
        if not file_content_b64:
            return False, "Error: No se ha subido ningún archivo."
        
        try:
            pdf_data = base64.b64decode(file_content_b64)
            del data['file_content_b64']
        except (base64.binascii.Error, TypeError) as e:
            return False, f"Error al decodificar el archivo: {e}"

    print(f"DEBUG: Datos recibidos en save: {data}")
    
    def clean_decimal(val, field_name):
        if not val:
            return None
        
        if isinstance(val, (int, float)):
            return Decimal(val)
        
        val_str = str(val).strip()
        if not val_str:
            return None
            
        val_clean = val_str.replace(',', '.')
        
        try:
            return Decimal(val_clean)
        except InvalidOperation:
            raise ValueError(f"El campo '{field_name}' tiene un valor inválido: '{val_str}'")

    try:
        data['p1_auto'] = clean_decimal(data.get('p1_auto'), 'Precio 1er Auto')
        data['p2_auto'] = clean_decimal(data.get('p2_auto'), 'Precio 2do Auto')
        data['p1_moto'] = clean_decimal(data.get('p1_moto'), 'Precio 1ra Moto')
        data['p2_moto'] = clean_decimal(data.get('p2_moto'), 'Precio 2da Moto')
        data['multa'] = clean_decimal(data.get('multa'), 'Valor Multa')
    except ValueError as e:
        print(f"DEBUG: Error de validación: {e}")
        return False, f"Error de validación: {str(e)}"

    repo = ContratoRepository(db_manager)
    return repo.save_contract_template(data, pdf_data, template_id)

def delete_by_id(db_manager, template_id):
    repo = ContratoRepository(db_manager)
    return repo.delete_contract_template(template_id)

def get_file(db_manager, template_id):
    repo = ContratoRepository(db_manager)
    file_data = repo.get_contract_file(template_id)
    if file_data and file_data.get('datos_archivo'):
        file_data['datos_archivo'] = base64.b64encode(file_data['datos_archivo']).decode('utf-8')
        return file_data
    return None

def get_raw_file(db_manager, template_id):
    repo = ContratoRepository(db_manager)
    return repo.get_contract_file(template_id)

def generate_pdf_for_resident(db_manager, resident_id):
    res_repo = ResidenteRepository(db_manager)
    details = res_repo.get_resident_details(resident_id)
    if not details or not details.get('residente'):
        return False, "Residente no encontrado."

    contrato_info = details.get('contrato')
    if not contrato_info or not contrato_info.get('id_contrato_archivo'):
        return False, "El residente no tiene una plantilla de contrato asignada."

    con_repo = ContratoRepository(db_manager)
    template_details = con_repo.get_contract_template_details(contrato_info['id_contrato_archivo'])
    
    if not template_details:
        return False, "No se encontraron los detalles de la plantilla de contrato."

    residente = details['residente']
    
   
    direccion = "Sin Dirección Registrada"
    if details['departamentos']:
        d = details['departamentos'][0]
        direccion = f"Cerro La Parva 995 Torre {d['torre']} depto. {d['numero']}"

    
    estacionamientos = details.get('estacionamientos', [])
    box_numeros = ", ".join([str(e['box_numero']) for e in estacionamientos]) or "Sin Asignar"
    
   
    vehiculos = details.get('vehiculos', [])
    if vehiculos:
        v = vehiculos[0]
        marca = v.get('marca') or "________"
        modelo = v.get('modelo') or "________"
        patente = v.get('patente') or "________"
    else:
        marca = "________"
        modelo = "________"
        patente = "________"

    # Monto
    cnt_auto = sum(1 for e in estacionamientos if e['tipo'] == 'AUTO')
    cnt_moto = sum(1 for e in estacionamientos if e['tipo'] == 'MOTO')
    
    monto = Decimal(0)
    
    def to_decimal(val):
        if val is None or val == "":
            return Decimal(0)
        return Decimal(str(val))

    p1_auto = to_decimal(template_details['precio_primer_estacionamiento_auto'])
    p2_auto = to_decimal(template_details['precio_segundo_estacionamiento_auto'])
    p1_moto = to_decimal(template_details['precio_estacionamiento_moto'])
    p2_moto = to_decimal(template_details['precio_segundo_estacionamiento_moto'])

    if cnt_auto > 0:
        monto += p1_auto
    if cnt_auto > 1:
        monto += p2_auto * (cnt_auto - 1)
    
    if cnt_moto > 0:
        monto += p1_moto
    if cnt_moto > 1:
        monto += p2_moto * (cnt_moto - 1)
        
    monto_int = int(monto)

    # Fechas
    fecha_inicio_val = contrato_info.get('fecha_inicio')
    if not fecha_inicio_val:
        fecha_inicio_obj = datetime.now()
    elif isinstance(fecha_inicio_val, str):
        try:
            fecha_inicio_obj = datetime.strptime(fecha_inicio_val, '%Y-%m-%d')
        except:
            fecha_inicio_obj = datetime.now()
    else: 
        fecha_inicio_obj = datetime.combine(fecha_inicio_val, datetime.min.time())
        
   
    try:
        fecha_termino_obj = fecha_inicio_obj.replace(year=fecha_inicio_obj.year + 1)
    except ValueError: 
        fecha_termino_obj = fecha_inicio_obj.replace(year=fecha_inicio_obj.year + 1, day=28)
    
    meses = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    
    def date_to_spanish(d):
        return f"{d.day} de {meses[d.month]} de {d.year}"

    data_pdf = {
        'fecha_actual_str': date_to_spanish(datetime.now()),
        'admin_nombre': "PEDRO A. MORALES SEGURA",
        'admin_rut': "6.735.821-K",
        'residente_nombre': residente['nombre_completo'],
        'residente_rut': residente['rut'],
        'residente_direccion': direccion,
        'residente_celular': residente['telefono'],
        'box_numero': box_numeros,
        'vehiculo_marca': marca,
        'vehiculo_modelo': modelo,
        'vehiculo_patente': patente,
        'monto': monto_int,
        'monto_palabras': pdf_generator.number_to_words_es(monto_int),
        'fecha_inicio_str': date_to_spanish(fecha_inicio_obj),
        'fecha_termino_str': date_to_spanish(fecha_termino_obj)
    }

    try:
        pdf_bytes = pdf_generator.generate_contract_pdf_bytes(data_pdf)
        return True, base64.b64encode(pdf_bytes).decode('utf-8')
    except Exception as e:
        return False, f"Error generando PDF: {str(e)}"