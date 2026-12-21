import secrets

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

def generar_codigo():
    """Código de 8 caracteres, sin O/0 ni I/1 para que no se confundan."""
    return "".join(secrets.choice(ALFABETO) for _ in range(8))