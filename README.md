<div align="center">
  <img src="docs/hero.png" alt="AI 手写工坊 2.0 —— 文档转手写 · 凹凸工坊同类能力，本地免费" width="100%">
</div>

<p align="center">
  <img src="docs/badges.png" alt="本地离线 · Word/PDF/OCR · 涂改/错别字/凌乱度 · 600 DPI · 个人字体 · MIT License · v2.0.0" width="1120">
</p>

<p align="center">
  <b>把一份文档，写成一页有温度的手写稿。</b><br>
  <sub>Word / PDF / 图片 OCR 一键转手写 · 涂改 / 错别字 / 凌乱度 · 600 DPI · 100 字生成个人字体 · 全程本地免费</sub>
</p>

<p align="center">
  <a href="#about"><b>一分钟看懂</b></a> &nbsp;·&nbsp;
  <a href="#vs"><b>对标凹凸工坊</b></a> &nbsp;·&nbsp;
  <a href="#screens"><b>界面预览</b></a> &nbsp;·&nbsp;
  <a href="#showcase"><b>效果展示</b></a> &nbsp;·&nbsp;
  <a href="#quickstart"><b>快速开始</b></a> &nbsp;·&nbsp;
  <a href="#engine"><b>AI 引擎与性价比</b></a> &nbsp;·&nbsp;
  <a href="#architecture"><b>技术架构</b></a> &nbsp;·&nbsp;
  <a href="#faq"><b>常见问题</b></a> &nbsp;·&nbsp;
  <a href="#license"><b>许可</b></a>
</p>

---

<a name="about"></a>

## ✨ 一分钟看懂

**AI 手写工坊 2.0** 是一个完全本地运行的 Windows 桌面工作台：上传 Word / PDF / 图片，本机 OCR 后直接排成手写稿；也可以让本地 AI 免费写初稿。它把凹凸工坊同类工具里按次/会员收费的能力——文档导入、涂改、错别字、位置/笔画凌乱度、600 DPI、个人手写字体、自定义字体与纸张——全部做成 **0 元、不限次数、不联网** 的本地功能，还能切换真实纸张的「桌面实拍」效果。

<table>
  <tr>
    <td width="33%" valign="top">
      <b>你给它</b><br><br>
      Word / PDF / 图片 / 文本<br>
      或一句题目让 AI 写
    </td>
    <td width="33%" valign="top">
      <b>它给你</b><br><br>
      可调涂改 / 错别字 / 凌乱度的手写稿<br>
      5 种字迹 × 5 种真实纸纹 × 2 种呈现
    </td>
    <td width="33%" valign="top">
      <b>你带走</b><br><br>
      A4 · 300 / 600 DPI PDF<br>
      桌面实拍图 / 逐页 PNG / 图片包
    </td>
  </tr>
</table>

> **省下的不只是钱**：默认引擎离线运行，0 调用费、0 按次费、不限次数；文档、提示词、字迹与设置都留在自己的电脑里。

<p align="center">
  <img src="docs/features.png" alt="文档转手写 · 凌乱度与涂改 · 300/600 DPI · 100字生成个人字体" width="100%">
</p>

> **v2.0 更新 · 把收费能力拉到本地**：新增本地文档导入（Word / PDF / 图片 OCR / TXT）、随机勾画涂改、错别字概率、文字位置凌乱度与字体笔画凌乱度双滑杆、字间距、300 / 600 DPI 输出、自定义字体与纸张；新增「字体工坊」，写 100 个字就能生成自己的手写字体（未写的字自动回退基准字体）。以上全部免费、不限次数。

<a name="vs"></a>

## ⚔️ 对标凹凸工坊：把收费的技术，在本地免费重新做一遍

[凹凸工坊](https://www.autohanding.com/) 是在线按次 / 会员工具，核心体验是“上传文档 → 选字体和纸张 → 调涂改、错别字、凌乱度 → 600 DPI 高清输出”。本项目采用同一套功能逻辑与参数体系，代码、界面、文案和素材全部原创实现，并在本地把收费点逐项打平：

| 能力 | 凹凸工坊（在线，按次 / 会员） | AI 手写工坊 v2.0（本地，免费） |
| :--- | :--- | :--- |
| 文档导入 | Word / PDF / 图片 / 纯文字 | Word（.docx）、PDF（文字层秒读，扫描页 OCR）、图片 OCR、TXT / Markdown / CSV |
| 涂改 | 随机勾画涂改概率 | 0–100% 同款滑杆：勾画划掉 + 上方小字重写 |
| 错别字 | 支持错别字模拟 | 0–100% 滑杆：常见形近字替换，默认 0%，不自动修正 |
| 凌乱度 | 文字位置 + 字体笔画 | 位置凌乱度 + 笔画凌乱度双滑杆，实时影响整行行气与单字形变 |
| 字体 | 多款内置字体 | 5 款内置字体 + 任意 .ttf/.otf 上传 + 字体工坊个人字体 |
| 纸张与实拍 | 实拍 / 打印纸张背景 | 5 款真实纸纹 + 自定义背景 + 胡桃木桌「桌面实拍」场景 |
| 高清输出 | 600 DPI | 300 / 600 DPI（600 为 2× 高清输出）；PDF / PNG / 实拍 JPG / ZIP |
| 个人字体 | 写完 100 字生成自己的字体 | **字体工坊**：写 100 字生成个人字形；6 字起可保存，未写自动回退 |
| 费用 | 按次套餐 / 包月 / 会员 | **0 元，不限次数，无会员、无水印** |
| 隐私 | 上传云端处理 | **全程本机**：文档识别、AI 写稿、排版、OCR 与生成都不出电脑 |

> 凹凸工坊的套餐与具体功能以官网为准；本表是功能层面的对照，不代表与其存在合作关系。

**为什么是这套组合？** 本地写稿用 [Qwen2.5-1.5B-Instruct](https://modelscope.cn/models/Qwen/Qwen2.5-1.5B-Instruct-GGUF)（Apache-2.0）+ [llama.cpp](https://github.com/ggml-org/llama.cpp)（MIT）；文档解析用 python-docx（MIT）+ pypdf（BSD-3-Clause）+ pypdfium2（Apache-2.0 / BSD-3-Clause）；OCR 用 RapidOCR（Apache-2.0）+ ONNX Runtime（MIT）。手写排版沿用轻量稳定的 [Handright](https://github.com/Gsllchb/Handright)（BSD-3-Clause）负责行/格布局与笔画扰动，在其绘制层外挂了自研的逐字字形变体、墨迹/纸纹/实拍合成层和字体工坊。整套没有云端调用费，普通 CPU 也能跑。

<a name="screens"></a>

## 🖼️ 界面预览

<p align="center">
  <img src="docs/screenshots/result.png" alt="文档转手写、排版与预览工作台" width="100%">
  <br>
  <sub>上传文档或让 AI 写稿 → 调涂改 / 错别字 / 凌乱度 → 一键导出 PDF、实拍图和 600 DPI 高清 PNG。</sub>
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/upload.png" alt="上传 Word / PDF / 图片后自动填入正文" width="100%"><br>
      <sub>上传 Word / PDF / 图片，本机解析或 OCR 后自动填入正文，文件名自动成为标题。</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/advanced.png" alt="高级转换设置：涂改、错别字、凌乱度、600 DPI" width="100%"><br>
      <sub>高级转换设置：位置凌乱度、笔画凌乱度、随机涂改、错别字、字间距、600 DPI。</sub>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/workshop.png" alt="字体工坊：写 100 字生成自己的手写字体" width="94%">
  <br>
  <sub>字体工坊：照着浅色字在格子里写，系统只取你的字形；没写的字自动用基准字体补齐。也可以直接导入 .ttf / .otf。</sub>
</p>

<details>
<summary><b>展开更多截图：首页、方格稿纸与手机窄屏</b></summary>
<br>
<p align="center">
  <img src="docs/screenshots/home.png" alt="打开即用的双栏工作台，支持上传文档和本地 AI 写稿" width="100%">
  <br>
  <sub>打开即用的工作台：上方直接拖入 Word / PDF / 图片；也可以写下题目，让本地 Qwen2.5 免费写。</sub>
</p>
<p align="center">
  <img src="docs/screenshots/grid.png" alt="方格稿纸 · 文楷手写 · 扫描纸面" width="100%">
  <br>
  <sub>方格稿纸 + 文楷手写 + 扫描纸面；字迹逐字入格，支持涂改与 600 DPI 输出。</sub>
</p>
<p align="center">
  <img src="docs/screenshots/mobile.png" alt="手机窄屏布局" width="280">
  <br>
  <sub>窄屏自适应：手机或小窗口也能顺畅操作；最近 60 次作品自动留存，可回看、重新下载或删除。</sub>
</p>
</details>

<a name="showcase"></a>

## 📄 效果展示

<p align="center">
  <img src="docs/showcase.png" alt="同一篇文字在横线纸、方格稿纸和牛皮纸上的手写效果" width="100%">
  <br>
  <sub>同一篇文字，换一种纸与笔，就是另一种心情。</sub>
</p>

<p align="center">
  <img src="docs/photo-demo.jpg" alt="桌面实拍：横线信纸放在胡桃木桌上的文楷手写稿" width="92%">
  <br>
  <sub>「桌面实拍」模式：纸张带透视地放在木桌上，有真实纸纤维、褶皱、柔和投影与暖光。</sub>
</p>

<p align="center">
  <img src="docs/workflow.png" alt="从一句题目到一页手写稿的四步流程" width="100%">
</p>

**它不是简单的「换字体」**：在 Handright 的排版与笔画扰动之外，v2.0 会在每次落字时生成独立的字形变体（缩放、倾斜、旋转、弹性形变），让重复出现的「的 / 我 / 奶」不再一模一样；再叠加真实纸张的纤维、褶皱、墨迹笔压、洇边和纸面牵引，最后由「桌面实拍」合成到木桌场景中。涂改会把个别字随手划掉并在上方重写，错别字会替换成形近字；这些参数单独可控，默认涂改 3%、错别字 0%。正文自动分页、段首缩进；标点按真实着墨中心贴回前字。

<a name="features"></a>

## 🧩 核心特性

| 模块 | 能做什么 |
| :--- | :--- |
| **AI 写稿** | 文章、润色、扩写；四档篇幅（约 260 / 480 / 720 / 1000 字）、六种文风；自动提取或根据题目补全标题；本地模型使用紧凑的 token 上限 + 句子边界裁剪，短篇不会写成「长篇」。 |
| **文档转手写** | 上传 .docx（段落 + 表格）、.pdf（文字层；扫描页逐页 OCR）、图片（JPG/PNG/WebP/BMP/TIFF OCR）、TXT / Markdown / CSV；识别结果自动填入正文。本地解析，文件不出电脑。 |
| **逐字手写引擎** | 在 Handright 的行/格布局与笔画扰动之上，每次落字生成独立字形变体（缩放、倾斜、旋转、弹性形变）；整行共享起始位移、基线偏移与行斜率；支持位置凌乱度、笔画凌乱度、字号、行距、字间距、段首缩进、页码。 |
| **涂改与错别字** | 随机勾画涂改 0–100%（划掉 + 上方小字重写）；错别字概率 0–100%（常见形近字替换，默认 0%，不自动修正）；两者可同时开启，预览后按需调整。 |
| **真实纸纹与墨迹** | 字迹：悠哉手写 / 文楷手写 / 小赖手写 / 楷体 / 仿宋；纸张：纯白 / 横线 / 方格 / 点阵 / 牛皮纸；墨水：蓝黑 / 墨黑 / 钢蓝 / 墨绿 / 深棕，或自定义颜色。纸张使用 AI 生成的空白纸扫描纹理，保留纤维、褶皱与色差；墨迹叠加笔压密度、洇墨、枯笔与纸纤维吸收。 |
| **字体工坊 / 自定义资产** | 在 10×10 格子里写 100 个常用字，生成个人手写字体；写 6 个字即可保存，没写的字自动回退到所选基准字体。也可以上传 .ttf / .otf 字体和 JPG/PNG/WebP 纸张背景，所有自定义资产只保存在本机。 |
| **桌面实拍 / 扫描** | 两种呈现方式：**扫描纸面**（A4 平铺，用于 PDF 打印）与 **桌面实拍**（透视纸张放在胡桃木桌上，带暖光、投影与相机颗粒，可用于分享）。 |
| **导出与留存** | 一键生成 A4 PDF、300 / 600 DPI PNG、2400×1800 / 4800×3600 实拍 JPG 和 zip 图片包；最近 60 次作品自动留在 `outputs/`，可回看、重新下载或删除。 |
| **隐私与成本** | 本地模型、文档解析和 OCR 全部本机运行，0 调用费、0 按次费、不限次数；只有主动切到外部 AI API 时才会把提示词发给对应平台；API Key 仅保存在本机 `data/settings.json`。 |
| **桌面体验** | 38 KB 的原生 EXE 启动器（C#），双击后在 Edge 应用窗口里打开；已有实例时复用它；无操作 3 小时后自动退出后台服务。 |

**适合的场景**：需要「手写感排版」的读书笔记、书信、演讲稿、工作总结、打印稿、课程作业草稿等。AI 给的是初稿，建议把措辞和细节改成自己的真实经历后再使用。

<a name="quickstart"></a>

## ⚡ 快速开始

### 方式一：下载 Release（不想碰命令行）

1. 到 [Releases](https://github.com/nazharmooduto37-hue/ai-handwriting-studio/releases/latest) 下载 `ai-handwriting-studio-v2.0.0-light.zip` 并解压。
2. 在解压后的文件夹里打开 PowerShell，运行：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\setup.ps1
   ```

3. 等待下载与安装完成，双击 **`AI手写工坊.exe`**（或运行 `.\start.ps1`）。

> **light 包说明**：为了不把 1 GB+ 的模型塞进 Release，压缩包里只有源码、字体、启动器和素材；`setup.ps1` 会自动安装 Python 依赖（含文档解析与本地 OCR），并下载 Qwen2.5-1.5B GGUF（约 1.07 GB）和 llama.cpp CPU 服务，支持断点续传。首次需要联网，之后 Word / PDF / 图片 OCR、AI 写稿与手写生成都可以完全离线使用。

### 方式二：克隆源码

```powershell
git clone https://github.com/nazharmooduto37-hue/ai-handwriting-studio.git
cd ai-handwriting-studio
powershell -ExecutionPolicy Bypass -File .\setup.ps1
.\start.ps1
```

### 环境要求

| 项目 | 要求 |
| :--- | :--- |
| 系统 | Windows 10 / 11 x64 |
| Python | 3.12 x64（安装时勾选 *Add python.exe to PATH*） |
| 内存 | 建议 8 GB 以上（本地模型常驻约 1.5 GB；OCR 运行时额外占几百 MB） |
| 磁盘 | 约 1.9 GB（模型 1.07 GB + Python / OCR 依赖 + llama.cpp） |
| 网络 | 仅首次 `setup.ps1` 下载时需要；本地生成与 OCR 可完全离线 |
| 浏览器 | Microsoft Edge（Windows 10/11 自带；缺失时回退到默认浏览器） |

<details>
<summary><b>setup.ps1 的开关与它做了什么</b></summary>
<br>

`setup.ps1` 是幂等的：已经存在的文件会跳过，加上 `-Force` 才会重新下载。

| 开关 | 作用 |
| :--- | :--- |
| `-SkipVenv` | 不创建/更新 `.venv`（复用已有环境） |
| `-SkipModel` | 不下载本地 GGUF 模型 |
| `-SkipLlama` | 不下载 llama.cpp |
| `-SkipLauncher` | 不编译 `AI手写工坊.exe` |
| `-Force` | 强制重新下载模型与 llama.cpp |

它依次完成四件事：

1. 创建 `.venv`，用清华 / 阿里云 / 官方 PyPI 依次回退安装 `requirements.txt`（包含 Word / PDF 解析与 RapidOCR 本地 OCR 依赖）；
2. 从 ModelScope 下载 `qwen2.5-1.5b-instruct-q4_k_m.gguf` 到 `models/`；
3. 下载 llama.cpp b13517 Windows CPU 构建，解压到 `tools/llama/`；
4. 调用 Windows 自带的 .NET Framework `csc.exe` 编译 `launcher/Launcher.cs`，生成 `AI手写工坊.exe`。

手动安装依赖（跳过 setup）时等价于：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app\app.py
```

</details>

<a name="engine"></a>

## 🤖 AI 引擎与性价比

<p align="center">
  <img src="docs/screenshots/engine.png" alt="AI 引擎设置：本地模型或外部 OpenAI 兼容接口" width="76%">
</p>

默认使用 **本地 Qwen2.5-1.5B（Q4_K_M）**：它会随 `setup.ps1` 下载到 `models/`，由 llama.cpp 的 `llama-server` 在 `127.0.0.1` 上提供 OpenAI 兼容接口。**不联网、无调用费、不限次数**，代价是文笔属于「初稿级」，偶尔会重复或平淡。

想要更稳的文字，点右上角 **「AI 引擎」** 切到外部接口，填入自己的 API Key 即可：

| 引擎 | 单篇成本 | 参考速度 | 文字质量 | 适合场景 |
| :--- | :--- | :--- | :--- | :--- |
| **本地 Qwen2.5-1.5B** | **¥0** | 短篇约 15–35 秒；中篇约 25–45 秒 | 初稿级，偶有重复 | 免费、离线、先写出来 |
| **DeepSeek** | 按平台实际计费 | 几秒 | 好 | 对文笔有要求 |
| **硅基流动** | 按量 / 免费额度以平台为准 | 几秒 | 取决于所选模型 | 想试更大的 Qwen / DeepSeek |
| **本机 Ollama** | ¥0（需自备 Ollama） | 取决于模型与显卡 | 取决于模型 | 已经装了 Ollama 的人 |

*参考速度为本机 Ryzen 7 5800H（8 核 16 线程，纯 CPU）实测；不同电脑会有差异。外部接口的模型名、价格与可用性以各平台为准。*

内置的三个外部预设：

| 预设 | API 地址 | 默认模型 | 备注 |
| :--- | :--- | :--- | :--- |
| DeepSeek | `https://api.deepseek.com/v1` | `deepseek-chat` | 需要 API Key；按量计费 |
| 硅基流动 | `https://api.siliconflow.cn/v1` | `Qwen/Qwen2.5-7B-Instruct` | 需要 API Key；模型名可自行修改 |
| 本机 Ollama | `http://127.0.0.1:11434/v1` | `qwen3:4b` | 无需 API Key；需先运行 Ollama |

任何 **OpenAI 兼容** 的 `/chat/completions` 服务都可以手动填入地址、模型名和 Key 使用。外部引擎只在你主动切换后才会收到提示词；API Key 以明文保存在 `data/settings.json`（已被 `.gitignore` 忽略），请不要把该文件分享给别人。

<a name="architecture"></a>

## 🏗️ 技术架构

```text
┌────────────────────────────────────────────────────────────────────────┐
│                          Edge 应用窗口（本机）                          │
│  原生 HTML / CSS / JS  ·  Flask 本地服务 127.0.0.1:8765               │
└───────────────────────────────┬────────────────────────────────────────┘
                                │
        ┌───────────────────────┴────────────────────────┐
        │                                                │
        ▼                                                ▼
┌───────────────────────┐                     ┌──────────────────────────┐
│ AI 写稿 / 文档导入     │                     │ 手写生成                  │
│ llama-server + Qwen   │                     │ Handright 行/格布局       │
│ python-docx / pypdf   │                     │ + 逐字字形变体层          │
│ pypdfium2 + RapidOCR  │                     │ 涂改 / 错别字 / 凌乱度     │
│ 外部 OpenAI 兼容 API  │                     │ 真纸纹 / 墨迹 / 实拍合成   │
│                       │                     │ 字体工坊 + 自定义字体/纸张 │
└───────────────────────┘                     └──────────────────────────┘
                                                        │
                                                        ▼
             A4 300 / 600 DPI PNG → PDF / 300/600 实拍 JPG / ZIP
```

| 层 | 选型 | 说明 |
| :--- | :--- | :--- |
| 手写布局 | [Handright 8.2.0](https://github.com/Gsllchb/Handright)（BSD-3-Clause） | 中文排版、字距 / 行距 / 字号扰动、笔画位移与旋转扰动 |
| 字形与墨迹 | 自研 Python 绘制层 | 逐字字形变体（缩放 / 旋转 / 剪切 / 弹性形变）、墨迹笔压与洇边、纸纤维吸收、涂改与错别字 |
| 纸感与实拍 | AI 生成空白纸张与木桌纹理 + Pillow / NumPy / SciPy | 压印纸纹、透视摆放、投影、暖光、扫描纹理与相机颗粒 |
| 文档解析 | python-docx（MIT）+ pypdf（BSD-3-Clause）+ pypdfium2（Apache-2.0 / BSD-3-Clause） | .docx 段落与表格、PDF 文字层、扫描页渲染 |
| 本地 OCR | RapidOCR（Apache-2.0）+ ONNX Runtime（MIT）+ OpenCV（Apache-2.0） | 中文 / 英文图片与扫描 PDF，模型随 pip 包安装在本机 |
| 字体工坊 | 自研 `font_store.py` | 画布字形切取、去背景、压缩缓存；按 base font 度量注入 Handright 逐字绘制；自定义字体 / 纸张索引 |
| 本地写稿 | [Qwen2.5-1.5B-Instruct GGUF](https://modelscope.cn/models/Qwen/Qwen2.5-1.5B-Instruct-GGUF)（Apache-2.0） | `qwen2.5-1.5b-instruct-q4_k_m.gguf`，约 1.07 GB |
| 本地推理 | [llama.cpp](https://github.com/ggml-org/llama.cpp) b13517 CPU（MIT） | 运行 `llama-server`，提供本地 OpenAI 兼容接口 |
| 后端 | Python 3.12 + Flask + Pillow + NumPy + SciPy + img2pdf | 无 Node 构建步骤，无外网字体 / CDN 依赖 |
| 前端 | 原生 HTML / CSS / JS（单页） | 暖纸色设计、响应式布局、无框架 |
| 启动器 | C# / .NET Framework 4.x `csc.exe` | 无控制台窗口，自动启动服务并复用已有实例 |

### 项目结构

```text
ai-handwriting-studio/
├─ app/
│  ├─ app.py                  # Flask 入口、API、上传、单实例与空闲退出
│  ├─ ai_writer.py            # llama-server 管理、外部 API 适配、提示词与文本清洗
│  ├─ document_ingest.py      # Word / PDF / 图片 OCR / 文本导入
│  ├─ font_store.py           # 自定义字体、纸张背景与个人字库
│  ├─ handwriting_engine.py   # 真纸纹、逐字变体、涂改、600 DPI、实拍合成
│  ├─ config.py               # 路径、字体 / 纸张 / 参数预设、字体工坊字表
│  ├─ templates/index.html
│  └─ static/                 # style.css · app.js · 纸纹与木桌素材 · 字体预览
├─ launcher/
│  ├─ Launcher.cs             # 原生 Windows 启动器
│  ├─ build.ps1               # 用 csc.exe 编译
│  └─ icon/favicon.ico
├─ fonts/                     # Yozai / 霞鹜文楷 / 小赖 + OFL 许可
├─ licenses/                  # Handright / llama.cpp / Qwen / 字体许可全文
├─ docs/                      # README 配图与截图
├─ models/                    # 运行时下载：GGUF 模型（git 忽略）
├─ tools/                     # 运行时下载：llama.cpp（git 忽略）
├─ outputs/                   # 生成的 PDF / PNG / 历史（git 忽略）
├─ data/                      # 用户自定义字体 / 纸张 / 个人字库 / 设置（git 忽略）
├─ setup.ps1                  # 一键安装
├─ start.ps1                  # 备用启动脚本
├─ requirements.txt
└─ LICENSE                    # MIT
```

### 本地实测

| 项目 | 结果 |
| :--- | :--- |
| EXE 启动到本地服务可访问 | 约 2.6 秒（模型预热在后台进行） |
| 本地模型就绪 | 约 1.5–2 秒（llama-server 加载 Q4 模型） |
| 短篇（约 260 字） | 约 15–35 秒（纯 CPU） |
| 中篇（约 480 字） | 约 25–45 秒（纯 CPU） |
| Word / PDF 文字层导入 | 约 0.02–0.3 秒 |
| 图片 OCR（1000×220 测试图） | 约 3–7 秒 / 张（CPU，首次加载 OCR 引擎另加 1–2 秒） |
| 扫描 PDF | 约 2–5 秒 / 页（180 DPI 渲染 + OCR） |
| 手写渲染（300 DPI，含逐字变体 + 涂改 + 实拍合成） | 约 10–25 秒 / 页（8 核 CPU） |
| 手写渲染（600 DPI，2× 高清输出） | 约 25–40 秒 / 页 |
| 输出规格 | 300 DPI：2480×3508 平面页 / 2400×1800 实拍；600 DPI：4960×7016 平面页 / 4800×3600 实拍；PDF 均为标准 A4 |

<a name="faq"></a>

## ❓ 常见问题

<details>
<summary><b>本地 AI 写出来的文章有点平淡、偶尔重复，正常吗？</b></summary>
<br>
正常。本地模型只有 1.5B 参数，定位是「免费把初稿写出来」，不是替代你的思考。建议写完后自己改几句，或者用「润色」按钮；正式文稿可以切到 DeepSeek 等外部模型。提示词里已经做了篇幅约束和口语化 / 去套话处理，但小模型仍可能不完美。
</details>

<details>
<summary><b>支持哪些文件？旧版 .doc、扫描件和图片行不行？</b></summary>
<br>
支持 .docx（段落与表格）、.pdf（优先读文字层；文字太少时用本机 OCR 识别扫描页）、图片（JPG / PNG / WebP / BMP / TIFF，OCR）、TXT / Markdown / CSV。单个文件上限 32 MB。旧版 .doc 请先在 Word 里另存为 .docx。PDF 超过 80 页只读前 80 页；扫描页超过 24 页只 OCR 前 24 页，界面会给出提示。
</details>

<details>
<summary><b>本机 OCR 准吗？为什么识别一张图要几秒？</b></summary>
<br>
RapidOCR 走 CPU 推理，手写体、强反光、斜拍、表格线都可能影响准确率；识别完成后的正文会填进文本框，**建议先检查再生成**。Word 和文字层 PDF 不需要 OCR，基本是秒开；图片 / 扫描 PDF 首次要先加载 OCR 引擎，之后每页几秒。OCR 模型和推理都在本机，图片不会上传。
</details>

<details>
<summary><b>字体工坊是怎么生成“我的字体”的？</b></summary>
<br>
在 10×10 格子里照着浅色字写（建议写满 100 个常用字）。前端把每格画布导出为透明 PNG，后端去掉背景、裁切字形、压缩缓存到 <code>data/personal_fonts</code>。渲染时，Handright 仍使用基准字体的字宽和行距；遇到你写过的字，就把你的字形位图按位置贴进去，再叠加逐字变体与墨迹；没写过的字自动回退到基准字体。它在本地生成，不需要上传照片，也不使用外部字体训练服务。写 6 个字就能先保存体验。
</details>

<details>
<summary><b>600 DPI 是重新按 600 DPI 渲染的吗？</b></summary>
<br>
不是。主渲染管线固定在 300 DPI（2480×3508）生成纸纹、字迹、墨迹和实拍场景；选 600 DPI 时，会对成品做 2× Lanczos 高清输出（平面页 4960×7016、实拍图 4800×3600）并轻微锐化，PDF 物理尺寸仍是标准 A4。对打印和放大查看足够用；如果你需要真正 600 DPI 的墨点级细节，建议等后续原生 600 DPI 管线。这个档位主要对标在线工具“600 DPI 高清图”的输出规格。
</details>

<details>
<summary><b>生成手写稿要等多久？为什么比换字体慢？</b></summary>
<br>
300 DPI 每页约 10–25 秒（8 核 CPU），600 DPI 每页约 25–40 秒：需要为每个字生成独立变体、叠加墨迹/纸纹、生成页面，并额外合成一张桌面实拍图。涂改比例很高或页数多时会更久。界面在生成时会显示进度文案，完成后自动切到成品预览。AI 写稿与文档 OCR 的时间另算。
</details>

<details>
<summary><b>和 HandtextAI、凹凸工坊等在线工具比，差在哪？</b></summary>
<br>
纸张、实拍、文档导入、涂改/错别字/凌乱度、600 DPI、个人字体这些功能，v2.0 已做到与在线同类工具同台：纸张与实拍层达到市面头部水准，文档与参数体系对齐凹凸工坊，并且全部本地免费。字迹层接近高档门槛：重复字已有独立形变、标点与行气也已修正，聊天缩略图场景可以混过去；但仍是基于字体轮廓与程序化变体，不是真人多字形语料训练出的神经笔迹，放大细看仍能看出字库与墨层均匀的痕迹。优势是完全本地、0 元、不限次数，没有按次或会员限制。
</details>

<details>
<summary><b>第一次启动很慢 / 界面显示模型正在载入？</b></summary>
<br>
首次打开需要加载 1.07 GB 的 GGUF 模型，通常几秒钟；之后再生成会直接复用。若超过一分钟仍无响应，请查看 <code>logs/llama-server.log</code> 与 <code>logs/app.log</code>，或在「AI 引擎」里先切到外部接口。
</details>

<details>
<summary><b>没有网络能用吗？</b></summary>
<br>
本地引擎可以：只要 <code>models/</code>、<code>tools/llama/</code> 和 <code>.venv</code> 里的 OCR 依赖已经安装好，写稿、Word / PDF / 图片 OCR、排版、导出全程离线。只有首次 <code>setup.ps1</code> 安装依赖与下载模型时需要网络；切换到外部 API 时也需要网络。
</details>

<details>
<summary><b>可以换别的本地模型吗？</b></summary>
<br>
可以。把兼容 llama.cpp 的 GGUF 放到 <code>models/</code>，并在 <code>app/config.py</code> 里把 <code>LOCAL_GGUF</code> 改成对应文件名即可（或替换同名文件）。更大的模型质量更好，但纯 CPU 生成会更慢；7B 以上建议有独立显卡。外部接口则可以直接在界面里改模型名。
</details>

<details>
<summary><b>为什么模型和 llama.cpp 不在仓库里？</b></summary>
<br>
模型 1.07 GB、llama.cpp 解压后约 100 MB，放进 Git 仓库既臃肿又不利于更新。仓库只保留轻量的源码、字体和启动器，由 <code>setup.ps1</code> 自动下载；Release 的 light 包同理。三套中文手写字体（Yozai / 霞鹜文楷 / 小赖）均为 SIL OFL 1.1，合计约 60 MB，允许随程序分发，所以直接内置了。
</details>

<details>
<summary><b>Windows 提示「已保护你的电脑」怎么办？</b></summary>
<br>
启动器是开源的 C# 小程序，没有购买代码签名证书，SmartScreen 可能提示未知发布者。点「更多信息」→「仍要运行」即可；也可以直接运行 <code>.\start.ps1</code> 绕过 EXE 启动器。介意的话可以先阅读 <code>launcher/Launcher.cs</code>（不到 60 行）再决定。
</details>

<details>
<summary><b>支持 macOS / Linux、公式、Word 或 Markdown 吗？</b></summary>
<br>
当前 v2.0 聚焦 Windows 桌面和中文手写稿：支持 .docx / .pdf / 图片 / 文本导入，但只按单栏流式排版，不保留原文档的表格样式、图片、分栏或复杂版式，也不支持 LaTeX 公式。核心 Python 代码本身是跨平台的，但一键脚本、EXE 启动器和 Edge 应用窗口只针对 Windows 调校过。
</details>

<details>
<summary><b>这是真正的「AI 笔迹」吗？可以用来模仿某人的签名吗？</b></summary>
<br>
这里的「AI」包括三部分：本地大模型负责写稿；Handright 负责行/格布局与笔画扰动；自研绘制层为每次落字生成独立字形变体，并叠加真实纸纹、墨迹和桌面实拍。字体工坊把你的书写位图作为个人字形，但仍然是字形级合成：**不是从真人书写语料训练的神经笔迹模型**，没有多字连笔、真实起收笔或纸墨物理仿真。聊天缩略图场景已经比较像真实手写，放大细看仍能看出字体痕迹；这也是后续希望用真实笔迹生成模型补足的方向。它更适合想要「手写感」的普通打印稿与分享图。
</details>

<a name="license"></a>

## 📜 许可与致谢

项目原创代码采用 **MIT License**，详见 [LICENSE](LICENSE)。感谢这些开源项目：

| 组件 | 许可 | 链接 |
| :--- | :--- | :--- |
| Handright | BSD-3-Clause | [Gsllchb/Handright](https://github.com/Gsllchb/Handright) |
| llama.cpp | MIT | [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) |
| Qwen2.5-1.5B-Instruct | Apache-2.0 | [Qwen/Qwen2.5-1.5B-Instruct-GGUF](https://modelscope.cn/models/Qwen/Qwen2.5-1.5B-Instruct-GGUF) |
| 悠哉字体 Yozai | SIL OFL 1.1 | [lxgw/yozai-font](https://github.com/lxgw/yozai-font) |
| 霞鹜文楷 LXGW WenKai | SIL OFL 1.1 | [lxgw/LxgwWenKai](https://github.com/lxgw/LxgwWenKai) |
| 小赖字体 Xiaolai | SIL OFL 1.1 | [lxgw/kose-font](https://github.com/lxgw/kose-font) |
| python-docx | MIT | [python-openxml/python-docx](https://github.com/python-openxml/python-docx) |
| pypdf | BSD-3-Clause | [py-pdf/pypdf](https://github.com/py-pdf/pypdf) |
| pypdfium2 / PDFium | Apache-2.0 / BSD-3-Clause | [pypdfium2-team/pypdfium2](https://github.com/pypdfium2-team/pypdfium2) |
| RapidOCR | Apache-2.0 | [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR) |
| ONNX Runtime | MIT | [microsoft/onnxruntime](https://github.com/microsoft/onnxruntime) |
| OpenCV | Apache-2.0 | [opencv/opencv](https://github.com/opencv/opencv) |
| Flask · Pillow · NumPy · SciPy · img2pdf · requests | BSD / HPND / LGPL-3.0 / Apache-2.0 等 | 见 `requirements.txt` |

完整许可文本随仓库提供：`licenses/Handright-LICENSE.txt`、`licenses/llama.cpp-LICENSE.txt`、`licenses/Qwen2.5-LICENSE.txt`、`licenses/Yozai-OFL.txt`、`licenses/LXGWWenKai-OFL.txt`、`licenses/Xiaolai-OFL.txt`、`licenses/Document-OCR-Licenses.txt` 与 `fonts/OFL.txt`。

- 楷体（simkai.ttf）与仿宋（simfang.ttf）使用系统已安装字体，仓库不再分发这些字体文件。
- 纸张与木桌底纹为本项目通过图像模型生成的空白素材，仓库内仅使用生成结果；市场竞品图片未被收录。
- 若用于公开发布或二次分发，请同时保留各依赖的许可文本，并遵守对应条款。
- 手写渲染是「字体 + 逐字变体 + 真纸纹/墨迹」的仿真效果，字体工坊使用用户自己写下的字形；不是对真实个人笔迹的身份仿写。
- 文档与 OCR 库（python-docx / pypdf / pypdfium2 / RapidOCR / ONNX Runtime / OpenCV）通过 pip 安装，不打包进仓库；`setup.ps1` 会自动安装。

---

<p align="center">
  <sub>把想法交给 AI，把温度留在纸上。</sub><br><br>
  <b>如果这个项目帮你省下了一晚上，点个 ⭐ Star 就是最好的支持。</b>
</p>
