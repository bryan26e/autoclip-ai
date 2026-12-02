"""Process lifecycle helpers; independent of multimedia processing."""
import json, subprocess, sys, tempfile, time, os
from pathlib import Path

def atomic_write(path,data):
    path=Path(path)
    fd,name=tempfile.mkstemp(prefix=path.name+'.',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2)
        for attempt in range(20):
            try: os.replace(name,path); break
            except PermissionError:
                if attempt==19: raise
                time.sleep(.1)
    finally: Path(name).unlink(missing_ok=True)

def child_command(root, mode, config_path, extra_args=()):
    """Comando para lanzar un proceso hijo (monitor o video publicado).

    - Congelado (.exe): el ejecutable se reinvoca a sí mismo con
      --worker o --published-worker; launcher.py hace el resto. Los
      .py no existen como archivos en el .exe, así que no se pueden
      lanzar directamente.
    - Desarrollo: el mismo Python ejecuta el .py correspondiente.
    """
    if getattr(sys, "frozen", False):
        return [sys.executable, mode, str(config_path)]
    script = "worker.py" if mode == "--worker" else "published_worker.py"
    return [sys.executable, *extra_args, str(Path(root) / script), str(config_path)]


def active(r):
    return r.get('proc') is not None and r['proc'].poll() is None

def monitor_status(r,path):
    try: d=json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError): d={}
    if not active(r):
        proc=r.get('proc'); code=proc.poll() if proc is not None else None
        if d.get('running') or code not in (None,0):
            d.update(running=False,capture='Detenido',analysis='Finalizado',error='El monitor terminó antes de completar la sesión.',exit_code=code)
        if r.get('log') is not None:
            r['log'].close(); r['log']=None
    return d

def start_monitor(r,root,state,stop,config):
    if active(r) or r.get('published_busy'): return False
    if r.get('log') is not None: r['log'].close(); r['log']=None
    r['proc']=None
    try:
        stop.unlink(missing_ok=True)
        # Arranque manual nuevo: los contadores acumulados de ciclos
        # anteriores (reinicio limpio v2.2.3) se borran, empiezan en 0.
        (root/'monitor_totals.json').unlink(missing_ok=True)
        atomic_write(root/'monitor_config.json',config)
        atomic_write(state,dict(running=True,capture='Iniciando',analysis='Pendiente',clips=0,captured=0))
        r['log']=open(root/'monitor.log','a',encoding='utf-8')
        r['proc']=subprocess.Popen(child_command(root, "--worker", root/'monitor_config.json'),cwd=root,stdout=r['log'],stderr=subprocess.STDOUT)
        return True
    except Exception:
        if r.get('log') is not None: r['log'].close(); r['log']=None
        atomic_write(state,dict(running=False,capture='Detenido',analysis='Finalizado',error='No se pudo iniciar el proceso del monitor.',clips=0,captured=0))
        raise

def published_job(r,root,config,on_stage):
    if active(r) or r.get('published_busy'): raise RuntimeError('Otro trabajo está activo.')
    r['published_busy']=True
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'job.json'; atomic_write(path,config)
            with open(root/'published.log','a',encoding='utf-8') as log:
                with subprocess.Popen(child_command(root, "--published-worker", path, extra_args=("-u",)),cwd=root,stdout=subprocess.PIPE,stderr=log,stdin=subprocess.DEVNULL,text=True,encoding='utf-8',errors='replace') as child:
                    result=None
                    try:
                        for line in child.stdout:
                            try: event=json.loads(line)
                            except ValueError: continue
                            if not isinstance(event,dict): continue
                            if 'stage' in event: on_stage(event['stage'])
                            if 'result' in event: result=event['result']
                        code=child.wait()
                        if code or result is None: raise RuntimeError('El procesamiento publicado no terminó correctamente. Revisa published.log.')
                        return result
                    finally:
                        if child.poll() is None: child.terminate(); child.wait()
    finally: r['published_busy']=False
