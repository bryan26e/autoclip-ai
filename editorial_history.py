"""Update publication metadata only; never rewrite video or producer metadata."""
import hashlib, json, os, tempfile, subprocess
from pathlib import Path
from editorial import editorial, VERSION

def pending(m):
    return m.get("editorial_status") != "ready" or not m.get("hashtags")

def present(m):
    if m.get("editorial_status") == "manual": return m
    if not pending(m) and m.get("editorial_version") == VERSION: return m
    result=editorial(dict(m))
    return result
FIELDS={'title','hashtags','description','editorial_version','editorial_status','classification','text'}
def sidecar(f,m):
    identity=json.dumps([m.get('start'),m.get('end')],ensure_ascii=False)
    return f.parent/('editorial-'+hashlib.sha256(identity.encode()).hexdigest()[:20]+'.json')
def overlay(f,m):
    try:
        data=json.loads(sidecar(f,m).read_text(encoding='utf-8'))
        return present(dict(m,**{k:v for k,v in data.items() if k in FIELDS}))
    except (OSError,ValueError,TypeError): return present(m)

def save(f,m,data):
    path=sidecar(f,m); tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False,suffix='.tmp') as h:
            tmp=Path(h.name); json.dump({k:v for k,v in data.items() if k in FIELDS},h,ensure_ascii=False)
        os.replace(tmp,path)
    finally:
        if tmp: tmp.unlink(missing_ok=True)

def refresh(rows, recover_audio=False, language='auto', progress=lambda *a:None, recognize_audio=None):
    groups={}
    for f,m,k in rows: groups.setdefault(sidecar(f,m),[]).append((f,m,k))
    done=missing=errors=0; used=set()
    for i,group in enumerate(groups.values()):
        f,m,_=group[0]; progress(i,len(groups))
        try:
            text=max((str(x.get('text') or '') for _,x,_ in group),key=len)
            updated=editorial({'text':text},used=used)
            if updated['editorial_status']!='ready' and recover_audio and recognize_audio:
                text=recognize_audio(f,language)
                updated=editorial({'text':text},used=used)
            if updated['editorial_status']!='ready':
                save(f,m,updated); missing+=1; continue
            save(f,m,updated); done+=1
        except Exception: errors+=1
    progress(len(groups),len(groups))
    return done,missing,errors

def audio_reader():
    from engine import model
    whisper=None
    def read(f,lang):
        nonlocal whisper
        with tempfile.TemporaryDirectory() as tmp:
            wav=Path(tmp)/'audio.wav'
            subprocess.run(['ffmpeg','-v','error','-y','-i',str(f),'-vn','-ac','1','-ar','16000',str(wav)],check=True,capture_output=True,timeout=180)
            if whisper is None: whisper=model('base',1)
            # Editorial-only recognition: no word timestamps required; do not change subtitle pipeline.
            segments,info=whisper.transcribe(str(wav),language=None if lang=='auto' else lang,task='transcribe',beam_size=5,vad_filter=True,condition_on_previous_text=False)
            return ' '.join(seg.text.strip() for seg in segments if seg.avg_logprob>=-1.0 and seg.no_speech_prob<.65 and seg.compression_ratio<=2.4)
    return read
