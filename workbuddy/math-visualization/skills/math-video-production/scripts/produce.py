"""Validate lesson timelines and create matching voiced/body-silent editions.

Uses existing ffmpeg/ffprobe binaries. Never installs software or generates speech.
"""
import argparse
from array import array
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def run(command, timeout=600, binary=False):
    options = {} if binary else {'text':True, 'encoding':'utf-8', 'errors':'replace'}
    proc = subprocess.run(command, capture_output=True, timeout=timeout, shell=False, **options)
    if proc.returncode:
        stderr = proc.stderr.decode('utf-8', errors='replace') if binary else proc.stderr
        raise ValueError('Media operation failed: ' + stderr[-2500:])
    return proc.stdout


def tool(value, name):
    path = value or shutil.which(name)
    if not path:
        raise ValueError(f'{name} unavailable. Supply an existing binary; no installation attempted.')
    return str(path)


def probe(file, ffprobe):
    return json.loads(run([ffprobe, '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(file)]))


def video(meta):
    return next(s for s in meta['streams'] if s['codec_type'] == 'video')


def duration(meta):
    return float(meta['format']['duration'])


def has_audio(meta):
    return any(s['codec_type'] == 'audio' for s in meta['streams'])


def validate_timeline(data):
    length = float(data['duration'])
    if not math.isfinite(length) or length <= 0:
        raise ValueError('Timeline duration must be positive and finite.')
    if not isinstance(data.get('cues'), list) or not data['cues']:
        raise ValueError('Timeline needs nonempty cues.')
    previous = 0.0
    for index, cue in enumerate(data['cues']):
        a, b = float(cue['start']), float(cue['end'])
        if not all(math.isfinite(v) for v in [a,b]) or not 0 <= a < b <= length:
            raise ValueError(f'Cue {index+1} outside body duration.')
        if a < previous:
            raise ValueError(f'Cue {index+1} overlaps or is out of order.')
        if not isinstance(cue.get('text'), str) or not cue['text'].strip():
            raise ValueError(f'Cue {index+1} has blank narration.')
        previous = b
    return {'ok':True, 'duration':length, 'cues':len(data['cues']), 'audio_measured':False}


def check_narration_duration(audio_duration, body_duration, tolerance):
    if not all(math.isfinite(v) and v > 0 for v in [audio_duration,body_duration]):
        raise ValueError('Media durations must be finite and positive.')
    # Frame tolerance is not permission to cut speech; allow only arithmetic noise.
    if audio_duration > body_duration + min(abs(tolerance), 1e-6):
        raise ValueError(f'Narration ({audio_duration:.3f}s) exceeds body ({body_duration:.3f}s); revise timing rather than truncate.')


def sha256(file):
    h = hashlib.sha256()
    with Path(file).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def require_hash(path, expected):
    if not expected or not re.fullmatch('[0-9a-fA-F]{64}', expected) or sha256(path) != expected.lower():
        raise ValueError('Locked intro SHA256 missing or mismatched. Original was not changed.')


def validate_destination(destination, sources):
    target = Path(destination).resolve()
    if target in {Path(s).resolve() for s in sources} or target.exists():
        raise ValueError('Output must be new and cannot overwrite a source: ' + str(target))


def publish_files(pairs):
    created=[]
    try:
        for source,destination in pairs:
            with Path(destination).open('xb') as target:
                created.append(Path(destination))
                with Path(source).open('rb') as data:
                    shutil.copyfileobj(data,target)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def measure_cues(data,base,ffprobe):
    validate_timeline(data)
    measured=[]
    for index,cue in enumerate(data['cues']):
        if not isinstance(cue.get('audio'),str) or not cue['audio'].strip():
            raise ValueError(f'Cue {index+1} needs an existing audio file; this tool does not create speech.')
        path=(Path(base)/cue['audio']).resolve()
        if not path.is_file():
            raise ValueError('Missing cue audio: '+str(path))
        meta=probe(path,ffprobe)
        if not has_audio(meta): raise ValueError('Cue file has no audio: '+str(path))
        length=duration(meta)
        check_narration_duration(length,float(cue['end'])-float(cue['start']),1e-6)
        measured.append({'file':str(path),'start':float(cue['start']),'duration':length,'cue':index+1})
    return measured


def mix(args):
    ffmpeg,ffprobe=tool(args.ffmpeg,'ffmpeg'),tool(args.ffprobe,'ffprobe')
    timeline=Path(args.file).resolve()
    data=json.loads(timeline.read_text(encoding='utf-8-sig'))
    measured=measure_cues(data,timeline.parent,ffprobe)
    output=Path(args.output).resolve()
    if output.suffix.lower()!='.wav': raise ValueError('Mix output must be .wav to avoid codec padding.')
    report_path=output.with_suffix('.report.json')
    for target in [output,report_path]: validate_destination(target,[timeline]+[m['file'] for m in measured])
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.mathviz_mix_',dir=output.parent) as tmp:
        tmp=Path(tmp); candidate=tmp/output.name
        command=[ffmpeg,'-v','error','-n']
        filters=[]
        for index,m in enumerate(measured):
            command+=['-i',m['file']]
            delay=round(m['start']*1000)
            filters.append(f'[{index}:a:0]aresample=48000,aformat=channel_layouts=stereo,adelay={delay}:all=1[a{index}]')
        inputs=''.join(f'[a{i}]' for i in range(len(measured)))
        filters.append(inputs+f'amix=inputs={len(measured)}:duration=longest:dropout_transition=0:normalize=0,apad,atrim=duration={data["duration"]}[a]')
        run(command+['-filter_complex',';'.join(filters),'-map','[a]','-c:a','pcm_s16le','-ar','48000','-ac','2',str(candidate)])
        actual=duration(probe(candidate,ffprobe))
        if abs(actual-float(data['duration']))>1/48000+1e-6: raise ValueError('Mixed waveform has unexpected duration.')
        report={'ok':True,'file':str(output),'duration':actual,'measured_cues':measured,
                'sha256':sha256(candidate),'speech_content_review':'not_performed'}
        candidate_report=tmp/report_path.name
        candidate_report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        publish_files([(candidate,output),(candidate_report,report_path)])
    print(json.dumps(report,ensure_ascii=False,indent=2)); return 0


def audio_rms(path, start, length, ffmpeg):
    raw = run([ffmpeg, '-v','error','-ss',str(start),'-i',str(path),'-t',str(length),
               '-vn','-ac','1','-ar','8000','-f','f32le','pipe:1'], binary=True)
    samples = array('f'); samples.frombytes(raw)
    if sys.byteorder != 'little':
        samples.byteswap()
    if not samples:
        raise ValueError('No decoded audio samples in requested interval.')
    return math.sqrt(sum(v*v for v in samples)/len(samples))


def frame_digest(path, ffmpeg):
    raw = run([ffmpeg,'-v','error','-i',str(path),'-map','0:v:0','-an','-f','framemd5','pipe:1'])
    lines = [line for line in raw.splitlines() if line and not line.startswith('#')]
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest(), len(lines)


def assemble(args):
    ffmpeg, ffprobe = tool(args.ffmpeg,'ffmpeg'), tool(args.ffprobe,'ffprobe')
    body, narration = Path(args.body).resolve(), Path(args.narration).resolve()
    sources = [body,narration]
    intro = Path(args.intro).resolve() if args.intro else None
    if intro:
        sources.append(intro); require_hash(intro, args.intro_sha256)
    for source in sources:
        if not source.is_file():
            raise ValueError('Missing source: ' + str(source))
    if not re.fullmatch(r'[\w.-]+',args.stem) or args.stem in {'.','..'}:
        raise ValueError('Stem must be a simple filename without slashes.')
    root = Path(args.output).resolve()
    voiced = root / f'{args.stem}_voiced.mp4'
    silent = root / f'{args.stem}_body_silent.mp4'
    report_path = root / f'{args.stem}_report.json'
    for destination in [voiced,silent,report_path]:
        validate_destination(destination,sources)
    bmeta, ameta = probe(body,ffprobe), probe(narration,ffprobe)
    if not has_audio(ameta):
        raise ValueError('Narration source has no audio stream.')
    bv = video(bmeta)
    rate = Fraction(bv['r_frame_rate']); fps = float(rate)
    if fps <= 0:
        raise ValueError('Invalid video frame rate.')
    body_duration = float(bv.get('duration',duration(bmeta)))
    check_narration_duration(duration(ameta),body_duration,1/fps)
    intro_duration = 0.0
    if intro:
        imeta = probe(intro,ffprobe); iv = video(imeta)
        if (iv['width'],iv['height'],Fraction(iv['r_frame_rate'])) != (bv['width'],bv['height'],rate):
            raise ValueError('Intro and body dimensions/frame rates differ; prepare matching sources first.')
        if not has_audio(imeta):
            raise ValueError('Selected intro has no sound; supply the intended music edition.')
        intro_duration = float(iv.get('duration',duration(imeta)))
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.mathviz_build_',dir=root) as work:
        work = Path(work)
        picture = work/'picture.mp4'
        candidate_voiced=work/voiced.name
        candidate_silent=work/silent.name
        if intro:
            command = [ffmpeg,'-v','error','-n','-i',str(intro),'-i',str(body),'-filter_complex',
                '[0:v:0]setpts=PTS-STARTPTS[v0];[1:v:0]setpts=PTS-STARTPTS[v1];[v0][v1]concat=n=2:v=1:a=0[v]',
                '-map','[v]']
        else:
            command = [ffmpeg,'-v','error','-n','-i',str(body),'-map','0:v:0']
        run(command+['-an','-c:v','libx264','-preset','medium','-crf','18','-pix_fmt','yuv420p',
                     '-r',str(rate),'-movflags','+faststart',str(picture)])
        picture_meta = probe(picture,ffprobe)
        full_duration = float(video(picture_meta).get('duration',duration(picture_meta)))
        if abs(full_duration-(body_duration+intro_duration)) > 2/fps:
            raise ValueError('Assembled frame duration differs from source durations.')
        for output, with_voice in [(candidate_voiced,True),(candidate_silent,False)]:
            command = [ffmpeg,'-v','error','-n','-i',str(picture)]
            if intro:
                command += ['-i',str(intro),'-i',str(narration)]
                intro_audio = f'[1:a:0]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={intro_duration},asetpts=PTS-STARTPTS[ia];'
                body_audio = (f'[2:a:0]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={body_duration},asetpts=PTS-STARTPTS[ba];'
                              if with_voice else f'anullsrc=r=48000:cl=stereo,atrim=duration={body_duration},asetpts=PTS-STARTPTS[ba];')
                filters = intro_audio+body_audio+'[ia][ba]concat=n=2:v=0:a=1[a]'
            else:
                command += ['-i',str(narration)]
                filters = (f'[1:a:0]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={body_duration},asetpts=PTS-STARTPTS[a]'
                           if with_voice else f'anullsrc=r=48000:cl=stereo,atrim=duration={body_duration},asetpts=PTS-STARTPTS[a]')
            run(command+['-filter_complex',filters,'-map','0:v:0','-map','[a]','-c:v','copy','-c:a','aac','-b:a','192k',
                         '-t',str(full_duration),'-movflags','+faststart',str(output)])
        vd,nv = frame_digest(candidate_voiced,ffmpeg), frame_digest(candidate_silent,ffmpeg)
        guard = max(.05,2/fps)
        # AAC windows can ring at a join; report this unmeasured boundary explicitly.
        sample_start = intro_duration+guard if intro else 0
        sample_length = body_duration-guard if intro else body_duration
        if sample_length <= 0:
            raise ValueError('Body is too short for a meaningful audio check.')
        silent_rms = audio_rms(candidate_silent,sample_start,sample_length,ffmpeg)
        voiced_rms = audio_rms(candidate_voiced,sample_start,sample_length,ffmpeg)
        intro_rms = audio_rms(candidate_silent,0,max(.01,intro_duration-guard),ffmpeg) if intro else None
        ok = vd == nv and silent_rms < 1e-5 and voiced_rms > 1e-5 and (intro_rms is None or intro_rms>1e-5)
        if not ok:
            raise ValueError(f'Candidate media verification failed: frames_equal={vd==nv}, silent_rms={silent_rms}, voiced_rms={voiced_rms}, intro_rms={intro_rms}')
        report = {'ok':ok,'voiced':str(voiced),'body_silent':str(silent),'video_frames_equal':vd==nv,
                  'decoded_frames':vd[1],'body_seconds':body_duration,'intro_seconds':intro_duration,
                  'dimensions':[bv['width'],bv['height']],'fps':str(rate),'body_silent_rms':silent_rms,
                  'body_voiced_rms':voiced_rms,'intro_rms':intro_rms,'boundary_guard_seconds':guard,
                  'sha256':{p.name:sha256(p) for p in [candidate_voiced,candidate_silent]},
                  'source_sha256':{role:{'path':str(path),'sha256':sha256(path)} for role,path in
                                   [('body',body),('narration',narration)]+([('intro',intro)] if intro else [])},
                  'picture_reencoded':True,'visual_review':'not_performed','speech_content_review':'not_performed'}
        candidate_report=work/report_path.name
        candidate_report.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        publish_files([(candidate_voiced,voiced),(candidate_silent,silent),(candidate_report,report_path)])
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if ok else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command',required=True)
    t = sub.add_parser('timeline'); t.add_argument('file')
    i = sub.add_parser('inspect'); i.add_argument('file'); i.add_argument('--ffprobe')
    m = sub.add_parser('mix'); m.add_argument('file'); m.add_argument('--output',required=True)
    m.add_argument('--ffmpeg'); m.add_argument('--ffprobe')
    a = sub.add_parser('assemble')
    for name in ['body','narration','output']:
        a.add_argument('--'+name,required=True)
    a.add_argument('--stem',default='lesson'); a.add_argument('--intro'); a.add_argument('--intro-sha256')
    a.add_argument('--ffmpeg'); a.add_argument('--ffprobe')
    args = p.parse_args()
    try:
        if args.command == 'timeline':
            result = validate_timeline(json.loads(Path(args.file).read_text(encoding='utf-8-sig')))
            print(json.dumps(result)); return 0
        if args.command == 'inspect':
            print(json.dumps(probe(args.file,tool(args.ffprobe,'ffprobe')),ensure_ascii=False,indent=2)); return 0
        if args.command == 'mix': return mix(args)
        return assemble(args)
    except (ValueError,OSError,KeyError,StopIteration,subprocess.TimeoutExpired) as exc:
        error={'ok':False,'error':str(exc)}
        if args.command=='assemble':
            try:
                root=Path(args.output).resolve(); root.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',prefix='failed_',suffix='.json',dir=root,delete=False) as out:
                    json.dump(error,out,ensure_ascii=False,indent=2); error['error_report']=out.name
            except OSError:
                pass
        print(json.dumps(error,ensure_ascii=False)); return 1


if __name__ == '__main__':
    raise SystemExit(main())
