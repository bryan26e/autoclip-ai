"""Offline extractive editorial metadata; no external services or extra models."""
import re, unicodedata, math
from collections import Counter
VERSION=4
STOP=set('a al algo algunas algunos ante antes aquel aquella aquí asi así aun aunque bajo bien cada casi como cómo con contra cual cuando cuánto que qué de del desde donde dos durante e el él ella ellas ellos en entre era eran es esa ese eso esta está estamos estas este esto estos fue fueron ha haber hace hacen hacer hacia han hasta hay la las le les lo los más mas me mi mis mucho muy nada ni no nos nosotros o otra otro para pero poco por porque pues se sé ser si sí sin sobre solo son su sus te tener tengo ti toda todo todos tu tú tus un una uno unos usted ustedes va vamos van y ya yo dije digo dice decir verdad mira oye bueno entonces también eso mismo cosa cosas gente persona personas vez momento video clip hablar conversación the a an and or but to of in on at for from by with as is are was were be been being it its this that these those they them their we our you your i me my he she his her not no so if then there here just really very can could would should will do does did have has had what when where why how about into up out all some one two more most than now say said like well um uh yeah yes eu você voce ele ela nós nos eles elas meu minha seu sua uma um os o dos das do da de em com por para que não nao sim mais muito isso isto foi são tem fazer et le les la du des un une dans pour avec sur est sont pas je tu il elle nous vous ils elles ce ces cette qui quoi que mais donc car mon ma mes'.split())
WORD=re.compile(r'[^\W\d_]+(?:[-’\'][^\W\d_]+)?',re.UNICODE)
def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c))
STOP={norm(w) for w in STOP} | set("nuestra nuestro nuestras nuestros quiero quieres quiere quieren queria quisiera podemos pueden puedo podria deberia decirte dijeron diciendo hablando habla hablar estoy estas estan estaba estaban tienen tiene tenia tenido tienen siendo sido hecho hechos vaya vamos venga dale dime sabes sabe saber entiendo entiende entiendo claro tipo manera forma realmente verdad simplemente literalmente demasiado bastante poquito ahora ayer hoy manana".split())
def terms(s): return [(norm(w),w) for w in WORD.findall(s) if len(w)>2 and norm(w) not in STOP]
def clean(s): return re.sub(r'\s+',' ',str(s or '')).strip()
def sentences(text):
    chunks=re.split(r'(?<=[.!?。！？])\s*|[\n;]+',text)
    result=[]
    for chunk in chunks:
        chunk=clean(chunk).strip(' -–—,;')
        if not chunk: continue
        if len(chunk)>90:
            # Prefer complete clauses over truncation in the middle of a word.
            parts=re.split(r',\s+|:\s+|\s+(?=pero\b|aunque\b|sin embargo\b|but\b|however\b)',chunk,flags=re.I)
            result.extend(p.strip(' ,;') for p in parts if p.strip(' ,;'))
        else: result.append(chunk)
    return result

def editorial(c, source='', used=None):
    raw=clean(c.get('text','')); phrases=sentences(raw)
    counts=Counter(t for t,_ in terms(raw)); ranked=[]
    for i,s in enumerate(phrases):
        keys={t for t,_ in terms(s)}; n=len(WORD.findall(s))
        if len(keys)<2 or n<4: continue
        # Relevance to the whole transcript, not a fixed topic dictionary.
        score=sum(1+math.log(counts[t]) for t in keys)/math.sqrt(len(keys))
        score+=sum(counts[t]>1 for t in keys)*.30
        if len(s)>90: score-=1.4
        if s.endswith('?'): score-=.8
        ranked.append((score,-i,s,keys))
    if not ranked:
        c.update(title='Título pendiente de análisis de voz',hashtags='',description='',editorial_version=VERSION,editorial_status='needs_audio')
        return c
    ranked.sort(reverse=True); used=used if used is not None else set()
    def title_for(s):
        if len(s)>90:
            s=s[:89].rsplit(' ',1)[0].rstrip(' ,;:')+'…'
        return s[0].upper()+s[1:].rstrip('.')
    best=next((x for x in ranked if title_for(x[2]) not in used),ranked[0]); _,_,sentence,keys=best
    title=title_for(sentence); used.add(title)
    # Hashtags derive exclusively from the selected central idea, not unrelated topics.
    selected=terms(title); ranked_terms=sorted(dict(selected).items(),key=lambda x:(-counts[x[0]],-len(x[1])))
    tags=[]
    for _,word in ranked_terms:
        tag='#'+word[0].upper()+word[1:].lower().replace('-','').replace("'",'').replace('’','')
        if tag.casefold() not in {t.casefold() for t in tags}: tags.append(tag)
        if len(tags)==6: break
    c.update(title=title,hashtags=' '.join(tags),description=sentence,editorial_version=VERSION,editorial_status='ready',classification='Idea central extraída de la transcripción')
    return c
