from decimal import Decimal, InvalidOperation
import mysql.connector
import datetime
from src.core.db_manager import _clean_db_results

class PagoRepository:
    def __init__(self, db_manager):
        self.db = db_manager

    def _ensure_connection(self):
        self.db._ensure_connection()
        return self.db.connection

    def create_payment_adjustment(self, resident_id, periodo, monto, observaciones):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            cursor.execute("SELECT id FROM contratos WHERE id_residente = %s AND estado = 'Vigente' LIMIT 1", (resident_id,))
            contrato = cursor.fetchone()
            if not contrato:
                return False, "El residente seleccionado no tiene un contrato vigente."
            
            id_contrato = contrato[0]
            monto_decimal = Decimal(monto)
            
            query = """
                INSERT INTO registros_pago
                (id_contrato, periodo, fecha_pago, monto_esperado, monto_multa, estado, monto_pagado, observaciones) 
                VALUES (%s, %s, NOW(), 0, 0, 'Ajuste', %s, %s)
            """
            params = (id_contrato, periodo, monto_decimal, observaciones)
            cursor.execute(query, params)
            connection.commit()
            return True, "Ajuste creado correctamente."
        except (mysql.connector.Error, InvalidOperation) as err:
            connection.rollback()
            return False, f"Error al crear el ajuste: {err}"
        finally:
            cursor.close()

    def delete_payment_record(self, payment_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            cursor.execute("DELETE FROM registros_pago WHERE id = %s", (payment_id,))
            connection.commit()
            if cursor.rowcount > 0:
                return True, "Registro de pago eliminado correctamente."
            else:
                return False, "No se encontró el registro de pago para eliminar."
        except mysql.connector.Error as err:
            connection.rollback()
            return False, f"Error de base de datos: {err}"
        finally:
            cursor.close()

    def get_payment_history(self, filters):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return {"error": "Conexion_Perdida"}
        
        cursor = connection.cursor(dictionary=True)
        
        query = """
            SELECT
                rp.id,
                r.nombre_completo AS residente_nombre,
                r.rut AS residente_rut,
                rp.periodo,
                rp.fecha_pago,
                rp.monto_esperado AS monto_arriendo,
                rp.monto_multa,
                rp.monto_pagado,
                rp.observaciones,
                rp.estado
            FROM registros_pago rp
            JOIN contratos c ON rp.id_contrato = c.id
            JOIN residentes r ON c.id_residente = r.id
        """
        
        params = []
        where_conditions = []

        if filters.get('residente'):
            where_conditions.append("(r.nombre_completo LIKE %s OR r.rut LIKE %s)")
            params.extend([f"%{filters['residente']}%", f"%{filters['residente']}%"])
        
        if filters.get('fecha_desde'):
            where_conditions.append("DATE(rp.fecha_pago) >= %s")
            params.append(filters['fecha_desde'])
            
        if filters.get('fecha_hasta'):
            where_conditions.append("DATE(rp.fecha_pago) <= %s")
            params.append(filters['fecha_hasta'])

        if filters.get('tipo'):
            if filters['tipo'] == 'Multa':
                where_conditions.append("rp.monto_multa > 0")
            elif filters['tipo'] == 'Ajuste':
                where_conditions.append("rp.estado = 'Ajuste'")
        
        if where_conditions:
            query += " WHERE " + " AND ".join(where_conditions)
            
        query += " ORDER BY rp.fecha_pago DESC, r.nombre_completo"
        
        try:
            cursor.execute(query, tuple(params))
            records = _clean_db_results(cursor.fetchall())
            
            total_arriendo = sum(Decimal(r.get('monto_arriendo', '0') or '0') for r in records if r['estado'] != 'Ajuste')
            total_multas = sum(Decimal(r.get('monto_multa', '0') or '0') for r in records if r['estado'] != 'Ajuste')
            total_ajustes = sum(Decimal(r.get('monto_pagado', '0') or '0') for r in records if r['estado'] == 'Ajuste')
            total_general = sum(Decimal(r.get('monto_pagado', '0') or '0') for r in records)

            summary = {
                "total_arriendo": str(total_arriendo),
                "total_multas": str(total_multas),
                "total_ajustes": str(total_ajustes),
                "total_general": str(total_general)
            }
            
            return {"records": records, "summary": summary}
        finally:
            cursor.close()

    def update_payment_record(self, payment_id, data):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            query = """
                UPDATE registros_pago SET
                    monto_esperado = %s,
                    monto_multa = %s,
                    monto_pagado = %s,
                    observaciones = %s
                WHERE id = %s
            """
            params = (
                Decimal(data.get('monto_arriendo', '0')),
                Decimal(data.get('monto_multa', '0')),
                Decimal(data.get('monto_pagado', '0')),
                data.get('observaciones', ''),
                payment_id
            )
            cursor.execute(query, params)
            connection.commit()
            return True, "Registro de pago actualizado correctamente."
        except (mysql.connector.Error, InvalidOperation) as err:
            connection.rollback()
            return False, f"Error al actualizar el registro: {err}"
        finally:
            cursor.close()

    def get_all_payment_records(self):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return []
        cursor = connection.cursor(dictionary=True)
        query = "SELECT id_contrato, periodo, estado FROM registros_pago"
        cursor.execute(query)
        return _clean_db_results(cursor.fetchall())

    def get_payments_by_resident(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return []
        cursor = connection.cursor(dictionary=True)
        query = """
            SELECT rp.periodo, rp.estado, rp.id_contrato
            FROM registros_pago rp
            JOIN contratos c ON rp.id_contrato = c.id
            WHERE c.id_residente = %s
        """
        cursor.execute(query, (resident_id,))
        return _clean_db_results(cursor.fetchall())

    def register_bulk_payments(self, payment_list):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            cursor.execute("START TRANSACTION;")

            for payment in payment_list:
                periodo_date = datetime.date.fromisoformat(payment['periodo'])
                
              
                check_query = "SELECT id FROM registros_pago WHERE id_contrato = %s AND periodo = %s AND estado != 'Ajuste'"
                cursor.execute(check_query, (payment['id_contrato'], periodo_date))
                existing = cursor.fetchone()

                if existing:
                   
                    update_query = """
                        UPDATE registros_pago SET 
                        fecha_pago = NOW(),
                        monto_esperado = %s,
                        monto_multa = %s,
                        monto_pagado = %s,
                        estado = 'Pagado',
                        observaciones = %s
                        WHERE id = %s
                    """
                    cursor.execute(update_query, (
                        payment['monto_esperado'],
                        payment['monto_multa'],
                        payment['monto_pagado'],
                        payment['observaciones'],
                        existing[0]
                    ))
                else:
                   
                    insert_query = """
                        INSERT INTO registros_pago 
                        (id_contrato, periodo, fecha_pago, monto_esperado, monto_multa, estado, monto_pagado, observaciones)
                        VALUES (%s, %s, NOW(), %s, %s, 'Pagado', %s, %s)
                    """
                    cursor.execute(insert_query, (
                        payment['id_contrato'],
                        periodo_date,
                        payment['monto_esperado'],
                        payment['monto_multa'],
                        payment['monto_pagado'],
                        payment['observaciones']
                    ))
            
            cursor.execute("COMMIT;")
            return True, "Pagos registrados correctamente."
        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            return False, f"Error al registrar pagos: {err}"
        finally:
            cursor.close()
