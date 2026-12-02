from visual import CSS, chip
import streamlit as st
from concurrent.futures import ThreadPoolExecutor
import shutil, time, hashlib
from PIL import Image
import streamlit.components.v1 as components
from studio import library as load_library, expire_clips, notification_state, moment_time, thumbnail
from pathlib import Path
from engine import ROOT, OUT, model
from worker import STATE, STOP
from preferences import read_preferences, save_preferences
from published import published_config
from session_control import start_monitor, monitor_status, published_job, active as monitor_active
from worker import lazy_model
from health import check_all as health_check_all, critical_failures as health_critical, warnings as health_warnings
from version import VERSION
import gc
PREFS=ROOT/'preferences.json'
from editorial_history import refresh, audio_reader, sidecar
from facebook_queue import build_queue, save_manifest
from quality import enhance
st.set_page_config(page_title='AutoClip AI',page_icon='✂️',layout='wide')
# v2.2.0-open: autochequeo al arrancar. Sin FFmpeg no hay clips:
# error claro y parada. Ver la galería nunca se bloquea.
# Código abierto (MIT), gratis y sin límite: la licencia de pago y
# la prueba de 3 clips de la v2.1.0 están desactivadas (license.py
# es solo un módulo legacy sin uso; ver LEEME.md).
_health_results = health_check_all(ROOT)
for _warn in health_warnings(_health_results):
    st.warning(_warn["message"])
_health_critical = health_critical(_health_results)
if _health_critical:
    for _crit in _health_critical:
        st.error(_crit["message"])
    st.stop()
st.caption(f"AutoClip AI v{VERSION} — código abierto, gratis.")
@st.cache_resource(max_entries=1)
def voice(size,threads): return model(size,threads)
@st.cache_resource
def runtime(): return {'proc':None,'log':None,'pool':ThreadPoolExecutor(max_workers=1),'future':None,'last_scan':0,'live_rows':[],'auto_seen':set()}
prefs=read_preferences(PREFS)
# Keep widget defaults stable across reruns, including older Streamlit releases.
initial_widgets={'livemin':prefs['livemin'],'discover_minutes':prefs['discover_minutes'],'discover_enabled':prefs['discover_enabled'],'discover_interval':prefs['discover_interval'],'published_count':prefs['published_count']}
for k,v in initial_widgets.items():
    if k not in st.session_state: st.session_state[k]=v
r=runtime(); active=monitor_active(r)
st.session_state["rendered_monitor_active"]=active
st.markdown("""<style>.stApp{background:#10131d;color:#eef0f8} [data-testid="stSidebar"]{background:#191e2b} [data-testid="stMetric"]{background:#1e2433;padding:18px;border-radius:14px;border:1px solid #30374b} .stButton button{border-radius:10px} h1,h2,h3{letter-spacing:-.035em}</style>""",unsafe_allow_html=True)
st.markdown("""<style>
/* Fixed to the viewport, independent of Streamlit's scrolling wrappers. */
.st-key-sticky_header {
 position:fixed !important; top:0 !important; left:0; right:0;
 width:100% !important; box-sizing:border-box; z-index:100;
 background:#10131d; padding:.65rem max(1rem, 4vw) .6rem;
 border-bottom:1px solid #30374b; box-shadow:0 5px 12px #0005;
}
.st-key-sticky_header h3 {margin:0;padding:0;line-height:1.25;}
.st-key-sticky_header [data-testid="stCaptionContainer"] p {margin:0;font-size:.78rem;}
.st-key-sticky_header [data-testid="stVerticalBlock"] {gap:.35rem;}
[data-testid="stHeader"] {display:none;}
/* CSS-only markdown widgets and the fixed header wrapper must not reserve rows. */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style):not(:has(p,h1,h2,h3)) {display:none!important;}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlockBorderWrapper"]:has(> .st-key-sticky_header) {height:0!important; min-height:0!important; margin:0!important; padding:0!important; border:0!important;}

[data-testid="stMainBlockContainer"], .stMainBlockContainer {padding-top:4.6rem !important;}
#mis-clips {scroll-margin-top:4.6rem;}
@media(max-width:640px){
 .st-key-sticky_header{padding:.5rem .75rem;}
 .st-key-sticky_header [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.3rem;}
 .st-key-sticky_header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]{min-width:0!important;flex:1 1 40%!important;width:auto!important;}
 .st-key-sticky_header [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child{flex-basis:100%!important;}
 .st-key-sticky_header [data-testid="stCaptionContainer"] p{font-size:.72rem;}
 [data-testid="stMainBlockContainer"], .stMainBlockContainer {padding-top:7.5rem !important;}
 #mis-clips{scroll-margin-top:7.5rem;}
}
</style>""",unsafe_allow_html=True)
st.markdown(CSS,unsafe_allow_html=True)
with st.container(key="sticky_header"):
    header, settings, bell = st.columns([3,1,1.5],vertical_alignment="center")
    with header:
        st.markdown('### AutoClip AI')
    with bell:
        with st.container(key="ac-notifications"):
            @st.fragment(run_every=5)
            def alerts():
                deleted, failed = expire_clips()
                if deleted:
                    st.toast(f'Se eliminaron {deleted} clips de más de 24 horas.', icon='🧹')
                if failed:
                    st.toast(f'No se pudieron eliminar {failed} clips (pueden estar en uso). Se reintentará automáticamente.', icon='⚠️')
                groups,current,new,pending=notification_state(load_library(),st.session_state.get('seen_moments'),st.session_state.get('unread_moments',set()))
                st.session_state['seen_moments']=current
                st.session_state['unread_moments']=pending
                if new:
                    n=len(new); st.toast('¡Nuevo momento disponible!' if n==1 else f'¡{n} nuevos momentos disponibles!',icon='🎬')
                with st.popover(f'🔔 Notificaciones ({len(pending)})',use_container_width=True):
                    st.caption('Momentos nuevos · una alerta por momento')
                    if not pending: st.info('No tienes notificaciones nuevas.')
                    for mid in sorted(pending,key=lambda x:moment_time(groups[x]),reverse=True)[:10]:
                        group=groups[mid]; f,m,k=group[0]
                        with st.container(border=True):
                            a,b=st.columns([1,2]); thumb=thumbnail(f)
                            if thumb: a.image(str(thumb),use_container_width=True)
                            b.write(m.get('title','Clip'))
                            b.caption(f"{round(m.get('end',0)-m.get('start',0))} s · {time.strftime('%d/%m %H:%M',time.localtime(moment_time(group)))}")
                            b.caption(f'{len(group)} destinos')
                            if b.button('Ver clip',key='notice-'+k):
                                st.session_state['unread_moments']=pending-{mid}
                                st.session_state['jump_clip']=k
                                st.rerun()
                    if len(pending)>10: st.caption('Mostrando las 10 alertas más recientes.')
                    if pending and st.button('Marcar todas como leídas',key='read-all'):
                        st.session_state['unread_moments']=set(); st.rerun(scope='fragment')
            alerts()
    with settings:
        with st.container(key="ac-settings"):
            st.caption('Modo automático · vertical 1080x1920 para Reels')
# Modo automático viral: sin ajustes manuales. Cada clip sale vertical
# 1080x1920 para Reels, de 30 a 45 s, con subtítulos grandes palabra
# por palabra en zona segura, texto gancho al inicio, arranque en el
# pico de energía, silencios recortados y audio normalizado a -14 LUFS.
# El retraso de audio calibrado se conserva desde preferences.json.
performance='Inteligente'; smart=True; speech_context=False; event_profile='Auto'
size='auto'; lo,hi=30,45; threshold=65; limit=5; subs=True; titles_audio=True; trim=True; crop=True; controversy=False; event=False; profiles=['Facebook Reels']
style='Palabra activa'; subtitle_size=140; watermark=''; advanced=False
subtitle_language='auto'; live_limit=prefs['live_limit']; live_fast=False
audio_delay_ms=prefs['audio_delay_ms']
categories=[]; logo_path=''; logo_size=20; logo_opacity=100; logo_x=95; logo_y=5
@st.fragment(run_every=10)
def overview():
    rows=load_library(); moments={(f.parent.name,m.get('start'),m.get('end')) for f,m,k in rows}
    a,b,c=st.columns(3); a.metric('Momentos guardados',len(moments)); b.metric('Exportaciones',len(rows)); c.metric('Monitor','Activo' if r['proc'] is not None and r['proc'].poll() is None else 'Inactivo')
# Refresh only when the gallery is not playing a clip; do not interrupt playback.
@st.fragment(run_every=10)
def library_watch():
    rows=load_library()
    signature=tuple((k,m.get('title'),m.get('hashtags')) for _,m,k in rows)
    selected=st.session_state.get('selected_clip')
    if selected and not any(k==selected for _,_,k in rows):
        st.session_state.pop('selected_clip',None)
        st.session_state.pop('enhanced_copy',None)
    previous=st.session_state.get('gallery_signature')
    if previous is None: st.session_state['gallery_signature']=signature
    # A single low-priority editorial job, only when the capture engine is idle.
    job=r.get('editorial_job')
    if job is not None and job.done():
        try: job.result()
        except Exception: pass
        r['editorial_job']=None
    if shutil.which('ffmpeg') and not monitor_active(r) and not r.get('published_busy') and not r.get('editorial_job'):
        tried=r.setdefault('editorial_tried',set())
        for f,m,k in rows:
            identity=str(sidecar(f,m))
            if m.get('editorial_status')=='needs_audio' and identity not in tried:
                tried.add(identity)
                r['editorial_job']=r['pool'].submit(refresh,[(f,m,k)],True,subtitle_language,recognize_audio=audio_reader())
                break
    if previous is not None and signature!=previous and not st.session_state.get('selected_clip'):
        st.session_state['gallery_signature']=signature
        st.rerun()
library_watch()
if st.session_state.get('jump_clip'):
    st.session_state['selected_clip']=st.session_state.pop('jump_clip'); st.session_state['gallery_page']=0; st.session_state['search']=''; st.session_state['platform_filter']='Todas'
    st.session_state['scroll_clips']=True

cfg=dict(subtitle_language=subtitle_language,subtitle_size=subtitle_size,logo_path=str(logo_path) if logo_path else '',logo_size=logo_size,logo_opacity=logo_opacity,logo_x=logo_x,logo_y=logo_y,speech_context=speech_context,performance=performance,smart=smart,event_profile=event_profile,style=style,watermark=watermark,advanced_score=advanced,categories=categories,size=size,lo=lo,hi=hi,threshold=threshold,limit=limit,subs=subs,crop=crop,controversy=controversy,event=event,profiles=profiles,audio_delay_ms=audio_delay_ms,titles_from_audio=titles_audio,trim_silence=trim)
def persist():
    save_preferences(PREFS,dict(cfg,live_limit=live_limit,live_fast=live_fast,**{k:(False if k=='discover_enabled' else st.session_state.get(k,prefs[k])) for k in ('livemin','discover_minutes','discover_enabled','discover_interval','published_count')}))
persist()
if not shutil.which('ffmpeg') or not shutil.which('ffprobe'): st.error('Instala FFmpeg y FFprobe primero.'); st.stop()
def launch_live(url, minutes, label='Transmisión en vivo', origin='manual'):
    if monitor_active(r) or r.get('published_busy') : return False
    voice.clear(); lazy_model.cache_clear(); gc.collect()
    return start_monitor(r,ROOT,STATE,STOP,dict(cfg,url=url,minutes=minutes,source_label=label,live_limit=live_limit,live_fast=live_fast,interval_origin=origin))

with st.container():
    st.header('Crea clips desde un enlace')
    st.caption('Pega un video publicado de YouTube o una transmisión compatible.')
    url=st.text_input('Enlace del video',placeholder='https://www.youtube.com/watch?v=…').strip()
    source=st.radio('Tipo de contenido',['Directo','Video publicado'],horizontal=True)
    if source=='Video publicado':
        st.markdown('**Video publicado**')
        st.number_input('Cantidad de clips',min_value=1,max_value=30,step=1,key='published_count',on_change=persist)
        st.caption('Clips de 45 segundos, vertical 1080x1920, listos para Reels. Se generan hasta los clips solicitados, sin superponerlos.')
    persist()
    auth=True
    if active:
        if STOP.exists(): st.info('Finalizando la captura y los trabajos pendientes. Generar clips se habilitará automáticamente al terminar.')
        else: st.info('Hay una captura en curso. Puedes detenerla abajo.')
    if st.button('Conectarse al directo' if source=='Directo' else 'Generar clips',key='ac-generate',type='primary',use_container_width=True,disabled=active or r.get('published_busy',False) or not(auth and profiles and url.startswith(('https://','http://','rtmp://','rtmps://')))):
        try:
            status=st.status('Identificando fuente'); status.markdown(chip('Identificando fuente','search'),unsafe_allow_html=True)
            def show_stage(msg):
                status.markdown(chip(msg),unsafe_allow_html=True)
            from engine import identify_source
            kind,label=identify_source(url,source)
            if kind=='live':
                if launch_live(url,st.session_state.get('livemin',prefs['livemin']),label):
                    status.update(label='Monitor iniciado',state='complete'); st.rerun()
                else: status.update(label='Ya hay un trabajo activo',state='error')
            else:
                published_cfg=published_config(dict(cfg,source_label=label,url=url),st.session_state.get('published_count',prefs['published_count']),45,False)
                voice.clear(); lazy_model.cache_clear(); gc.collect()
                n=published_job(r,ROOT,published_cfg,show_stage)
                requested=published_cfg['limit']; status.update(label=f'{n} de {requested} momentos generados',state='complete' if n else 'error')
                if n<requested: st.warning(f'Se generaron {n} de {requested} clips. La duración disponible o el procesamiento pueden limitar el resultado.')
                else: st.toast(f'{n} momentos generados',icon='🎬')
        except Exception as e:
            status.update(label='Operación no completada',state='error')
            st.error('No se pudo completar la operación. Consulta monitor.log o published.log para el diagnóstico.')
with st.container():
    st.divider()
    def stop_monitor():
        STOP.touch(); st.session_state['discover_auto']=False
    if st.button('Detener monitor',key='ac-stop-monitor',disabled=not active,on_click=stop_monitor): st.info('Solicitud de parada enviada.')
    if st.button('Actualizar estado',key='ac-refresh-state'): st.rerun()
    @st.fragment(run_every=5)
    def live_status():
        # A fragment refresh does not rebuild controls outside it. Rebuild once on transition.
        current_active=monitor_active(r)
        if current_active != st.session_state.get("rendered_monitor_active",False):
            st.session_state["rendered_monitor_active"]=current_active
            st.rerun()
        if current_active and STOP.exists():
            st.caption("Finalizando: esperando el cierre del monitor y sus trabajos pendientes.")
        if STATE.exists():
            d=monitor_status(r,STATE); st.metric('Clips generados',d.get('clips',0)); st.markdown(chip(d.get('capture','Sin captura') if current_active else 'Inactivo'),unsafe_allow_html=True)
            if current_active: st.markdown(chip(d.get('analysis','Sin análisis')),unsafe_allow_html=True)
            if d.get('error'):
                from interval_diagnostics import classify
                st.caption('Diagnóstico: '+classify(d['error']) if not any(d['error'].startswith(x) for x in ('Captura:', 'Análisis o exportación:', 'Monitor:')) else 'Diagnóstico: '+d['error'])
                if d.get('running') and d.get('capture') == 'Reintentando':
                    st.caption('Conexión interrumpida. Reintentando automáticamente…')
                elif d.get('running'):
                    st.caption('No se pudo procesar un intervalo. El monitor continúa.')
                else:
                    st.caption('Monitor detenido. Revisa monitor.log si terminó inesperadamente y vuelve a iniciar la captura.')
    live_status()
with st.container():
    @st.fragment
    def gallery():
        st.subheader('Clips generados',anchor='mis-clips')
        if st.button('Eliminar clips de más de 24 h', key='purge-old'):
            deleted, failed = expire_clips()
            if deleted:
                st.success(f'Se eliminaron {deleted} clips antiguos.')
            if failed:
                st.warning(f'No se pudieron eliminar {failed} clips (pueden estar en uso). Se reintentará automáticamente.')
            if not deleted and not failed:
                st.info('No hay clips de más de 24 horas.')
        rows=sorted(load_library(), key=lambda row: row[1].get('created_at',0), reverse=True)
        if not rows:
            st.caption('Los clips se eliminan automáticamente después de 24 horas.')
            st.info('Aún no hay clips disponibles.')
            return
        st.caption('Los clips se eliminan automáticamente después de 24 horas.')
        # Facebook queue: today's clips, ready to schedule on Facebook.
        st.subheader('Cola para Facebook', anchor='cola-facebook')
        st.caption('Reels listos para tu página: texto corto con una pregunta y hashtags, cada ~90 minutos, el mejor clip a las 21:00. Hecha para cliperos: son clips reales, sin etiqueta de contenido generado con IA. El texto final en inglés se revisa al programar.')
        if st.button('Generar cola de hoy', key='build-queue'):
            manifest = build_queue([dict(m, file=str(f)) for f, m, k in rows])
            path = save_manifest(manifest, OUT)
            st.session_state['fb_queue'] = manifest
            st.session_state['fb_queue_path'] = str(path)
        manifest = st.session_state.get('fb_queue')
        if manifest:
            if manifest['items']:
                for item in manifest['items']:
                    star = ' ⭐ Mejor del día' if item['best'] else ''
                    st.markdown(f"**{item['scheduled_local'][11:16]}** — {item['title']}{star}")
                    st.caption(item['post_text'])
            else:
                st.info('No hay clips listos de hoy para la cola. Los clips necesitan título y hashtags.')
            if manifest['pending']:
                st.caption(f"{len(manifest['pending'])} clip(s) no caben hoy y quedan pendientes.")
            path = st.session_state.get('fb_queue_path')
            if path:
                st.caption(f'Manifiesto guardado en {path}. Usa ese archivo junto con los clips para programarlos en Facebook.')
                st.download_button('Descargar manifiesto', data=Path(path).read_bytes(), file_name=Path(path).name, key='download-queue')
        # Group identical moments; choose platform inside selected moment.
        groups={}
        for f,m,k in rows:
            groups.setdefault((f.parent.name,m.get('start'),m.get('end')),[]).append((f,m,k))
        moments=list(groups.values()); total=len(moments)
        st.caption(f'{total} clips disponibles')
        if not total: st.info('No hay clips que coincidan.'); return
        pages=(total+2)//3; page=min(st.session_state.get('gallery_page',0),pages-1)
        if st.session_state.get('selected_clip'):
            found=next((i for i,g in enumerate(moments) if any(k==st.session_state['selected_clip'] for _,_,k in g)),None)
            if found is not None: page=found//3
        a,b,c=st.columns([1,2,1])
        if a.button('← Anterior',key='ac-prev',disabled=page==0): page-=1; st.session_state.pop('selected_clip',None); st.session_state.pop('enhanced_copy',None)
        if c.button('Siguiente →',key='ac-next',disabled=page>=pages-1): page+=1; st.session_state.pop('selected_clip',None); st.session_state.pop('enhanced_copy',None)
        st.session_state['gallery_page']=page; b.markdown(f'**Página {page+1} de {pages}**')
        for col,group in zip(st.columns(3),moments[page*3:page*3+3]):
            base,base_meta,base_key=group[0]
            with col:
                with st.container(border=True):
                    selected=st.session_state.get('selected_clip')
                    is_open=any(key==selected for _,_,key in group)
                    preferred=next((i for i,(_,_,key) in enumerate(group) if key==selected),0)
                    if len(group)>1:
                        idx=st.selectbox('Formato',range(len(group)),index=preferred,format_func=lambda i:group[i][1].get('platform','Original'),key='card-format-'+base_key+'-'+str(preferred))
                    else: idx=0
                    p,m,k=group[idx]
                    if is_open:
                        st.video(str(p))
                    else:
                        thumb=thumbnail(p)
                        if thumb: st.image(str(thumb),use_container_width=True)
                    st.markdown(f"**{m.get('title','Clip')}**")
                    st.caption(f"{round(m.get('end',0)-m.get('start',0))} s · {len(group)} destinos")
                    if m.get('editorial_status')=='needs_audio':
                        st.caption('Título pendiente de análisis automático.')
                    view,download=st.columns(2)
                    if view.button('Cerrar' if is_open else 'Ver clip',key='pick-'+base_key,use_container_width=True):
                        if is_open: st.session_state.pop('selected_clip',None); st.session_state.pop('enhanced_copy',None)
                        else: st.session_state['selected_clip']=k
                        st.rerun(scope='fragment')
                    try:
                        with p.open('rb') as clip_file:
                            download.download_button('Descargar',clip_file,file_name=p.name,mime='video/mp4',key='d-'+k,use_container_width=True)
                    except OSError:
                        download.caption('Clip no disponible')
                    if m.get('hashtags'): st.caption(m['hashtags'])
                    if is_open:
                        with st.expander('Mejorar calidad de descarga'):
                            resolution=st.selectbox('Resolución',[720,1080,1440],index=1,key='quality-'+k,format_func=lambda x:f'{x}p')
                            sharp=st.checkbox('Nitidez suave',key='sharp-'+k)
                            audio=st.checkbox('Normalizar volumen',key='normalize-'+k)
                            st.caption('Una copia mejorada. Aumentar resolución no recupera detalle perdido.')
                            busy=monitor_active(r) or r.get('published_busy',False)
                            if busy: st.caption('Disponible cuando termine la captura.')
                            if st.button('Preparar copia',key='enhance-'+k,disabled=busy):
                                try:
                                    with st.spinner('Preparando copia mejorada…'):
                                        data=enhance(p,resolution,sharp,audio)
                                    st.session_state['enhanced_copy']=(k,resolution,data)
                                except Exception:
                                    st.warning('No se pudo mejorar el video. El original sigue disponible.')
                            copy=st.session_state.get('enhanced_copy')
                            if copy and copy[0]==k:
                                st.download_button('Descargar copia mejorada',copy[2],file_name=f'{p.stem}_{copy[1]}p.mp4',mime='video/mp4',key='enhanced-download-'+k)
        components.html('''<script>
const root=window.parent; const doc=root.document;
function pause(){doc.querySelectorAll('video').forEach(v=>v.pause());}
function onVisibility(){if(doc.hidden)pause();}
root.addEventListener('blur',pause); doc.addEventListener('visibilitychange',onVisibility);
window.addEventListener('pagehide',()=>{root.removeEventListener('blur',pause);doc.removeEventListener('visibilitychange',onVisibility);pause();});
</script>''',height=0)
    st.divider()
    gallery()
    if st.session_state.pop('scroll_clips',False):
        components.html("<script>const el=window.parent.document.getElementById('mis-clips'); if(el)el.scrollIntoView({behavior:'smooth'});</script>",height=0)
