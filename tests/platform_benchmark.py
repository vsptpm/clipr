"""Offline matched-host render study. Generates footage; never loads or downloads a model.

Run on both hosts with the SAME --source file (copy the generated source from the first host).
Results retain the source SHA-256, commands, sampled process-tree RSS/CPU, and decoded quality.
Use --sustain-seconds 600 for a separate sustained-load study after the short study.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import psutil
from engine.media import probe, render, video_filters
from engine.metrics import ResourceSampler
from engine.shot_index import measure, SETTINGS
from engine.workspace import check_disk


def command(args, **kwargs):
    return subprocess.run(list(map(str,args)),check=True,capture_output=True,**kwargs)


def measured(args, **kwargs):
    started = time.perf_counter()
    with ResourceSampler() as usage:
        result = command(args,**kwargs)
    return result, dict(wallSeconds=round(time.perf_counter()-started,4),
                        sampledTreePeakRssBytes=usage.peak,sampledTreeCpuSeconds=round(sum(usage.cpu.values()),4),
                        command=list(map(str,args)))


def streams(path):
    return json.loads(command(['ffprobe','-v','error','-show_streams','-show_format','-of','json',path]).stdout)


def sync(source, target, seconds):
    import numpy as np
    def audio(path):
        raw = command(['ffmpeg','-v','error','-i',path,'-t',str(seconds),'-vn','-ac','1','-ar','16000','-f','f32le','-']).stdout
        data = np.frombuffer(raw,dtype='<f4')
        # Energy envelope at 1 kHz preserves the generated amplitude changes.
        return np.abs(data[:len(data)//16*16]).reshape(-1,16).mean(axis=1)
    ref, actual = audio(source),audio(target)
    scores = []
    for offset in range(-100,101):
        a,b = (ref[offset:],actual) if offset>=0 else (ref,actual[-offset:])
        length = min(len(a),len(b))
        a,b = a[:length],b[:length]
        scores.append((float(np.corrcoef(a,b)[0,1]),offset))
    score,offset = max(scores)
    return dict(audioLagMs=-offset,envelopeCorrelation=round(score,5))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--source',type=Path)
    parser.add_argument('--seconds',type=float,default=8)
    parser.add_argument('--repeats',type=int,default=3)
    parser.add_argument('--sustain-seconds',type=float,default=0)
    args = parser.parse_args()
    if args.seconds<=0 or args.repeats<2 or args.sustain_seconds<0:
        parser.error('Positive duration, at least two repeats and nonnegative sustained time required')
    out = args.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    check_disk(out)
    source = args.source.resolve() if args.source else out/'matched-source.mp4'
    if not args.source and not source.exists():
        command(['ffmpeg','-v','error','-nostdin','-n','-f','lavfi','-i',f'testsrc2=s=640x360:r=30:d={args.seconds}',
                 '-f','lavfi','-i',f'aevalsrc=sin(2*PI*(300+20*floor(t))*t)*(0.3+0.2*sin(2*PI*3*t)):s=48000:d={args.seconds}',
                 '-c:v','libx264','-threads','2','-preset','veryfast','-crf','0','-c:a','aac',source])
    meta = probe(source)
    if meta['duration']<args.seconds:
        parser.error('Source is shorter than the requested measurement')
    clip = dict(startSeconds=0,endSeconds=args.seconds,captions=[])
    work = out/'work'
    work.mkdir(exist_ok=True)
    filters = video_filters(clip,work)
    ref = out/'reference.mkv'
    command(['ffmpeg','-v','error','-nostdin','-y','-i',source,'-t',args.seconds,'-an','-vf',filters,
             '-filter_threads','2','-c:v','ffv1','-threads','2',ref])
    encoders = command(['ffmpeg','-hide_banner','-encoders']).stdout.decode()
    modes = {'libx264':['-c:v','libx264','-threads','2','-preset','veryfast','-crf','21']}
    if 'h264_videotoolbox' in encoders and sys.platform=='darwin':
        # Reject software fallback: this study must actually acquire the hardware encoder.
        modes['videotoolbox'] = ['-c:v','h264_videotoolbox','-allow_sw','0','-realtime','0','-b:v','6M']
    report = dict(platform=platform.platform(),architecture=platform.machine(),python=sys.version,
                  memory=psutil.virtual_memory()._asdict(),swap=psutil.swap_memory()._asdict(),
                  freeBytes=shutil.disk_usage(out).free,source=str(source),
                  sourceSha256=hashlib.file_digest(source.open('rb'),'sha256').hexdigest(),
                  seconds=args.seconds,repeats=args.repeats,
                  ffmpeg=command(['ffmpeg','-version']).stdout.decode().splitlines()[0],
                  runs=[],captionRuns=[],shotRuns=[],decodeRuns=[],failures=[])
    started = time.monotonic()
    for repeat in range(args.repeats):
        order = list(modes) if repeat%2==0 else list(reversed(modes))
        for name in order:
            target = out/f'{name}-{repeat}.mp4'
            cmd = ['ffmpeg','-v','error','-nostdin','-y','-i',source,'-t',args.seconds,'-vf',filters,
                   '-filter_threads','2',*modes[name],'-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',target]
            try:
                _,result = measured(cmd)
                result.update(encoder=name,repeat=repeat,bytes=target.stat().st_size,probe=streams(target),**sync(source,target,args.seconds))
                quality = command(['ffmpeg','-hide_banner','-nostdin','-i',target,'-i',ref,'-an',
                                   '-filter_complex','[0:v][1:v]ssim','-f','null','-']).stderr.decode()
                result['ssim'] = float(re.findall(r'All:([0-9.]+)',quality)[-1])
                report['runs'].append(result)
            except subprocess.CalledProcessError as exc:
                report['failures'].append(dict(encoder=name,repeat=repeat,error=exc.stderr.decode()[-1200:]))
        caption = dict(clip,captions=[dict(start=0,end=args.seconds,text='Clipr caption verification')])
        render_work = out/f'caption-work-{repeat}'
        render_work.mkdir(exist_ok=True)
        begin = time.perf_counter()
        with ResourceSampler() as usage:
            render(source,meta,caption,out/f'caption-{repeat}.mp4',render_work)
        report['captionRuns'].append(dict(wallSeconds=time.perf_counter()-begin,
            sampledTreePeakRssBytes=usage.peak,sampledTreeCpuSeconds=sum(usage.cpu.values())))
        begin = time.perf_counter()
        with ResourceSampler() as usage:
            measure(source,SETTINGS)
        report['shotRuns'].append(dict(wallSeconds=time.perf_counter()-begin,
            sampledTreePeakRssBytes=usage.peak,sampledTreeCpuSeconds=sum(usage.cpu.values())))
    for accel in ('software','videotoolbox') if sys.platform=='darwin' else ('software',):
        try:
            _,result = measured(['ffmpeg','-v','error','-nostdin',*(['-hwaccel','videotoolbox'] if accel!='software' else []),
                                  '-i',source,'-t',args.seconds,'-an','-f','framemd5','-'])
            result.update(mode=accel,decodedFrameMd5=hashlib.sha256(_.stdout).hexdigest())
            report['decodeRuns'].append(result)
        except subprocess.CalledProcessError as exc:
            report['failures'].append(dict(decoder=accel,error=exc.stderr.decode()[-1200:]))
    report['shortStudySeconds'] = time.monotonic()-started
    report['sustained'] = []
    deadline = time.monotonic()+args.sustain_seconds
    while time.monotonic()<deadline:
        for name in modes:
            _,result = measured(['ffmpeg','-v','error','-nostdin','-i',source,'-t',args.seconds,'-vf',filters,
                                 '-filter_threads','2',*modes[name],'-an','-f','null','-'])
            report['sustained'].append(dict(encoder=name,**result))
    (out/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    for name in modes:
        rows = [row for row in report['runs'] if row['encoder']==name]
        if rows:
            print(name,'median seconds',round(statistics.median(row['wallSeconds'] for row in rows),3),
                  'SSIM',round(statistics.median(row['ssim'] for row in rows),5),flush=True)
    print(out/'report.json',flush=True)

if __name__=='__main__':
    main()
