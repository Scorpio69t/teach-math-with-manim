---
name: manim-math-animation
display_name: 数学教学动画
display_name_en: Verified Math Animation
description: "Use for creating, modifying, rendering or reviewing Manim Community mathematical teaching animations and their storyboard, geometry and dynamic labels."
description_zh: 根据数学关系设计分镜，生成和修改Manim场景，探测环境并检查渲染产物。
description_en: Design, implement and verify mathematical teaching scenes in Manim Community.
version: 2.0.0
author: 成都智序云洲科技
examples_zh:
  - 比较一次函数的正负斜率，图像和读数同步变化。
  - 单位圆生成正弦曲线，在负峰共同停两秒。
  - 检查三维字幕换词后的残影与画面定位。
examples_en:
  - Compare positive and negative slopes using one shared parameter.
  - Trace a sine wave from the unit circle with a synchronized trough pause.
  - Verify fixed-frame captions while a 3D camera moves.
---

# 数学教学动画

把数学关系落实为可修改、能检查的ManimCE场景。按实际任务使用工具，不把每次回答都扩成制作工程。

## 输入与选择

提取知识点及学段、视觉主角、动作与参照、节奏/停顿、所需交付物。缺少一般偏好可默认中文、二维、黑底横版；会改变结论的条件须先确定。用户要求可拖动演示时交给交互图技能；只要数学解释时不强制写动画。

## 数学、模板与布局

先读 @references/math-checks.md 中对应题型；写代码或审片时读 @references/scene-craft.md。默认从最接近的模板改：

| 文件（相对于本技能目录） | 场景类 | 适用任务 |
| --- | --- | --- |
| templates/slope_scene.py | SlopeScene | 等比例坐标、参数与测量同源、零与负值 |
| templates/unit_circle_scene.py | UnitCircleScene | 转角、同高投影、保留轨迹、同步停顿 |
| templates/triangle_angles.py | OpeningScene | 角纸片刚性搬运、平行线和内错角 |
| templates/solid_scene.py | SolidScene | 低网格三维几何、固定字幕正确换词 |

模板自包含，不依赖作者的生产目录。每个模板都有可调项；改题时先核对数学模型，不能只换标题。三角形模板保留完整58秒教学过程，其余为短技术示例，不能当作固定微课时长。

## 实际执行

工具入口 `scripts/mathviz.py` 使用标准库；`render`执行指定场景，所选Python必须已安装Manim。通过当前工具可访问的真实绝对路径调用；以下尖括号由实际路径替换，不按原样执行。

```text
<已有Python> <本技能目录>/scripts/mathviz.py doctor --workspace <工作目录>
<已有Python> <本技能目录>/scripts/mathviz.py check <scene.py>
<已有Python> <本技能目录>/scripts/mathviz.py render <scene.py> <SceneName> --python <已有Manim的Python> --output <本次预览目录>
<已有Python> <本技能目录>/scripts/mathviz.py frames <本次视频.mp4> --times 0.5,2,4 --ffmpeg <已有ffmpeg> --ffprobe <已有ffprobe> --output <本次检查帧目录>
```

1. doctor只探测现有解释器、版本、常用中文字体和工具，不自动安装。若当前Python没有Manim，查看工作目录已存在的虚拟环境候选，再选`--python`。检查报告不代表自动赋予执行权限。
2. check只做有限AST检查：语法、场景类、空白文字、GL旧接口、LaTeX使用与高网格三维提示；它不是安全沙箱，也不证明数学或布局正确。
3. render默认低清、禁缓存，不弹播放器。每次在指定输出目录下新建独立运行目录，保留日志、命令、状态和实际视频路径；报错不伪报成功。只运行本任务已授权的自写或审读场景。
4. 渲染通过后按分镜抽帧，包括构造完成、关键边界、换句与运镜后；打开图片检查字形、遮挡和位置。请求正式成片时再用`--quality high`，不能只用低清报告代替高清验收。
5. 渲染失败按具体原因修复，最多三轮；缺依赖不静默安装。执行不可用则交源码并标明未渲染，可提供无需Manim的HTML替代。

纯文字用Text；确需复杂公式且LaTeX已存在时用MathTex。不凭记忆新增API；可用`api`子命令读取当前安装对象签名，再对照官方文档。动态文字与三维字幕按scene-craft实施。

## 交付

交动画时提供实际视频/脚本、简短分镜、讲解词和验证状态；代码请求则以源码为主。完整脚本后明确：保存为 `实际文件名.py`，运行：，并给匹配的命令。预览与正式视频分清；配音、锁定片头、双版本需求交给math-video-production，不擅自重做母版。

默认先保留一套叙述字幕。旁白与停顿的具体时间来自共享时间表；详见制作技能。无声模板只有画面，不宣称含配音。
