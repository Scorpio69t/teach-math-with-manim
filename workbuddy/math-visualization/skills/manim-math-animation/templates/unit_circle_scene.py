"""One angle drives circle, projection, trace and values. Save as unit_circle_scene.py.
Run: python -m manim -qh unit_circle_scene.py UnitCircleScene
Adjust TROUGH_PAUSE to make a teaching revision without changing the mathematics.
"""
import math
import os
import platform
import numpy as np
from manim import *

FONT = os.environ.get('MATHVIZ_FONT', {'Windows':'Microsoft YaHei','Darwin':'PingFang SC'}.get(platform.system(),'Noto Sans CJK SC'))
TROUGH_PAUSE = 2.0


def model(theta):
    return {'circle':(math.cos(theta),math.sin(theta)), 'curve':(theta,math.sin(theta))}


class UnitCircleScene(Scene):
    def construct(self):
        self.camera.background_color = '#070C13'
        title = Text('同一个高度，怎样留下正弦曲线？',font=FONT,font_size=31).to_edge(UP,buff=.3)
        anchor = np.array([0.,-3.25,0.])
        caption = Text('右图横轴记录转角，单位是弧度。',font=FONT,font_size=25).move_to(anchor)
        radius, center = 1.5,np.array([-3.7,.1,0.])
        circle = Circle(radius=radius,color=BLUE).move_to(center)
        circle_axes = VGroup(Line(center+LEFT*1.8,center+RIGHT*1.8,color=GREY_B),
                             Line(center+DOWN*1.8,center+UP*1.8,color=GREY_B))
        axes = Axes(x_range=[0,TAU,PI/2],y_range=[-1.2,1.2,1],x_length=4.8,y_length=3.6,
                    tips=False,axis_config={'color':GREY_B,'stroke_width':1.5})
        axes.shift(np.array([.5,.1,0.])-axes.c2p(0,0))
        labels = VGroup(Text('转角 θ（弧度）',font=FONT,font_size=21).move_to([3.,-2.15,0]),
                        Text('单位圆',font=FONT,font_size=23).move_to([-3.7,-2.15,0]))
        angle = ValueTracker(0)
        def p():
            x,y=model(angle.get_value())['circle']; return center+radius*np.array([x,y,0])
        def q(): return axes.c2p(*model(angle.get_value())['curve'])
        radius_line = always_redraw(lambda:Line(center,p(),color=GOLD))
        cp = always_redraw(lambda:Dot(p(),color=GOLD,radius=.07))
        qp = always_redraw(lambda:Dot(q(),color=TEAL,radius=.07))
        same_height = always_redraw(lambda:DashedLine(p(),q(),color=TEAL,dash_length=.12,stroke_width=1.8))
        def trace():
            t=angle.get_value()
            points=[axes.c2p(a,math.sin(a)) for a in np.linspace(0,t,max(2,int(t*35)+2))]
            return VMobject(color=TEAL,stroke_width=3).set_points_as_corners(points)
        curve=always_redraw(trace)
        def display_height():
            value=math.sin(angle.get_value())
            return 0. if abs(value)<.0005 else value
        reading=always_redraw(lambda:Text(f'θ = {angle.get_value():.2f} rad    高度 = {display_height():+.2f}',
                                         font=FONT,font_size=24).move_to([0,2.55,0]))
        self.add(title,caption,circle,circle_axes,axes,labels,radius_line,cp,qp,same_height,curve,reading)
        self.wait(1)
        for target in [PI/2,PI,3*PI/2,TAU]:
            if target==TAU:
                caption.become(Text('继续转动，两边的高度始终对应。',font=FONT,font_size=25).move_to(anchor))
            self.play(angle.animate.set_value(target),run_time=1.5,rate_func=linear)
            if target==3*PI/2:
                caption.become(Text('负峰：圆上点、投影和描点一起停在高度−1。',font=FONT,font_size=25).move_to(anchor))
                if TROUGH_PAUSE > 0:
                    self.wait(TROUGH_PAUSE)
            else:
                self.wait(.5)
        caption.become(Text('一圈对应0到2π，形成一个完整周期。',font=FONT,font_size=25).move_to(anchor))
        self.wait(1)
        for mob in [radius_line,cp,qp,same_height,curve,reading]: mob.clear_updaters()
