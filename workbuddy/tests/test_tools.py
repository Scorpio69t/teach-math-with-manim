"""Regression tests for portable expert resources and observable tool behavior."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PACKAGE = Path(os.environ.get('MATHVIZ_PACKAGE_ROOT', Path(__file__).resolve().parents[1] / 'math-visualization'))
ANIMATION = PACKAGE / 'skills/manim-math-animation'
VIDEO = PACKAGE / 'skills/math-video-production'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PackageContractTests(unittest.TestCase):
    def test_author_and_resource_contract(self):
        meta = json.loads((PACKAGE / '.codebuddy-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertTrue(meta.get('author', {}).get('name'), 'missing publisher attribution')
        self.assertTrue(meta.get('author', {}).get('email'), 'missing public contact')
        for rel in meta['agents'] + meta['skills'] + [meta['avatar']]:
            self.assertTrue((PACKAGE / rel).exists(), rel)
        self.assertEqual(meta['defaultInitPrompt'], meta['quickPrompts'][0])
        self.assertEqual(len(meta['quickPrompts']), 3)

    def test_workflows_have_executable_resources(self):
        for rel in ['scripts/mathviz.py', 'templates/slope_scene.py',
                    'templates/unit_circle_scene.py', 'templates/solid_scene.py',
                    'templates/triangle_angles.py', 'references/math-checks.md']:
            self.assertTrue((ANIMATION / rel).is_file(), 'missing ' + rel)
        self.assertTrue((PACKAGE / 'skills/math-interactive-explorer/templates/quadratic.html').is_file())
        self.assertTrue((VIDEO / 'scripts/produce.py').is_file())


class SourceToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load(ANIMATION / 'scripts/mathviz.py', 'mathviz_tests')

    def test_empty_text_and_gl_are_rejected(self):
        result = self.mod.check_source('from manimlib import *\nclass A(Scene):\n def construct(self):\n  a=Text(" ")\n')
        codes = {item['code'] for item in result['errors']}
        self.assertIn('MANIM_GL', codes)
        self.assertIn('EMPTY_TEXT', codes)

    def test_syntax_errors_are_reported(self):
        self.assertFalse(self.mod.check_source('def bad(:')['ok'])

    def test_no_tex_is_required_for_plain_text(self):
        result = self.mod.check_source('from manim import *\nclass Demo(Scene):\n def construct(self):\n  self.add(Text("Hello"))\n')
        self.assertTrue(result['ok'])
        self.assertFalse(result['requires_latex'])
        self.assertEqual(result['scenes'], ['Demo'])

    def test_latex_and_missing_resolution_are_visible(self):
        result = self.mod.check_source('from manim import *\nclass Demo(ThreeDScene):\n def construct(self):\n  self.add(Sphere(), MathTex("x"))\n')
        self.assertTrue(result['requires_latex'])
        self.assertIn('DENSE_3D', {i['code'] for i in result['warnings']})

    def test_direct_scene_and_parent_inheritance(self):
        result = self.mod.check_source('from manim import *\nclass Base(Scene):\n def construct(self): pass\nclass Child(Base): pass\n')
        self.assertEqual(result['scenes'], ['Base', 'Child'])

    def test_frames_reject_outside_duration(self):
        self.assertEqual(self.mod.parse_times('0, 1.25, 2', 3), [0.0, 1.25, 2.0])
        with self.assertRaises(ValueError):
            self.mod.parse_times('3', 3)
        with self.assertRaises(ValueError):
            self.mod.parse_times('-1', 3)

    def test_render_missing_scene_fails_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'scene.py'
            p.write_text('from manim import *\nclass Demo(Scene):\n def construct(self): pass\n')
            result = subprocess.run([sys.executable, str(ANIMATION / 'scripts/mathviz.py'),
                                     'render', str(p), 'Missing', '--output', str(Path(tmp)/'out')],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((Path(tmp)/'out').exists())


class VideoToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load(VIDEO / 'scripts/produce.py', 'produce_tests')

    def test_cues_accept_gaps_and_reject_overlap(self):
        self.mod.validate_timeline({'duration': 4, 'cues': [
            {'start':0,'end':1,'text':'first'}, {'start':2,'end':3,'text':'second'}]})
        with self.assertRaises(ValueError):
            self.mod.validate_timeline({'duration':4, 'cues':[
                {'start':0,'end':2,'text':'first'}, {'start':1,'end':3,'text':'second'}]})

    def test_empty_out_of_bounds_and_nan_cues_fail(self):
        for cue in [{'start':0,'end':1,'text':' '}, {'start':-1,'end':1,'text':'x'},
                    {'start':0,'end':5,'text':'x'}, {'start':float('nan'),'end':1,'text':'x'}]:
            with self.assertRaises(ValueError):
                self.mod.validate_timeline({'duration':4,'cues':[cue]})

    def test_measured_audio_must_fit_each_cue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'speech.wav').write_bytes(b'test')
            data={'duration':4,'cues':[{'start':0,'end':1,'text':'x','audio':'speech.wav'}]}
            with patch.object(self.mod,'probe',return_value={'streams':[{'codec_type':'audio'}], 'format':{'duration':'1.01'}}):
                with self.assertRaises(ValueError): self.mod.measure_cues(data,root,'ffprobe')

    def test_measure_cues_resolves_relative_audio_and_keeps_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'speech.wav').write_bytes(b'test')
            data={'duration':4,'cues':[{'start':1,'end':2,'text':'x','audio':'speech.wav'}]}
            with patch.object(self.mod,'probe',return_value={'streams':[{'codec_type':'audio'}], 'format':{'duration':'.5'}}):
                values=self.mod.measure_cues(data,root,'ffprobe')
            self.assertEqual(values[0]['start'],1)
            self.assertEqual(values[0]['duration'],.5)
            self.assertEqual(Path(values[0]['file']),root/'speech.wav')

    def test_audio_never_truncates_speech(self):
        with self.assertRaises(ValueError):
            self.mod.check_narration_duration(5, 4, 1/60)
        with self.assertRaises(ValueError):
            self.mod.check_narration_duration(4.01, 4, 1/60)
        self.mod.check_narration_duration(3.9, 4, 1/60)

    def test_mismatching_intro_hash_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'intro.mp4'; f.write_bytes(b'test')
            with self.assertRaises(ValueError):
                self.mod.require_hash(f, '0'*64)

    def test_assemble_cannot_overwrite_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'movie.mp4'; f.write_bytes(b'test')
            with self.assertRaises(ValueError):
                self.mod.validate_destination(f, [f])

    def test_failure_never_publishes_half_pair(self):
        from argparse import Namespace
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); body=root/'body.mp4'; narration=root/'narration.wav'
            body.write_bytes(b'body'); narration.write_bytes(b'audio')
            out=root/'out'
            meta={'streams':[{'codec_type':'video','r_frame_rate':'30/1','duration':'2','width':640,'height':360},
                             {'codec_type':'audio'}], 'format':{'duration':'2'}}
            def fake_run(command,**kwargs):
                if str(command[-1]).endswith('_body_silent.mp4'):
                    raise ValueError('injected second-encode failure')
                Path(command[-1]).write_bytes(b'candidate')
                return ''
            args=Namespace(body=str(body),narration=str(narration),output=str(out),stem='lesson',
                           intro=None,intro_sha256=None,ffmpeg='ffmpeg',ffprobe='ffprobe')
            with patch.object(self.mod,'probe',return_value=meta),patch.object(self.mod,'run',side_effect=fake_run):
                with self.assertRaises(ValueError): self.mod.assemble(args)
            self.assertFalse((out/'lesson_voiced.mp4').exists())
            self.assertFalse((out/'lesson_body_silent.mp4').exists())
            self.assertEqual(body.read_bytes(),b'body')


class MathematicalModelTests(unittest.TestCase):
    def test_slope_boundary_and_measurement(self):
        mod = load(ANIMATION/'templates/slope_scene.py','slope_test')
        for k in [-3,-1,0,.5,1,2,3]:
            m=mod.model(k)
            self.assertAlmostEqual(m['dy']/m['dx'],k)
            x=mod.visible_domain(k)
            self.assertLessEqual(abs(x*k),2.6+1e-9)
        self.assertEqual(mod.visible_domain(0),2.6)

    def test_circle_height_matches_wave_and_unit_radius(self):
        import math
        mod=load(ANIMATION/'templates/unit_circle_scene.py','circle_test')
        for i in range(361):
            theta=2*math.pi*i/360
            m=mod.model(theta)
            self.assertAlmostEqual(sum(v*v for v in m['circle']),1)
            self.assertAlmostEqual(m['circle'][1],m['curve'][1])
        self.assertAlmostEqual(mod.model(1.5*math.pi)['curve'][1],-1)

    def test_circle_accepts_zero_and_positive_teaching_pause(self):
        from manim import tempconfig
        mod=load(ANIMATION/'templates/unit_circle_scene.py','circle_pause_test')
        with tempfile.TemporaryDirectory() as tmp:
            with tempconfig({'dry_run':True,'media_dir':tmp,'verbosity':'ERROR'}):
                for pause in (0.0,2.0):
                    with self.subTest(pause=pause):
                        mod.TROUGH_PAUSE=pause
                        mod.UnitCircleScene(skip_animations=True).render()

    def test_triangle_rigid_rotation_preserves_angle(self):
        import math
        import numpy as np
        mod=load(ANIMATION/'templates/triangle_angles.py','triangle_test')
        for top in [[.35,1.55,0],[-2.9,1,0],[3.6,1,0],[0,.1,0]]:
            data=mod.triangle_corners(top)
            self.assertAlmostEqual(sum(d['angle'] for d in data),math.pi)
            for d in data[:2]:
                before=d['points']; after=-(before-d['vertex'])+np.array(top)
                for i,j in [(0,1),(0,2),(1,2)]:
                    self.assertAlmostEqual(np.linalg.norm(before[i]-before[j]),np.linalg.norm(after[i]-after[j]))


if __name__ == '__main__':
    unittest.main()
