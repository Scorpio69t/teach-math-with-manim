"""Validate the WorkBuddy bundle and create deterministic expert/skill/evaluation ZIPs.

Developer tool: Python 3.10+ and PyYAML (already used by Manim). No installation.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import struct
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import yaml

ROOT=Path(__file__).resolve().parent
PACKAGE=ROOT/'math-visualization'


def frontmatter(path):
    text=path.read_text(encoding='utf-8-sig')
    match=re.match(r'\A---\s*\n(.*?)\n---\s*\n',text,re.S)
    if not match: raise ValueError('Missing frontmatter: '+str(path))
    return yaml.safe_load(match.group(1))


def validate(root):
    meta=json.loads((root/'.codebuddy-plugin/plugin.json').read_text(encoding='utf-8'))
    required=['name','version','description','author','agents','agentName','expertType','displayName',
              'profession','displayDescription','avatar','categoryId','defaultInitPrompt','plugin','tags','quickPrompts']
    for field in required:
        if not meta.get(field): raise ValueError('Missing expert field: '+field)
    if meta['name']!=meta['plugin'] or meta['expertType']!='agent': raise ValueError('Invalid expert identity.')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',meta['author'].get('email','')): raise ValueError('Author email missing.')
    if not meta['author'].get('name'): raise ValueError('Author name missing.')
    if not 40<=len(meta['displayDescription']['zh'])<=50: raise ValueError('Chinese market description must be 40–50 characters.')
    if len(meta['tags'])!=3 or len(meta['quickPrompts'])!=3 or meta['defaultInitPrompt']!=meta['quickPrompts'][0]:
        raise ValueError('Market tags/quick prompts/default prompt mismatch.')
    for field in ['displayName','profession','displayDescription','defaultInitPrompt']:
        if not all(meta[field].get(language) for language in ['zh','en']): raise ValueError('Bilingual field incomplete: '+field)
    names=[]
    for relative in meta['agents']+meta['skills']+[meta['avatar']]:
        p=(root/relative).resolve()
        if not p.is_relative_to(root.resolve()) or not p.exists(): raise ValueError('Invalid package path: '+relative)
    for relative in meta['skills']:
        path=root/relative/'SKILL.md'; header=frontmatter(path); names.append(header['name'])
        for field in ['name','description','display_name','display_name_en','description_zh','description_en','version','author']:
            if not header.get(field): raise ValueError('Missing skill metadata: '+str(path)+': '+field)
        if header['name']!=path.parent.name or header['version']!=meta['version']: raise ValueError('Skill identity/version mismatch.')
    agent=frontmatter(root/meta['agents'][0])
    if agent['name']!=meta['agentName'] or sorted(agent['skills'])!=sorted(names): raise ValueError('Agent preloads do not match bundled skills.')
    png=(root/meta['avatar']).read_bytes()
    if png[:8]!=b'\x89PNG\r\n\x1a\n' or struct.unpack('>II',png[16:24])!=(512,512) or len(png)>500*1024:
        raise ValueError('Avatar must be 512x512 PNG below 500KB.')
    for path in root.rglob('*'):
        if not path.is_file() or '__pycache__' in path.parts: continue
        if path.suffix in {'.mp4','.wav','.mov','.zip','.pyc'}: raise ValueError('Unexpected generated media: '+str(path))
        if path.suffix in {'.md','.py','.json','.html'}:
            text=path.read_text(encoding='utf-8-sig')
            if '\ufffd' in text: raise ValueError('Replacement character in '+str(path))
            if path.suffix=='.py': ast.parse(text,filename=str(path))
            for relative in re.findall(r'@((?:references|templates)/[\w./-]+)',text):
                if not (path.parent/relative).is_file(): raise ValueError('Broken progressive reference: '+str(path)+': '+relative)
    return meta


def pack(output, entries):
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'w',compression=ZIP_DEFLATED,compresslevel=9) as archive:
        for name,data in sorted(entries.items()):
            item=ZipInfo(name,date_time=(2026,12,10,0,0,0)); item.compress_type=ZIP_DEFLATED
            item.external_attr=0o644<<16
            archive.writestr(item,data)
    with ZipFile(output) as archive:
        if archive.testzip(): raise ValueError('Archive CRC failure.')
    return {'file':output.name,'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'entries':len(entries)}


def collect(root,prefix):
    return {prefix+'/'+p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.log'}}


def build(output):
    meta=validate(PACKAGE); version=meta['version']; results=[]
    results.append(pack(output/f'math-visualization-v{version}.zip',collect(PACKAGE,'math-visualization')))
    for relative in meta['skills']:
        skill=PACKAGE/relative
        entries=collect(skill,skill.name)
        entries[skill.name+'/LICENSE']=(PACKAGE/'LICENSE').read_bytes()
        results.append(pack(output/f'{skill.name}-v{version}.zip',entries))
    evaluation=ROOT/'evaluation'
    header=json.loads((evaluation/'header.json').read_text(encoding='utf-8'))
    dimensions={d['key'] for d in header['profile']['dimensions']}
    if abs(sum(d['weight'] for d in header['profile']['dimensions'])-1)>1e-9: raise ValueError('Evaluation weights must sum to 1.')
    cases=[json.loads(line) for line in (evaluation/'cases.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    if len({c['case_name'] for c in cases})!=len(cases): raise ValueError('Duplicate evaluation names.')
    for case in cases:
        if not all(case.get(k) for k in ['case_name','user_question','expected','checklist_by_dim','anchors_by_dim']): raise ValueError('Incomplete evaluation case.')
        if set(case['checklist_by_dim'])!=dimensions or set(case['anchors_by_dim'])!=dimensions: raise ValueError('Evaluation dimensions mismatch.')
    results.append(pack(output/f'math-visualization-evaluation-v{version}.zip',{
        'header.json':(evaluation/'header.json').read_bytes(),'cases.jsonl':(evaluation/'cases.jsonl').read_bytes()}))
    report={'version':version,'archives':results,'evaluation_cases':len(cases),
            'note':'This build validates local package/schema only. Consult README and the client run report for WorkBuddy import evidence. This script does not perform online evaluation or official review.'}
    (output/'release-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'dist')
    args=parser.parse_args()
    try:
        print(json.dumps(build(args.output.resolve()),ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError,yaml.YAMLError) as exc:
        parser.exit(1,str(exc)+'\n')
