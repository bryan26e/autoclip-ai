"""Safe interval diagnostics; never log signed source URLs or headers."""
import re
from datetime import datetime

def access_restricted(error):
    s=str(error).lower()
    return any(x in s for x in ("429", "too many requests", "sign in to confirm", "not a bot", "http error 403", "http error 401"))

def classify(error):
    s=str(error).lower()
    if any(x in s for x in ("429", "too many requests")): return "Límite de solicitudes de la fuente (429)"
    if any(x in s for x in ('403','401','forbidden','unauthorized','sign in','bot')): return 'Acceso a la fuente rechazado'
    if any(x in s for x in ('no space left','disk full','winerror 112')): return 'Espacio insuficiente en disco'
    if any(x in s for x in ('difference','diferencia inicial')): return 'Diferencia temporal entre pistas'
    if any(x in s for x in ('captura incompleta','captura vacía','falta audio','too small')): return 'Contenido recibido incompleto'
    if any(x in s for x in ('invalid data','incomplete','dañado','error opening input','http error')): return 'Fuente multimedia no válida o interrumpida'
    if any(x in s for x in ('timed out','timeout','connection','conexión')): return 'Conexión interrumpida o agotada'
    if any(x in s for x in ('permission','access denied','winerror 5')): return 'Permisos de archivo insuficientes'
    if any(x in s for x in ('memory','alloc','memoria')): return 'Memoria insuficiente'
    return 'Error de procesamiento multimedia'

def safe_detail(error):
    s=str(error)
    # Strip complete URL-bearing lines and credential-like headers, including signed media paths.
    lines=[]
    for line in s.splitlines():
        if re.search(r'https?://|rtmps?://|authorization|cookie|bearer|signature|[?&](?:sig|token|key)=',line,re.I):
            lines.append('[detalle de red omitido]')
        else:
            lines.append(line)
    return '\n'.join(lines)[-3000:]

def report(stage,error,step=''):
    import traceback
    category=classify(error)
    detail=safe_detail(error)
    frames=traceback.extract_tb(error.__traceback__) if error.__traceback__ else []
    location=' > '.join(f'{__import__("os").path.basename(f.filename)}:{f.lineno}:{f.name}' for f in frames[-5:])
    print(f'{datetime.now().isoformat(timespec="seconds")} | {stage} | {category} | {type(error).__name__} | {safe_detail(step)} | {location}\n{detail}',flush=True)
    return f'{stage}: {category}'

def safe_unlink(path):
    import time
    for attempt in range(5):
        try: path.unlink(missing_ok=True); return
        except PermissionError as e:
            if attempt==4: report('Limpieza temporal',e); return
            time.sleep(.1)

def effective_minutes(minutes,lo):
    import math
    return max(int(minutes),math.ceil(float(lo)/60))
