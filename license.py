"""LEGACY — DESACTIVADO en v2.2.0-open.

Este módulo era la licencia de pago y la prueba de 3 clips de la
v2.1.0. Desde la v2.2.0-open AutoClip AI es código abierto bajo
licencia MIT, gratis y sin límite: NADA de app.py ni de worker.py
importa ya este módulo, y ningún bloqueo de licencia se aplica.

Se conserva solo como referencia histórica y para que sus pruebas
(test_license.py) sigan documentando cómo funcionaba. No lo uses
para limitar nada nuevo: la licencia del proyecto es LICENSE (MIT).

Cómo funcionaba, sin rodeos:

- Prueba gratis: 3 exportaciones. El contador vive en DOS archivos
  (trial.json junto a la app y una copia en la carpeta personal del
  usuario) con un hash encadenado: cambiar el número a mano rompe la
  cadena y se detecta. Si se borra UN archivo, la otra copia conserva
  el conteo. Si se borran LOS DOS, el contador vuelve a cero: esto es
  una protección simple contra el borrado casual, no una protección
  real. La protección real es el .exe (el código fuente no viaja con
  el comprador) y, más adelante, una comprobación en servidor.
- Licencia de pago: un archivo license.json con email, clave y el
  hash de la máquina. La clave es una firma RSA (PKCS#1 v1.5 con
  SHA-256) del vendedor sobre "email|hash-de-máquina|fecha". La app
  solo lleva la CLAVE PÚBLICA: cualquiera puede comprobar una clave,
  nadie puede falsificarla sin la clave privada del vendedor, que
  NUNCA va en el paquete de venta (vive solo en tools/ del vendedor).
- Verificación offline: no hay servidor ni internet. La clave está
  atada a una máquina: si el comprador cambia de PC, necesita una
  clave nueva del vendedor.
- Lo que NUNCA se guarda en claro: identificadores de la máquina
  (nombre de equipo, MAC). Solo se guarda su hash SHA-256.

Solo usa la biblioteca estándar. La criptografía RSA está
implementada aquí mismo (firma y comprobación con pow() de Python);
la generación de claves vive en tools/make_license_key.py, que usa
estas mismas funciones.
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import platform
import secrets
import tempfile
import uuid
from pathlib import Path

TRIAL_LIMIT = 3
TRIAL_FILENAME = "trial.json"
TRIAL_HOME_DIRNAME = ".autoclip-ai"
LICENSE_FILENAME = "license.json"
KEY_VERSION = "v1"

# Clave pública RSA del vendedor. La clave privada correspondiente
# vive SOLO en tools/seller_private.pem (del vendedor) y nunca se
# incluye en el paquete de venta. Este número lo escribe
# tools/make_license_key.py --generate-keypair; no lo edites a mano.
PUBLIC_KEY_E = 65537
PUBLIC_KEY_N = 18897148812491359888513999351441651459990713281402863670645366641671193960006257115745671121601591219844399066016296719624752767139142073900777138611485623106497037228027766845164691402012923855151868309184878503025899832203319290865891146324197869400158059396377044779111637784924080042044273120432856488300902369775806619077230057294861210116111506201105227269726337100633476480525916675551470483257769027538504803789153957301723045876516277308740479828760929176196461157562055079583454098300451712512808522227209772470635277335073881311439274988126756558944328182238852561907306222740854832049919718287248597621229


# ---------------------------------------------------------------- RSA
_SHA256_DER_PREFIX = bytes.fromhex("3031300d060960864801650304020105000420")


def _emsa_pkcs1_v15_encode(msg, em_len):
    """Codificación EMSA-PKCS1-v1_5 con SHA-256 (RFC 8017)."""
    digest = hashlib.sha256(msg).digest()
    t = _SHA256_DER_PREFIX + digest
    ps_len = em_len - len(t) - 3
    if ps_len < 8:
        raise ValueError("Clave RSA demasiado corta para firmar con SHA-256.")
    return b"\x00\x01" + b"\xff" * ps_len + b"\x00" + t


def rsa_sign(n, d, msg):
    """Firma msg con la clave privada (n, d). Solo la usa el vendedor."""
    if isinstance(msg, str):
        msg = msg.encode("utf-8")
    k = (n.bit_length() + 7) // 8
    em = _emsa_pkcs1_v15_encode(msg, k)
    return pow(int.from_bytes(em, "big"), d, n).to_bytes(k, "big")


def rsa_verify(n, e, msg, sig):
    """Comprueba una firma con la clave pública (n, e)."""
    if isinstance(msg, str):
        msg = msg.encode("utf-8")
    if not n or not e or not sig:
        return False
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    m = pow(int.from_bytes(sig, "big"), e, n)
    em = m.to_bytes(k, "big")
    try:
        expected = _emsa_pkcs1_v15_encode(msg, k)
    except ValueError:
        return False
    return hmac.compare_digest(em, expected)


_SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def _is_probable_prime(n, rounds=12):
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n % p == 0:
            return n == p
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        a = secrets.randbelow(n - 3) + 2
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def _gen_prime(bits):
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if _is_probable_prime(candidate):
            return candidate


def generate_keypair(bits=2048):
    """Genera un par RSA (lento en Python puro; se hace una sola vez).

    Devuelve {"n", "e", "d", "p", "q"}. La parte privada (d, p, q)
    es solo para el vendedor.
    """
    e = 65537
    while True:
        p = _gen_prime(bits // 2)
        q = _gen_prime(bits // 2)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if phi % e == 0:
            continue
        try:
            d = pow(e, -1, phi)
        except ValueError:
            continue
        return {"n": p * q, "e": e, "d": d, "p": p, "q": q}


# ------------------------------------------------------- máquina (hash)
def machine_hash():
    """Hash SHA-256 estable de esta máquina.

    Se mezclan nombre de equipo, arquitectura y dirección MAC, y solo
    se devuelve el hash: ningún identificador queda guardado en claro.
    Si el equipo cambia de nombre o de adaptador de red, el hash puede
    cambiar y la licencia dejará de coincidir (el vendedor emite una
    clave nueva).
    """
    raw = "|".join([platform.node(), platform.machine(),
                    format(uuid.getnode(), "x")])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ------------------------------------------------------------ codificación
def _b64e(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64d(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_key_payload(email, machine, issued):
    return f"{email.strip().lower()}|{machine}|{issued}"


def build_key(private, email, machine, issued):
    """Firma una clave de licencia (solo el vendedor)."""
    payload = make_key_payload(email, machine, issued)
    sig = rsa_sign(private["n"], private["d"], payload)
    return f"{KEY_VERSION}.{_b64e(payload.encode('utf-8'))}.{_b64e(sig)}"


def verify_key(key, machine=None, public_n=None, public_e=None):
    """Comprueba una clave. Devuelve (ok, info_o_motivo).

    `info` es {"email", "machine_hash", "issued"} cuando la clave es
    válida para esta máquina.
    """
    machine = machine or machine_hash()
    public_n = PUBLIC_KEY_N if public_n is None else public_n
    public_e = PUBLIC_KEY_E if public_e is None else public_e
    if not isinstance(key, str):
        return False, "La clave no es texto."
    parts = key.strip().split(".")
    if len(parts) != 3 or parts[0] != KEY_VERSION:
        return False, "Formato de clave no válido."
    try:
        payload = _b64d(parts[1]).decode("utf-8")
        sig = _b64d(parts[2])
    except Exception:
        return False, "La clave no se puede leer (está incompleta o corrupta)."
    fields = payload.split("|")
    if len(fields) != 3:
        return False, "La clave no tiene el formato esperado."
    email, key_machine, issued = fields
    if not email or "@" not in email:
        return False, "La clave no tiene un email válido."
    try:
        issued_date = datetime.date.fromisoformat(issued)
    except ValueError:
        return False, "La clave no tiene una fecha válida."
    if issued_date > datetime.date.today():
        return False, "La clave tiene una fecha futura."
    if not hmac.compare_digest(key_machine, machine):
        return False, ("Esta clave es de otro equipo. Pide al vendedor una "
                       "clave para este equipo (código de equipo en la app).")
    if not rsa_verify(public_n, public_e, payload, sig):
        return False, "La firma de la clave no es válida."
    return True, {"email": email, "machine_hash": key_machine, "issued": issued}


# ------------------------------------------------------------- archivos
def license_path(root):
    return Path(root) / LICENSE_FILENAME


def trial_paths(root):
    return [Path(root) / TRIAL_FILENAME,
            Path.home() / TRIAL_HOME_DIRNAME / TRIAL_FILENAME]


def _atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                                dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(name, path)
        return True
    except OSError:
        try:
            Path(name).unlink(missing_ok=True)
        except OSError:
            pass
        return False


def load_license(root):
    """La licencia guardada, o None si no hay o no es válida."""
    try:
        data = json.loads(license_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    ok, info = verify_key(data.get("key", ""), machine_hash())
    if not ok:
        return None
    if data.get("email", "").strip().lower() != info["email"]:
        return None
    return {"email": info["email"], "machine_hash": info["machine_hash"],
            "issued": info["issued"], "key": data["key"]}


def activate(root, email, key):
    """Guarda una licencia tras comprobarla. Devuelve (ok, mensaje)."""
    email = (email or "").strip().lower()
    if not email or "@" not in email:
        return False, "Escribe el email con el que compraste la licencia."
    ok, info = verify_key(key, machine_hash())
    if not ok:
        return False, info
    if info["email"] != email:
        return False, "La clave es de otro email. Revisa el email de compra."
    data = {"email": email, "machine_hash": info["machine_hash"],
            "issued": info["issued"], "key": key.strip()}
    if not _atomic_write_json(license_path(root), data):
        return False, "No se pudo guardar la licencia. Revisa los permisos."
    return True, "Licencia activada. Ya puedes generar clips sin límite."


# --------------------------------------------------- contador de prueba
def _chain(salt, count):
    cur = hashlib.sha256(f"{salt}:0".encode("utf-8")).hexdigest()
    for i in range(1, count + 1):
        cur = hashlib.sha256(f"{cur}:{i}".encode("utf-8")).hexdigest()
    return cur


def _read_trial_copy(path):
    """Una copia del contador, o None si falta o fue alterada."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    count, salt, chain = data.get("count"), data.get("salt"), data.get("chain")
    if not isinstance(count, int) or count < 0 or not isinstance(salt, str):
        return None
    if not isinstance(chain, str) or not hmac.compare_digest(chain, _chain(salt, count)):
        return None
    return {"count": count, "salt": salt}


def read_trial(root):
    """Estado del contador de prueba.

    Devuelve {"count", "salt", "tampered"}: `tampered` es True cuando
    existe un archivo de contador pero ninguna copia es válida (alguien
    cambió el número a mano). En ese caso el conteo se da por agotado.
    """
    copies = [_read_trial_copy(p) for p in trial_paths(root)]
    valid = [c for c in copies if c is not None]
    existing = [p for p in trial_paths(root) if Path(p).exists()]
    if valid:
        best = max(valid, key=lambda c: c["count"])
        return {"count": best["count"], "salt": best["salt"], "tampered": False}
    if existing:
        return {"count": TRIAL_LIMIT, "salt": secrets.token_hex(16), "tampered": True}
    return {"count": 0, "salt": secrets.token_hex(16), "tampered": False}


def trial_remaining(root):
    if load_license(root) is not None:
        return None  # licencia activa: sin límite
    return max(0, TRIAL_LIMIT - read_trial(root)["count"])


def can_export(root):
    if load_license(root) is not None:
        return True
    return read_trial(root)["count"] < TRIAL_LIMIT


def record_export(root, n=1):
    """Cuenta n exportaciones correctas. Devuelve el conteo nuevo.

    Con licencia activa no toca el contador. Si una copia no se puede
    escribir (permisos), se escribe la otra y no se interrumpe nada.
    """
    if load_license(root) is not None:
        return None
    state = read_trial(root)
    new_count = min(state["count"] + max(0, int(n)), TRIAL_LIMIT)
    data = {"count": new_count, "salt": state["salt"],
            "chain": _chain(state["salt"], new_count)}
    for path in trial_paths(root):
        _atomic_write_json(path, data)
    return new_count


def status(root):
    """Estado para mostrar en la app."""
    lic = load_license(root)
    if lic is not None:
        return {"state": "licensed", "remaining": None, "email": lic["email"],
                "message": f"Licencia activa ({lic['email']}). Sin límite de clips."}
    remaining = trial_remaining(root)
    if remaining and remaining > 0:
        return {"state": "trial", "remaining": remaining, "email": None,
                "message": f"Prueba gratis: te quedan {remaining} de "
                           f"{TRIAL_LIMIT} clips. Activa tu licencia para seguir."}
    return {"state": "trial_ended", "remaining": 0, "email": None,
            "message": "Prueba terminada, introduce tu clave de licencia "
                       "para seguir generando clips."}
