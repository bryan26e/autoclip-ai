"""Optional download enhancement; never overwrites the original clip."""
import json, subprocess, tempfile
from pathlib import Path

def enhance(path, height=1080, sharpen=False, normalize=False):
    path=Path(path)
    if height not in (720,1080,1440): raise ValueError('Resolución no admitida')
    def run(args):
        return subprocess.run(args,check=True,capture_output=True,timeout=600)
    info=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(path)]).stdout)
    video=next(s for s in info['streams'] if s['codec_type']=='video')
    w,h=video['width'],video['height']
    # Preserve aspect ratio and original frame timing; no stretching.
    tw,th=round(w*height/h/2)*2,height
    filters=f'scale={max(2,tw)}:{th}:flags=lanczos,setsar=1'
    if sharpen: filters+=',unsharp=5:5:0.45:5:5:0.0'
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/'enhanced.mp4'
        args=['ffmpeg','-v','error','-y','-i',str(path),'-map','0:v:0','-map','0:a:0?','-vf',filters,'-c:v','libx264','-preset','fast','-crf','19','-pix_fmt','yuv420p','-threads','2','-filter_threads','1','-c:a','aac','-b:a','192k']
        if normalize: args+=['-af','loudnorm=I=-16:TP=-1.5:LRA=11']
        args+=['-movflags','+faststart',str(out)]
        run(args)
        check=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(out)]).stdout)
        if not any(s['codec_type']=='video' and s['height']==height for s in check['streams']): raise RuntimeError('Exportación no válida')
        return out.read_bytes()
