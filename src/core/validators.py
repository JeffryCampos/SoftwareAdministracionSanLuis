import re

class RutValidator:
    @staticmethod
    def format(rut_str):
        if not rut_str:
            return ''
        rut_str = str(rut_str).replace('.', '').replace('-', '').strip().upper()
        if len(rut_str) < 2:
            return rut_str
        
        body = rut_str[:-1]
        verifier = rut_str[-1]
        
        try:
            body_formatted = f"{int(body):,}".replace(",", ".")
            return f"{body_formatted}-{verifier}"
        except ValueError:
            return rut_str

    @staticmethod
    def validate_format(rut):
        
        return bool(re.match(r'^\d{7,8}-?[\dkK]$', rut.replace('.', ''), re.IGNORECASE))

class ResidentValidator:
    @staticmethod
    def validate(data):
        rut = data.get('residente', {}).get('rut', '')
        if not RutValidator.validate_format(rut):
            return False, "Formato de RUT inválido. Debe contener 7 u 8 dígitos y dígito verificador."

        nombre = data.get('residente', {}).get('nombre_completo', '')

        if not re.match(r'^[a-zA-ZñÑáéíóúÁÉÍÓÚ\s\.\'-]{3,100}$', nombre):
             return False, "El nombre contiene caracteres inválidos o tiene una longitud incorrecta (3-100)."
             
        return True, ""
