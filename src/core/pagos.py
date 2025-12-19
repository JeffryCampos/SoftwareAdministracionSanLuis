import datetime
from decimal import Decimal
import threading
import time


from src.core.services.uf_service import UfService
from src.core.services.report_service import ReportService
from src.core.strategies.pricing_strategy import FeeCalculator, PairDiscountPricingStrategy, LinearPricingStrategy
from src.core.repositories.pago_repository import PagoRepository
from src.core.repositories.contrato_repository import ContratoRepository
from src.core.repositories.residente_repository import ResidenteRepository


uf_service = UfService()
report_service = ReportService()


fee_calculator = FeeCalculator(
    auto_strategy=PairDiscountPricingStrategy(),
    moto_strategy=LinearPricingStrategy()
)

def periodic_uf_updater():
   
    while True:
        try:
            success, msg = uf_service.update_from_api()
            if success:
                print(f"{msg}")
            else:
                print(f"{msg}")
        except Exception as e:
            print(f"Error en actualización periódica de UF: {e}")
        
        time.sleep(4 * 60 * 60) 

def get_uf_data():
    
    data = uf_service.get_current_data()
    return {
        'uf_value': str(data['uf_value']),
        'current_date': data['date'].strftime('%d/%m/%Y')
    }



def get_all_active_residents_for_dropdown(db_manager):
    repo = ResidenteRepository(db_manager)
    return repo.get_all_active_residents_for_dropdown()

def create_payment_adjustment(db_manager, resident_id, periodo, monto, observaciones):
    repo = PagoRepository(db_manager)
    return repo.create_payment_adjustment(resident_id, periodo, monto, observaciones)

def delete_payment_record(db_manager, payment_id):
    repo = PagoRepository(db_manager)
    return repo.delete_payment_record(payment_id)

def get_payment_history(db_manager, filters):
    repo = PagoRepository(db_manager)
    return repo.get_payment_history(filters)

def update_payment_record(db_manager, payment_id, data):
    repo = PagoRepository(db_manager)
    return repo.update_payment_record(payment_id, data)

def get_resident_status_list(db_manager):
    uf_data = uf_service.get_current_data()
    current_date = uf_data['date']
    uf_value = uf_data['uf_value']

    residente_repo = ResidenteRepository(db_manager)
    pago_repo = PagoRepository(db_manager)

    all_residents_contracts = residente_repo.get_all_active_residents_for_status()
    resident_payments = pago_repo.get_all_payment_records()

    payments_by_contract = {}
    for payment in resident_payments:
        if payment.get('estado') in ['Pagado', 'Ajuste']:
            contract_id = payment['id_contrato']
            if contract_id not in payments_by_contract:
                payments_by_contract[contract_id] = set()
            payments_by_contract[contract_id].add(str(payment['periodo']))

    status_list = []
    
   
    residents_data = {}
    for contract in all_residents_contracts:
        res_id = contract['id_residente']
        if res_id not in residents_data:
            residents_data[res_id] = {
                "id_residente": res_id,
                "nombre_completo": contract['nombre_completo'],
                "rut": contract['rut'],
                "contratos": []
            }
        residents_data[res_id]['contratos'].append(contract)

    for resident_id, resident in residents_data.items():
        status = "Al día"
        dias_de_atraso = 0
        dia_pago_display = set()
        all_pagos_realizados = set()
        tiene_pagos_adelantados = False

        for contrato in resident['contratos']:
            fecha_inicio = datetime.date.fromisoformat(contrato['fecha_inicio']) if isinstance(contrato['fecha_inicio'], str) else contrato['fecha_inicio']
            dia_pago_display.add(str(fecha_inicio.day))
            pagos_del_contrato = payments_by_contract.get(contrato['id_contrato'], set())
            all_pagos_realizados.update(pagos_del_contrato)

            contrato_status = "Al día"
            mes_a_evaluar = fecha_inicio.replace(day=1)
            
            
            while mes_a_evaluar <= current_date.replace(day=1):
                periodo_str = mes_a_evaluar.strftime('%Y-%m-%d')
                if periodo_str not in pagos_del_contrato:
                    fecha_vencimiento = mes_a_evaluar.replace(day=fecha_inicio.day)
                    if current_date > fecha_vencimiento:
                        contrato_status = "Pendiente" 
                        atraso_actual = (current_date - fecha_vencimiento).days
                        dias_de_atraso = max(dias_de_atraso, atraso_actual)
                        if dias_de_atraso >= 30:
                            contrato_status = "Atrasado"
                        break 
                
                
                mes_a_evaluar = (mes_a_evaluar.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)

            if (status == "Al día" and contrato_status in ["Pendiente", "Atrasado"]) or \
               (status == "Pendiente" and contrato_status == "Atrasado"):
                status = contrato_status

        if status == "Al día":
            mes_siguiente = (current_date.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
            if mes_siguiente.strftime('%Y-%m-%d') in all_pagos_realizados:
                tiene_pagos_adelantados = True

        final_status = status
        if status == "Al día" and tiene_pagos_adelantados:
            final_status = "Adelantado"
        elif status == "Atrasado" and dias_de_atraso < 30:
            final_status = "Pendiente"

        status_list.append({
            "id_residente": resident['id_residente'],
            "nombre_completo": resident['nombre_completo'],
            "rut": resident['rut'],
            "nombre_contrato": ", ".join([c.get('nombre_contrato', 'N/A') for c in resident['contratos']]),
            "estado": final_status,
            "dia_pago": ", ".join(sorted(list(dia_pago_display))),
            "dias_atraso": dias_de_atraso
        })
    
    return {
        'status_list': status_list,
        'uf_value': str(uf_value),
        'current_date': current_date.strftime('%d/%m/%Y')
    }

def get_resident_debt_details(db_manager, resident_id):
    uf_data = uf_service.get_current_data()
    current_date = uf_data['date']
    uf_value = uf_data['uf_value']
    
    
    contrato_repo = ContratoRepository(db_manager)
    details = contrato_repo.get_resident_contract_details(resident_id)

    if not details:
        return {"error": "Residente no encontrado"}

    pago_repo = PagoRepository(db_manager)
    pagos_realizados_raw = pago_repo.get_payments_by_resident(resident_id)
    
    
    monto_mensual = fee_calculator.calculate_total_fee(details)
    
    meses_adeudados = []
    meses_futuros_disponibles = []

    if details and isinstance(details['fecha_inicio'], str):
        fecha_inicio = datetime.date.fromisoformat(details['fecha_inicio'])
    else:
        fecha_inicio = details['fecha_inicio']

    dia_pago = fecha_inicio.day
    mes_a_evaluar = fecha_inicio.replace(day=1)
    
    fecha_limite_futura = (current_date + datetime.timedelta(days=540)).replace(day=1)

    contract_id_str = str(details['id_contrato'])
    
    pagos_contrato_actual = {
        str(p['periodo']) 
        for p in pagos_realizados_raw 
        if p.get('estado') in ['Pagado', 'Ajuste'] and str(p.get('id_contrato', '')) == contract_id_str
    }

    while mes_a_evaluar < fecha_limite_futura:
        periodo_str = mes_a_evaluar.strftime('%Y-%m-%d')
        
        if periodo_str not in pagos_contrato_actual:
            mes_info = {
                "periodo_display": mes_a_evaluar.strftime('%B %Y').capitalize(),
                "periodo_iso": periodo_str,
                "monto": str(monto_mensual)
            }
            if mes_a_evaluar <= current_date.replace(day=1):
                meses_adeudados.append(mes_info)
            else:
                meses_futuros_disponibles.append(mes_info)

        if mes_a_evaluar.month == 12:
            mes_a_evaluar = mes_a_evaluar.replace(year=mes_a_evaluar.year + 1, month=1)
        else:
            mes_a_evaluar = mes_a_evaluar.replace(month=mes_a_evaluar.month + 1)
    
    multas_info = {"cantidad": 0, "monto_total": "0.00", "monto_unitario": "0.00"}
    if meses_adeudados:
        primer_mes_adeudado_date = datetime.date.fromisoformat(meses_adeudados[0]['periodo_iso'])
        fecha_vencimiento = primer_mes_adeudado_date.replace(day=dia_pago)
        
        if current_date > fecha_vencimiento:
            dias_de_atraso = (current_date - fecha_vencimiento).days
            cantidad_multas = dias_de_atraso // 30

            if cantidad_multas > 0:
                precio_multa_uf_str = details.get('precio_multa_uf')
                monto_multa_uf = Decimal(precio_multa_uf_str) if precio_multa_uf_str else Decimal('0.00')
                monto_multa_clp = (monto_multa_uf * uf_value).quantize(Decimal('0'))
                
                multas_info = {
                    "cantidad": cantidad_multas,
                    "monto_total": str(monto_multa_clp * cantidad_multas),
                    "monto_unitario": str(monto_multa_clp)
                }

    return {
        "nombre_completo": details['nombre_completo'],
        "meses_adeudados": sorted(meses_adeudados, key=lambda x: x['periodo_iso']),
        "meses_futuros_disponibles": sorted(meses_futuros_disponibles, key=lambda x: x['periodo_iso'])[:12],
        "multas": multas_info
    }

def process_payment(db_manager, resident_id, meses_a_pagar, cobrar_multas):
    contrato_repo = ContratoRepository(db_manager)
    details = contrato_repo.get_resident_contract_details(resident_id)
    if not details:
        return False, "No se encontraron los detalles del residente."

    id_contrato = details['id_contrato']
    pagos_a_registrar = []
    
    for mes in meses_a_pagar:
        pagos_a_registrar.append({
            "id_contrato": id_contrato,
            "periodo": mes['periodo_iso'],
            "monto_esperado": Decimal(mes['monto']),
            "monto_multa": Decimal('0.00'),
            "monto_pagado": Decimal(mes['monto']),
            "observaciones": "Pago de arriendo mensual."
        })

    if cobrar_multas.get('aplicar') and meses_a_pagar:
        pagos_a_registrar.append({
            "id_contrato": id_contrato,
            "periodo": meses_a_pagar[0]['periodo_iso'],
            "monto_esperado": Decimal('0.00'),
            "monto_multa": Decimal(cobrar_multas.get('monto_total', '0')),
            "monto_pagado": Decimal(cobrar_multas.get('monto_total', '0')),
            "observaciones": f"Pago de {cobrar_multas.get('cantidad', 0)} multa(s) por atraso."
        })

    pago_repo = PagoRepository(db_manager)
    return pago_repo.register_bulk_payments(pagos_a_registrar)



def export_payment_history_to_excel(records):
    if not records: return None
    return report_service.generate_excel(records)

def export_payment_history_to_csv(records):
    
    from src.core.services.report_service import StringIO, csv, base64
    output = StringIO()
    writer = csv.writer(output)
    headers = ["ID", "Residente", "RUT", "Periodo", "Fecha Pago", "Monto Arriendo", "Monto Multa", "Total Pagado", "Observaciones", "Estado"]
    writer.writerow(headers)
    for rec in records:
        writer.writerow([
            rec.get('id'), rec.get('residente_nombre'), rec.get('residente_rut'),
            rec.get('periodo'), rec.get('fecha_pago'), rec.get('monto_arriendo'),
            rec.get('monto_multa'), rec.get('monto_pagado'), rec.get('observaciones'), rec.get('estado')
        ])
    return base64.b64encode(output.getvalue().encode('utf-8')).decode('utf-8')

def export_full_history_to_excel(db_manager, filters):
    
    repo = PagoRepository(db_manager)
    history_data = repo.get_payment_history(filters)
    if history_data.get("error") or not history_data.get("records"):
        return None
    return report_service.generate_excel(history_data["records"])

def export_full_history_to_csv(db_manager, filters):
    repo = PagoRepository(db_manager)
    history_data = repo.get_payment_history(filters)
    if history_data.get("error") or not history_data.get("records"):
        return None
    return export_payment_history_to_csv(history_data["records"]) 

def export_payment_history_to_pdf(db_manager, filters):
    repo = PagoRepository(db_manager)
    history_data = repo.get_payment_history(filters)
    if history_data.get("error") or not history_data.get("records"):
        return None
    return report_service.generate_pdf(history_data["records"], history_data["summary"])

def export_payment_history_to_pdf_current_view(records):
    if not records: return None
    total_arriendo = sum(Decimal(r.get('monto_arriendo', '0') or '0') for r in records if r['estado'] != 'Ajuste')
    total_general = sum(Decimal(r.get('monto_pagado', '0') or '0') for r in records)
    summary = {
        "total_arriendo": str(total_arriendo),
        "total_general": str(total_general)
    }
    return report_service.generate_pdf(records, summary)

def export_audit_log_to_excel(db_manager):

    records = db_manager.get_payment_audit_log()
    if not records: return None
    return report_service.generate_excel(records)

def export_audit_log_to_csv(db_manager):
    records = db_manager.get_payment_audit_log()
    if not records: return None
    return export_payment_history_to_csv(records)
