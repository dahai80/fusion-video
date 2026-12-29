import re
import argparse
import hashlib
import json
import os
import time
import random
import shutil
import tempfile
import sys
import subprocess
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed, ThreadPoolExecutor

# Direct invocation from src/ also needs the repository's prompts package.
if __name__ in ("__main__", "__mp_main__"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gpt_request import *
from prompts import *
from prompts.direction import treatment
from prompts.stage1 import get_prompt_beats
from fvtools.composition import compose, linked_groups, select_presentation
from fvtools.motion import model_intent, name_of
from fvtools.presentations import (
    batch_dir, board, compare_cuts, cut_dir, next_cut, plan_catalog, preview_selection, publish, publish_comparison,
    retry_order,
)
from fvtools.planner import outline_document, plan_from_objects, read_json
from fvtools.storyboard import apply_copy_edit, check_brief, check_outline, check_storyboard, directed_code, local_document, copy_key, summary_lines
from prompts.stage4 import get_feedback_revise_labels
from fvtools.review import review, inspect_motion
from utils import *
from scope_refine import *
from external_assets import process_storyboard_with_assets


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def materials_note():
    # Uploaded user materials (worker sets FUSION_VIDEO_MATERIALS to colon-
    # separated absolute paths). Surfaced to the codegen LLM so brand assets
    # can be composited into scenes via ImageMobject. Empty when unset.
    raw = os.environ.get("FUSION_VIDEO_MATERIALS", "")
    paths = [p for p in raw.split(":") if p]
    if not paths:
        return ""
    listing = "\n".join(f"- {p}" for p in paths)
    print(f"📎 Injecting {len(paths)} uploaded material(s) into codegen prompts")
    return (
        "\n\nThe user uploaded these image assets (absolute paths). If and only if one of them "
        "genuinely helps the explanation or branding, include it with "
        'ImageMobject("<exact absolute path>") scaled to fit the layout grid. '
        "Never reference any other file path, and never use these paths as text content:\n" + listing + "\n"
    )


@dataclass
class Section:
    id: str
    title: str
    lecture_lines: List[str]
    animations: List[str]
    visual: Optional[dict] = None
    composition: Optional[dict] = None
    intent: Optional[str] = None
    prior_copy: List[str] = field(default_factory=list)


@dataclass
class TeachingOutline:
    topic: str
    target_audience: str
    sections: List[Dict[str, Any]]


@dataclass
class VideoFeedback:
    section_id: str
    video_path: str
    has_issues: bool
    suggested_improvements: List[str]
    raw_response: Optional[str] = None


@dataclass
class RunConfig:
    use_feedback: bool = True
    use_assets: bool = True
    api: Callable = None
    feedback_rounds: int = 2
    iconfinder_api_key: str = ""
    max_code_token_length: int = 10000
    max_fix_bug_tries: int = 10
    max_regenerate_tries: int = 10
    max_feedback_gen_code_tries: int = 3
    max_mllm_fix_bugs_tries: int = 3
    style: Optional[str] = None
    storyboard_path: Optional[str] = None
    local_brief: bool = False
    directed_only: bool = False
    plan_only: bool = False
    variations: int = 1
    seed: Optional[int] = None


class TeachingVideoAgent:
    def __init__(
        self,
        idx,
        knowledge_point,
        folder="CASES",
        cfg: Optional[RunConfig] = None,
    ):
        """1. Global parameter"""
        self.learning_topic = knowledge_point
        self.idx = idx
        self.cfg = cfg = cfg or RunConfig()
        self.style = treatment(knowledge_point) if cfg.style in (None,"auto") else cfg.style
        if self.style not in ("explainer", "promo"):
            raise ValueError(f"Unknown treatment: {self.style}")

        self.offline = bool(cfg.storyboard_path or cfg.local_brief)
        self.directed_only = self.offline or cfg.directed_only or cfg.variations > 1
        self.use_feedback = cfg.use_feedback and not self.offline
        self.use_assets = cfg.use_assets and not self.offline
        self.API = None if self.offline else cfg.api
        self.feedback_rounds = cfg.feedback_rounds
        self.iconfinder_api_key = cfg.iconfinder_api_key
        self.max_code_token_length = cfg.max_code_token_length
        self.max_fix_bug_tries = cfg.max_fix_bug_tries
        self.max_regenerate_tries = cfg.max_regenerate_tries
        self.max_feedback_gen_code_tries = cfg.max_feedback_gen_code_tries
        self.max_mllm_fix_bugs_tries = cfg.max_mllm_fix_bugs_tries

        """2. Path for output"""
        self.folder = folder
        self.output_dir = get_output_dir(idx=idx, knowledge_point=self.learning_topic, base_dir=folder)
        self.output_dir = self.output_dir.with_name(f"{self.output_dir.name}--{self.style}")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        source_dir = Path(__file__).resolve().parent
        self.assets_dir = source_dir / "assets" / "icon"
        self.assets_dir.mkdir(exist_ok=True)

        """3. ScopeRefine & Anchor Visual"""
        self.scope_refine_fixer = ScopeRefineFixer(self.API, self.max_code_token_length)
        self.extractor = GridPositionExtractor()

        """4. External Database"""
        knowledge_ref_mapping_path = source_dir / "json_files" / "long_video_ref_mapping.json"
        with open(knowledge_ref_mapping_path) as f:
            self.KNOWLEDGE2PATH = json.load(f)
        self.knowledge_ref_img_folder = source_dir / "assets" / "reference"

        """5. Data structure"""
        self.outline = None
        self.planned_shots = None
        self.plan_source = "storyboard"
        self.enhanced_storyboard = None
        self.sections = []
        self.section_codes = {}
        self.section_videos = {}
        self.video_feedbacks = {}
        self.review_status = {}
        self.shot_checks = {}
        self.design_repairs = {}
        self.layout_fallbacks = {}
        self.render_errors = {}
        self.batch_clips = {}
        self.cut_source = None

        """6. For Efficiency"""
        self.token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    def _request_api_and_track_tokens(self, prompt, max_tokens=10000):
        """packages API requests and automatically accumulates token usage"""
        response, usage = self.API(prompt, max_tokens=max_tokens)
        if usage:
            self.token_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
            self.token_usage["completion_tokens"] += usage.get("completion_tokens", 0)
            self.token_usage["total_tokens"] += usage.get("total_tokens", 0)
        return response

    def get_serializable_state(self):
        """返回可以序列化保存的Agent状态"""
        return {"idx": self.idx, "knowledge_point": self.learning_topic, "folder": self.folder, "cfg": self.cfg}

    def generate_outline(self) -> TeachingOutline:
        check_brief(self.learning_topic)
        outline_file = self.output_dir / "outline.json"

        if outline_file.exists():
            print("📂 ...")
            with open(outline_file, "r", encoding="utf-8") as f:
                outline_data = json.load(f)
        else:
            """Step 1: Generate teaching outline from topic"""
            refer_img_path = (
                self.knowledge_ref_img_folder / img_name
                if (img_name := self.KNOWLEDGE2PATH.get(self.learning_topic)) is not None
                else None
            )
            prompt1 = get_prompt1_outline(knowledge_point=self.learning_topic, reference_image_path=refer_img_path, style=self.style)

            print("📝 Generating Outline...")

            for attempt in range(1, self.max_regenerate_tries + 1):
                api_func = self._request_api_and_track_tokens
                prompt = prompt1
                if attempt == 1 and not self.use_assets:
                    try:
                        draft = plan_from_objects(self.learning_topic, [], self.style)
                    except ValueError:
                        draft = None
                    draw = (not draft or any(s["visual"]["kind"] == "stage" for s in draft["sections"]))
                    prompt = get_prompt_beats(self.learning_topic, draw=draw, draft=draft)
                response = api_func(prompt, max_tokens=self.max_code_token_length)
                if response is None:
                    print(f"⚠️ Attempt {attempt} failed, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("API requests failed multiple times")
                    continue
                try:
                    content = response.candidates[0].content.parts[0].text
                except Exception:
                    try:
                        content = response.choices[0].message.content
                    except Exception:
                        content = str(response)
                content = extract_json_from_markdown(content)
                try:
                    try:
                        outline_data = outline_document(read_json(content), self.learning_topic)
                        check_outline(outline_data, self.learning_topic)
                    except ValueError:
                        # Salvage only an unambiguous sequence explicitly specified in the brief.
                        recovered = plan_from_objects(self.learning_topic, [], self.style)
                        if not recovered:
                            raise
                        outline_data = outline_document(recovered, self.learning_topic)
                        self.planned_shots = recovered
                        self.plan_source = "brief_recovery"
                    with open(self.output_dir / "outline.json", "w", encoding="utf-8") as f:
                        json.dump(outline_data, f, ensure_ascii=False, indent=2)
                    break
                except ValueError as exc:
                    prompt1 += f"\nYour previous JSON was rejected: {exc}. Return a complete corrected JSON object."
                    print(f"⚠️ Invalid outline on attempt {attempt}: {exc}")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError(f"Planning failed after {attempt} attempt(s): {exc}") from exc

        check_outline(outline_data, self.learning_topic)
        if not self.use_assets and self.planned_shots is None:
            try:
                self.planned_shots = plan_from_objects(self.learning_topic, outline_data["sections"], self.style)
            except ValueError as exc:
                print(f"⚠️ Compact plan needs a full storyboard: {exc}")
            if self.planned_shots:
                self.plan_source = "compact"
        if self.planned_shots and len(self.planned_shots["sections"]) != len(outline_data["sections"]):
            # With no requested count, the number of supported actions determines the cut.
            outline_data = dict(outline_data, sections=self.planned_shots["sections"])
        self.outline = TeachingOutline(
            topic=outline_data["topic"],
            target_audience=outline_data["target_audience"],
            sections=outline_data["sections"],
        )
        print(f"== Outline generated: {self.outline.topic}")
        return self.outline

    def generate_storyboard(self) -> List[Section]:
        """Step 2: Generate teaching storyboard from outline (optionally with asset enhancement)"""
        if not self.outline:
            raise ValueError("Outline not generated, please generate outline first")

        storyboard_file = self.output_dir / "storyboard.json"
        enhanced_storyboard_file = self.output_dir / "storyboard_with_assets.json"

        if self.use_assets and enhanced_storyboard_file.exists():
            print("📂 Found enhanced storyboard, loading...")
            with open(enhanced_storyboard_file, "r", encoding="utf-8") as f:
                self.enhanced_storyboard = json.load(f)
        elif storyboard_file.exists():
            print("📂 Found storyboard, loading...")
            with open(storyboard_file, "r", encoding="utf-8") as f:
                storyboard_data = json.load(f)
            if self.use_assets:
                self.enhanced_storyboard = self._enhance_storyboard_with_assets(storyboard_data)
            else:
                self.enhanced_storyboard = storyboard_data
        elif self.planned_shots:
            self.enhanced_storyboard = self.planned_shots
            storyboard_file.write_text(json.dumps(self.planned_shots, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            print("🎬 Generating storyboard...")
            refer_img_path = (
                self.knowledge_ref_img_folder / img_name
                if (img_name := self.KNOWLEDGE2PATH.get(self.learning_topic)) is not None
                else None
            )

            prompt2 = get_prompt2_storyboard(
                outline=json.dumps(self.outline.__dict__, ensure_ascii=False, indent=2),
                reference_image_path=refer_img_path,
                style=self.style,
                brief=self.learning_topic,
            )
            if self.directed_only:
                prompt2 += "\nUse structured visuals or design a stage. Never use custom. Do not output code."

            for attempt in range(1, self.max_regenerate_tries + 1):
                api_func = self._request_api_and_track_tokens
                response = api_func(prompt2, max_tokens=self.max_code_token_length)
                if response is None:
                    print(f"⚠️ Outline format invalid on attempt {attempt}, retrying...")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError("API requests failed multiple times")
                    continue

                try:
                    content = response.candidates[0].content.parts[0].text
                except Exception:
                    try:
                        content = response.choices[0].message.content
                    except Exception:
                        content = str(response)

                try:
                    json_str = extract_json_from_markdown(content)
                    storyboard_data = check_storyboard(
                        read_json(json_str), len(self.outline.sections), self.learning_topic,
                        offline=self.directed_only, style=self.style
                    )

                    # Save original storyboard
                    with open(storyboard_file, "w", encoding="utf-8") as f:
                        json.dump(storyboard_data, f, ensure_ascii=False, indent=2)

                    # Enhance storyboard (add assets)
                    if self.use_assets:
                        self.enhanced_storyboard = self._enhance_storyboard_with_assets(storyboard_data)
                    else:
                        self.enhanced_storyboard = storyboard_data
                    break

                except ValueError as exc:
                    # Persist rejected responses so validation failures are
                    # diagnosable after the run instead of burning retries blind.
                    try:
                        (self.output_dir / f"storyboard-rejected-{attempt}.json").write_text(
                            content, encoding="utf-8"
                        )
                    except OSError:
                        pass
                    prompt2 += f"\nYour previous JSON was rejected: {exc}. Return a complete corrected JSON object."
                    print(f"⚠️ Invalid storyboard on attempt {attempt}: {exc}")
                    if attempt == self.max_regenerate_tries:
                        raise ValueError(f"Storyboard failed after {attempt} attempt(s): {exc}") from exc

        return self.load_sections(self.enhanced_storyboard)

    def load_sections(self, document):
        check_storyboard(document, len(self.outline.sections) if self.outline else None,
                         self.learning_topic if not self.cfg.storyboard_path else None,
                         offline=self.directed_only, style=self.style)
        self.sections = []
        seen = []
        for section_data in document["sections"]:
            section = Section(
                id=section_data["id"],
                title=section_data["title"],
                lecture_lines=section_data.get("lecture_lines", []),
                animations=section_data.get("animations", []),
                visual=section_data.get("visual"),
                composition=section_data.get("composition"),
                intent=model_intent(section_data),
                prior_copy=seen.copy(),
            )
            if self.style == "explainer" and section.visual and section.visual.get("kind") != "focus":
                lines = summary_lines(section.title, section.visual, section.lecture_lines, seen)
                seen.extend(map(copy_key, lines))
            self.sections.append(section)

        print(f"== Storyboard processed, {len(self.sections)} sections generated")
        return self.sections

    def _enhance_storyboard_with_assets(self, storyboard_data: dict) -> dict:
        """Enhance storyboard: smart analysis and download assets"""
        print("🤖 Enhancing storyboard: smart analysis and download assets...")

        try:
            enhanced_storyboard = process_storyboard_with_assets(
                storyboard=storyboard_data,
                api_function=self.API,
                assets_dir=str(self.assets_dir),
                iconfinder_api_key=self.iconfinder_api_key,
            )
            enhanced_storyboard_file = self.output_dir / "storyboard_with_assets.json"
            with open(enhanced_storyboard_file, "w", encoding="utf-8") as f:
                json.dump(enhanced_storyboard, f, ensure_ascii=False, indent=2)
            print("✅ Storyboard enhanced with assets")
            return enhanced_storyboard

        except Exception as e:
            print(f"⚠️ Asset download failed, using original storyboard: {e}")
            return storyboard_data

    def generate_section_code(self, section: Section, attempt: int = 1, feedback_improvements=None, *, conservative=False) -> str:
        """Generate Manim code for a single section"""
        code_file = self.output_dir / f"{section.id}.py"

        if not feedback_improvements:
            repairs = []
            reason = self.render_errors.get(section.id, "") if conservative else ""
            static = "FAIL static scene" in reason and reason.count("FAIL") == 1
            code = directed_code(
                section, self.style, repairs=repairs, conservative=conservative and not static, restore_motion=static
            )
            if code is not None:
                self.design_repairs[section.id] = repairs
                self.section_codes[section.id] = code
                code_file.write_text(code, encoding="utf-8")
                return code

        if self.directed_only:
            raise ValueError(f"{section.id} requires a supported visual. Custom code generation is disabled")

        if attempt == 1 and code_file.exists() and not feedback_improvements:
            print(f"📂 Found existing code for {section.id}, reading...")
            with open(code_file, "r", encoding="utf-8") as f:
                code = f.read()
                self.section_codes[section.id] = code
                return code
        # print(f"💻 Generating Manim code for {section.id} (attempt {attempt}/{self.max_regenerate_tries})...")
        regenerate_note = ""
        if attempt > 1:
            regenerate_note = get_regenerate_note(attempt, MAX_REGENERATE_TRIES=self.max_regenerate_tries)

        # Apply exact grid edits locally. Other feedback needs a real revision.
        if feedback_improvements:
            current_code = self.section_codes.get(section.id, "")
            try:
                modifier = GridCodeModifier(current_code)
                modified_code = modifier.parse_feedback_and_modify(feedback_improvements)
                if modified_code == current_code:
                    raise ValueError("No matching grid edit")
                with open(code_file, "w", encoding="utf-8") as f:
                    f.write(modified_code)

                self.section_codes[section.id] = modified_code
                return modified_code
            except Exception as e:
                print(f"⚠️ GridCodeModifier failed, falling back to original code: {e}")
                code_gen_prompt = get_feedback_improve_code(
                    feedback=get_feedback_list_prefix(feedback_improvements),
                    code=current_code[current_code.rfind("class Section"):],
                )

        else:
            code_gen_prompt = get_prompt3_code(regenerate_note=regenerate_note, section=section, base_class=base_class, style=self.style)
        code_gen_prompt += materials_note()

        response = self._request_api_and_track_tokens(code_gen_prompt, max_tokens=self.max_code_token_length)
        if response is None:
            print(f"❌ Failed to generate code for {section.id} via API call.")
            return ""

        try:
            code = response.candidates[0].content.parts[0].text
        except Exception:
            try:
                code = response.choices[0].message.content
            except Exception:
                code = str(response)
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].strip()

        # Replace base class
        scene_base = base_class.replace("promo = False", f"promo = {self.style == 'promo'}")
        code = replace_base_class(code, scene_base)

        # Ensure manim imports exist (GLM sometimes omits them)
        if "from manim import" not in code:
            code = "from manim import *\n" + code

        with open(code_file, "w", encoding="utf-8") as f:
            f.write(code)

        self.section_codes[section.id] = code
        return code

    def debug_and_fix_code(self, section_id: str, max_fix_attempts: int = 3, directed=False) -> bool:
        """Enhanced debug and fix code method"""
        if section_id not in self.section_codes:
            return False

        for fix_attempt in range(max_fix_attempts):
            print(f"🔧 {self.learning_topic} Debugging {section_id} (attempt {fix_attempt + 1}/{max_fix_attempts})")

            try:
                scene_name = f"{section_id.title().replace('_', '')}Scene"
                code_file = f"{section_id}.py"
                if not directed:
                    scene_base = base_class.replace("promo = False", f"promo = {self.style == 'promo'}")
                    checked = checked_scene_source(self.section_codes[section_id], scene_name, scene_base)
                    self.section_codes[section_id] = checked
                    (self.output_dir / code_file).write_text(checked, encoding="utf-8")
                quality = os.environ.get("C2V_QUALITY", "ql")
                quality_flag = "-qh" if quality == "qh" else "-ql"
                quality_dir = "1080p60" if quality == "qh" else "480p15"
                render_timeout = 900 if quality == "qh" else 180
                # Manim creates text cache directories non-atomically. Isolate workers and SVG writes.
                media_dir = Path("media") / section_id
                cached = self.output_dir / media_dir / "videos" / section_id / quality_dir / f"{scene_name}.mp4"
                manifest = cached.with_suffix(".qa.json")
                qa_version = file_digest(Path(__file__).parent / "fvtools" / "review.py")
                signature = hashlib.sha256((qa_version + self.section_codes[section_id]).encode()).hexdigest()
                if directed and not cached.exists() and (source := self.batch_clips.get(signature)):
                    # Seed this take from a sibling. The ordinary signature and media checks below
                    # still run, including when a previous candidate was edited or truncated.
                    if source.is_file() and source.with_suffix(".qa.json").is_file():
                        cached.parent.mkdir(exist_ok=True, parents=True)
                        shutil.copy2(source, cached)
                        shutil.copy2(source.with_suffix(".qa.json"), manifest)
                if directed and cached.is_file() and manifest.is_file():
                    try:
                        saved = json.loads(manifest.read_text(encoding="utf-8"))
                        if (saved["source"] == signature and saved["video"] == file_digest(cached)
                                and not saved["motion"]["findings"]):
                            self.section_videos[section_id] = str(cached)
                            self.shot_checks[section_id] = dict(saved["motion"], reused=True)
                            print(f"📂 Reusing checked {quality_dir} render for {section_id}")
                            return True
                    except (KeyError, TypeError, ValueError):
                        pass
                # Reuse only whole verified sections. Partial cache hits skip frame-level layout checks.
                cmd = [sys.executable, "-m", "manim", quality_flag, "--disable_caching", "--media_dir", str(media_dir),
                       str(code_file), scene_name]

                result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.output_dir, timeout=render_timeout)

                if result.returncode == 0:
                    video_patterns = [
                        self.output_dir / media_dir / "videos" / section_id / quality_dir / f"{scene_name}.mp4",
                        self.output_dir / media_dir / "videos" / quality_dir / f"{scene_name}.mp4",
                    ]

                    for video_path in video_patterns:
                        if video_path.exists():
                            motion = inspect_motion(video_path, generated=True)
                            if motion["findings"]:
                                result.stderr = "Visible render defects: " + ", ".join(motion["findings"])
                                break
                            self.section_videos[section_id] = str(video_path)
                            self.shot_checks[section_id] = dict(motion, reused=False)
                            if directed and video_path == cached:
                                manifest.write_text(json.dumps({"source": signature, "video": file_digest(cached),
                                                                "motion": motion}), encoding="utf-8")
                            print(f"✅ {self.learning_topic} {section_id} finished")
                            return True

                if directed or not self.API:
                    detail = result.stderr[-600:].rsplit("ValueError: ", 1)[-1].strip()
                    self.render_errors[section_id] = detail
                    print(f"⚠️ {section_id} rejected candidate: {detail}")
                    return False
                current_code = self.section_codes[section_id]
                fixed_code = self.scope_refine_fixer.fix_code_smart(section_id, current_code, result.stderr, self.output_dir)

                if fixed_code:
                    self.section_codes[section_id] = fixed_code
                    with open(self.output_dir / code_file, "w", encoding="utf-8") as f:
                        f.write(fixed_code)
                else:
                    break

            except subprocess.TimeoutExpired:
                print(f"❌ {self.learning_topic} {section_id} timed out")
                break
            except Exception as e:
                print(f"❌ {self.learning_topic} {section_id} failed with exception: {e}")
                break

        return False

    def get_mllm_feedback(self, section: Section, video_path: str, round_number: int = 1) -> VideoFeedback:
        print(f"🤖 {self.learning_topic} Using MLLM to analyze video ({round_number}/{self.feedback_rounds}): {section.id}")

        current_code = self.section_codes[section.id]
        if (section.visual or {}).get("kind", "custom") != "custom":
            position_table = json.dumps(section.visual, ensure_ascii=False)
        else:
            positions = self.extractor.extract_grid_positions(current_code)
            position_table = self.extractor.generate_position_table(positions)
        analysis_prompt = get_prompt4_layout_feedback(section=section, position_table=position_table, style=self.style)

        def _parse_layout(feedback_content):
            has_layout_issues, suggested_improvements = False, []
            try:
                data = json.loads(feedback_content)
                lay = data.get("layout", {})
                if not isinstance(lay.get("has_issues"), bool):
                    raise ValueError("Missing visual verdict")
                has_layout_issues = lay["has_issues"]
                for it in lay.get("improvements", []) or []:
                    if isinstance(it, dict):
                        prob = str(it.get("problem", "")).strip()
                        sol = str(it.get("solution", "")).strip()
                        if prob or sol:
                            suggested_improvements.append(f"[LAYOUT] Problem: {prob}; Solution: {sol}")

            except json.JSONDecodeError:
                print(f"⚠️ {self.learning_topic} JSON parse failed, fallback to keyword analysis")

                for m in re.finditer(
                    r"Problem:\s*(.*?);\s*Solution:\s*(.*?)(?=\n|$)", feedback_content, flags=re.IGNORECASE | re.DOTALL
                ):
                    suggested_improvements.append(f"[LAYOUT] Problem: {m.group(1).strip()}; Solution: {m.group(2).strip()}")

                if not suggested_improvements:
                    for sol in re.findall(r"Solution\s*:\s*(.+)", feedback_content, flags=re.IGNORECASE):
                        suggested_improvements.append(f"[LAYOUT] Problem: ; Solution: {sol.strip()}")

                if not suggested_improvements:
                    raise ValueError("Visual review did not return a verdict")
            return has_layout_issues or bool(suggested_improvements), suggested_improvements

        try:
            response = request_glm_video_img(prompt=analysis_prompt, video_path=video_path)
            feedback_content = extract_answer_from_response(response)
            has_layout_issues, suggested_improvements = _parse_layout(feedback_content)
            feedback = VideoFeedback(
                section_id=section.id,
                video_path=video_path,
                has_issues=has_layout_issues,
                suggested_improvements=suggested_improvements,
                raw_response=feedback_content,
            )
            self.video_feedbacks[f"{section.id}_round{round_number}"] = feedback
            return feedback

        except Exception as e:
            print(f"❌ {self.learning_topic} MLLM analysis failed: {str(e)}")
            return VideoFeedback(
                section_id=section.id,
                video_path=video_path,
                has_issues=False,
                suggested_improvements=[],
                raw_response=f"Error: {str(e)}",
            )

    def optimize_with_feedback(self, section: Section, feedback: VideoFeedback) -> bool:
        """Optimize the code based on feedback from the MLLM"""
        if not feedback.has_issues or not feedback.suggested_improvements:
            print(f"✅ {self.learning_topic} {section.id} no optimization needed")
            return True

        sid = section.id
        original = self.section_codes[sid]
        directed = (section.visual or {}).get("kind", "custom") != "custom"
        source = self.output_dir / f"{sid}.py"
        video = Path(self.section_videos[sid])
        with tempfile.TemporaryDirectory(dir=self.output_dir) as tmp:
            backup = Path(tmp) / "original.mp4"
            shutil.copy2(video, backup)
            for attempt in range(1, self.max_feedback_gen_code_tries + 1):
                accepted = False
                try:
                    if directed:
                        prompt = get_feedback_revise_labels(section, feedback.suggested_improvements)
                        raw = self._request_api_and_track_tokens(prompt, max_tokens=600)
                        edit = json.loads(extract_answer_from_response(raw))
                        revised = apply_copy_edit(section, edit)
                        code = self.generate_section_code(revised)
                    else:
                        code = self.generate_section_code(section, attempt, feedback.suggested_improvements)
                    if not code or code == original:
                        break
                    if self.debug_and_fix_code(sid, max_fix_attempts=self.max_mllm_fix_bugs_tries, directed=directed):
                        if directed:
                            section.title, section.visual = revised.title, revised.visual
                        accepted = True
                        return True
                finally:
                    if not accepted:
                        self.section_codes[sid] = original
                        self.section_videos[sid] = str(video)
                        source.write_text(original, encoding="utf-8")
                        shutil.copy2(backup, video)
        return False

    def generate_codes(self) -> Dict[str, str]:
        if not self.sections:
            raise ValueError(f"{self.learning_topic} Please generate teaching sections first")

        def task(section):
            try:
                self.generate_section_code(section, attempt=1)
                return section.id, None
            except Exception as e:
                return section.id, e

        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {executor.submit(task, section): section for section in self.sections}
            for future in as_completed(futures):
                section_id, err = future.result()
                if err:
                    print(f"❌ {self.learning_topic} {section_id} code generation failed: {err}")

        return self.section_codes

    def render_section(self, section: Section) -> bool:
        section_id = section.id

        try:
            success = False
            directed = (section.visual or {}).get("kind", "custom") != "custom"
            for regenerate_attempt in range(1 if directed else self.max_regenerate_tries):
                # print(f"🎯 Processing {section_id} (regenerate attempt {regenerate_attempt + 1}/{self.max_regenerate_tries})")
                try:
                    if regenerate_attempt > 0:
                        self.generate_section_code(section, attempt=regenerate_attempt + 1)
                    success = self.debug_and_fix_code(section_id, max_fix_attempts=self.max_fix_bug_tries, directed=directed)
                    if success:
                        break
                    else:
                        pass
                except Exception as e:
                    print(f"⚠️ {section_id} attempt {regenerate_attempt + 1} raised exception: {str(e)}")
                    continue
            defects = ("Unreadable label", "No clear path", "Off-stage", "Sparse drawing",
                       "Overlapping", "Clipped", "Visible render defects", "Text crosses")
            if directed and not success and "design" in (section.composition or {}):
                reason = self.render_errors.get(section_id, "")
                if any(tag in reason for tag in defects):
                    self.generate_section_code(section, conservative=True)
                    self.design_repairs[section_id].insert(0, {
                        "issue": "render", "action": "repair and recheck", "reason": " ".join(reason.splitlines())
                    })
                    self.render_errors.pop(section_id, None)
                    success = self.debug_and_fix_code(section_id, self.max_fix_bug_tries, directed=True)
            if directed and not success:
                rejected = []
                for name in self.layout_fallbacks.get(section_id, []):
                    reason = self.render_errors.get(section_id, "")
                    if not any(tag in reason for tag in defects):
                        break
                    rejected.append({**section.composition, "reason": " ".join(reason.splitlines())})
                    print(f"Trying {name} for {section_id} with the same content")
                    section.composition = select_presentation(section, name).composition
                    self.generate_section_code(section)
                    self.render_errors.pop(section_id, None)
                    success = self.debug_and_fix_code(section_id, self.max_fix_bug_tries, directed=True)
                    if success:
                        self.shot_checks[section_id]["rejected_layouts"] = rejected
                        break
            if not success:
                print(f"❌{self.learning_topic} {section_id} all failed, skipping section")
                return False

            if self.design_repairs.get(section_id):
                self.shot_checks.setdefault(section_id, {})["repairs"] = self.design_repairs[section_id]
            if self.use_feedback:
                for round_number in range(1, self.feedback_rounds + 1):
                    try:
                        feedback = self.get_mllm_feedback(section, self.section_videos[section_id], round_number)
                        if (feedback.raw_response or "").startswith("Error:"):
                            self.review_status[section_id] = "unavailable"
                            break
                        if not feedback.has_issues:
                            self.review_status[section_id] = "clear"
                            break
                        self.review_status[section_id] = "needs_review"
                        if self.cfg.variations > 1 or self.cut_source:
                            # The reviewer can flag a take but cannot change its content independently.
                            break
                        if not feedback.suggested_improvements or not self.optimize_with_feedback(section, feedback):
                            break
                        self.review_status[section_id] = "revised_unconfirmed"
                    except Exception as exc:
                        print(f"⚠️ {section_id} visual review unavailable: {exc}")
                        self.review_status[section_id] = "unavailable"
                        break
            return success

        except Exception as e:
            print(f"❌ {self.learning_topic} {section_id} render process exception: {str(e)}")
            return False

    def render_section_worker(self, section_data):
        section_id = "unknown"
        try:
            section, agent_class, kwargs = section_data
            section_id = section.id
            agent = agent_class(**kwargs)
            agent.output_dir = self.output_dir
            agent.layout_fallbacks = self.layout_fallbacks
            agent.design_repairs = self.design_repairs.copy()
            agent.batch_clips = self.batch_clips
            agent.cut_source = self.cut_source
            if section.id in self.section_codes:
                agent.section_codes[section.id] = self.section_codes[section.id]
            success = agent.render_section(section)
            video_path = agent.section_videos.get(section.id) if success else None
            return section_id, success, video_path, agent.review_status, section, agent.shot_checks

        except Exception as e:
            print(f"❌ {self.learning_topic} {section_id} render process exception: {str(e)}")
            return section_id, False, None, {}, None, {}

    def render_all_sections(self, max_workers: int = 6) -> Dict[str, str]:
        print(f"🎥 Start parallel rendering of all section videos (up to {max_workers} processes)...")

        tasks = []
        for section in self.sections:
            try:
                task_data = (section, self.__class__, self.get_serializable_state())
                tasks.append(task_data)
            except Exception as e:
                print(f"⚠️ Error preparing task data for {section.id}: {str(e)}")
                continue

        if not tasks:
            print("❌ No valid tasks to execute")
            return {}

        results = {}
        successful_count = 0
        failed_count = 0

        try:
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                future_to_section = {}
                for task in tasks:
                    try:
                        future = executor.submit(self.render_section_worker, task)
                        future_to_section[future] = task[0].id
                    except Exception as e:
                        section_id = task[0].id if task and len(task) > 0 else "unknown"
                        print(f"⚠️ Error submitting task for {section_id}: {str(e)}")
                        failed_count += 1

                for future in as_completed(future_to_section):
                    section_id = future_to_section[future]
                    try:
                        sid, success, video_path, review_status, revised, checks = future.result(timeout=300)
                        self.shot_checks.update(checks)
                        self.review_status.update(review_status)
                        if success and revised and revised.visual:
                            target = next(s for s in self.sections if s.id == sid)
                            target.title, target.visual = revised.title, revised.visual
                            target.composition = revised.composition
                            if checks.get(sid, {}).get("rejected_layouts"):
                                self.section_codes[sid] = directed_code(target, self.style)

                        if success and video_path:
                            results[sid] = video_path
                            successful_count += 1
                            print(f"✅ {sid} video rendered successfully: {video_path}")
                        else:
                            failed_count += 1
                            print(f"⚠️ {sid} video rendering failed")

                    except Exception as e:
                        failed_count += 1
                        print(f"❌ {section_id} video rendering process error: {str(e)}")

        except Exception as e:
            print(f"❌ Critical error in parallel rendering process: {str(e)}")

        # 更新结果并输出统计信息
        self.section_videos = results

        total_sections = len(self.sections)
        print("\n📊 Rendering Statistics:")
        print(f"   Total Sections: {total_sections}")
        print(f"   Success Rate: {successful_count/total_sections*100:.1f}%" if total_sections > 0 else "   Success Rate: 0%")

        if successful_count == 0:
            print("❌ All section videos failed to render")
        elif failed_count > 0:
            print(
                f"⚠️ {failed_count} section videos failed to render, but {successful_count} section videos rendered successfully"
            )
        else:
            print("🎉 All section videos rendered successfully!")

        return results

    def merge_videos(self, output_filename: str = None) -> str:
        """Step 5: Merge all section videos"""
        if not self.section_videos:
            raise ValueError("No video files available to merge")

        if output_filename is None:
            safe_name = topic_to_safe_name(self.learning_topic)
            output_filename = f"{safe_name}.mp4"

        output_path = self.output_dir / output_filename

        expected_ids = [section.id for section in self.sections]
        missing = [sid for sid in expected_ids
                   if sid not in self.section_videos or not Path(self.section_videos[sid]).is_file()]
        if not expected_ids or missing:
            raise ValueError(f"Cannot merge an incomplete storyboard. Missing sections: {missing}")

        print("🔗 Start merging section videos...")

        video_list_file = self.output_dir / "video_list.txt"
        with open(video_list_file, "w", encoding="utf-8") as f:
            for section_id in expected_ids:
                video_path = self.section_videos[section_id].replace(f"{self.output_dir}/", "")
                f.write(f"file '{video_path}'\n")

        # ffmpeg
        try:
            result = subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(video_list_file), "-c", "copy", "-movflags", "+faststart", str(output_path)],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                return str(output_path)
            else:
                # stream params differ between optimized and raw renders - re-encode fallback
                print("⚠️ concat -c copy failed, retrying with re-encode")
                retry = subprocess.run(
                    ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(video_list_file),
                     "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output_path)],
                    capture_output=True,
                    text=True,
                )
                if retry.returncode == 0:
                    return str(output_path)
                print(f"❌ Failed to merge section videos: {retry.stderr[-500:]}")
                return None
        except Exception as e:
            print(f"❌ Failed to merge section videos: {e}")
            return None

    def _render_take(self):
        self.section_codes = {}
        self.section_videos = {}
        self.shot_checks = {}
        self.review_status = {}
        self.video_feedbacks = {}
        self.generate_codes()
        self.render_all_sections()
        if len(self.section_videos) != len(self.sections):
            missing = [s.id for s in self.sections if s.id not in self.section_videos]
            raise ValueError(f"Sections need attention: {missing}. Previous export preserved")

        with tempfile.TemporaryDirectory(dir=self.output_dir) as scratch:
            merged = self.merge_videos(Path(scratch).resolve() / "candidate.mp4")
            if not merged:
                raise ValueError("Could not assemble the rendered sections")
            report = review(merged)
            if report["verdict"] != "PASS":
                raise ValueError(f"Review failed: {report['findings']}")
            hd = os.environ.get("C2V_QUALITY", "ql") == "qh"
            if hd and (report["video"]["size"] != "1920x1080" or report["motion"]["fps"] != 60):
                raise ValueError("Expected a 1080p60 output")
            name = topic_to_safe_name(self.learning_topic)
            final_video = self.output_dir / (f"{name}.mp4" if hd else f"{name}.preview.mp4")
            report.update(path=str(final_video), sections=[s.id for s in self.sections],
                          style=self.style, planner=self.plan_source,
                          shot_checks=self.shot_checks, seed=self.cfg.seed or 0,
                          composition={s.id: s.composition for s in self.sections})
            report["visual_review"] = self.review_status if self.use_feedback else "not_requested"
            if self.cut_source:
                report["cut_source"] = self.cut_source
            for sid, status in self.review_status.items():
                if status != "clear":
                    report["findings"].append(f"WARN {sid} visual review: {status}")
            board = {"style": self.style, "sections": [vars(s) for s in self.sections]}
            suffix = "" if hd else ".preview"
            for filename, content in [("rendered_storyboard", board), ("review", report)]:
                tmp = Path(scratch) / f"{filename}{suffix}.json"
                tmp.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
                tmp.replace(self.output_dir / tmp.name)
            Path(merged).replace(final_video)
        print(f"🎉 Video generated success: {final_video}")
        return str(final_video)

    def _presentations(self):
        self.batch_clips = {}
        history = self.output_dir / "last_cut.json"
        state = {}
        rotate = (self.cfg.variations == 1 and self.cfg.seed is None and
                  all((s.visual or {}).get("kind", "custom") != "custom" for s in self.sections))
        plans, options = compose(self.sections, self.style, self.cfg.variations, self.cfg.seed or 0,
                                 brief="" if self.cfg.storyboard_path else self.learning_topic, rotate=rotate)
        if rotate and (len(plans) > 1 or any("design" in (s.composition or {}) for s in plans[0])):
            quality = os.environ.get("C2V_QUALITY", "ql")
            state = next_cut(history, self.sections, self.style, quality, len(plans))
            plans = [preview_selection(plans[state["index"]], options, state.get("choices"))]
        repeat = state.get("index", 0)
        self.cut_source = state.get("source")
        if len(plans) == 1:
            self.sections = plans[0]
            self.layout_fallbacks = {}
            for group in linked_groups(self.sections):
                if len(group) == 1:
                    i = group[0]
                    section = self.sections[i]
                    selected, *fallbacks = retry_order(section, options, state, i)
                    if selected != name_of(section.composition):
                        self.sections[i] = select_presentation(section, selected)
                    self.layout_fallbacks[section.id] = fallbacks
            catalog = plan_catalog(plans, options, self.style, self.cfg.seed or 0)
            parent = self.output_dir
            try:
                if self.cfg.seed is not None or repeat:
                    self.output_dir = (parent / "variations" / f"seed-{self.cfg.seed}" if self.cfg.seed is not None
                                       else cut_dir(parent, repeat))
                    self.output_dir.mkdir(parents=True, exist_ok=True)
                    publish(self.output_dir / "storyboard.json", board(self.style, self.sections))
                print("Animation: " + " / ".join(name_of(s.composition) for s in self.sections))
                result = None if self.cfg.plan_only else self._render_take()
                publish(self.output_dir / "composition.json", catalog)
                selected = publish(self.output_dir / "selected_storyboard.json", catalog["takes"][0])
                if self.cfg.plan_only:
                    print(f"Validated {len(self.sections)} shots: {selected}")
                    return str(selected)
                if state and result:
                    state["choices"] = [name_of(s.composition) for s in self.sections]
                    publish(history, state)
                    if isinstance(result, (str, Path)):
                        page = compare_cuts(parent, Path(result).name, catalog, state)
                        if page:
                            print(f"Watch and choose shots: {page}")
                return result
            finally:
                self.output_dir = parent

        parent, original = self.output_dir, self.sections
        catalog = plan_catalog(plans, options, self.style, self.cfg.seed or 0)
        root = batch_dir(parent, catalog)
        suffix = "" if os.environ.get("C2V_QUALITY", "ql") == "qh" else ".preview"
        self.layout_fallbacks = {}
        try:
            for i, (sections, take) in enumerate(zip(plans, catalog["takes"]), 1):
                self.sections = sections
                self.output_dir = root / f"take-{i:02d}"
                self.output_dir.mkdir(parents=True, exist_ok=True)
                path = publish(self.output_dir / "storyboard.json", board(self.style, sections))
                take["storyboard"] = path.relative_to(root).as_posix()
                if not self.cfg.plan_only:
                    print(f"Rendering variation {i}/{len(plans)}")
                    movie = Path(self._render_take())
                    take["repairs"] = {key: data["repairs"] for key,data in self.shot_checks.items() if data.get("repairs")}
                    take["movie"] = movie.relative_to(root).as_posix()
                    take["clips"] = [Path(self.section_videos[s.id]).relative_to(root).as_posix() for s in sections]
                    for clip in take["clips"]:
                        manifest = (root / clip).with_suffix(".qa.json")
                        if manifest.is_file():
                            signature = json.loads(manifest.read_text(encoding="utf-8"))["source"]
                            self.batch_clips[signature] = root / clip
            if self.cfg.plan_only:
                result = publish(root / "plans.json", catalog)
            else:
                result = publish_comparison(root, catalog, suffix)
            print(f"Compare {len(plans)} variations: {result}")
            return str(result)
        finally:
            self.output_dir, self.sections = parent, original

    def GENERATE_VIDEO(self) -> str:
        """Generate complete video with MLLM feedback optimization"""
        try:
            if self.offline:
                if self.cfg.local_brief:
                    check_brief(self.learning_topic)
                    data = plan_from_objects(self.learning_topic, [], self.style)
                    if not data:
                        raise ValueError("No supported local shot. Name an action or labeled measurements, "
                                         "or provide --storyboard examples/variety.json")
                    self.plan_source = "local_brief"
                else:
                    source = Path(self.cfg.storyboard_path)
                    data = local_document(json.loads(source.read_text(encoding="utf-8")))
                    self.plan_source = "local"
                data["style"] = self.style
                self.load_sections(data)
                (self.output_dir / "storyboard.json").write_text(
                    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            else:
                self.generate_outline()
                self.generate_storyboard()
            return self._presentations()
        except Exception as e:
            print(f"❌ Video generation failed: {e}")
            return None


def process_knowledge_point(idx, kp, folder_path: Path, cfg: RunConfig):
    print(f"\n🚀 Processing knowledge topic: {kp}")
    start_time = time.time()

    agent = TeachingVideoAgent(
        idx=idx,
        knowledge_point=kp,
        folder=folder_path,
        cfg=cfg,
    )
    video_path = agent.GENERATE_VIDEO()

    duration_minutes = (time.time() - start_time) / 60
    total_tokens = agent.token_usage["total_tokens"]

    status = "✅ Completed" if video_path else "❌ Failed"
    print(f"{status} {kp!r} in {duration_minutes:.2f} min. Tokens: {total_tokens}")
    return kp, video_path, duration_minutes, total_tokens


def process_batch(batch_data, cfg: RunConfig):
    """Process a batch of knowledge points (serial within a batch)"""
    batch_idx, kp_batch, folder_path = batch_data
    results = []
    print(f"Batch {batch_idx + 1} starts processing {len(kp_batch)} knowledge points")

    for local_idx, (idx, kp) in enumerate(kp_batch):
        try:
            if local_idx > 0:
                delay = random.uniform(3, 6)
                print(f"⏳ Batch {batch_idx + 1} waits {delay:.1f}s before processing {kp}...")
                time.sleep(delay)
            results.append(process_knowledge_point(idx, kp, folder_path, cfg))
        except Exception as e:
            print(f"❌ Batch {batch_idx + 1} processing {kp} failed: {e}")
            results.append((kp, None, 0, 0))
    return batch_idx, results


def run_Code2Video(
    knowledge_points: List[str], folder_path: Path, parallel=True, batch_size=3, max_workers=8, cfg: RunConfig = RunConfig()
):
    all_results = []

    if parallel:
        batches = []
        for i in range(0, len(knowledge_points), batch_size):
            batch = [(i + j, kp) for j, kp in enumerate(knowledge_points[i : i + batch_size])]
            batches.append((i // batch_size, batch, folder_path))

        print(
            f"🔄 Parallel batch processing mode: {len(batches)} batches, each with {batch_size} knowledge points, {max_workers} concurrent batches"
        )
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(process_batch, batch, cfg): batch for batch in batches}
            for future in as_completed(futures):
                try:
                    batch_idx, batch_results = future.result()
                    all_results.extend(batch_results)
                    print(f"✅ Batch {batch_idx + 1} completed")
                except Exception as e:
                    print(f"❌ Batch {batch_idx + 1} processing failed: {e}")
    else:
        print("🔄 Serial processing mode")
        for idx, kp in enumerate(knowledge_points):
            try:
                all_results.append(process_knowledge_point(idx, kp, folder_path, cfg))
            except Exception as e:
                print(f"❌ Serial processing {kp} failed: {e}")
                all_results.append((kp, None, 0, 0))

    successful_runs = [r for r in all_results if r[1] is not None]
    total_runs = len(all_results)
    if not successful_runs:
        print("\nNo output. Correct the reported problem and run again.")
        return False

    total_duration = sum(r[2] for r in successful_runs)
    total_tokens_consumed = sum(r[3] for r in successful_runs)
    num_successful = len(successful_runs)

    print("\n" + "=" * 50)
    print(f"   Total knowledge points: {total_runs}")
    print(f"   Successfully processed: {num_successful} ({num_successful/total_runs*100:.1f}%)")
    print(f"   Average duration [min]: {total_duration/num_successful:.2f} minutes/knowledge point")
    print(f"   Average token consumption: {total_tokens_consumed/num_successful:,.0f} tokens/knowledge point")
    print("=" * 50)
    return num_successful == len(knowledge_points)


def get_api_and_output(API_name):
    mapping = {
        "gpt-41": (request_gpt41_token, "Chatgpt41"),
        "claude": (request_claude_token, "CLAUDE"),
        "glm": (request_claude_token, "GLM"),
        "gpt-5": (request_gpt5_token, "Chatgpt5"),
        "gpt-4o": (request_gpt4o_token, "Chatgpt4o"),
        "gpt-o4mini": (request_o4mini_token, "Chatgpto4mini"),
        "Gemini": (request_gemini_token, "Gemini"),
    }
    try:
        return mapping[API_name]
    except KeyError:
        raise ValueError("Invalid API model name")


def build_and_parse_args():
    parser = argparse.ArgumentParser()
    # TODO: Core hyperparameters
    parser.add_argument(
        "--API",
        type=str,
        choices=["gpt-41", "claude", "glm", "gpt-5", "gpt-4o", "gpt-o4mini", "Gemini"],
        default="gpt-41",
    )
    parser.add_argument(
        "--folder_prefix",
        type=str,
        default="TEST",
    )
    parser.add_argument("--knowledge_file", type=str, default="long_video_topics_list.json")
    parser.add_argument("--iconfinder_api_key", type=str, default="")

    # Basically invariant parameters
    parser.add_argument("--use_feedback", action="store_true", default=False)
    parser.add_argument("--no_feedback", action="store_false", dest="use_feedback")
    parser.add_argument("--use_assets", action="store_true", default=False)
    parser.add_argument("--no_assets", action="store_false", dest="use_assets")

    parser.add_argument("--max_code_token_length", type=int, help="max # token for generating code", default=10000)
    parser.add_argument("--max_fix_bug_tries", type=int, help="max # tries for SR to fix bug", default=10)
    parser.add_argument("--max_regenerate_tries", type=int, help="max # tries to regenerate", default=10)
    parser.add_argument("--max_feedback_gen_code_tries", type=int, help="max # tries for Critic", default=3)
    parser.add_argument("--max_mllm_fix_bugs_tries", type=int, help="max # tries for Critic to fix bug", default=3)
    parser.add_argument("--feedback_rounds", type=int, default=2)

    parser.add_argument("--parallel", action="store_true", default=False)
    parser.add_argument("--no_parallel", action="store_false", dest="parallel")
    parser.add_argument("--parallel_group_num", type=int, default=3)
    parser.add_argument("--max_concepts", type=int, help="Limit # concepts for a quick run, -1 for all", default=-1)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--knowledge_point", type=str, help="Generate a video from a topic with a model")

    parser.add_argument("--preview", action="store_true", help="Use 480p15 without replacing the HD export")
    parser.add_argument("--plan-only", action="store_true", help="Validate or generate the storyboard and stop before rendering")
    parser.add_argument("--variations", type=int, default=1, metavar="N",
                        help="Compare animation techniques and layouts. Multiple takes use structured visuals")
    parser.add_argument("--seed", type=int, help="Repeat a fixed cut instead of rotating on a new render")
    parser.add_argument("--directed-only", action="store_true", help="Limit the model to built-in visual forms, never generate Python")
    source.add_argument("--storyboard", type=Path, help="Render reviewed visual JSON locally with no API calls")
    source.add_argument("--local", help="Render an explicit short brief locally with no model or code generation")
    return parser.parse_args()


if __name__ == "__main__":
    args = build_and_parse_args()
    if args.preview:
        os.environ["C2V_QUALITY"] = "ql"
    if os.environ.get("C2V_QUALITY", "ql") not in ("ql", "qh"):
        raise ValueError("C2V_QUALITY must be ql or qh")

    api, folder_name = get_api_and_output(args.API)
    folder = Path(__file__).resolve().parent / "CASES" / f"{args.folder_prefix}_{folder_name}"

    style = None
    if args.storyboard or args.local is not None:
        args.use_feedback = args.use_assets = False
        api = None
        folder = folder.with_name(f"{args.folder_prefix}_LOCAL")
        if args.storyboard:
            try:
                local_plan = local_document(json.loads(args.storyboard.read_text(encoding="utf-8")))
            except (OSError, ValueError) as exc:
                raise SystemExit(f"{args.storyboard}: {exc}") from exc
            if os.environ.get("C2V_STYLE", "auto").strip().lower() == "auto":
                style = local_plan.get("style")
            knowledge_points = [args.storyboard.stem]
        else:
            knowledge_points = [args.local]
    elif args.knowledge_point:
        print(f"🔄 Single knowledge point mode: {args.knowledge_point}")
        knowledge_points = [args.knowledge_point]
        args.parallel_group_num = 1
    elif args.knowledge_file:
        with open(Path(__file__).resolve().parent / "json_files" / args.knowledge_file, "r", encoding="utf-8") as f:
            knowledge_points = json.load(f)
            if args.max_concepts > 0:
                knowledge_points = knowledge_points[: args.max_concepts]
    else:
        raise ValueError("Must provide --knowledge_point | --knowledge_file")

    cfg = RunConfig(
        api=api,
        style=style,
        storyboard_path=str(args.storyboard.resolve()) if args.storyboard else None,
        local_brief=args.local is not None,
        directed_only=args.directed_only,
        plan_only=args.plan_only,
        variations=args.variations,
        seed=args.seed,
        iconfinder_api_key=args.iconfinder_api_key or cfg("iconfinder", "api_key", ""),
        use_feedback=args.use_feedback,
        use_assets=args.use_assets,
        max_code_token_length=args.max_code_token_length,
        max_fix_bug_tries=args.max_fix_bug_tries,
        max_regenerate_tries=args.max_regenerate_tries,
        max_feedback_gen_code_tries=args.max_feedback_gen_code_tries,
        max_mllm_fix_bugs_tries=args.max_mllm_fix_bugs_tries,
        feedback_rounds=args.feedback_rounds,
    )

    success = run_Code2Video(
        knowledge_points,
        folder,
        parallel=args.parallel,
        batch_size=max(1, int(len(knowledge_points) / args.parallel_group_num)),
        max_workers=get_optimal_workers(),
        cfg=cfg,
    )
    if not success:
        raise SystemExit(1)
