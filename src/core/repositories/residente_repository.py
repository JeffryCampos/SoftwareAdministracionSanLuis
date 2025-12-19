from src.core.db_manager import _clean_db_results
import mysql.connector

class ResidenteRepository:
    def __init__(self, db_manager):
        self.db = db_manager

    def _ensure_connection(self):
        self.db._ensure_connection()
        return self.db.connection

    def get_all(self, search_term=None, status='Activo'):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): 
            return {"error": "Conexion_Perdida"}
        cursor = connection.cursor(dictionary=True)
        
        query = """
            SELECT
                r.id AS id_residente, r.nombre_completo AS nombre, r.rut, r.estado,
                GROUP_CONCAT(CONCAT(t.nombre, '-', e.box_numero) SEPARATOR ', ') AS estacionamientos_asignados
            FROM residentes r
            LEFT JOIN contratos c ON r.id = c.id_residente
            LEFT JOIN contrato_estacionamiento ce ON c.id = ce.id_contrato
            LEFT JOIN estacionamientos e ON ce.id_estacionamiento = e.id
            LEFT JOIN torres t ON e.id_torre = t.id
        """
        params = []
        where_conditions = ["r.estado = %s"]
        params.append(status)

        if search_term:
            where_conditions.append("(r.nombre_completo LIKE %s OR r.rut LIKE %s)")
            params.extend([f"%{search_term}%", f"%{search_term}%"])
        
        query += " WHERE " + " AND ".join(where_conditions)
        query += " GROUP BY r.id ORDER BY r.nombre_completo"
        
        try:
            cursor.execute(query, tuple(params))
            return _clean_db_results(cursor.fetchall())
        finally:
            cursor.close()

    def get_resident_details(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return {}
        cursor = connection.cursor(dictionary=True)
        try:
            query = """
                SELECT 
                    r.id, r.nombre_completo, r.rut, r.email, r.telefono, r.estado,
                    ps.nombre_completo as pagador_nombre, ps.rut as pagador_rut,
                    d.id as depto_id, d.numero as depto_numero, t_d.nombre as depto_torre,
                    v.id as vehiculo_id, v.patente, v.marca, v.modelo, v.tag, v.tipo as vehiculo_tipo,
                    c.id as contrato_id, c.id_contrato_archivo, c.fecha_inicio,
                    e.id as est_id, e.box_numero as est_box_numero, t_e.nombre as est_torre, e.tipo as est_tipo
                FROM residentes r
                LEFT JOIN pagadores_secundarios ps ON r.id = ps.id_residente
                LEFT JOIN residente_departamento rd ON r.id = rd.id_residente
                LEFT JOIN departamentos d ON rd.id_departamento = d.id
                LEFT JOIN torres t_d ON d.id_torre = t_d.id
                LEFT JOIN residente_vehiculo rv ON r.id = rv.id_residente
                LEFT JOIN vehiculos v ON rv.id_vehiculo = v.id
                LEFT JOIN contratos c ON r.id = c.id_residente AND c.estado = 'Vigente'
                LEFT JOIN contrato_estacionamiento ce ON c.id = ce.id_contrato
                LEFT JOIN estacionamientos e ON ce.id_estacionamiento = e.id
                LEFT JOIN torres t_e ON e.id_torre = t_e.id
                WHERE r.id = %s;
            """
            cursor.execute(query, (resident_id,))
            rows = _clean_db_results(cursor.fetchall())

            if not rows:
                return {}
            
            first_row = rows[0]
            details = {
                'residente': {
                    'id': first_row['id'], 'nombre_completo': first_row['nombre_completo'],
                    'rut': first_row['rut'], 'email': first_row['email'],
                    'telefono': first_row['telefono'], 'estado': first_row['estado']
                },
                'pagadores_secundarios': [], 'departamentos': [], 'vehiculos': [],
                'contrato': None, 'estacionamientos': []
            }

            if first_row['contrato_id']:
                details['contrato'] = {
                    'id': first_row['contrato_id'],
                    'id_contrato_archivo': first_row['id_contrato_archivo'],
                    'fecha_inicio': first_row['fecha_inicio']
                }

            pagadores_seen, deptos_seen, vehiculos_seen, est_seen = set(), set(), set(), set()

            for row in rows:
                if row['pagador_rut'] and row['pagador_rut'] not in pagadores_seen:
                    details['pagadores_secundarios'].append({'nombre_completo': row['pagador_nombre'], 'rut': row['pagador_rut']})
                    pagadores_seen.add(row['pagador_rut'])
                if row['depto_id'] and row['depto_id'] not in deptos_seen:
                    details['departamentos'].append({'id': row['depto_id'], 'numero': row['depto_numero'], 'torre': row['depto_torre']})
                    deptos_seen.add(row['depto_id'])
                if row['vehiculo_id'] and row['vehiculo_id'] not in vehiculos_seen:
                    details['vehiculos'].append({'id': row['vehiculo_id'], 'patente': row['patente'], 'marca': row['marca'], 'modelo': row['modelo'], 'tag': row['tag'], 'tipo': row['vehiculo_tipo']})
                    vehiculos_seen.add(row['vehiculo_id'])
                if row['est_id'] and row['est_id'] not in est_seen:
                    details['estacionamientos'].append({'id': row['est_id'], 'box_numero': row['est_box_numero'], 'torre': row['est_torre'], 'tipo': row['est_tipo']})
                    est_seen.add(row['est_id'])

            return details

        finally:
            cursor.close()

    def _execute_transactional_update(self, cursor, resident_id, data, resident_status):
        depto_ids_to_remove = tuple(set(data.get("departamentos", [])) - {r['id_departamento'] for r in cursor.fetchall()})

        pass

    def save_resident(self, data, resident_id=None):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return False, "Sin conexión a la base de datos."
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("START TRANSACTION;")
            
            if resident_id:
                cursor.execute("SELECT estado FROM residentes WHERE id = %s", (resident_id,))
                result = cursor.fetchone() # This fetches the result of the query above.
                if not result:
                    cursor.execute("ROLLBACK;")
                    return False, "Error: El residente que intenta editar no existe."
                resident_status = result['estado']
                
               

                self._update_resident_transactional(cursor, resident_id, data, resident_status)

            else:
                cursor.execute("INSERT INTO residentes (nombre_completo, rut, email, telefono, estado) VALUES (%s, %s, %s, %s, 'Activo')",
                               (data['residente']['nombre_completo'], data['residente']['rut'], data['residente']['email'], data['residente']['telefono']))
                new_resident_id = cursor.lastrowid
                
               
                self._update_resident_transactional(cursor, new_resident_id, data, 'Activo')

            cursor.execute("COMMIT;")
            return True, "Datos guardados correctamente."
        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            if err.errno == 1062:
                if 'residentes.rut' in err.msg:
                    return False, "El RUT ingresado ya se encuentra registrado."
                elif 'vehiculos.patente' in err.msg:
                    return False, "La patente de vehículo ingresada ya se encuentra registrada."
                elif 'vehiculos.tag' in err.msg:
                    return False, "El TAG de vehículo ingresado ya se encuentra registrado."
                elif 'estacionamientos.idx_box_torre_tipo_unica' in err.msg:
                    return False, "La combinación de Box, Torre y Tipo de estacionamiento ya se encuentra registrada."
                else:
                    return False, "Se encontró un valor duplicado que ya existe en el sistema."
            return False, f"Error de base de datos: {err}"
        finally:
            cursor.close()

    def _update_resident_transactional(self, cursor, resident_id, data, resident_status):
       
        cursor.execute("SELECT id_departamento FROM residente_departamento WHERE id_residente = %s", (resident_id,))
        old_deptos = {r['id_departamento'] for r in cursor.fetchall()}
        
       
        
        cursor.execute("UPDATE residentes SET nombre_completo=%s, rut=%s, email=%s, telefono=%s WHERE id=%s",
                       (data['residente']['nombre_completo'], data['residente']['rut'], data['residente']['email'], data['residente']['telefono'], resident_id))
        
        new_deptos = set(map(int, data.get("departamentos", [])))
        deptos_to_add = new_deptos - old_deptos
        deptos_to_remove = old_deptos - new_deptos 

        if deptos_to_remove:
            deptos_to_remove_tuple = tuple(deptos_to_remove)
            if resident_status == 'Activo':
                cursor.execute(f"UPDATE departamentos SET estado = 'DISPONIBLE' WHERE id IN ({','.join(['%s'] * len(deptos_to_remove_tuple))})", deptos_to_remove_tuple)
            cursor.execute(f"DELETE FROM residente_departamento WHERE id_residente = %s AND id_departamento IN ({','.join(['%s'] * len(deptos_to_remove_tuple))})", (resident_id,) + deptos_to_remove_tuple)
        
        for depto_id in deptos_to_add:
            cursor.execute("INSERT INTO residente_departamento (id_residente, id_departamento) VALUES (%s, %s)", (resident_id, depto_id))
            if resident_status == 'Activo':
                cursor.execute("UPDATE departamentos SET estado = 'OCUPADO' WHERE id = %s", (depto_id,))

        cursor.execute("DELETE FROM pagadores_secundarios WHERE id_residente = %s", (resident_id,))
        for pagador in data.get("pagadores_secundarios", []):
            if pagador.get('nombre_completo') and pagador.get('rut'):
                cursor.execute("INSERT INTO pagadores_secundarios (id_residente, nombre_completo, rut) VALUES (%s, %s, %s)",
                               (resident_id, pagador["nombre_completo"], pagador["rut"]))

        cursor.execute("SELECT v.id FROM vehiculos v JOIN residente_vehiculo rv ON v.id = rv.id_vehiculo WHERE rv.id_residente = %s", (resident_id,))
        old_vehicle_ids = {row['id'] for row in cursor.fetchall()}
        current_vehicle_ids = set()

        for vehiculo in data.get("vehiculos", []):
            veh_id = vehiculo.get('id')
            if veh_id and veh_id in old_vehicle_ids:
                cursor.execute("UPDATE vehiculos SET patente=%s, marca=%s, modelo=%s, tag=%s, tipo=%s WHERE id=%s",
                               (vehiculo["patente"], vehiculo["marca"], vehiculo["modelo"], vehiculo["tag"], vehiculo["tipo"], veh_id))
                current_vehicle_ids.add(veh_id)
            elif vehiculo.get("patente"):
                cursor.execute("INSERT INTO vehiculos (patente, marca, modelo, tag, tipo) VALUES (%s, %s, %s, %s, %s)",
                               (vehiculo["patente"], vehiculo["marca"], vehiculo["modelo"], vehiculo["tag"], vehiculo["tipo"]))
                new_veh_id = cursor.lastrowid
                cursor.execute("INSERT INTO residente_vehiculo (id_residente, id_vehiculo) VALUES (%s, %s)", (resident_id, new_veh_id))
                current_vehicle_ids.add(new_veh_id)
        
        vehicles_to_delete = old_vehicle_ids - current_vehicle_ids
        if vehicles_to_delete:
            vehicles_to_delete_tuple = tuple(vehicles_to_delete)
            cursor.execute(f"DELETE FROM residente_vehiculo WHERE id_vehiculo IN ({','.join(['%s'] * len(vehicles_to_delete_tuple))})", vehicles_to_delete_tuple)
            cursor.execute(f"DELETE FROM vehiculos WHERE id IN ({','.join(['%s'] * len(vehicles_to_delete_tuple))})", vehicles_to_delete_tuple)
        
        cursor.execute("SELECT id, id_contrato_archivo, fecha_inicio FROM contratos WHERE id_residente = %s AND estado = 'Vigente' LIMIT 1", (resident_id,))
        contrato_actual = cursor.fetchone()
        
        new_estacionamientos_data = data.get("estacionamientos", [])
        new_estacionamientos_ids = {e['id'] for e in new_estacionamientos_data}

        if contrato_actual:
            cursor.execute("SELECT id_estacionamiento FROM contrato_estacionamiento WHERE id_contrato = %s", (contrato_actual['id'],))
            old_estacionamientos_ids = {r['id_estacionamiento'] for r in cursor.fetchall()}
            
            est_to_add = new_estacionamientos_ids - old_estacionamientos_ids
            est_to_remove = old_estacionamientos_ids - new_estacionamientos_ids

            if est_to_remove:
                est_to_remove_tuple = tuple(est_to_remove)
                if resident_status == 'Activo':
                    cursor.execute(f"UPDATE estacionamientos SET estado = 'DISPONIBLE' WHERE id IN ({','.join(['%s'] * len(est_to_remove_tuple))})", est_to_remove_tuple)
                cursor.execute(f"DELETE FROM contrato_estacionamiento WHERE id_contrato = %s AND id_estacionamiento IN ({','.join(['%s'] * len(est_to_remove_tuple))})", (contrato_actual['id'],) + est_to_remove_tuple)

            for est_id in est_to_add:
                cursor.execute("INSERT INTO contrato_estacionamiento (id_contrato, id_estacionamiento) VALUES (%s, %s)", (contrato_actual['id'], est_id))
                if resident_status == 'Activo':
                    cursor.execute("UPDATE estacionamientos SET estado = 'OCUPADO' WHERE id = %s", (est_id,))
            
            cursor.execute("UPDATE contratos SET id_contrato_archivo=%s, fecha_inicio=%s WHERE id=%s",
                           (data['contrato']['id_contrato_archivo'], data['contrato']['fecha_inicio'], contrato_actual['id']))

        elif new_estacionamientos_ids or data['contrato'].get('id_contrato_archivo'):
            cursor.execute("INSERT INTO contratos (id_residente, fecha_inicio, id_contrato_archivo) VALUES (%s, %s, %s)",
                           (resident_id, data['contrato']['fecha_inicio'], data['contrato']['id_contrato_archivo']))
            contract_id = cursor.lastrowid
            for est_id in new_estacionamientos_ids:
                cursor.execute("INSERT INTO contrato_estacionamiento (id_contrato, id_estacionamiento) VALUES (%s, %s)", (contract_id, est_id))
                if resident_status == 'Activo':
                    cursor.execute("UPDATE estacionamientos SET estado = 'OCUPADO' WHERE id = %s", (est_id,))

    def deactivate_resident(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return False
        cursor = connection.cursor()
        try:
            cursor.execute("START TRANSACTION;")
            
            cursor.execute("SELECT id_departamento FROM residente_departamento WHERE id_residente = %s", (resident_id,))
            depto_ids = [row[0] for row in cursor.fetchall()]
            if depto_ids:
                depto_ids_tuple = tuple(depto_ids)
                cursor.execute(f"UPDATE departamentos SET estado = 'DISPONIBLE' WHERE id IN ({','.join(['%s']*len(depto_ids_tuple))})", depto_ids_tuple)

            cursor.execute("SELECT id FROM contratos WHERE id_residente = %s", (resident_id,))
            contrato_ids = [row[0] for row in cursor.fetchall()]
            if contrato_ids:
                contrato_ids_tuple = tuple(contrato_ids)
                cursor.execute(f"SELECT id_estacionamiento FROM contrato_estacionamiento WHERE id_contrato IN ({','.join(['%s']*len(contrato_ids_tuple))})", contrato_ids_tuple)
                est_ids = [row[0] for row in cursor.fetchall()]
                if est_ids:
                    est_ids_tuple = tuple(est_ids)
                    cursor.execute(f"UPDATE estacionamientos SET estado = 'DISPONIBLE' WHERE id IN ({','.join(['%s']*len(est_ids_tuple))})", est_ids_tuple)
            
            cursor.execute("UPDATE residentes SET estado = 'Inactivo' WHERE id = %s", (resident_id,))
            
            cursor.execute("COMMIT;")
            return True
        except mysql.connector.Error:
            cursor.execute("ROLLBACK;")
            return False
        finally:
            cursor.close()

    def check_and_reactivate_resident(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Error de Conexión: No se pudo conectar a la base de datos."
        
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("START TRANSACTION;")

            cursor.execute("""
                SELECT d.id, t.nombre as torre, d.numero 
                FROM departamentos d 
                JOIN torres t ON d.id_torre = t.id
                JOIN residente_departamento rd ON d.id = rd.id_departamento 
                WHERE rd.id_residente = %s
            """, (resident_id,))
            deptos_asignados = cursor.fetchall()
            depto_ids = [d['id'] for d in deptos_asignados]

            cursor.execute("""
                SELECT e.id, t.nombre as torre, e.box_numero, e.tipo 
                FROM estacionamientos e 
                JOIN torres t ON e.id_torre = t.id
                JOIN contrato_estacionamiento ce ON e.id = ce.id_estacionamiento
                JOIN contratos c ON ce.id_contrato = c.id
                WHERE c.id_residente = %s
            """, (resident_id,))
            estacionamientos_asignados = cursor.fetchall()
            est_ids = [e['id'] for e in estacionamientos_asignados]

            conflicts = []
            if depto_ids:
                depto_ids_tuple = tuple(depto_ids)
                
                query_depto_conflicts = f"SELECT t.nombre as torre, d.numero FROM departamentos d JOIN torres t ON d.id_torre=t.id WHERE d.id IN ({','.join(['%s']*len(depto_ids_tuple))}) AND d.estado = 'OCUPADO'"
                cursor.execute(query_depto_conflicts, depto_ids_tuple)
                deptos_ocupados = cursor.fetchall()
                for d in deptos_ocupados:
                    conflicts.append(f"Departamento {d['torre']}-{d['numero']}")
            
            if est_ids:
                est_ids_tuple = tuple(est_ids)
                query_est_conflicts = f"SELECT t.nombre as torre, e.box_numero, e.tipo FROM estacionamientos e JOIN torres t ON e.id_torre=t.id WHERE e.id IN ({','.join(['%s']*len(est_ids_tuple))}) AND e.estado = 'OCUPADO'"
                cursor.execute(query_est_conflicts, est_ids_tuple)
                est_ocupados = cursor.fetchall()
                for e in est_ocupados:
                    conflicts.append(f"Estacionamiento {e['tipo'].capitalize()} {e['torre']}-{e['box_numero']}")

            if conflicts:
                cursor.execute("ROLLBACK;")
                conflict_list_str = "\n- " + "\n- ".join(conflicts)
                message = (f"Reactivación Bloqueada. El residente no puede ser reactivado porque los siguientes recursos "
                           f"que tenía asignados ya están siendo utilizados por otra persona:{conflict_list_str}\n\n"
                           f"Para reactivar, primero debe editar el perfil del residente inactivo y eliminar estas asignaciones conflictivas.")
                return False, message

            if depto_ids:
                depto_ids_tuple = tuple(depto_ids)
                query_update_deptos = f"UPDATE departamentos SET estado = 'OCUPADO' WHERE id IN ({','.join(['%s']*len(depto_ids_tuple))})"
                cursor.execute(query_update_deptos, depto_ids_tuple)
            if est_ids:
                est_ids_tuple = tuple(est_ids)
                query_update_est = f"UPDATE estacionamientos SET estado = 'OCUPADO' WHERE id IN ({','.join(['%s']*len(est_ids_tuple))})"
                cursor.execute(query_update_est, est_ids_tuple)
            
            cursor.execute("UPDATE residentes SET estado = 'Activo' WHERE id = %s", (resident_id,))
            
            cursor.execute("COMMIT;")
            return True, "Residente ha sido reactivado con éxito."
        
        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            return False, f"Error de base de datos: {err}"
        finally:
            cursor.close()

    def delete_resident_permanently(self, resident_id):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return False, "Sin conexión a la base de datos."
        
        cursor = connection.cursor()
        try:
            cursor.execute("START TRANSACTION;")
            cursor.execute("DELETE FROM residentes WHERE id = %s", (resident_id,))
            
            rows_deleted = cursor.rowcount

            if rows_deleted > 0:
                cursor.execute("COMMIT;")
                return True, "Residente y todos sus registros han sido eliminados permanentemente."
            else:
                cursor.execute("ROLLBACK;")
                return False, "No se encontró al residente para eliminar."

        except mysql.connector.Error as err:
            cursor.execute("ROLLBACK;")
            return False, f"Error de base de datos: {err}"
        finally:
            cursor.close()

    def get_all_active_residents_for_dropdown(self):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected():
            return []
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, nombre_completo, rut FROM residentes WHERE estado = 'Activo' ORDER BY nombre_completo")
            return _clean_db_results(cursor.fetchall())
        finally:
            cursor.close()

    def get_all_active_residents_for_status(self):
        connection = self._ensure_connection()
        if not connection or not connection.is_connected(): return []
        cursor = connection.cursor(dictionary=True)
        query = """
            SELECT 
                r.id AS id_residente, 
                r.nombre_completo, 
                r.rut, 
                c.id AS id_contrato, 
                c.fecha_inicio,
                ca.nombre_contrato
            FROM residentes r
            JOIN contratos c ON r.id = c.id_residente
            LEFT JOIN contratos_archivos ca ON c.id_contrato_archivo = ca.id
            WHERE r.estado = 'Activo' AND c.estado = 'Vigente'
            AND (
                SELECT COUNT(ce.id_estacionamiento) 
                FROM contrato_estacionamiento ce 
                WHERE ce.id_contrato = c.id
            ) > 0
            ORDER BY r.nombre_completo
        """
        cursor.execute(query)
        return _clean_db_results(cursor.fetchall())
