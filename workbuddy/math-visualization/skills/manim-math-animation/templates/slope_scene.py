"""Equal-scale slope exploration. Save as slope_scene.py.
Run: python -m manim -qh slope_scene.py SlopeScene
No LaTeX or external assets. Set MATHVIZ_FONT to an existing font if needed.
"""
import os
import platform
import numpy as np
from manim import *

FONT = os.environ.get('MATHVIZ_FONT', {'Windows':'Microsoft YaHei','Darwin':'PingFang SC'}.get(platform.system(),'Noto Sans CJK SC'))
K_TARGET = 2.0
CAPTION_POS = np.array([0.,-3.25,0.])


def visible_domain(k, limit=2.6):
    return min(limit, limit/abs(k)) if abs(k)>1e-12 else limit


def model(k):
    return {'start':(0.,0.), 'corner':(1.,0.), 'end':(1.,k), 'dx':1.,'dy':k}


class SlopeScene(Scene):
    def construct(self):
        self.camera.background_color = '#070C13'
        title = Text('斜率：向右一步，纵向变多少？',font=FONT,font_size=32).to_edge(UP,buff=.3)
        caption = Text('同一坐标系里，横纵单位长度相同。',font=FONT,font_size=25).move_to(CAPTION_POS)
        axes = Axes(x_range=[-3,3,1],y_range=[-3,3,1],x_length=5.2,y_length=5.2,tips=False,
                    axis_config={'stroke_width':1.6,'color':GREY_B}).shift(LEFT*2)
        axis_labels=VGroup(Text('x',font=FONT,font_size=20).next_to(axes.x_axis.get_end(),RIGHT,buff=.13),
                           Text('y',font=FONT,font_size=20).next_to(axes.y_axis.get_end(),UP,buff=.1))
        for value in [-2,-1,1,2]:
            axis_labels.add(Text(str(value),font=FONT,font_size=17,color=GREY_B).next_to(axes.c2p(value,0),DOWN,buff=.1))
            axis_labels.add(Text(str(value),font=FONT,font_size=17,color=GREY_B).next_to(axes.c2p(0,value),LEFT,buff=.1))
        k = ValueTracker(1.)
        def line():
            value = k.get_value(); x = visible_domain(value)
            return Line(axes.c2p(-x,-x*value),axes.c2p(x,x*value),color=GOLD,stroke_width=4)
        graph = always_redraw(line)
        def measurement():
            value = model(k.get_value())
            return VGroup(Line(axes.c2p(*value['start']),axes.c2p(*value['corner']),color=BLUE),
                          Line(axes.c2p(*value['corner']),axes.c2p(*value['end']),color=TEAL),
                          Dot(axes.c2p(*value['end']),color=GOLD,radius=.055))
        measure = always_redraw(measurement)
        panel_anchor = np.array([3.4,.7,0.])
        def reading():
            value = k.get_value()
            if abs(value)<.0005: value=0.
            return VGroup(Text('y = kx',font=FONT,font_size=34),
                          Text(f'k = {value:+.2f}',font=FONT,font_size=30,color=GOLD),
                          Text('向右 1',font=FONT,font_size=27,color=BLUE),
                          Text(f'纵向变化 {value:+.2f}',font=FONT,font_size=27,color=TEAL)
                          ).arrange(DOWN,buff=.35).move_to(panel_anchor)
        panel = always_redraw(reading)
        self.add(title,caption,axes,axis_labels,graph,measure,panel)
        self.wait(1)
        self.play(k.animate.set_value(K_TARGET),run_time=2,rate_func=linear)
        self.wait(1)
        caption.become(Text('让k逐渐减小到0，再看水平线。',font=FONT,font_size=25).move_to(CAPTION_POS))
        self.play(k.animate.set_value(0),run_time=1.5,rate_func=linear)
        caption.become(Text('k = 0时，直线是水平线。',font=FONT,font_size=25).move_to(CAPTION_POS))
        self.wait(1)
        caption.become(Text('再把k调到负数，观察直线的变化。',font=FONT,font_size=25).move_to(CAPTION_POS))
        self.play(k.animate.set_value(-1),run_time=1.5,rate_func=linear)
        caption.become(Text('k为负：向右移动，纵坐标减小。',font=FONT,font_size=25).move_to(CAPTION_POS))
        self.wait(2)
        for mob in [graph,measure,panel]: mob.clear_updaters()
