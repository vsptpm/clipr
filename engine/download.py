"""Rights-confirmed single-video acquisition. No AI, cookies, DRM bypass or remote plugins."""
import json
import math
import os
from pathlib import Path
import time

from . import duration
from .language import metadata_evidence
from .media import probe
from .workspace import ResourceLimit, check_disk, check_memory, folder_bytes, limits, workspace
from .youtube import video_id

HELD_OUT_VIDEO = 'r2nlcsUDopQ'


def identifier(url):
    value = video_id(url)
    if value == HELD_OUT_VIDEO:
        raise ValueError('This held-out source is reserved for EVL-006 and cannot be downloaded')
    return value


def byte_limit():
    value = min(int(os.getenv('CLIPR_MAX_BYTES',str(2**31))),
                int(os.getenv('CLIPR_YOUTUBE_MAX_BYTES',str(512*2**20))))
    if value <= 0:
        raise ValueError('YouTube download size limit must be positive')
    return value


def arguments(cmd):
    cmd.add_argument('url')
    cmd.add_argument('--confirm-rights',required=True,action='store_true')
    cmd.add_argument('--height',type=int,choices=(480,720,1080),default=720)
    cmd.add_argument('--duration',type=float,required=True,help='Expected project source duration in seconds')
    cmd.add_argument('--language',default='en')
    cmd.add_argument('--output',required=True,type=Path,help='New MP4 destination')
    cmd.add_argument('--progress',type=Path,help='JSON file updated with bytes done against the exact total, when YouTube states it')


def acquire(url, target, expected_seconds, language='en', height=720, *, rights=False, factory=None, progress=None):
    # These checks precede importing or constructing the network client.
    if rights is not True:
        raise ValueError('Confirm permission to download and edit this source')
    key = identifier(url)
    if height not in (480,720,1080):
        raise ValueError('Choose 480p, 720p or 1080p')
    duration.project(expected_seconds,language)
    if not math.isfinite(expected_seconds) or expected_seconds <= 0:
        raise ValueError('Invalid expected duration')
    target = Path(target).resolve()
    if target.suffix.lower()!='.mp4' or target.exists():
        raise ValueError('Download destination must be a new MP4 file')
    target.parent.mkdir(parents=True,exist_ok=True)
    maximum = byte_limit()
    timeout = int(os.getenv('CLIPR_YOUTUBE_TIMEOUT_SECONDS','3600'))
    if timeout<=0:
        raise ValueError('YouTube download timeout must be positive')
    check_disk(target.parent)
    if factory is None:
        try:
            os.environ['YTDLP_NO_PLUGINS'] = '1'
            from yt_dlp import YoutubeDL
        except ImportError:
            raise ValueError('Install the downloader with: python -m pip install -r requirements-download.txt') from None
        factory = YoutubeDL
    canonical = f'https://www.youtube.com/watch?v={key}'
    with workspace('download',root=target.parent) as work:
        started = time.monotonic()
        def guard(_=None):
            check_disk(work)
            check_memory()
            size = folder_bytes(work)
            cap = min(maximum*2,limits()['maxTempBytes'] or maximum*2)
            if size>cap:
                raise ResourceLimit('Download staging exceeds its storage budget')
            if time.monotonic()-started>timeout:
                raise ResourceLimit('YouTube download timed out; retry starts a fresh transfer')
        # Bytes done against the exact size of the chosen formats (UIX-025). The total is known only when YouTube
        # states an exact size for every chosen format; otherwise nothing is written and Studio shows an
        # indeterminate bar. An approximate size is never used as a total.
        expected, done, written = None, {}, [0.0]
        def report(state=None):
            if progress is None or expected is None or not isinstance(state,dict):
                return
            name = state.get('filename') or state.get('tmpfilename') or ''
            value = (state.get('total_bytes') or state.get('downloaded_bytes')) if state.get('status')=='finished' else state.get('downloaded_bytes')
            if isinstance(value,(int,float)) and value>=0:
                done[name] = value
            if time.monotonic()-written[0]<0.5 and state.get('status')!='finished':
                return
            written[0] = time.monotonic()
            temporary = Path(str(progress)+'.part')
            temporary.write_text(json.dumps(dict(doneBytes=min(sum(done.values()),expected),totalBytes=expected)),encoding='utf-8')
            os.replace(temporary,progress)
        def match(info, *, incomplete=False):
            # yt-dlp invokes this on the actual download metadata as well as our preflight.
            if incomplete:
                return None
            if info.get('id') != key or info.get('_type','video')!='video':
                return 'Only the matching single YouTube video can be downloaded'
            if info.get('is_live') or info.get('live_status') in ('is_live','is_upcoming'):
                return 'Live and upcoming streams are not supported'
            seconds = info.get('duration')
            if not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or abs(seconds-expected_seconds)>2:
                return 'Video duration differs from the project; create a matching project'
            if info.get('has_drm'):
                return 'DRM-protected media is not supported'
            if (info.get('filesize') or 0)>maximum:
                return 'Video exceeds the configured download size limit'
            return None
        options = dict(
            noplaylist=True,quiet=True,no_warnings=True,ignoreerrors=False,
            # H.264/AAC MP4 plays in Studio on both Windows and macOS without transcoding the source.
            format=f'bv[ext=mp4][vcodec^=avc1][height<={height}]+ba[ext=m4a]/b[ext=mp4][vcodec^=avc1][height<={height}]',
            merge_output_format='mp4',outtmpl=str(work/'source.%(ext)s'),
            max_filesize=maximum,overwrites=False,continuedl=False,
            socket_timeout=20,retries=2,fragment_retries=2,concurrent_fragment_downloads=1,
            progress_hooks=[guard,report],postprocessor_hooks=[guard],match_filter=match,
            # Use the existing native Node runtime and bundled challenge scripts only.
            js_runtimes={'node':{}},remote_components=set(),
            plugin_dirs=[],cachedir=False,usenetrc=False,
        )
        with factory(options) as downloader:
            info = downloader.extract_info(canonical,download=False)
            if not isinstance(info,dict):
                raise ValueError('YouTube did not return a downloadable video')
            reason = match(info)
            if reason:
                raise ValueError(reason)
            chosen = info.get('requested_formats') or [info]
            sizes = [item.get('filesize') for item in chosen]
            if sizes and all(isinstance(size,int) and size>0 for size in sizes):
                expected = sum(sizes)
            guard()
            downloaded = downloader.extract_info(canonical,download=True)
            if not isinstance(downloaded,dict) or (reason := match(downloaded)):
                raise ValueError(reason or 'YouTube returned no downloadable media')
        guard()
        source = work/'source.mp4'
        if not source.is_file() or source.is_symlink() or source.stat().st_size>maximum:
            raise ValueError('Download is missing or exceeds the configured size limit')
        meta = probe(source)
        if abs(meta['duration']-expected_seconds)>2:
            raise ValueError('Downloaded media duration differs from the project')
        if meta['height']>height or not meta['hasAudio']:
            raise ValueError('Downloaded source must contain audio and respect the selected resolution')
        if target.exists():
            raise ValueError('Download destination already exists')
        # Same-volume hard-link publication is atomic and refuses an existing
        # destination, even if another process creates it after our first check.
        os.link(source,target)
        source.unlink()
    # Spoken-language evidence from the metadata already fetched (LNG-001): no extra request, no URLs kept.
    # Most Replayed (EVD-035) comes in the same metadata: kept with its provenance, validated against the downloaded
    # media's duration; a video without it is normal. Never a virality score.
    from .replay import evidence as replay_evidence
    return dict(videoId=key,metadata=meta,heightLimit=height,bytes=target.stat().st_size,
                languageEvidence=metadata_evidence(downloaded),
                replayHeatmap=replay_evidence(downloaded,meta['duration'],key))


def execute(args):
    result = acquire(args.url,args.output,args.duration,args.language,args.height,rights=args.confirm_rights,
                     progress=getattr(args,'progress',None))
    args.output.with_suffix('.json').write_text(json.dumps(result),encoding='utf-8')
    print('Source downloaded and validated locally. No AI analysis was requested.')
