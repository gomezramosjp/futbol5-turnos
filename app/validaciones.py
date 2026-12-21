import re
 
NOMBRE_OK = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]{2,40}")
CELULAR_OK = re.compile(r"[1-3]\d{9}")  # 10 dígitos, área 11/2xx/3xx
 
 
def limpiar_nombre(texto):
    """Nombre prolijo o None si no es válido."""
    nombre = " ".join(texto.split())  # saca espacios de más
    if NOMBRE_OK.fullmatch(nombre):
        return nombre
    return None
 
 
def limpiar_nombre_cancha(texto):
    """Sin espacios de más y con la primera letra en mayúscula."""
    nombre = " ".join(texto.split())
    return nombre[:1].upper() + nombre[1:]
 
 
def orden_natural(nombre):
    """Clave para ordenar: 'Cancha 2' va antes que 'Cancha 10'."""
    return re.sub(r"\d+", lambda numero: numero.group().zfill(6), nombre.lower())
 
 
def limpiar_telefono(texto):
    """Celular de 10 dígitos (ej 2644123456) o None."""
    digitos = "".join(c for c in texto if c.isdigit())
    if digitos.startswith("549"):
        digitos = digitos[3:]
    elif digitos.startswith("54"):
        digitos = digitos[2:]
    digitos = digitos.lstrip("0")
    if CELULAR_OK.fullmatch(digitos) and len(set(digitos)) > 2:
        return digitos  # el set descarta cosas tipo 1111111111
    return None