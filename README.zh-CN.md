# Fusion Video

用一句话或一份 JSON 分镜生成讲解动画、数据对比和产品演示。讲原理时跟随对象，比较数据时共用零点和尺度，宣传片把镜头给到产品动作。默认保留天蓝色背景 `#e0f2fe`。

## 直接给一句话

安装完成后，在仓库根目录执行下面这条命令。

```sh
sh src/run_glm_fusion.sh "加载耗时，首次访问 480 ms，再次访问 320 ms，命中缓存 82 ms。示例数据。"
```

配置了 `GLM_API_KEY` 时，程序调用[已配置的模型](#接入文本模型)生成结构化分镜，高清模式还会发送抽样帧复核。没配密钥时，程序用本地规则识别内容。需要完全离线时可显式使用 `--local`。

第一次运行自动选动作。原样再跑，程序优先换一种讲法。上面的耗时可以让三只秒表同时起跑，也可以抽出共同部分比较差值，或用同一只仪表逐项读数。包裹配送可以跟拍货车，也可以逐站展示交接。打开命令给出的 `index.html` 就能对照已成功生成的版本。

## 让物件自己动起来

直接说清谁在动、哪里不动、最后停在哪里。无需选模板或填写坐标。

```sh
sh src/run_glm_fusion.sh "风车的叶片越转越快，塔身留在原地。"
sh src/run_glm_fusion.sh "让气球和纸飞机迎面飞来，交错后互换位置。"
```

配置模型后，它可以画出新物件的部件，安排各自的支点、轨迹和时序。比如给灯塔画出塔身、灯室和光束后，按名称转动光束，让塔身保持不动。一个部件也可以由多层图形组成。只得到短句时，程序从原文恢复能确认的动作。离线模式也能识别常用动作。已有数据、事件和传输方向优先保留。比如输入“请求耗时，首次 480 ms，重试 320 ms。先计时，再看差距。”会用同一组数值先跑秒表，再拆出差值。

程序会检查图层遮挡后的可见面积，预排物件和标签的完整轨迹。相交时优先改道或分时，必要时切镜。遇到线稿、重复色块或缺少细节的物件时，尝试补画。渲染时逐帧核对实际边界，导出前再解码检查。若修复后仍不合格，保留已有成片。检查覆盖几何和动效，陌生物件可能以示意图呈现，仍需核对外形和语义。

想看两种演法时，运行 `sh src/run_glm_fusion.sh --preview --variations 2 --storyboard examples/choreography.json`。在选片页点击拍次查看动作，修复记录见页面和 `review.preview.json` 的 `shot_checks`。示例的折扇和纸飞机均由[分镜数据](examples/choreography.json)绘制，可直接修改。

## 先在本地预览

安装 Python 3.12、FFmpeg 和 ffprobe，以及 Manim 需要的 Cairo、Pango 等系统依赖。中文字体可用苹方或 Noto Sans CJK SC。在仓库根目录执行以下命令。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r src/requirements.txt
sh src/run_glm_fusion.sh --preview --local "数据从手机经过网关传到数据库。"
sh src/run_glm_fusion.sh --preview --variations 3 --local "手机 → 网关 → [搜索、数据库] → 服务器"
sh src/run_glm_fusion.sh --preview --local "展示反馈闭环：采集 → 评估 → 训练 → 部署 → 采集。"
```

`--local` 直接识别明确的对象、动作和测量值，无需密钥。复杂内容可以编辑[示例分镜](examples/variety.json)，再用 `--storyboard` 渲染。两种本地入口都不会调用模型或执行模型生成的代码。

| 要做的事 | 从仓库根目录运行 |
| --- | --- |
| 只检查分镜 | `sh src/run_glm_fusion.sh --plan-only --storyboard examples/compare.json` |
| 看 480p15 预览 | `sh src/run_glm_fusion.sh --preview --storyboard examples/remote-promo.json` |
| 导出 1080p60 | `sh src/run_glm_fusion.sh --storyboard examples/remote-promo.json` |

## 同一份内容，逐镜选画面

模型可以用 `intent` 提示这一镜要观众注意什么。即使模型没写，程序也会按内容、对象、单位和事件顺序筛选动作，再用实际字体测量布局。比如耗时可以用秒表，容量不会套用计时动画。[15 镜示例](examples/techniques.json)没有指定任何动画手法。

- 每次生成一版。首版保存在主题目录，后续版本放在 `variations/auto-2/`、`auto-3/` 等目录。相同动作换个位置只计一次。可选动作最多的那一镜轮完后，下一次回到首版。有些内容只有一种合适的动作。
- 预览后紧接着导出同一份分镜的高清版，程序沿用预览实际采用的动作。失败和 `--plan-only` 都不会推进 `last_cut.json` 中的轮换记录。单镜未通过画面检查时，程序会优先尝试没用过的兼容动作。
- 想固定推荐版可用 `--seed 0`，也可以保存选中的分镜。需要一次比较多版时，运行下面的命令。

```sh
sh src/run_glm_fusion.sh --preview --variations 3 --storyboard examples/techniques.json
sh src/run_glm_fusion.sh --preview --variations 3 --local "对比加载耗时，首次 480 ms，再次 320 ms，缓存命中 82 ms。示例数据。"
sh src/run_glm_fusion.sh --preview --variations 3 --local "包裹从仓库经配送车送到门店。"
```

1. 打开命令末尾的 `index.preview.html`，保留同目录下的各版文件。切换镜头，一起播放，拖动进度，或查看定格。
2. 逐镜点“选用”。往返操作、自动关联的训练与推理镜头会一起切换。同一画面只显示一次，展开“全部整片”可看其他组合。
3. 点“导出所选分镜”，用 `sh src/run_glm_fusion.sh --storyboard 选中的文件.json` 渲染高清。此步在本地运行，无需模型。

`--variations N` 只规划一次内容，再生成 N 个不同的整片组合。多版只使用结构化分镜，已核验的相同镜头可复用。两镜各有三种独立构图时，可以生成九版。全零读数只有一种画法，手动锁定和往返联动也会减少组合数。请求超过可用数量时会提示实际数量。`--plan-only` 可先查看各版计划，`--seed 1` 可以只换一个可复现的组合。

## 按内容选镜

| 内容 | 分镜类型 | 输入要点 |
| --- | --- | --- |
| 自画物件、部件联动、多拍动作 | [`stage`](examples/choreography.json) | 原文中的 1–6 个物件名，`design` 编排一条时间线，`designs` 保存多种演法。详见[动作字段](README.md#author-a-timeline) |
| 图片、文档、包裹或请求传递 | [`route`](examples/cache.json) | 按传递顺序列出 2–4 站。可用 `track` 横向跟随、`weave` 分步展开、`relay` 逐段特写 |
| 并行、汇合、回流和局部强调 | [`scene`](examples/compositions.json) | 用事件组合 2–8 个对象。可用 `flow` 全景、`weave` 分步、`relay` 交接 |
| 性能对比 | [`compare`](examples/compare.json) | 2–4 组名称、数值和同一个单位。横条、竖柱、分格都使用同一零点与尺度 |
| 分期走势 | [`trend`](examples/variety.json) | 按顺序给出 3–6 个等间距的时期和数值 |
| 整体构成 | [`share`](examples/variety.json) | 2–5 个百分比，合计须为 100%。独立的成功率用 `compare` |
| 反馈闭环 | [`cycle`](examples/variety.json) | 3–4 个不同阶段，末尾自动回到起点 |
| 分层架构 | `layers` | 从上到下列出 2–4 层 |
| 产品操作 | [`focus`](examples/remote-promo.json) | 指定对象 `icon` 和动作短句 `detail` |
| 勾股定理 | `squares` | 用 `legs` 指定两条直角边的长度 |

示例数据应标记 `illustrative: true`。只改一镜后重新运行，未变且通过校验的镜头会复用。预览和高清成片分开保存，缺镜或校验失败时保留上一版成片。

### 组合新场景

用 `from` 和 `to` 表达传递，用数组表达并行或汇合，用 `focus` 把注意力带回某个对象。每镜最多 12 个事件，每次最多分成 4 路或合并 4 路。程序根据实际图形与标签位置规划路径。可以从[对象词表](src/fvtools/subjects.py)给陌生名称指定 `icons`。

```json
[
  {
    "title": "两路查询后汇总",
    "kind": "scene",
    "events": [
      {"from": "网关", "to": ["搜索", "数据库"]},
      {"focus": "搜索"},
      {"from": ["搜索", "数据库"], "to": "服务器"}
    ],
    "composition": {"emphasis": "overview"}
  }
]
```

保存的分镜可用 `composition.design` 指定从 1 开始的时间线编号、用 `composition.technique` 锁定动作，或用 `composition.layout` 锁定原有构图，三者互斥。默认可省略 `composition` 交给程序选择，也可以用 `emphasis` 提示 `overview` 全貌、`sequence` 顺序、`detail` 细节或 `result` 结果。要锁定构图，填入 `"composition":{"layout":"flow","reveal":"progressive"}`。`flow` 和 `weave` 支持 `progressive` 逐步出现或 `together` 同时出现。各类型可用构图见[英文表格](README.md#write-a-storyboard)。

## 接入文本模型

先确认服务地址，再设置 `CLAUDE_BASE_URL`、`CLAUDE_MODEL` 和 `GLM_API_KEY`。兼容 OpenAI 的文本模型可直接用下面的方式试跑。

```sh
sh src/run_glm_fusion.sh --preview --directed-only --knowledge_point "示例数据，对比两次耗时，优化前 480 ms，优化后 320 ms。"
sh src/run_glm_fusion.sh --preview --variations 3 --knowledge_point "网关把请求同时发给搜索和数据库，再把结果汇总到服务器。"
```

`--directed-only` 接受物件、动作关系和结构化绘图数据。程序检查并执行分镜。单版模型模式去掉此选项后可生成自定义 Python，请在可信隔离环境中运行。高清模式默认向配置的服务发送抽样帧进行视觉复核，纯文本模型可加 `--no_feedback`。自动轮换和多版的视觉复核只记录建议，保持各版内容一致。

本地结果在 `src/CASES/FUSION_LOCAL/`，模型结果在 `src/CASES/FUSION_GLM/`。`composition.json` 记录动作、构图和选择依据。自动轮换的对比页和 `choices.json` 在主题目录下，一次生成多版的对比页在 `variations/` 下。查看 `rendered_storyboard.json` 和 `review.json` 了解实际采用的分镜及检查结果，预览文件名带 `.preview`。自动检查能发现常见的文字重叠、裁切和仅有细线的画面，仍需人工核对事实、动作含义和短暂遮挡。

---

# Code2Video: 通过代码生成视频

<p align="right">
  <a href="./README.md">English</a> | <b>简体中文</b>
</p>

<p align="center">
  <b>Code2Video: 以代码为中心的教学视频生成新范式</b>
</p>
<video src="assets/video.mp4" width="600" controls>
  您的浏览器不支持 video 标签。
</video>

<p align="center">
  <a href="https://scholar.google.com.hk/citations?user=9lIMS-EAAAAJ&hl=zh-CN&oi=sra">Yanzhe Chen*</a>,
  <a href="https://qhlin.me/">Kevin Qinghong Lin*</a>,
  <a href="https://scholar.google.com/citations?user=h1-3lSoAAAAJ&hl=en">Mike Zheng Shou</a> <br>
  新加坡国立大学 Show Lab
</p>

<p align="center">
  <a href="https://arxiv.org/abs/2510.01174">📄 Arxiv 论文</a> &nbsp; | &nbsp;
  <a href="https://huggingface.co/papers/2510.01174">🤗 Daily Paper</a> &nbsp; | &nbsp;
  <a href="https://huggingface.co/datasets/YanzheChen/MMMC">🤗 数据集</a> &nbsp; | &nbsp;
  <a href="https://showlab.github.io/Code2Video/">🌐 项目主页</a> &nbsp; | &nbsp;
  <a href="https://x.com/KevinQHLin/status/1974199353695941114">💬 推特 (X)</a>
</p>



---

## 🔥 更新
- [x] [2025.10.11] 近期收到关于 [ICONFINDER](https://www.iconfinder.com/account/applications) 注册问题的反馈，在 [MMMC](https://huggingface.co/datasets/YanzheChen/MMMC/tree/main/assets) 数据集中更新了 Code2Video 自动收集的 icon，作为临时替代方案。
- [x] [2025.10.6] 在 Huggingface 上更新了 [MMMC](https://huggingface.co/datasets/YanzheChen/MMMC) 数据集。
- [x] [2025.10.3] 感谢 @_akhaliq 在 [推特](https://x.com/_akhaliq/status/1974189217304780863)上分享我们的工作！
- [x] [2025.10.2] 我们发布了 [ArXiv](https://arxiv.org/abs/2510.01174)、[代码](https://github.com/showlab/Code2Video)和[数据集](https://huggingface.co/datasets/YanzheChen/MMMC)。
- [x] [2025.9.22] Code2Video 已被 **NeurIPS 2025 Workshop ([DL4C](https://dl4c.github.io/))** 接收。

---

### 目录
- [🌟 项目总览](#-项目总览)
- [🚀 快速上手](#-快速上手)
  - [1. 环境配置](#1-环境配置)
  - [2. 配置 LLM API 密钥](#2-配置-llm-api-密钥)
  - [3. 运行智能体](#3-运行智能体)
  - [4. 项目结构](#4-项目结构)
- [📊 评测 -- MMMC](#-评测----mmmc)
- [🙏 致谢](#-致谢)
- [📌 引用](#-引用)
- 
---

## 🌟 项目总览

<p align="center">
  <img src="figures/first.png" alt="Overview" width="90%">
</p>

**Code2Video** 是一个**基于智能体、以代码为中心**的框架，能够根据知识点生成高质量的**教学视频**。
与基于像素空间的文生视频模型不同，我们的方法生成可执行的 **Manim 代码**来确保视频的**清晰度、连贯性和可复现性**。

**核心特性**:
- 🎬 **以代码为中心的范式** — 将可执行代码作为统一媒介，同时实现教学视频的时间序列和空间布局组织。
- 🤖 **模块化三智能体设计** — 规划者 (Planner) 负责故事板扩展，编码员 (Coder) 负责可调试代码的合成，鉴赏家 (Critic) 负责通过视觉锚点（Visual Anchor）优化布局，三者协同完成结构化生成。
- 📚 **MMMC 基准** — 用于代码驱动视频生成的基准数据集，涵盖了 117 个受 3Blue1Brown 启发的精选学习主题，横跨多个领域。
- 🧪 **多维度评测** — 从效率、美学和端到端知识传递三个维度进行系统性评估。

---

## 🚀 快速上手

<p align="center">
  <img src="figures/approach.png" alt="Approach" width="85%">
</p>

### 1. 环境配置

```bash
cd src/
pip install -r requirements.txt
```
这里是 Manim Community v0.19.0 的[官方安装指南](https://docs.manim.community/en/stable/installation.html)，以帮助您正确设置环境。

### 2. 配置 LLM API 密钥

请在 `api_config.json` 文件中填入您的 **API key**。

* **LLM API**:
  * 运行 Planner 和 Coder 所需。
  * 使用 **Claude-4-Opus** 可获得最佳的 Manim 代码质量。
  * 使用 **ChatGPT-4.1** 亦具有不错的生成表现。
* **VLM API**:
  * 运行 Critic 所需。
  * 为优化布局和美学，请提供 **Gemini API key**。
  * 使用 **gemini-2.5-pro-preview-05-06** 可获得最佳质量。
* **视觉素材 API**:
  * 为丰富视频内容，请从 [IconFinder](https://www.iconfinder.com/account/applications) 获取并设置 `ICONFINDER_API_KEY`。

### 3. 运行智能体

提供了两种 Shell 脚本，用于不同的生成模式：

#### (a) 单个主题生成

脚本: `run_agent_single.sh`

从脚本中指定的单个**知识点**生成视频。

```bash
sh run_agent_single.sh --knowledge_point "Linear transformations and matrices"
```

**`run_agent_single.sh` 内部重要参数:**

* `API`: 指定使用的 LLM。
* `FOLDER_PREFIX`: 输出文件夹的前缀 (例如, `TEST-single`)。
* `KNOWLEDGE_POINT`: 目标概念，例如 `"Linear transformations and matrices"`。

---

#### (b) 完整基准测试模式

脚本: `run_agent.sh`

运行 `long_video_topics_list.json` 中定义的所有（或部分）学习主题。

```bash
sh run_agent.sh
```

**`run_agent.sh` 内部重要参数:**

* `API`: 指定使用的 LLM。
* `FOLDER_PREFIX`: 输出文件夹的前缀 (例如, `TEST-LIST`)。
* `MAX_CONCEPTS`: 要运行的概念数量 (`-1` 表示全部)。
* `PARALLEL_GROUP_NUM`: 并行运行的组数。

### 4. 项目结构

建议的目录结构如下：
```
src/
│── agent.py
│── run_agent.sh
│── run_agent_single.sh
│── api_config.json
│── ...
│
├── assets/
│   ├── icons/       # 通过 IconFinder API 下载的视觉素材缓存
│   └── reference/   # 参考图像
│
├── json_files/      # 基于 JSON 的主题列表及元数据
├── prompts/         # 用于 LLM 调用的提示模板
├── CASES/           # 生成的案例，按 FOLDER_PREFIX 组织
│   └── TEST-LIST/   # 示例：多主题生成结果
│   └── TEST-single/ # 示例：单主题生成结果
```

---

## 📊 评测 -- MMMC

从以下**三个互补的维度**进行评测：

1. **知识传递 (TeachQuiz)**
   ```bash
   python3 eval_TQ.py
   ```

2. **美学质量 (AES)**
   ```bash
   python3 eval_AES.py
   ```

3. **效率指标 (EFF)**
   * Token 使用量
   * 执行时间

👉 更多数据和评测脚本请见：
[HuggingFace: MMMC 基准](https://huggingface.co/datasets/YanzheChen/MMMC)

---

## 🙏 致谢

* 视频数据来源于 **[3Blue1Brown 官方课程](https://www.3blue1brown.com/#lessons)**。
  这些视频代表了教学视频在清晰度和美学设计上的最高标准，并为我们的评测指标提供了参考。
* 感谢 **Show Lab @ NUS** 所有成员的支持！
* 本项目得益于 **Manim 社区**和 AI 研究生态系统的开源贡献。
* 高质量的视觉素材（图标）由 **[IconFinder](https://www.iconfinder.com/)** 和 **[Icons8](https://icons8.com/icons)** 提供，用于丰富教学视频内容。

---

## 📌 引用

如果我们的工作对您有帮助，欢迎引用我们的工作：

```bibtex
@misc{code2video,
      title={Code2Video: A Code-centric Paradigm for Educational Video Generation},
      author={Yanzhe Chen and Kevin Qinghong Lin and Mike Zheng Shou},
      year={2025},
      eprint={2510.01174},
      archivePrefix={arXiv},
      primaryClass={cs.CV},
      url={[https://arxiv.org/abs/2510.01174](https://arxiv.org/abs/2510.01174)},
}
```

如果您喜欢我们的项目，欢迎在 GitHub 上给我们一个 Star ⭐ 以获取最新动态！
[![Star History Chart](https://api.star-history.com/svg?repos=showlab/Code2Video&type=Date)](https://star-history.com/#showlab/Code2Video&Date)
