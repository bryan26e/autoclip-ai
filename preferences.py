"""Local preferences, independent of the running monitor's immutable launch config."""
import json, os, tempfile, time
from pathlib import Path

DEFAULTS=dict(lo=60,hi=120,subs=True,crop=True,profiles=['Facebook Reels','TikTok'],style='Clásico',subtitle_size=100,watermark='',subtitle_language='auto',live_limit=1,live_fast=True,logo_path='',logo_size=20,logo_opacity=100,logo_x=95,logo_y=5,livemin=3,discover_minutes=3,discover_enabled=True,discover_interval=120,published_count=3,published_duration=60,published_fast=True,audio_delay_ms=0,titles_from_audio=True,trim_silence=True,complete_idea=True,per_clip_sync=True)

def read_preferences(path):
    try:
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        return {**DEFAULTS,**{k:v for k,v in data.items() if k in DEFAULTS}} if isinstance(data,dict) else dict(DEFAULTS)
    except (OSError,ValueError): return dict(DEFAULTS)

def save_preferences(path, values):
    path=Path(path); data={k:values.get(k,v) for k,v in DEFAULTS.items()}
    if path.exists() and read_preferences(path)==data: return
    fd,name=tempfile.mkstemp(prefix='.preferences-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2)
        for attempt in range(5):
            try: os.replace(name,path); break
            except PermissionError:
                if attempt==4: raise
                time.sleep(.05)
    finally: Path(name).unlink(missing_ok=True)

def capture_config(base,path):
    """Snapshot only editable preferences, never URL or source identity."""
    if not Path(path).exists(): return dict(base)
    p=read_preferences(path)
    result=dict(base)
    for k in DEFAULTS:
        if not k.startswith('published_') and k not in ('livemin','discover_minutes','discover_enabled','discover_interval'): result[k]=p[k]
    # An empty destination selection is not a valid export configuration.
    if not result['profiles']: result['profiles']=list(base['profiles'])
    result['minutes']=p['discover_minutes' if base.get('interval_origin')=='favorite' else 'livemin']
    return result
