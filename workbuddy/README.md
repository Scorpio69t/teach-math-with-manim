# WorkBuddy数学可视化专家

专家源包：[math-visualization](math-visualization/README.md)。v2.0.0署名成都智序云洲科技，保留原标识`math-visualization`与显示名“数形结合”。

分发包位于`dist/`：专家ZIP、三个可独立导入的技能ZIP、12项行为评测用例ZIP，以及SHA256清单。ZIP不含视频、音频、运行缓存或作者私人书稿。

开发验证：

```text
<已有Manim的Python> workbuddy/tests/test_tools.py -v
<已有Python和PyYAML的环境> workbuddy/build_release.py
```

评测集按官方当前公开示例组织，平台模板如有变化需重新对齐；离线校验不是线上评测或审核。独立行为走读、具体渲染与媒体集成的结果分别记录，不混称WorkBuddy内成功率。
