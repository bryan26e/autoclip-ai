from preferences import capture_config
from smart import scan, events, resources, trim_silence, peak_start, complete_idea, MODES
import datetime
import argparse, json, os, sys, time, tempfile, uuid, re, subprocess, threading, queue, hashlib
from pathlib import Path
from studio import expire_clips, best_frame_time
from engine import ROOT, OUT, capture_source, run, model, ass_file, av_offset, audio_correction_filter, delay_filter, measure_clip_offset, SYNC_TOLERANCE
STATE=ROOT/'monitor_state.json'; STOP=ROOT/'monitor.stop'
TOTALS=ROOT/'monitor_totals.json'
# Reinicio limpio (v2.2.3): el desfase crece con la sesión — los 2
# primeros intervalos/clips salen bien y los demás se desincronizan.
# Cada ciclo captura/procesa 2 y luego para, descansa y arranca de
# nuevo como recién iniciado (proceso nuevo, modelo de voz nuevo,
# medición de desfase nueva). Los contadores de clips/capturas se
# guardan en disco antes del reinicio y se retoman al arrancar.
CLEAN_RESTART_EVERY=2
CLEAN_RESTART_PAUSE_S=10
CLEAN_RESTART_CLIP_PAUSE_S=5

def load_totals(root=ROOT):
    """Clips y capturas acumulados de ciclos anteriores (0, 0) si no hay."""
    try:
        d=json.loads((Path(root)/'monitor_totals.json').read_text(encoding='utf-8'))
        return int(d.get('clips',0)), int(d.get('captured',0))
    except (OSError,ValueError,TypeError,AttributeError):
        return 0,0

def save_totals(root, clips, captured):
    try: atomic(Path(root)/'monitor_totals.json',{'clips':int(clips),'captured':int(captured)})
    except OSError: pass

def clean_restart_due(count, remaining):
    """True cuando toca el reinicio limpio: cada 2 y aún queda trabajo."""
    return count>0 and count%CLEAN_RESTART_EVERY==0 and remaining>0

def restart_command(root=ROOT):
    """Comando que relanza el monitor con su misma configuración."""
    config=Path(root)/'monitor_config.json'
    if getattr(sys,'frozen',False):
        return [sys.executable,'--worker',str(config)]
    return [sys.executable,str(Path(__file__).resolve()),str(config)]

def fresh_restart(root=ROOT, pause=CLEAN_RESTART_PAUSE_S, _sleep=time.sleep, _exec=os.execv):
    """Pausa y reemplaza este proceso por uno nuevo (nunca vuelve).

    Si el usuario pidió detener el monitor durante la pausa, no se
    reinicia: se vuelve sin hacer nada y el monitor termina normal.
    """
    _sleep(pause)
    if (Path(root)/'monitor.stop').exists(): return
    argv=restart_command(root)
    _exec(argv[0],argv)
PROFILES={'Facebook Reels':(1080,1920),'Instagram Reels':(1080,1920),'Instagram Feed':(1080,1350),'TikTok':(1080,1920),'X vertical':(1080,1920),'X horizontal':(1920,1080)}

def atomic(path,data):
    from session_control import atomic_write
    atomic_write(path,data)
from functools import lru_cache
@lru_cache(maxsize=1)
def lazy_model(size,threads): return model(size,threads)

def process(video, cfg, whisper, seen, status, language_state=None, spans=None):
    """Export the selected moments of one interval.

    `spans` is a shared list of (start, end) epoch seconds of clips
    already exported from earlier intervals. Picks that mostly repeat
    one are skipped, so a moment carried over an interval boundary by
    the tail overlap is exported once, not twice.
    """
    from subtitles import recognize
    if language_state is None: language_state={}
    whisper_was_none = whisper is None
    # v2.2.0-open: código abierto, gratis y sin límite. La licencia
    # de pago y la prueba de 3 clips de la v2.1.0 están desactivadas:
    # nada aquí comprueba licencias (license.py es legacy sin uso).
    expire_clips()
    total=float(run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',video]).strip())
    # Defence in depth: the source may carry a constant A/V offset
    # (capture/download already normalise it, but a file that arrived
    # any other way must not pass it on to the clips). The correction
    # is measured once per source and applied to the export and to the
    # Whisper excerpt, so subtitles stay aligned with the fixed audio.
    offset=av_offset(video)
    correction=audio_correction_filter(offset)
    manual=delay_filter(cfg.get('audio_delay_ms',0))
    parts=[p for p in (manual,correction) if p]
    audio_af=','.join(parts)+',aresample=async=1' if parts else 'aresample=async=1'
    # Export only: normalize loudness to -14 LUFS so every clip sounds
    # equally loud on a phone. The Whisper excerpt keeps audio_af so
    # transcription is unaffected.
    export_af = audio_af + ',loudnorm=I=-14:TP=-1.5:LRA=11'
    if manual: status(f'Ajuste manual de audio de {int(cfg.get("audio_delay_ms",0))} ms')
    if abs(offset)>0.08: status(f'Corrigiendo desfase audio/video de {offset:+.2f} s')
    status('Analizando señales audiovisuales'); signals=scan(video,total,cfg) if cfg.get('smart',True) else None
    if cfg.get('published'):
        from published import choose_windows
        visual=choose_windows(signals if signals else scan(video,total,cfg),total,cfg['limit'],cfg['lo'])
    else:
        visual=events(signals,total,cfg) if signals else []
    # Analyze only selected windows. Never transcribe the entire source.
    picks=visual
    if cfg.get('live_fast') and cfg.get('size')=='auto':
        cfg=dict(cfg,size='base')
    if cfg.get('size')=='auto':
        import psutil
        available=psutil.virtual_memory().available / 1024**3
        cfg=dict(cfg,size='small' if available>=4 else 'base')
    if not cfg.get('published') and not cfg.get('smart',True):
        picks=events(scan(video,total,cfg),total,cfg)
    for c in picks:
        m=c.get('metrics',{}); motion=m.get('Movimiento',0); sustained=m.get('Actividad sostenida',0)
        # Describe observable visual signals, never quote speech or invent an activity.
        if motion>=40 and sustained>=45:
            title='Movimiento intenso y sostenido en la escena'
        elif motion>=25:
            title='La escena cobra movimiento'
        elif motion>=15:
            title='Cambios de movimiento durante la escena'
        else:
            title='Escena con poca actividad visual'
        c.update(title=title, hashtags='#Movimiento #Escena #Clips' if motion>=15 else '#Escena #Clips', description='Selección basada en movimiento visual. Revisa la actividad concreta antes de publicar.',classification='Señales visuales; actividad específica no identificada')
    if not cfg.get('published'):
        picks=sorted((c for c in picks if c['score']>=cfg['threshold']),key=lambda c:c['score'],reverse=True)
    # Trim dead air at the edges, so the clip starts on the action and
    # does not drag at the end. Runs before dedup so the spans below
    # describe the clip that is actually exported.
    if cfg.get('trim_silence', True) and signals:
        for c in picks:
            ns, ne = trim_silence(c, signals)
            if (ns, ne) != (c['start'], c['end']):
                status(f'Silencios recortados: clip de {c["end"]-c["start"]:.0f} s a {ne-ns:.0f} s')
                c['start'], c['end'] = ns, ne
    # Start on the peak: the clip opens at its highest-energy second,
    # and when the best frame of that moment is within 2 s, it opens
    # on that frame, so the first frame is the best frame.
    if signals:
        for c in picks:
            ns = peak_start(c, signals)
            bt = best_frame_time(video, ns, c['end'])
            if bt is not None and ns <= bt <= ns + 2 and c['end'] - bt >= 15:
                ns = bt
            if ns != c['start']:
                status(f'Inicio en el pico de energía ({c["start"]:.0f} s → {ns:.0f} s)')
                c['start'] = ns
    # Cross-interval dedup: absolute time of each pick, from the
    # interval's capture start. A pick mostly inside an already
    # exported span is a repeat, not a new moment.
    base_time=None
    if spans is not None:
        try: base_time=datetime.datetime.fromisoformat(str(cfg.get('captured_at','')))
        except ValueError: base_time=None
    if base_time is not None and spans:
        kept=[]
        for c in picks:
            s=base_time+datetime.timedelta(seconds=c['start']); e=base_time+datetime.timedelta(seconds=c['end'])
            pick_len=e.timestamp()-s.timestamp()
            duplicate=False
            for a,b in spans:
                inter=max(0.0,min(e.timestamp(),b)-max(s.timestamp(),a))
                # Same 25% rule as the within-run dedup below: a pick
                # that mostly repeats an exported clip is the same
                # moment, not a new one.
                if inter>0.25*min(pick_len,b-a):
                    duplicate=True; break
            if not duplicate: kept.append(c)
        picks=kept
    job=OUT/uuid.uuid4().hex[:10]; results=[]; count=0
    accepted=[]
    used_titles=set()
    for idx, c in enumerate(picks):
        if any(max(0,min(c['end'],x['end'])-max(c['start'],x['start']))>0.25*min(c['end']-c['start'],x['end']-x['start']) for x in accepted): continue
        if count>=cfg['limit']: break
        # Per-clip sync (v2.0.47): the offset drifts during a live
        # session, so measure it where this clip sits instead of
        # trusting the interval's single reading. The same correction
        # goes to the Whisper excerpt and to the export, so subtitles
        # stay aligned with the fixed audio. When the measurement is
        # not confident the clip keeps the interval correction only.
        clip_audio_af, clip_export_af = audio_af, export_af
        if cfg.get('per_clip_sync', True):
            clip_offset, _conf = measure_clip_offset(video, c['start'], c['end'])
            if clip_offset is not None and abs(clip_offset) > SYNC_TOLERANCE:
                clip_filter = audio_correction_filter(clip_offset)
                if clip_filter:
                    parts = [p for p in (manual, correction, clip_filter) if p]
                    clip_audio_af = ','.join(parts) + ',aresample=async=1'
                    clip_export_af = clip_audio_af + ',loudnorm=I=-14:TP=-1.5:LRA=11'
                    status(f'Desfase del clip: {clip_offset:+.2f} s; corrigiendo')
        segs=[]
        if cfg.get('subs') or cfg.get('titles_from_audio', True):
            status('Analizando audio del fragmento seleccionado')
            # Transcribe a little beyond the pick so the idea's real
            # edges are visible: a phrase that starts before the cut
            # or ends after it. Subtitles and the title only use what
            # lands inside the final clip.
            pad_back = 5.0 if cfg.get('complete_idea', True) else 0.0
            pad_fwd = 15.0 if cfg.get('complete_idea', True) else 0.0
            ex_start = max(0.0, c['start'] - pad_back)
            ex_end = min(total, c['end'] + pad_fwd)
            with tempfile.TemporaryDirectory() as temp:
                wav=Path(temp)/'excerpt.wav'
                try:
                    run(['ffmpeg','-v','error','-y','-ss',ex_start,'-i',video,'-t',ex_end-ex_start,'-vn','-ac','1','-ar','16000','-af',clip_audio_af,wav])
                    if whisper is None: whisper=lazy_model(cfg['size'],MODES[cfg.get('performance','Inteligente')][2])
                    rows,lang,confidence,warning=recognize(whisper,wav,language_state,cfg.get('subtitle_language','auto'))
                    c.update(subtitle_language=lang,subtitle_model=cfg['size'],subtitle_language_confidence=confidence)
                    if warning: c['audio_warning']=warning; status(warning)
                    base=ex_start; segs=[dict(start=x['start']+base,end=x['end']+base,text=x['text'],words=[dict(start=w['start']+base,end=w['end']+base,text=w['text']) for w in x['words']]) for x in rows]
                except Exception as e: c['audio_warning']=str(e)[:150]; status('No se pudieron generar subtítulos: '+str(e)[:120])
            # Snap the edges to the whole idea: finish the phrase (or
            # the action) instead of cutting it at a fixed second.
            if cfg.get('complete_idea', True) and signals:
                ns, ne = complete_idea(c, segs, signals, total)
                if (ns, ne) != (c['start'], c['end']):
                    status(f'Idea completa: clip de {c["end"]-c["start"]:.0f} s a {ne-ns:.0f} s')
                    c['start'], c['end'] = ns, ne
            c['text']=' '.join(x['text'] for x in segs if x['end'] > c['start'] and x['start'] < c['end'])
        elif cfg.get('complete_idea', True) and signals:
            # No transcription: complete the idea from the signals alone.
            ns, ne = complete_idea(c, [], signals, total)
            if (ns, ne) != (c['start'], c['end']):
                status(f'Idea completa: clip de {c["end"]-c["start"]:.0f} s a {ne-ns:.0f} s')
                c['start'], c['end'] = ns, ne
        words=set(re.findall(r'\w+',c['text'].lower())); fingerprint=hashlib.sha256(' '.join(re.findall(r'\w+',c['text'].lower())).encode()).hexdigest()
        if not cfg.get('published') and words and (fingerprint in seen or any(len(words & old)/max(1,len(words | old))>.85 for old in seen.values())): continue
        # Title from what happens in this clip, computed before the
        # export so it can be used for the file name. Falls back to
        # the motion title.
        try:
            from moment import describe_moment
            describe_moment(c, signals, cfg.get('source_label',''),
                            used_titles, rank=len(accepted),
                            live=not cfg.get('published'))
        except Exception:
            pass
        job.mkdir(exist_ok=True); status('Renderizando '+c['title'][:60]); exports={}
        publication=None
        with tempfile.TemporaryDirectory() as tmp:
            td=Path(tmp)
            for profile in cfg['profiles']:
                w,h=PROFILES[profile]; key=f'{w}x{h}'
                if key not in exports:
                    slug=re.sub(r'[^\w -]','',c['title']).strip().replace(' ','_')[:70] or 'Momento'; output=job/f'{slug}_{uuid.uuid4().hex[:6]}_{key}.mp4'
                    vf=f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}' if cfg['crop'] else f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2'
                    if cfg['subs']: ass_file(segs,c,td/'captions.ass',w,h,cfg.get('style','Palabra activa'),cfg.get('subtitle_size',140)); vf+=',ass=captions.ass'
                    if cfg.get('watermark'):
                        (td/'brand.txt').write_text(cfg['watermark'][:60],encoding='utf-8'); vf+=",drawtext=textfile=brand.txt:expansion=none:fontsize=36:fontcolor=white:box=1:boxcolor=black@0.55:x=w-tw-24:y=24"
                    vf+=',setsar=1,fps=30'
                    logo=cfg.get('logo_path')
                    logo_args=[]; filters=['-vf',vf,'-map','0:v:0','-map','0:a:0?']
                    if logo and Path(logo).is_file():
                        lw=max(2,int(w*cfg.get('logo_size',20)/100)//2*2); lh=max(2,int(h*cfg.get('logo_size',20)/100)//2*2)
                        opacity=cfg.get('logo_opacity',100)/100; x=cfg.get('logo_x',95)/100; y=cfg.get('logo_y',5)/100
                        logo_args=['-i',str(Path(logo).resolve())]
                        filters=['-filter_complex_threads','1','-filter_complex',f'[0:v]{vf}[base];[1:v]scale={lw}:{lh}:force_original_aspect_ratio=decrease,format=rgba,colorchannelmixer=aa={opacity}[logo];[base][logo]overlay=(W-w)*{x}:(H-h)*{y}:eof_action=repeat[v]','-map','[v]','-map','0:a?']
                    p=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(c['start']),'-i',str(video)]+logo_args+['-t',str(c['end']-c['start'])]+filters+['-filter_threads','1','-r','30','-fps_mode','cfr','-threads',str(MODES[cfg.get('performance','Inteligente')][2]),'-c:v','libx264','-preset','fast','-g','60','-max_muxing_queue_size','2048','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-af',clip_export_af,'-avoid_negative_ts','make_zero','-movflags','+faststart',str(output)],cwd=td,capture_output=True,text=True,encoding='utf-8',errors='replace')
                    if p.returncode: raise RuntimeError(p.stderr[-2000:])
                    exports[key]=output.name
                # The title, hashtags and description were already
                # computed from this clip before the export.
                if publication is None:
                    publication=dict(c)
                item=dict(publication,file=exports[key],platform=profile,created_at=time.time()); results.append(item); atomic(job/'metadata.json',results)
        if words: seen[fingerprint]=words
        accepted.append(c)
        if base_time is not None and spans is not None:
            spans.append(((base_time+datetime.timedelta(seconds=c['start'])).timestamp(),
                          (base_time+datetime.timedelta(seconds=c['end'])).timestamp()))
        if len(seen)>200: seen.pop(next(iter(seen)))
        count+=1
        # Reinicio limpio (v2.2.3, video publicado): cada 2 clips, si
        # quedan más, pausa y arranca el audio como nuevo — se
        # recarga el modelo de voz y se vuelve a medir el desfase de
        # la fuente, en vez de seguir con el estado acumulado.
        if clean_restart_due(count, len(picks)-idx-1):
            status('Pausa: reinicio limpio del audio…')
            time.sleep(cfg.get('clean_restart_pause_s', CLEAN_RESTART_CLIP_PAUSE_S))
            if whisper_was_none:
                lazy_model.cache_clear(); whisper=None
            offset=av_offset(video); correction=audio_correction_filter(offset)
            parts=[p for p in (manual,correction) if p]
            audio_af=','.join(parts)+',aresample=async=1' if parts else 'aresample=async=1'
            export_af=audio_af+',loudnorm=I=-14:TP=-1.5:LRA=11'
            if abs(offset)>0.08: status(f'Desfase medido de nuevo: {offset:+.2f} s')
    return count

from interval_diagnostics import report, safe_unlink, access_restricted

def overlap_tail(prev_path, current_path, tail_seconds, tmpdir):
    """Build a file with the tail of the previous interval + the current one.

    Intervals are captured back to back, so a moment starting near the
    end of one interval can never form a full clip there: `events()`
    only generates windows starting at most `lo` seconds before the
    end. Carrying the last `lo` seconds over lets the next interval
    see that moment whole. Returns (combined_path, tail_seconds_in_
    combined) or None on any failure, in which case the caller just
    processes the current interval alone, as before.
    """
    tmpdir = Path(tmpdir)
    tag = uuid.uuid4().hex[:8]
    tail_path = tmpdir / f'overlap-tail-{tag}.mkv'
    combined = tmpdir / f'overlap-combined-{tag}.mkv'
    listing = tmpdir / f'overlap-list-{tag}.txt'
    try:
        prev_dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                              '-of', 'default=noprint_wrappers=1:nokey=1', str(prev_path)]).strip())
        cur_dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                             '-of', 'default=noprint_wrappers=1:nokey=1', str(current_path)]).strip())
        tail = min(float(tail_seconds), prev_dur)
        if tail <= 0 or cur_dur <= 0:
            return None
        run(['ffmpeg', '-v', 'error', '-y', '-ss', str(max(0.0, prev_dur - tail)),
             '-i', str(prev_path), '-c', 'copy', str(tail_path)])
        listing.write_text(f"file '{tail_path.as_posix()}'\nfile '{Path(current_path).as_posix()}'\n",
                           encoding='utf-8')
        run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0',
             '-i', str(listing), '-c', 'copy', str(combined)])
        combined_dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                  '-of', 'default=noprint_wrappers=1:nokey=1', str(combined)]).strip())
        offset = combined_dur - cur_dur
        # The concat demuxer only re-bases timestamps when both files
        # share a time base (both .mkv from capture do); a mismatch
        # stretches timestamps wildly (a 45 s file reporting thousands
        # of seconds). Reject any combined file whose tail length does
        # not match what was requested, and fall back to the current
        # interval alone.
        if offset <= 0 or offset > tail + 1.0 or combined_dur > cur_dur + tail + 1.0 or not combined.is_file():
            return None
        return combined, offset
    except Exception:
        for p in (tail_path, combined, listing):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        return None


def monitor(cfg):
    _total_clips,_total_captured=load_totals()
    cycle={'restart_due':False}
    q=queue.Queue(maxsize=6); done=threading.Event(); stats={'running':True,'captured':_total_captured,'clips':_total_clips,'pending':0,'queue_capacity':6,'capture':'Iniciando','analysis':'Esperando intervalo','error':''}; lock=threading.Lock()
    def update(**kw):
        with lock:
            stats.update(kw); stats['pending']=q.qsize()
            try: atomic(STATE,stats)
            except OSError as e:
                from interval_diagnostics import report
                report('Estado del monitor',e)
    def stop(): return STOP.exists() or done.is_set()
    def producer(td):
        consecutive=0; cycle_captured=0
        try:
            while not stop():
                # Reinicio limpio (v2.2.3): 2 intervalos por ciclo.
                # Cuando se capturaron 2, el productor se detiene, el
                # consumidor termina los pendientes y el monitor se
                # reinicia como recién arrancado (ver abajo).
                if cycle_captured>=CLEAN_RESTART_EVERY:
                    cycle['restart_due']=True; break
                expire_clips()
                if resources()['free']<5: update(capture='Disco bajo: captura pausada'); time.sleep(5); continue
                if q.full(): update(capture='Cola llena: procesando pendientes; captura en pausa'); time.sleep(2); continue
                path=td/(uuid.uuid4().hex+'.mkv')
                try:
                    snapshot=capture_config(cfg,ROOT/'preferences.json')
                    update(capture='Capturando intervalo'); capture_source(snapshot['url'],snapshot['minutes']*60,path,MODES[snapshot.get('performance','Inteligente')][1]); consecutive=0
                    q.put((path,datetime.datetime.now()-datetime.timedelta(seconds=snapshot['minutes']*60),snapshot)); cycle_captured+=1; update(captured=stats['captured']+1,capture='Intervalo guardado',error='')
                except Exception as e:
                    safe_unlink(path); consecutive+=1
                    if access_restricted(e):
                        update(error=report('Captura',e),capture='Acceso restringido: captura detenida'); break
                    update(error=report('Captura',e),capture='Reintentando'); time.sleep(5)
                    if consecutive>=5: break
        finally: done.set()
    update()
    try:
        with tempfile.TemporaryDirectory(dir=ROOT,ignore_cleanup_errors=True) as tmp:
            thread=threading.Thread(target=producer,args=(Path(tmp),),daemon=True); thread.start(); whisper=None; seen={}; language_state={}
            prev_path=None; spans=[]
            while not done.is_set() or not q.empty():
                try: path,captured_at,snapshot=q.get(timeout=1)
                except queue.Empty: continue
                combined=None
                try:
                    while not stop() and resources()['ram']>95:
                        update(analysis='Esperando memoria disponible'); time.sleep(3)
                    local=dict(snapshot,limit=min(snapshot['limit'],snapshot.get('live_limit',1)),live_fast=snapshot.get('live_fast',True),captured_at=captured_at.isoformat(),source_label=snapshot.get('source_label','Transmisión en vivo'))
                    if language_state.get('override') != local.get('subtitle_language','auto'):
                        language_state.clear(); language_state['override']=local.get('subtitle_language','auto')
                    work_path, work_start = path, captured_at
                    if prev_path is not None and Path(prev_path).is_file():
                        combined=overlap_tail(prev_path,path,local.get('lo',60),Path(tmp))
                        if combined is not None:
                            work_path, work_start = combined[0], captured_at-datetime.timedelta(seconds=combined[1])
                            local=dict(local,captured_at=work_start.isoformat())
                    # v2.2.0-open: sin límite de licencia; el monitor
                    # procesa todos los intervalos hasta que se detenga.
                    n=process(work_path,local,whisper,seen,lambda msg:update(analysis=msg),language_state,spans=spans); update(clips=stats['clips']+n,analysis='Esperando intervalo')
                except Exception as e: update(error=report('Análisis o exportación',e,stats.get('analysis','')),analysis='Error en intervalo')
                finally:
                    if prev_path is not None: safe_unlink(prev_path)
                    if combined is not None: safe_unlink(combined[0])
                    prev_path = path
                    q.task_done()
            if prev_path is not None: safe_unlink(prev_path)
            thread.join()
        # Reinicio limpio (v2.2.3): la carpeta temporal ya se limpió
        # al salir del `with`. Pausa de 10 s y arranque nuevo con la
        # misma configuración; los contadores se guardan antes, así
        # la interfaz no vuelve a cero. Si el usuario detuvo el
        # monitor durante la pausa, fresh_restart no reinicia.
        # os.execv reemplaza el proceso: el `finally` no se ejecuta.
        if cycle['restart_due'] and not STOP.exists():
            update(capture='Pausa: reinicio limpio en 10 s…',analysis='Reinicio limpio: pausa y arranque nuevo')
            save_totals(ROOT,stats['clips'],stats['captured'])
            fresh_restart(ROOT)
    except Exception as e: done.set(); update(error=report('Monitor',e))
    finally: update(running=False,capture='Detenido',analysis='Finalizado' if stats['clips'] else ('Error: sin clips generados' if stats['error'] else 'Sin clips generados'))
if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('config'); args=parser.parse_args(); monitor(json.loads(Path(args.config).read_text(encoding='utf-8')))
