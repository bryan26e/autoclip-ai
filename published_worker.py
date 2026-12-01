"""Run the existing published-video pipeline in its own process."""
import json, sys, tempfile
from pathlib import Path
from engine import download_youtube_video
from worker import process
from smart import MODES

def emit(**event): print(json.dumps(event,ensure_ascii=True),flush=True)
def main(config):
    def stage(msg): emit(stage=str(msg))
    with tempfile.TemporaryDirectory() as tmp:
        p,label=download_youtube_video(config['url'],tmp,MODES[config['performance']][1],stage)
        cfg=dict(config,source_label=label)
        n=process(p,cfg,None,{},stage)
    emit(result=n)
if __name__=='__main__': main(json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')))
