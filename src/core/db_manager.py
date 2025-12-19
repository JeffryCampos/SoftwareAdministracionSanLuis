import mysql.connector
from settings.config import DB_CONFIG
from src.core.utils import clean_db_results

_clean_db_results = clean_db_results

class DBManager:
    def __init__(self):
        self.config = DB_CONFIG
        self.connection = None

    def connect(self):
        try:
            if self.connection and self.connection.is_connected():
                self.connection.close()
            
            self.connection = mysql.connector.connect(**self.config)
            return True
        except mysql.connector.Error as err:
            self.connection = None
            return False

    def _ensure_connection(self):
        try:
            if not self.connection or not self.connection.is_connected():
                raise mysql.connector.Error("Conexión no existente o cerrada.")
            self.connection.ping(reconnect=True, attempts=3, delay=2)
        except mysql.connector.Error as err:
            self.connect()

    def close(self):
        if self.connection and self.connection.is_connected():
            self.connection.close()

    def get_available_resources(self):
        self._ensure_connection()
        if not self.connection or not self.connection.is_connected(): return {}
        cursor = self.connection.cursor(dictionary=True)
        resources = {}
        
        try:
            cursor.execute("""
                SELECT d.id, d.numero, t.nombre as torre 
                FROM departamentos d 
                JOIN torres t ON d.id_torre = t.id
                WHERE d.estado = 'DISPONIBLE' 
                ORDER BY t.nombre, CAST(d.numero AS UNSIGNED)
            """)
            resources['departamentos'] = _clean_db_results(cursor.fetchall())
            
            cursor.execute("""
                SELECT e.id, e.box_numero, t.nombre as torre, e.tipo 
                FROM estacionamientos e 
                JOIN torres t ON e.id_torre = t.id
                WHERE e.estado = 'DISPONIBLE' 
                ORDER BY e.tipo, t.nombre, CAST(e.box_numero AS UNSIGNED)
            """)
            resources['estacionamientos'] = _clean_db_results(cursor.fetchall())
            
            cursor.execute("SELECT id, nombre_contrato FROM contratos_archivos ORDER BY nombre_contrato")
            resources['contratos_archivos'] = _clean_db_results(cursor.fetchall())

            cursor.execute("SELECT id, nombre FROM torres ORDER BY nombre")
            resources['torres'] = _clean_db_results(cursor.fetchall())
            
            return resources
        finally:
            cursor.close()

    def get_payment_audit_log(self):
        
        self._ensure_connection()
        if not self.connection or not self.connection.is_connected(): return []
        cursor = self.connection.cursor(dictionary=True)
        try:
          
            return [] 
        finally:
            cursor.close()