import secrets
import time
from passlib.context import CryptContext

class AuthService:
    def __init__(self, db_manager):
        self.db = db_manager
        self.pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
        
        self.sessions = {} 
        self.failed_attempts = {} 
        self.SESSION_DURATION = 3600 
        self.MAX_ATTEMPTS = 5
        self.LOCKOUT_DURATION = 300 

    def login(self, rut, password):
        if rut in self.failed_attempts:
            data = self.failed_attempts[rut]
            if data['count'] >= self.MAX_ATTEMPTS:
                remaining_time = int(data['lock_until'] - time.time())
                if remaining_time > 0:
                    return False, f"Cuenta bloqueada temporalmente por intentos fallidos. Espere {remaining_time} segundos."
                else:
                    
                    del self.failed_attempts[rut]

        self.db._ensure_connection()
        connection = self.db.connection
        if not connection or not connection.is_connected():
            return False, "Error de conexión a la base de datos."

        cursor = connection.cursor(dictionary=True)
        try:
            query = "SELECT clave_hash FROM administrador WHERE rut = %s"
            cursor.execute(query, (rut,))
            admin = cursor.fetchone()

            if admin and self.pwd_context.verify(password, admin['clave_hash']):
                
                if rut in self.failed_attempts:
                    del self.failed_attempts[rut]
                
                token = secrets.token_hex(32)
                self.sessions[token] = {
                    'rut': rut,
                    'expires_at': time.time() + self.SESSION_DURATION
                }
                return True, token
            else:
                
                if rut not in self.failed_attempts:
                    self.failed_attempts[rut] = {'count': 0, 'lock_until': 0}
                
                self.failed_attempts[rut]['count'] += 1
                attempts_left = self.MAX_ATTEMPTS - self.failed_attempts[rut]['count']
                
                msg = "Credenciales incorrectas."
                if attempts_left <= 2:
                    msg += f" Quedan {attempts_left} intentos."

                if self.failed_attempts[rut]['count'] >= self.MAX_ATTEMPTS:
                    self.failed_attempts[rut]['lock_until'] = time.time() + self.LOCKOUT_DURATION
                    msg = "Demasiados intentos fallidos. Cuenta bloqueada por 5 minutos."
                
                return False, msg
        except Exception as e:
            return False, f"Error en login: {e}"
        finally:
            cursor.close()

    def validate_session(self, token):
        if not token or token not in self.sessions:
            return False
        
        session = self.sessions[token]
        if time.time() > session['expires_at']:
            del self.sessions[token]
            return False
        
    
        session['expires_at'] = time.time() + self.SESSION_DURATION
        return True

    def logout(self, token):
        if token in self.sessions:
            del self.sessions[token]
            return True
        return False
