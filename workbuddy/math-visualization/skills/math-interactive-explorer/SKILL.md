---
name: math-interactive-explorer
display_name: 交互数学探索
display_name_en: Interactive Mathematics Explorer
description: "Use when the user wants draggable mathematical parameters, an offline classroom exploration or a mathematical diagram without a Manim installation."
description_zh: 制作无需安装和联网的单文件数学交互图，拖动参数观察同源图像与读数。
description_en: Create self-contained offline mathematical explorations with synchronized controls and values.
version: 2.0.0
author: 成都智序云洲科技
---

# 交互数学探索

当用户需要自己拖动参数、没有Manim环境或静态图不足以表达关系时，优先交一个可直接打开的HTML。只需一张图时提供SVG，不机械增加滑杆。

## 制作

从本技能的 `templates/quadratic.html` 复制到用户输出目录并按知识点改编。模板离线运行，无外部字体、CDN、账户、统计或网络请求。它实际实现二次函数参数探索，并显示a=0时的退化分类；它不是任意题目的自动绘图引擎。

修改时把函数、读数、顶点、分类和参考线共用同一模型。边界值有定义才显示：a=0时不计算二次函数顶点，不用小非零数替代；调参后撤掉失效标签。坐标轴比例一致；手机宽度变化时按CSS尺寸和设备像素比重绘，不改变数学比例。

需要公式时，简单表达用普通HTML、Unicode和上下标；复杂公式只有配备真正渲染器才用LaTeX。离线成果不依赖远程MathJax。用户输入写入HTML先转义，不拼接到脚本执行。

## 验证与交付

打开真实HTML测试滑杆、键盘调整与重置；至少检查正常值、负值和0，核对可见曲线、读数和分类。缩小窗口检查标签、对照与控制项不溢出。只做源码检查时标“未浏览器实测”，不要声称已交互验证。

交付可打开文件、观察任务（例如“把a从1变到−1，经过0时发生什么”）和一句必要的数学说明。图形帮助发现，不能用拖过几个值代替证明。需要录像或确定节奏的讲解时再采用Manim技能。
