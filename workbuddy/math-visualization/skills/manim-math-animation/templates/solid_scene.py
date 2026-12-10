"""3D geometry with explicit low meshes and correctly replaced fixed captions.
Save as solid_scene.py. Run: python -m manim -qh solid_scene.py SolidScene
"""
import os
import platform
from manim import *

FONT = os.environ.get('MATHVIZ_FONT', {'Windows':'Microsoft YaHei','Darwin':'PingFang SC'}.get(platform.system(),'Noto Sans CJK SC'))


class SolidScene(ThreeDScene):
    def set_caption(self,message):
        new=Text(message,font=FONT,font_size=25).move_to(DOWN*3.2)
        if hasattr(self,'caption'):
            old=self.caption
            self.remove_fixed_in_frame_mobjects(old)
            self.remove(old)
            assert all(m not in self.camera.fixed_in_frame_mobjects for m in old.get_family())
            assert all(m not in self.get_mobject_family_members() for m in old.get_family())
        self.add_fixed_in_frame_mobjects(new)
        self.caption=new

    def construct(self):
        self.camera.background_color='#070C13'
        self.set_camera_orientation(phi=65*DEGREES,theta=-45*DEGREES)
        title=Text('镜头改变，空间对象没有改变',font=FONT,font_size=30).to_edge(UP,buff=.3)
        self.add_fixed_in_frame_mobjects(title)
        self.set_caption('先看球与坐标轴，字幕固定在屏幕下方。')
        axes=ThreeDAxes(x_range=[-2,2,1],y_range=[-2,2,1],z_range=[-2,2,1],
                        x_length=4,y_length=4,z_length=4)
        sphere=Sphere(radius=1.05,resolution=(8,16)).set_color(BLUE).set_opacity(.65)
        point=Dot3D(axes.c2p(1,0,0),radius=.07,resolution=(4,8),color=GOLD)
        self.add(axes,sphere,point)
        self.wait(1)
        self.set_caption('改变观察方向，同一点的空间坐标保持不变。')
        self.move_camera(theta=5*DEGREES,run_time=3)
        self.wait(1)
        self.set_caption('换句时卸下旧字，再把新字重新钉在屏幕上。')
        self.wait(2)
