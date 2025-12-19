import re
from src.core.repositories.residente_repository import ResidenteRepository
from src.core.validators import ResidentValidator

def validate_resident_data(data):
    rut = data.get('residente', {}).get('rut', '')
    if not re.match(r'^\d{7,8}-?[\dkK]$', rut.replace('.', ''), re.IGNORECASE):
        return False, "Formato de RUT inválido. Debe contener 7 u 8 dígitos y dígito verificador."

    nombre = data.get('residente', {}).get('nombre_completo', '')
    if not re.match(r'^[a-zA-ZñÑáéíóúÁÉÍÓÚ\s\.\'-]{3,100}$', nombre):
        return False, "El nombre contiene caracteres inválidos o tiene una longitud incorrecta (3-100)."
        
    return True, ""

def get_list(db_manager, search_term=None, status='Activo'):
    repo = ResidenteRepository(db_manager)
    return repo.get_all(search_term, status)

def get_details_for_form(db_manager, resident_id=None):
    response = {}
   
    response['available'] = db_manager.get_available_resources()
    if resident_id:
        repo = ResidenteRepository(db_manager)
        response['details'] = repo.get_resident_details(resident_id)
    return response

def save(db_manager, data, resident_id=None):
    is_valid, error_msg = validate_resident_data(data)
    if not is_valid:
        return False, error_msg
        
    repo = ResidenteRepository(db_manager)
    return repo.save_resident(data, resident_id)

def delete_by_id(db_manager, residente_id):
    repo = ResidenteRepository(db_manager)

    return repo.deactivate_resident(residente_id)

def reactivate_by_id(db_manager, residente_id):
    repo = ResidenteRepository(db_manager)
    return repo.check_and_reactivate_resident(residente_id)

def permanently_delete_by_id(db_manager, residente_id):
    repo = ResidenteRepository(db_manager)
    return repo.delete_resident_permanently(residente_id)