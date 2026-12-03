"""Contraseñas: generación, política de complejidad, hash y verificación (bcrypt)."""
import re
import secrets
import string

import bcrypt

BCRYPT_MAX_BYTES = 72
MAX_INTENTOS_GENERACION = 20
LARGO_GENERADA = 12
ESPECIALES = "!@#$%&*()?"

# 6 a 12 caracteres, con al menos un dígito, una minúscula, una mayúscula y un especial
POLITICA_RE = re.compile(r'^(?=.*\d)(?=.*[a-z])(?=.*[A-Z])(?=.*[!@#$%^&*(),.?{}|<>]).{6,12}$')

# Para que verificar un usuario inexistente tarde lo mismo que uno real
DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt()).decode()


def password_check(pwd) -> bool:
    """True si cumple la política de complejidad."""
    return bool(POLITICA_RE.search(pwd))


def password_generator() -> str:
    """Contraseña aleatoria con al menos una mayúscula, minúscula, número y especial."""
    mayusculas = string.ascii_uppercase
    minusculas = string.ascii_lowercase
    numeros = string.digits

    password = [
        secrets.choice(mayusculas),
        secrets.choice(minusculas),
        secrets.choice(numeros),
        secrets.choice(ESPECIALES),
    ]
    caracteres = mayusculas + minusculas + numeros + ESPECIALES
    password += [secrets.choice(caracteres) for _ in range(LARGO_GENERADA - 4)]

    secrets.SystemRandom().shuffle(password)
    return ''.join(password)


def generar_password_valida() -> str:
    """Genera contraseñas hasta obtener una que cumpla la política."""
    for _ in range(MAX_INTENTOS_GENERACION):
        password = password_generator()
        if password_check(password):
            return password
    raise RuntimeError("No se pudo generar una contraseña válida")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, stored_hash: str) -> bool:
    pw = password.encode()
    if len(pw) > BCRYPT_MAX_BYTES:
        return False
    return bcrypt.checkpw(pw, stored_hash.encode())
