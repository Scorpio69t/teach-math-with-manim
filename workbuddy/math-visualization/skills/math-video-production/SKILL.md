---
name: math-video-production
display_name: 数学微课制作与审片
display_name_en: Math Lesson Production
description: "Use for timing narration with mathematical scenes, reviewing existing lesson videos, assembling supplied narration and intros, or delivering voiced and body-silent versions."
description_zh: 对齐讲解时间与画面，检查音频窗口，合成配音与正文静音双版并保留指定片头声音。
description_en: Validate lesson timing and assemble supplied audio and video into matching voiced and body-silent editions.
version: 2.0.0
author: 成都智序云洲科技
---

# 数学微课制作与审片

先读 @references/production-contract.md。素材已存在时先检查实际视频；不要根据当前脚本推断旧成片每秒画面。按用户的预览、成片或审看请求选择工作量。

## 从一份时间表开始

`templates/timeline.json`给出正文时长及讲解段落格式。每句有start、end、text，可附已有音频路径。画面与旁白使用同一时间表；片头是正文之外的独立区间。先试读或测真实音频，再调停顿，不把所有语句硬塞进估算秒数。

工具 `scripts/produce.py` 只用标准库调现有FFmpeg/ffprobe，不安装或联网合成语音：

```text
<已有Python> <本技能目录>/scripts/produce.py timeline <timeline.json>
<已有Python> <本技能目录>/scripts/produce.py mix <timeline.json> --output <正文旁白.wav> --ffmpeg <已有ffmpeg> --ffprobe <已有ffprobe>
<已有Python> <本技能目录>/scripts/produce.py inspect <video.mp4> --ffprobe <已有ffprobe>
<已有Python> <本技能目录>/scripts/produce.py assemble --body <body.mp4> --narration <正文旁白.wav> --output <新输出目录> --stem lesson --ffmpeg <已有ffmpeg> --ffprobe <已有ffprobe>
```

用户提供了锁定片头时，额外传 `--intro <intro.mp4> --intro-sha256 <已确认SHA256>`；没有片头则不加，不从网络随意找一段。工具核对画幅和帧率是否已匹配，不匹配时拒绝；片头哈希不符、旁白长于正文或输出覆盖源文件也会拒绝。它会制作视频流一致的带配音与正文静音双版；已有正文音轨不进入最终正文静音版，片头音轨保留。输出还包括媒体与解码画面核验报告。两版先在临时目录制作并核验，通过后才发布最终文件；失败保留错误说明，清理本轮未通过的候选文件。

本工具不生成语音、不烧字幕、不理解数学，也不代替审片。需要TTS时先使用用户已有服务或离线音色，说明实际服务和消耗；服务不可用时明确失败，不偷偷换音色。已具备逐句音频时，为每条cue加`audio`路径（相对于时间表），运行mix：逐句实测时长，超过窗口直接拒绝，通过后按start定位并保留间隔，输出与正文等长的WAV。timeline只检查文本窗口，mix才测逐句音频，assemble负责双版封装；不混报完成状态。

## 审片与修改

先定位真实时间和画面：主语对应的对象是否已出现，读数是否已经变化，参照是否还在，字幕有没有重述，关键停靠有没有足够时间。数学不对先修模型；字形和时序问题定位到具体镜头。若修改涉及成片，只输出新预览，用户批准后再备份并替换正式文件。

交付实际双版文件、分镜/旁白、环境与素材来源、真实检查情况及未完成环节。不把编码/音频检查通过描述成已完整观看，也不把历史Codex实录标成WorkBuddy实录。
