"""Portable, non-installing checks and render helpers. Python 3.10+."""
import argparse
import ast
from datetime import datetime, timezone
import importlib.util
import inspect
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def run(command, timeout=30):
    return subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=timeout, shell=False)


def name_of(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ''


def check_source(source):
    result = {'ok': True, 'errors': [], 'warnings': [], 'scenes': [], 'requires_latex': False}
    def add(level, code, node, message):
        result[level].append({'code': code, 'line': getattr(node, 'lineno', 0), 'message': message})
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        result.update(ok=False, errors=[{'code':'SYNTAX', 'line':exc.lineno, 'message':exc.msg}])
        return result
    known = {'Scene', 'MovingCameraScene', 'ThreeDScene', 'ZoomedScene', 'VectorScene', 'LinearTransformationScene'}
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    for _ in classes:
        for n in classes:
            if any(name_of(b) in known for b in n.bases):
                known.add(n.name)
    result['scenes'] = [n.name for n in classes if n.name in known]
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or '']
            if any(m == 'manimlib' or m.startswith('manimlib.') for m in modules):
                add('errors', 'MANIM_GL', node, 'Use Manim Community, not manimlib.')
        if not isinstance(node, ast.Call):
            continue
        name = name_of(node.func)
        if name in {'ShowCreation', 'TextMobject', 'TexMobject'}:
            add('errors', 'GL_API', node, 'Legacy ManimGL interface.')
        if name in {'Text', 'MarkupText'} and node.args:
            value = node.args[0]
            if isinstance(value, ast.Constant) and isinstance(value.value, str) and not value.value.strip():
                add('errors', 'EMPTY_TEXT', node, 'Initialize dynamic text with a real first sentence.')
        if name in {'Tex', 'MathTex'}:
            result['requires_latex'] = True
        if name in {'Sphere', 'Cylinder', 'Surface'} and not any(k.arg == 'resolution' for k in node.keywords):
            add('warnings', 'DENSE_3D', node, 'Set explicit low mesh resolution before preview.')
    if not result['scenes']:
        add('warnings', 'NO_SCENE', tree, 'No supported Scene subclass found; inspect aliases or external bases manually.')
    result['ok'] = not result['errors']
    return result


def parse_times(value, duration):
    times = [float(v.strip()) for v in value.split(',') if v.strip()]
    if not times or not all(math.isfinite(t) and 0 <= t < duration for t in times):
        raise ValueError('Frame times must be finite and inside [0, duration).')
    return times


def executable(value, default):
    found = value or shutil.which(default)
    if not found:
        raise ValueError(f'{default} unavailable; provide its existing path. No software was installed.')
    return str(found)


def probe(path, ffprobe=None):
    command = [executable(ffprobe, 'ffprobe'), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)]
    proc = run(command)
    if proc.returncode:
        raise ValueError(proc.stderr[-2000:])
    return json.loads(proc.stdout)


def doctor(args):
    workspace = Path(args.workspace).resolve()
    candidates = [Path(args.python or sys.executable)]
    for rel in ['.venv-manim/Scripts/python.exe', '.venv/Scripts/python.exe', '.venv-manim/bin/python', '.venv/bin/python']:
        if (workspace/rel).is_file():
            candidates.append(workspace/rel)
    records = []
    snippet = ('import json,sys,importlib.util; '
               'print(json.dumps({"python":sys.version.split()[0],"manim_available":importlib.util.find_spec("manim") is not None}))')
    for candidate in dict.fromkeys(str(p.resolve()) for p in candidates):
        try:
            proc = run([candidate, '-X', 'utf8', '-c', snippet])
            record = {'executable':candidate, 'probe_exit_code':proc.returncode}
            if proc.returncode == 0:
                record.update(json.loads(proc.stdout))
                if record['manim_available']:
                    detail = run([candidate, '-X', 'utf8', '-c',
                        'import json,manim,manimpango; print(json.dumps({"manim_version":manim.__version__,"chinese_fonts":[f for f in manimpango.list_fonts() if f in ["Microsoft YaHei","PingFang SC","Noto Sans CJK SC","Source Han Sans SC"]]}))'])
                    if detail.returncode == 0:
                        record.update(json.loads(detail.stdout))
                    else:
                        record['import_error'] = detail.stderr[-1000:]
            else:
                record['error'] = proc.stderr[-1000:]
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
            record = {'executable':candidate, 'error':str(exc)}
        records.append(record)
    emit({'workspace':str(workspace), 'interpreters':records,
          'tools_on_path':{n:shutil.which(n) for n in ['ffmpeg','ffprobe','latex','dvisvgm']},
          'note':'Probe only. Fonts and binaries outside PATH may already exist; do not reinstall blindly.'})
    return 0


def render(args):
    file = Path(args.file).resolve()
    if not file.is_file() or file.suffix != '.py':
        raise ValueError('Source must be an existing .py file.')
    report = check_source(file.read_text(encoding='utf-8-sig'))
    if not report['ok']:
        emit(report)
        return 1
    if args.scene not in report['scenes']:
        raise ValueError(f'Scene {args.scene!r} was not found: {report["scenes"]}')
    python = str(Path(args.python or sys.executable).resolve())
    version = run([python, '-c', 'import manim; print(manim.__version__)'])
    if version.returncode:
        raise ValueError('Selected Python cannot import Manim. Inspect doctor output; no installation attempted.\n' + version.stderr[-1500:])
    root = Path(args.output).resolve()
    root.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='render_', dir=root))
    quality = '-ql' if args.quality == 'low' else '-qh'
    command = [python, '-m', 'manim', quality, '--disable_caching', '--progress_bar', 'none',
               '--media_dir', str(output/'media'), str(file), args.scene]
    start = time.monotonic()
    try:
        proc = run(command, args.timeout)
        log = proc.stdout + '\n' + proc.stderr
        code = proc.returncode
    except subprocess.TimeoutExpired as exc:
        log = f'Timed out after {args.timeout}s.\n{exc}'
        code = 124
    videos = [p for p in (output/'media').rglob('*.mp4')
              if 'partial_movie_files' not in p.parts and p.stem == args.scene]
    success = code == 0 and bool(videos) and all(p.stat().st_size > 0 for p in videos)
    result = {'rendered':success, 'exit_code':code, 'manim_version':version.stdout.strip(),
              'quality':args.quality, 'elapsed_seconds':round(time.monotonic()-start, 3),
              'source':str(file), 'scene':args.scene, 'command':command,
              'videos':[str(p) for p in videos], 'source_check':report,
              'visual_review':'not_performed', 'mathematical_review':'not_performed',
              'utc':datetime.now(timezone.utc).isoformat()}
    (output/'render.log').write_text(log, encoding='utf-8')
    (output/'render_report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    emit({'report':str(output/'render_report.json'), **result})
    return 0 if success else 1


def frames(args):
    source = Path(args.file).resolve()
    meta = probe(source, args.ffprobe)
    times = parse_times(args.times, float(meta['format']['duration']))
    root = Path(args.output).resolve()
    root.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, timestamp in enumerate(times):
        target = root / f'{index+1:02d}_{timestamp:.3f}s.png'
        if target.exists():
            raise ValueError(f'Frame already exists: {target}')
        proc = run([executable(args.ffmpeg, 'ffmpeg'), '-v', 'error', '-n', '-ss', str(timestamp),
                    '-i', str(source), '-frames:v', '1', str(target)])
        if proc.returncode or not target.is_file():
            raise ValueError('Frame extraction failed: ' + proc.stderr[-1500:])
        paths.append(str(target))
    emit({'source':str(source), 'frames':paths, 'visual_review':'not_performed'})
    return 0


def api(args):
    import manim
    obj = manim
    for part in args.name.split('.'):
        if part.startswith('_') or not hasattr(obj, part):
            raise ValueError('Public API not found: ' + args.name)
        obj = getattr(obj, part)
    try:
        signature = str(inspect.signature(obj))
    except (ValueError, TypeError):
        signature = 'Signature unavailable; inspect official documentation.'
    emit({'manim_version':manim.__version__, 'name':args.name, 'signature':signature,
          'doc':(inspect.getdoc(obj) or '')[:1800]})
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('doctor'); p.add_argument('--workspace', default='.'); p.add_argument('--python'); p.set_defaults(handler=doctor)
    p = sub.add_parser('check'); p.add_argument('file')
    def check(args):
        result = check_source(Path(args.file).read_text(encoding='utf-8-sig')); emit(result)
        return 0 if result['ok'] else 1
    p.set_defaults(handler=check)
    p = sub.add_parser('render'); p.add_argument('file'); p.add_argument('scene'); p.add_argument('--python')
    p.add_argument('--output', required=True); p.add_argument('--quality', choices=['low','high'], default='low')
    p.add_argument('--timeout', type=int, default=600); p.set_defaults(handler=render)
    p = sub.add_parser('frames'); p.add_argument('file'); p.add_argument('--times', required=True)
    p.add_argument('--output', required=True); p.add_argument('--ffmpeg'); p.add_argument('--ffprobe'); p.set_defaults(handler=frames)
    p = sub.add_parser('api'); p.add_argument('name'); p.set_defaults(handler=api)
    args = parser.parse_args()
    try:
        return args.handler(args)
    except (OSError, ValueError, subprocess.TimeoutExpired, ImportError) as exc:
        emit({'ok':False, 'error':str(exc)})
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
