# 场景、文字和相机的实现要点

目标验证环境为ManimCE0.21.0，不自动升级。其他版本先运行版本/API探测。官方文档：https://docs.manim.community/；动态文本：https://docs.manim.community/en/stable/reference/manim.mobject.text.text_mobject.Text.html；三维：https://docs.manim.community/en/stable/reference/manim.scene.three_d_scene.ThreeDScene.html。

## 文本与二维更新

Text用真实首句初始化，不能用空串或空白占位再next_to/to_edge。字幕有固定锚点；新文字先按同一锚点定位，再用become原位替换，避免remove/add闪烁。句子换完检查宽度和最多两行的高度；太长拆句，不无限缩字。

图内标签识别对象，字幕解释关系；不要另设状态条重复字幕。底板不等于额外叙述字幕。图和读数共用tracker，动态读数固定对齐，避免正负号变化引起跳动；负零应在显示层规范化，模型仍用真实零。

moving camera不是ThreeDCamera，不能调用其固定帧方法。需要屏幕叠加时，根据相机frame的位置和比例映射屏幕模板，文字在模板内排好再映射；换词后刷新。运镜后打开实际帧复核，不能只看世界坐标框。

## 三维fixed-frame换词

ThreeDScene中的固定字幕不是普通二维换词。需要创建新文字，再依次：

```python
new_label = Text(message, font=font_name, font_size=26).move_to(anchor)
self.remove_fixed_in_frame_mobjects(old_label)
self.remove(old_label)
self.add_fixed_in_frame_mobjects(new_label)
old_label = new_label
```

旧字形既要离开相机固定名单，也要从场景移除；不能只become后假定新字形仍被钉屏。模板solid_scene.py示范该流程。

标题、讲解面板、字幕属于屏幕层；点名和轴名属于空间标注，需要跟随空间位置并维持可读朝向，不能全部钉屏造成标签离开对象。Sphere、Cylinder、Surface显式给resolution，先低采样验证；只有数学关系需要时才使用三维，镜头每次只服务一个观察目的。

## 图形和API

只导入manim社区版，不用manimlib、ShowCreation、TextMobject等旧接口。Axes.plot明确范围；高斜率时对可见定义域裁切，不能让曲线越过上屏文字。TracedPath传位置callable，不传对象本身。清理已不用的updater后再淡出，避免对象被更新器重新出现。

比较不同函数时保持轴比例；变换对象、目标和引用对应。数学公式需要部分匹配时核对实际子对象，不按猜测的索引切片。复杂MathTex确认LaTeX工具链；中文用Text与实际存在的字体。不要为了规避字体缺字把公式符号悄悄换成另一种数学含义。

## 时序与审片

先可见对象，再讲它；画面变化结束后再读结论或读数。避免开头黑场配旁白、移动时字幕仍解释旧状态、尾卡和字幕重复。暂停时保留要比较的参照，运镜不要同时改关键参数。

源脚本可有单元断言，但成片还需要打开关键帧：首个有意义画面、构造完成、参数0与正负边界、文字换句后、运动停靠、相机变化后、结尾。逐帧扫描只能查特定指标，不能替代视觉和数学审看。

竖屏是一套新布局，不是横版中心裁切；先把图形、对照与标签放进9:16逻辑画幅，再渲染检查。画幅和帧率在渲染开始前设置，不边渲边改全局配置。
