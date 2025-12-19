import mysql.connector
import binascii
from src.core.db_manager import _clean_db_results

class ContratoRepository:
    def __init__(self, db_manager):
        self.db = db_manager

    def _ensure_connection(self):
        self.db._ensure_connection()
        return self.db.connection

    def get_contract_templates(self):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return []
        cursor = connection.cursor(dictionary=True)
        try:
            query = """
                SELECT 
                    id, nombre_contrato, nombre_archivo, 
                    DATE_FORMAT(fecha_subida, '%Y-%m-%d') AS fecha_subida 
                FROM contratos_archivos 
                ORDER BY id DESC
            """
            cursor.execute(query)
            return _clean_db_results(cursor.fetchall())
        finally:
            cursor.close()

    def get_contract_template_details(self, template_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): 
            return None
        cursor = connection.cursor(dictionary=True)
        try:
            query = """
                SELECT 
                    id, nombre_contrato, nombre_archivo, 
                    DATE_FORMAT(fecha_subida, '%Y-%m-%d') AS fecha_subida,
                    descripcion, 
                    precio_primer_estacionamiento_auto,
                    precio_segundo_estacionamiento_auto,
                    precio_estacionamiento_moto,
                    precio_segundo_estacionamiento_moto,
                    precio_multa_uf
                FROM contratos_archivos 
                WHERE id = %s
            """
            cursor.execute(query, (template_id,))
            return _clean_db_results(cursor.fetchone())
        except mysql.connector.Error:
            return None
        finally:
            if cursor:
                cursor.close()

    def save_contract_template(self, data, pdf_data=None, template_id=None):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            cursor.execute("START TRANSACTION;")
            if template_id:
                query = """UPDATE contratos_archivos SET
                            nombre_contrato = %s, descripcion = %s, precio_primer_estacionamiento_auto = %s,
                            precio_segundo_estacionamiento_auto = %s, precio_estacionamiento_moto = %s,
                            precio_segundo_estacionamiento_moto = %s, precio_multa_uf = %s
                            WHERE id = %s"""
                params = (data['nombre_contrato'], data.get('descripcion', None), data['p1_auto'], data['p2_auto'],
                          data['p1_moto'], data['p2_moto'], data['multa'], template_id)
                message = "Plantilla de contrato actualizada correctamente."
                cursor.execute(query, params)
            else:
                query = """INSERT INTO contratos_archivos
                            (nombre_contrato, descripcion, nombre_archivo, datos_archivo, 
                             precio_primer_estacionamiento_auto, precio_segundo_estacionamiento_auto,
                             precio_estacionamiento_moto, precio_segundo_estacionamiento_moto, 
                             precio_multa_uf)
                            VALUES (%(nombre_contrato)s, %(descripcion)s, %(nombre_archivo)s, UNHEX(%(datos_archivo)s),
                                    %(p1_auto)s, %(p2_auto)s, %(p1_moto)s, %(p2_moto)s, %(multa)s)"""
                pdf_hex = binascii.hexlify(pdf_data)
                params_dict = {
                    'nombre_contrato': data['nombre_contrato'],
                    'descripcion': data.get('descripcion', None),
                    'nombre_archivo': data['nombre_archivo'],
                    'datos_archivo': pdf_hex,
                    'p1_auto': data['p1_auto'],
                    'p2_auto': data['p2_auto'],
                    'p1_moto': data['p1_moto'],
                    'p2_moto': data['p2_moto'],
                    'multa': data['multa']
                }
                message = "Plantilla de contrato subida correctamente."
                cursor.execute(query, params_dict)
            cursor.execute("COMMIT;")
            return True, message
        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            return False, f"Error de base de datos: {err}"
        finally:
            cursor.close()

    def delete_contract_template(self, template_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        cursor = connection.cursor()
        try:
            cursor.execute("START TRANSACTION;")
            cursor.execute("DELETE FROM contratos_archivos WHERE id = %s", (template_id,))
            rows_deleted = cursor.rowcount
            if rows_deleted > 0:
                cursor.execute("COMMIT;")
                return True, "Plantilla eliminada correctamente."
            else:
                cursor.execute("ROLLBACK;")
                return False, "No se encontró la plantilla para eliminar."
        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            if err.errno == 1451:
                return False, "Error: No se puede eliminar esta plantilla porque está siendo utilizada por uno o más residentes."
            return False, f"Error de base de datos: {err}"

    def get_contract_file(self, template_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return None
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT nombre_archivo, datos_archivo FROM contratos_archivos WHERE id = %s", (template_id,))
            return cursor.fetchone()
        finally:
            cursor.close()

    def get_resident_contract_details(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return None
        cursor = connection.cursor(dictionary=True)
        query = """
            SELECT 
                r.nombre_completo, c.id AS id_contrato, c.fecha_inicio,
                ca.precio_primer_estacionamiento_auto, ca.precio_segundo_estacionamiento_auto,
                ca.precio_estacionamiento_moto, ca.precio_segundo_estacionamiento_moto,
                ca.precio_multa_uf,
                (SELECT COUNT(e.id) FROM estacionamientos e JOIN contrato_estacionamiento ce ON e.id = ce.id_estacionamiento WHERE ce.id_contrato = c.id AND e.tipo = 'AUTO') AS autos_count,
                (SELECT COUNT(e.id) FROM estacionamientos e JOIN contrato_estacionamiento ce ON e.id = ce.id_estacionamiento WHERE ce.id_contrato = c.id AND e.tipo = 'MOTO') AS motos_count
            FROM residentes r
            JOIN contratos c ON r.id = c.id_residente
            JOIN contratos_archivos ca ON c.id_contrato_archivo = ca.id
            WHERE r.id = %s AND r.estado = 'Activo'
        """
        cursor.execute(query, (resident_id,))
        return _clean_db_results(cursor.fetchone())
