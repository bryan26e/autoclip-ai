"""Local speech recognition, with a stable language per source."""
def recognize(whisper, wav, state, override='auto'):
    language = override if override != 'auto' else state.get('language')
    segments, info = whisper.transcribe(str(wav), language=language, task='transcribe', multilingual=False,
        beam_size=5, temperature=0.0, vad_filter=True,
        vad_parameters={'min_silence_duration_ms':450,'min_speech_duration_ms':250,'speech_pad_ms':250},
        word_timestamps=True, condition_on_previous_text=False,
        language_detection_segments=3, language_detection_threshold=0.85,
        no_speech_threshold=0.6, log_prob_threshold=-0.8, compression_ratio_threshold=2.2,
        hallucination_silence_threshold=1.5)
    rows=[]
    for seg in segments:
        if seg.avg_logprob < -1.0 or seg.compression_ratio > 2.4 or (seg.no_speech_prob > .65 and seg.avg_logprob < -.5): continue
        words=[dict(start=w.start,end=w.end,text=w.word.strip()) for w in (seg.words or []) if w.end>w.start and w.word.strip()]
        if words: rows.append(dict(start=seg.start,end=seg.end,text=seg.text.strip(),words=words))
    confidence=float(info.language_probability or 0)
    if override=='auto' and not language:
        # Do not publish uncertain-language text or lock on silence.
        if confidence<.75: return [],info.language,confidence,'Idioma incierto; selecciona el idioma original en Configuración.'
        if sum(len(x['words']) for x in rows)>=8 and confidence>=.85: state['language']=info.language
    return rows, info.language, confidence, ''
