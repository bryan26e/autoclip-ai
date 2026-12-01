import html
PALETTE={'capture':('#f87171','Captura'),'analysis':('#60a5fa','Análisis'),'voice':('#c4b5fd','Subtítulos'),'export':('#2dd4bf','Exportación'),'done':('#86efac','Completado'),'wait':('#fbbf24','En espera'),'error':('#fb7185','Incidencia'),'idle':('#a8b5ca','Inactivo'),'search':('#67e8f9','Búsqueda')}
def classify(message):
    s=str(message).lower()
    for words,key in [(('error','no se pudieron','no verificable','fallo','acceso restringido'),'error'),(('sin clips generados',),'idle'),(('esperando','pausada','cola llena','reintentando','pendiente'),'wait'),(('render','export'),'export'),(('subtítulo','analizando audio','transcrib'),'voice'),(('analiz',),'analysis'),(('capturando','en vivo','descargando'),'capture'),(('guardado','generados','finalizado','completado'),'done'),(('identific','consultando','buscando'),'search')]:
        if any(w in s for w in words): return key
    return 'idle'
def chip(message,kind=None):
    color,label=PALETTE[kind or classify(message)]
    return f'<div class="ac-state" style="--tone:{color}"><span class="ac-dot"></span><span><small>{label}</small><strong>{html.escape(str(message))}</strong></span></div>'
CSS='''<style>
.stApp{background:radial-gradient(ellipse at 10% 0%,#22203c 0,transparent 35%),#10131d;color:#eef0f8}
[data-testid="stMainBlockContainer"]{max-width:1200px}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px}
.stButton button,.stDownloadButton button,.stFormSubmitButton button{border-radius:10px;min-height:42px;transition:border-color .15s,background .15s}
.stButton button[kind="primary"]{background:#7956d9;border-color:#a78bfa;color:white}
.stButton button:hover,.stDownloadButton button:hover{border-color:#b4a1ff}
[data-testid="stMetric"]{background:linear-gradient(145deg,#252a3c,#1b2030);border:1px solid #343d53}
.ac-state{display:flex;align-items:flex-start;gap:10px;background:#1a2030;border:1px solid #343d53;border-left:3px solid var(--tone);padding:12px 14px;border-radius:10px;margin:4px 0;overflow-wrap:anywhere}
.ac-dot{background:var(--tone);width:9px;height:9px;border-radius:50%;flex:none;margin-top:6px}
.ac-state small{display:block;color:var(--tone);font-size:12px;font-weight:650;letter-spacing:.03em}.ac-state strong{display:block;color:#eef0f8;font-size:14px;font-weight:500}
.st-key-sticky_header{border-bottom:1px solid #51456e!important;background:#151827!important}

/* v2.0.10: semantic button colors, independent of captions and locale. */
.st-key-ac-start :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-start:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#2563eb; --ac-accent:#2563eb; }
.st-key-ac-add-channel :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-add-channel:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#2563eb; --ac-accent:#2563eb; }
[class*="st-key-capture-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-capture-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#2563eb; --ac-accent:#2563eb; }
.st-key-ac-stop-capture :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-stop-capture:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#dc2626; --ac-accent:#dc2626; }
.st-key-ac-stop-monitor :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-stop-monitor:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#dc2626; --ac-accent:#dc2626; }
[class*="st-key-remove-fav-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-remove-fav-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#dc2626; --ac-accent:#dc2626; }
.st-key-ac-generate :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-generate:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#9333ea; --ac-accent:#9333ea; }
.st-key-ac-prepare :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-prepare:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#9333ea; --ac-accent:#9333ea; }
.st-key-ac-download-zip :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-download-zip:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#047857; --ac-accent:#059669; }
[class*="st-key-txt-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-txt-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#047857; --ac-accent:#059669; }
[class*="st-key-d-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-d-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#047857; --ac-accent:#059669; }
[class*="st-key-save-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-save-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#047857; --ac-accent:#059669; }
[class*="st-key-notice-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-notice-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
[class*="st-key-pick-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-pick-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
.st-key-ac-search :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-search:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
.st-key-ac-refresh-state :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-refresh-state:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
.st-key-ac-refresh-library :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-refresh-library:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
.st-key-ac-prev :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-prev:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
.st-key-ac-next :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-ac-next:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#0e7490; --ac-accent:#0891b2; }
[class*="st-key-repair-"] :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, [class*="st-key-repair-"]:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#92400e; --ac-accent:#d97706; }
.st-key-ac-settings [data-testid="stPopoverButton"] { --ac-button:#92400e; --ac-accent:#d97706; }
.st-key-read-all :is(.stButton,.stDownloadButton,.stFormSubmitButton) button, .st-key-read-all:is(.stButton,.stDownloadButton,.stFormSubmitButton) button { --ac-button:#475569; --ac-accent:#475569; }
.st-key-ac-notifications [data-testid="stPopoverButton"] { --ac-button:#475569; --ac-accent:#475569; }

.stApp :is(.stButton,.stDownloadButton,.stFormSubmitButton) button,
.stApp [data-testid="stPopoverButton"] {
 background:var(--ac-button,#475569)!important; border:1px solid var(--ac-accent,#64748b)!important;
 color:#fff!important; font-weight:600; border-radius:10px; min-height:42px;
 transition:filter .15s ease,box-shadow .15s ease;
}
.stApp :is(.stButton,.stDownloadButton,.stFormSubmitButton) button p,
.stApp [data-testid="stPopoverButton"] p {color:inherit!important;}
.stApp :is(.stButton,.stDownloadButton,.stFormSubmitButton) button:not(:disabled):hover,
.stApp [data-testid="stPopoverButton"]:not(:disabled):hover {filter:brightness(1.13);box-shadow:0 2px 10px #0004;}
.stApp :is(.stButton,.stDownloadButton,.stFormSubmitButton) button:focus-visible,
.stApp [data-testid="stPopoverButton"]:focus-visible {outline:2px solid #e0e7ff;outline-offset:3px;}
.stApp :is(.stButton,.stDownloadButton,.stFormSubmitButton) button:disabled,
.stApp [data-testid="stPopoverButton"]:disabled {background:#252b38!important;border-color:#3b4558!important;color:#9ca8bc!important;filter:none;box-shadow:none;cursor:not-allowed;}
@media(prefers-reduced-motion:reduce){.stApp button{transition:none!important;}}
</style>'''
