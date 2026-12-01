from pathlib import Path
import os, subprocess, shutil, json, re, tempfile, sys
from urllib.parse import urlparse

# Audio/video sync: a constant offset between the two tracks is only
# perceptible above ~80 ms, and the old code tolerated up to 1.5 s and
# passed it through to every clip. Offsets above 1.5 s still mean the
# source timestamps are broken, not a simple delay.
SYNC_TOLERANCE = 0.08
SYNC_MAX = 1.5


def probe_streams(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                        'stream=codec_type,start_time', '-of', 'json', str(path)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode or p.stderr.strip():
        raise RuntimeError('No se pudo inspeccionar el archivo multimedia: ' + p.stderr[-600:])
    return json.loads(p.stdout)


def av_offset(path):
    """Audio start minus video start, in seconds.

    Positive means the audio content plays late relative to the video.
    Returns 0.0 when either stream is missing or the file cannot be
    probed, so a probe failure never blocks an export.
    """
    try:
        info = probe_streams(path)
    except Exception:
        return 0.0
    streams = info.get('streams', [])
    def timestamp(codec):
        for s in streams:
            if s.get('codec_type') == codec:
                try:
                    return float(s['start_time'])
                except (KeyError, ValueError, TypeError):
                    return None
        return None
    v, a = timestamp('video'), timestamp('audio')
    if v is None or a is None:
        return 0.0
    return a - v


def audio_correction_filter(offset):
    """FFmpeg audio filter that removes a constant A/V offset.

    Audio late: drop its first `offset` seconds. Audio early: pad the
    same amount of silence at the start. Returns '' when in tolerance.
    """
    if offset > SYNC_TOLERANCE:
        return f'atrim=start={offset:.3f},asetpts=PTS-STARTPTS'
    if offset < -SYNC_TOLERANCE:
        return f'adelay={int(round(-offset * 1000))}:all=1,asetpts=PTS-STARTPTS'
    return ''


def delay_filter(delay_ms):
    """Manual audio delay in milliseconds, for sources whose offset is
    baked into the samples and no timestamp can reveal it (the live
    stream itself arrives out of sync). Positive delays the audio —
    use it when voices are heard before the lips move; negative trims
    its start, for voices heard after. Returns '' when zero.
    """
    try:
        ms = int(delay_ms or 0)
    except (TypeError, ValueError):
        return ''
    if ms > 0:
        return f'adelay={ms}:all=1,asetpts=PTS-STARTPTS'
    if ms < 0:
        return f'atrim=start={-ms / 1000:.3f},asetpts=PTS-STARTPTS'
    return ''


# Per-clip sync (v2.0.47): the A/V offset of a live source is not
# constant — it drifts as the session goes on, so the first clips look
# fine and the later ones come out off. Measuring once per interval
# cannot see that drift, and re-measuring the same interval file
# returns the same number. The offset has to be measured where each
# clip actually sits, from the content itself (container start times
# are clean even when the samples are not).
CLIP_SYNC_MIN_WINDOW = 10.0   # seconds of clip needed for a reading
CLIP_SYNC_MAX = 0.6           # beyond this the reading is noise, not drift
CLIP_SYNC_MIN_CORR = 0.15     # lowest onset correlation worth trusting
CLIP_SYNC_AGREE = 0.2         # the two halves of the clip must agree within this


def measure_clip_offset(path, start, end, fps=10):
    """Content-based audio-minus-video offset around a clip position.

    Same sign convention as :func:`av_offset`: positive means the audio
    plays LATE relative to the video (fix with ``atrim``), negative
    means it plays EARLY, voices ahead of lips (fix with ``adelay``).
    Returns ``(offset, confidence)``; ``(None, 0.0)`` when the scene
    gives no reliable reading — too little speech or motion, or the two
    halves of the clip disagree. Correlates audio onsets with motion
    onsets in a 3x3 grid, per half of the window, and only trusts a
    reading both halves agree on.
    """
    try:
        import numpy as np
    except ImportError:
        return None, 0.0
    try:
        dur = float(end) - float(start)
        if dur < CLIP_SYNC_MIN_WINDOW:
            return None, 0.0
        p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', str(path),
                            '-t', str(dur), '-vn', '-ac', '1', '-ar', '16000',
                            '-f', 'f32le', '-'], capture_output=True)
        if p.returncode:
            return None, 0.0
        a = np.frombuffer(p.stdout, dtype=np.float32)
        win = 16000 // fps
        n = len(a) // win
        if n < int(CLIP_SYNC_MIN_WINDOW * fps):
            return None, 0.0
        a = a[:n * win].reshape(n, win)
        env = np.sqrt((a ** 2).mean(axis=1))
        env_on = np.maximum(0, np.diff(env, prepend=env[0]))
        if float(env_on.std()) < 1e-6:
            return None, 0.0
        p = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', str(path),
                            '-t', str(dur), '-vf', f'fps={fps},scale=216:384,format=gray',
                            '-f', 'rawvideo', '-'], capture_output=True)
        if p.returncode:
            return None, 0.0
        fr = np.frombuffer(p.stdout, dtype=np.uint8)
        nf = len(fr) // (216 * 384)
        nf = min(nf, n)
        if nf < int(CLIP_SYNC_MIN_WINDOW * fps):
            return None, 0.0
        fr = fr[:nf * 216 * 384].reshape(nf, 384, 216).astype(np.float32)
        # diff[i] is the change fr[i] -> fr[i+1], first visible at frame
        # i+1: shift it so motion[i] lines up with frame i, the same
        # frame the audio window i covers. Without this the motion
        # reads one frame (0.1 s) early and every reading is biased.
        diff = np.abs(np.diff(fr, axis=0))
        diff = np.concatenate([np.zeros((1, 384, 216), dtype=np.float32), diff], axis=0)
        cells = []
        for r in range(3):
            for c in range(3):
                cells.append(diff[:, r * 384 // 3:(r + 1) * 384 // 3,
                                  c * 216 // 3:(c + 1) * 216 // 3].mean(axis=(1, 2)))
        cells = np.array(cells)
        motion_on = np.maximum(0, np.diff(cells, axis=1, prepend=cells[:, :1]))
        T = min(len(env_on), motion_on.shape[1])

        def z(x):
            x = x - x.mean()
            s = x.std()
            return x / s if s > 1e-9 else x

        lags = np.arange(-1.0, 1.01, 0.1)

        def best_lag(e, m):
            best_c, best_l = -2.0, None
            for lag in lags:
                s = int(round(float(lag) * fps))
                if s >= 0:
                    ee, mm = e[s:], m[:len(m) - s] if s else m
                else:
                    ee, mm = e[:s], m[-s:]
                if len(ee) < 20:
                    continue
                cc = float(np.corrcoef(ee, mm)[0, 1])
                if cc > best_c:
                    best_c, best_l = cc, float(lag)
            return best_l, best_c

        half = T // 2
        readings = []
        for (i0, i1) in ((0, half), (half, T)):
            e = z(env_on[i0:i1])
            best = (-2.0, None)
            for ci in range(9):
                lag, corr = best_lag(e, z(motion_on[ci, i0:i1]))
                if corr > best[0]:
                    best = (corr, lag)
            if best[1] is None or best[0] < CLIP_SYNC_MIN_CORR:
                return None, 0.0
            readings.append(best)
        (c1, l1), (c2, l2) = readings
        if abs(l1 - l2) > CLIP_SYNC_AGREE:
            return None, 0.0
        off = (l1 + l2) / 2.0
        if abs(off) > CLIP_SYNC_MAX:
            return None, 0.0
        return float(off), float(min(c1, c2))
    except Exception:
        return None, 0.0


def normalize_sync(path):
    """Re-mux `path` in place so both tracks start together (stream copy).

    Delays the early track with `-itsoffset` on a second input of the
    same file; no re-encode, no quality loss. Returns the path unchanged
    when the offset is already within tolerance.
    """
    path = Path(path)
    offset = av_offset(path)
    if abs(offset) <= SYNC_TOLERANCE:
        return path
    if abs(offset) > SYNC_MAX:
        raise RuntimeError(f'Captura descartada: diferencia inicial entre pistas de {abs(offset):.2f} s. Reintenta la fuente.')
    fd, name = tempfile.mkstemp(prefix=path.stem + '-sync-', suffix=path.suffix, dir=path.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        delay = f'{abs(offset):.3f}'
        # Audio late -> delay the video; audio early -> delay the audio.
        video_in, audio_in = ('1', '0') if offset > 0 else ('0', '1')
        run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
             '-i', str(path), '-itsoffset', delay, '-i', str(path),
             '-map', f'{video_in}:v:0', '-map', f'{audio_in}:a:0',
             '-c', 'copy', '-avoid_negative_ts', 'make_zero', str(tmp)])
        fixed = av_offset(tmp)
        if abs(fixed) > 0.15:
            raise RuntimeError(f'No se pudo corregir el desfase audio/video ({fixed:+.2f} s).')
        os.replace(tmp, path)
        return path
    finally:
        tmp.unlink(missing_ok=True)


def resolve_source(url, height=720):
    host=(urlparse(url).hostname or "").lower()
    if host not in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "twitch.tv", "www.twitch.tv", "kick.com", "www.kick.com", "tiktok.com", "www.tiktok.com"):
        return [{"url":url}], False
    import yt_dlp
    options={"format":"b[protocol^=m3u8][height<=720]/bv[protocol^=m3u8][height<=720]+ba[protocol^=m3u8]/bv[height<=720]+ba/b[height<=720]/bv+ba/b", "noplaylist":True, "quiet":True, "no_color":True, "socket_timeout":20}
    options["format"]=options["format"].replace("720",str(height))
    with yt_dlp.YoutubeDL(options) as ydl:
        info=ydl.extract_info(url, download=False)
    formats=info.get("requested_formats") or [info] if info else []
    if not formats or any(not f.get("url") for f in formats):
        raise ValueError("No se encontraron fuentes de audio y video accesibles.")
    return formats, len(formats)==2

def identify_source(url, choice='Detectar automáticamente'):
    host=(urlparse(url).hostname or '').lower()
    if choice=='Directo': return 'live','Transmisión en vivo'
    if host not in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be','twitch.tv','www.twitch.tv','kick.com','www.kick.com','tiktok.com','www.tiktok.com'):
        if choice=='Video publicado': raise ValueError('Los videos publicados se admiten actualmente desde YouTube.')
        if urlparse(url).scheme in ('rtmp','rtmps') or urlparse(url).path.lower().endswith('.m3u8'): return 'live','Transmisión en vivo'
        raise ValueError('Fuente no reconocida. Para una URL multimedia directa selecciona Directo.')
    import yt_dlp
    with yt_dlp.YoutubeDL({'quiet':True,'no_color':True,'noplaylist':True,'socket_timeout':20,'ignore_no_formats_error':True}) as ydl:
        info=ydl.extract_info(url,download=False)
    if not info or info.get('_type') in ('playlist','multi_video'): raise ValueError('Selecciona un solo video o directo.')
    if info.get('live_status') in ('is_upcoming','post_live'): raise ValueError('La transmisión todavía no está disponible para procesar.')
    live=info.get('is_live') or info.get('live_status')=='is_live'
    if live and choice=='Video publicado': raise ValueError('Este video está en directo.')
    if not live and host not in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be'): raise ValueError('Los videos publicados se admiten actualmente desde YouTube.')
    return ('live' if live else 'video'),str(info.get('title') or 'Video')

def download_youtube_video(url, target_dir, height=720, progress=None):
    """Download one authorized, completed YouTube video with synchronized muxing."""
    import yt_dlp
    host=(urlparse(url).hostname or '').lower()
    if urlparse(url).scheme!='https' or host not in ('youtube.com','www.youtube.com','m.youtube.com','youtu.be'):
        raise ValueError('Introduce un enlace HTTPS de un video publicado en YouTube.')
    folder=Path(target_dir).resolve()
    def hook(d):
        if shutil.disk_usage(folder).free < 5*1024**3:
            raise RuntimeError('Descarga detenida: quedan menos de 5 GB libres.')
        if progress and d.get('status')=='finished': progress('Pista descargada; preparando archivo multimedia')
    options={'format':f'b[height<={height}]/bv[height<={height}]+ba/best',
             'noplaylist':True,'quiet':True,'no_color':True,'socket_timeout':30,
             'outtmpl':str(folder/'youtube_source.%(ext)s'), 'merge_output_format':'mkv',
             'progress_hooks':[hook], 'retries':3}
    with yt_dlp.YoutubeDL(options) as ydl:
        info=ydl.extract_info(url,download=False)
        if not info or info.get('_type') in ('playlist','multi_video') or info.get('live_status') in ('is_live','is_upcoming','post_live') or info.get('is_live'):
            raise ValueError('Selecciona un video publicado y disponible; para directos utiliza el monitor.')
        if shutil.disk_usage(folder).free < 5*1024**3:
            raise RuntimeError('Se necesitan al menos 5 GB libres para comenzar.')
        if progress: progress('Descargando video publicado (puede tardar según su duración)')
        ydl.download([url])
    files=[p for p in folder.glob('youtube_source.*') if p.suffix.lower() in ('.mp4','.mkv','.webm','.mov') and p.name.count('.')==1]
    if len(files)!=1: raise RuntimeError('No se encontró un archivo multimedia final único.')
    result=files[0]
    duration=float(info.get('duration') or 0)
    if duration>0: validate_capture(result,duration)
    normalize_sync(result)
    return result, str(info.get('title') or 'Video de YouTube')

def capture_source(url, seconds, target, height=720):
    target=Path(target)
    staging=target.with_name(target.stem+'.partial.mkv')
    errors=[]
    for attempt in range(2):
        staging.unlink(missing_ok=True)
        try:
            formats, separate=resolve_source(url,height)
            args=['ffmpeg','-hide_banner','-loglevel','error','-y']
            # First retain the shared clock; retry with normal FFmpeg input timing
            # if the source clock results in an empty or incomplete capture.
            if separate and attempt==0: args+=['-copyts','-start_at_zero']
            for idx,f in enumerate(formats):
                if f.get('protocol','').startswith('m3u8'): args+=['-live_start_index','-3']
                if separate and idx==1 and attempt==0: args+=['-isync','0']
                args+=['-fflags','+genpts+discardcorrupt','-rw_timeout','15000000']
                headers=f.get('http_headers') or {}
                if headers and f['url'].startswith(('https://','http://')):
                    args+=['-headers',''.join(f'{k}: {v}\r\n' for k,v in headers.items() if '\n' not in str(v) and '\r' not in str(v))]
                args+=['-i',f['url']]
            args+=['-t',str(seconds),'-map','0:v:0','-map','1:a:0' if separate else '0:a:0','-c:v','copy','-c:a','aac','-ar','48000','-af','aresample=async=1000','-avoid_negative_ts','make_zero',str(staging)]
            run(args)
            validate_capture(staging,seconds)
            # A constant A/V offset from the source (separate DASH/HLS
            # tracks often start at different timestamps) is corrected
            # here, once per interval, instead of being baked into
            # every clip exported from it.
            normalize_sync(staging)
            staging.replace(target)
            return
        except Exception as exc:
            from interval_diagnostics import access_restricted
            if access_restricted(exc): raise
            errors.append(str(exc)[-600:])
        finally:
            staging.unlink(missing_ok=True)
    raise RuntimeError('No se pudo completar una captura válida tras dos intentos. No se generarán clips de archivos dañados. '+errors[-1])

def validate_capture(path, requested):
    path=Path(path)
    if not path.is_file() or path.stat().st_size<4096:
        raise RuntimeError('Captura vacía o demasiado pequeña.')
    probe=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,start_time:format=duration','-of','json',str(path)],capture_output=True,text=True,encoding='utf-8',errors='replace')
    if probe.returncode or probe.stderr.strip():
        raise RuntimeError('Archivo multimedia incompleto o dañado: '+probe.stderr[-600:])
    info=json.loads(probe.stdout)
    streams=info.get('streams',[])
    v=next((x for x in streams if x.get('codec_type')=='video'),None)
    a=next((x for x in streams if x.get('codec_type')=='audio'),None)
    if v is None or a is None: raise RuntimeError('Captura incompleta: falta audio o video.')
    def timestamp(x):
        try: return float(x['start_time'])
        except (KeyError,ValueError,TypeError): return None
    vt,at=timestamp(v),timestamp(a)
    if vt is not None and at is not None and abs(vt-at)>1.5:
        raise RuntimeError(f'Captura descartada: diferencia inicial entre pistas de {abs(vt-at):.2f} s. Reintenta la fuente.')
    info['av_offset'] = (at - vt) if vt is not None and at is not None else 0.0
    duration=float(info.get('format',{}).get('duration',0))
    if duration<min(requested*0.8, max(1,requested-5)):
        raise RuntimeError(f'Captura incompleta ({duration:.1f} s de {requested} s).')
    return info

from faster_whisper import WhisperModel

def _resolve_root():
    """Carpeta de la app.

    - Congelado (.exe, PyInstaller): la carpeta del ejecutable, donde
      viven clips y preferencias. En one-file _MEIPASS es
      temporal y NO sirve para archivos que deben persistir.
    - Desarrollo: la carpeta de este archivo.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _prepend_bundled_ffmpeg():
    """Si el .exe trae ffmpeg/ffprobe empaquetados, ponerlos en el PATH
    para que shutil.which y los subprocess los encuentren sin instalar
    nada más. En desarrollo no hace nada."""
    if not getattr(sys, "frozen", False):
        return
    candidates = [ROOT]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass))
    for folder in candidates:
        if (folder / "ffmpeg.exe").is_file() or (folder / "ffmpeg").is_file():
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
            return


ROOT = _resolve_root()
_prepend_bundled_ffmpeg()
OUT=ROOT/'clips'; OUT.mkdir(exist_ok=True)

def run(args):
    p=subprocess.run([str(x) for x in args],capture_output=True,text=True,encoding='utf-8',errors='replace')
    if p.returncode: raise RuntimeError(p.stderr[-3000:])
    return p.stdout

def model(size, threads=2): return WhisperModel(size,device='cpu',compute_type='int8',cpu_threads=threads,num_workers=1)

def stamp(t):
    cs=round(max(0,t)*100); h,cs=divmod(cs,360000); m,cs=divmod(cs,6000); s,cs=divmod(cs,100)
    return f'{h}:{m:02}:{s:02}.{cs:02}'

def ass_file(segs,c,path,w,h,style="Palabra activa", subtitle_size=140):
    vertical=h>w
    font=max(20,round(min(w,h)*(0.078 if style=="Minimalista" else 0.092)*subtitle_size/100))
    margin=max(20,round(w*0.065))
    # MarginV keeps subtitles above the bottom UI zone where Facebook
    # puts the description and action buttons (about the bottom 20%).
    lines=['[Script Info]','ScriptType: v4.00+',f'PlayResX: {w}',f'PlayResY: {h}','[V4+ Styles]','Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',f'Style: Default,Arial,{font},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,1,2,{margin},{margin},{400 if vertical else 90},1','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    # Yellow, high-contrast subtitles: the word-by-word style and the
    # Amarillo style both use yellow as the primary colour.
    if style in ('Amarillo','Palabra activa'): lines=[x.replace('&H00FFFFFF','&H0000FFFF') if x.startswith('Style:') else x for x in lines]
    if style=='Minimalista': lines=[x.replace(',1,5,1,2,',',1,3,0,2,') if x.startswith('Style:') else x for x in lines]
    for s in segs:
        if style=='Palabra activa' and s.get('words'):
            for word in s['words']:
                a=max(word['start'],c['start']); b=min(word['end'],c['end'])
                if b>a:
                    clean=word['text'].replace(chr(92),'').replace('{','').replace('}','')
                    lines.append(f'Dialogue: 0,{stamp(a-c["start"])},{stamp(b-c["start"])},Default,,0,0,0,,'+clean)
            continue
        if s.get('words'):
            words=s['words']
            for i in range(0,len(words),4):
                group=words[i:i+4]; a=max(group[0]['start'],c['start']); b=min(group[-1]['end'],c['end'])
                if b<=a: continue
                clean=' '.join(w['text'] for w in group).replace(chr(92),'').replace('{','').replace('}','')
                lines.append(f'Dialogue: 0,{stamp(a-c["start"])},{stamp(b-c["start"])},Default,,0,0,0,,'+clean)
            continue
        a=max(s['start'],c['start']); b=min(s['end'],c['end'])
        if b<=a: continue
        ws=s['text'].split(); chunks=[' '.join(ws[i:i+4]) for i in range(0,len(ws),4)]
        for i,chunk in enumerate(chunks):
            t=a+(b-a)*i/len(chunks); u=a+(b-a)*(i+1)/len(chunks)
            chunk=chunk.replace('\\','').replace('{','').replace('}','')
            lines.append(f'Dialogue: 0,{stamp(t-c["start"])},{stamp(u-c["start"])},Default,,0,0,0,,'+chunk)
    path.write_text('\n'.join(lines),encoding='utf-8-sig')

