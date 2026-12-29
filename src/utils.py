import ast
import os
import hashlib
import subprocess
from typing import List
from manim import *
import multiprocessing
import re
import psutil
from pathlib import Path


def extract_json_from_markdown(text):
    # Match ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return match.group(1)
    return text


def extract_answer_from_response(response):
    try:
        content = response.candidates[0].content.parts[0].text
    except Exception:
        try:
            content = response.choices[0].message.content
        except Exception:
            content = str(response)
    content = extract_json_from_markdown(content)
    return content


def fix_png_path(code_str: str, assets_dir: Path) -> str:
    assets_dir = Path(assets_dir).resolve()

    def replacer(match):
        original_path = match.group(1)  # matched XXX.png
        path_obj = Path(original_path)
        # not an absolute path and is not under assets_dir
        if not path_obj.is_absolute():
            # concat to absolute path
            return f'"{assets_dir / path_obj.name}"'
        # absolute path but not under assets_dir
        try:
            if assets_dir not in path_obj.parents:
                return f'"{assets_dir / path_obj.name}"'
        except RuntimeError:
            return f'"{assets_dir / path_obj.name}"'
        return match.group(0)  # keep original

    pattern = r'["\']([^"\']+\.png)["\']'
    return re.sub(pattern, replacer, code_str)


def get_optimal_workers():
    """Calculate the optimal number of parallel processes adaptively based on # CPU cores and load"""
    try:
        cpu_count = multiprocessing.cpu_count()
    except NotImplementedError:
        cpu_count = 6  # default

    # Manim rendering is CPU-intensive; usually set workers to CPU cores or cores minus one
    # reserve 1 core for system/other processes
    optimal = max(1, cpu_count - 1)

    # If the machine is high-performance multicore (>16 cores),
    # it's appropriate to limit the number of workers to avoid memory overflow
    if optimal > 16:
        optimal = 16

    print(f"⚙️ Detected {cpu_count} cores, using {optimal} parallel processes")
    return optimal


def monitor_system_resources():
    """Monitor system resource usage"""
    try:
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()

        print(f"📊 Resource usage: CPU {cpu_percent:.1f}% | Memory {memory.percent:.1f}%")

        if cpu_percent > 95:
            print("⚠️ CPU usage is high")
        if memory.percent > 90:
            print("⚠️ Memory usage is high")

        return True
    except Exception:
        return False


def checked_scene_source(code, scene_name, teaching_scene):
    # Preserve the layout checks when a code-generation or repair pass rewrites the class.
    # This is an interface check. Free-form Python still requires a trusted execution environment.
    tree = ast.parse(code)
    scenes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == scene_name]
    if len(scenes) != 1:
        raise ValueError(f"Expected one {scene_name}(TeachingScene) class")
    scene = scenes[0]
    if len(scene.bases) != 1 or not isinstance(scene.bases[0], ast.Name) or scene.bases[0].id != "TeachingScene":
        raise ValueError(f"{scene_name} must inherit TeachingScene")
    methods = {n.name: n for n in scene.body if isinstance(n, ast.FunctionDef)}
    reserved = {
        "setup_layout", "update_to_time", "update_mobjects", "tear_down", "check_visible_text",
        "check_artwork", "check_frame", "play", "wait", "reserve", "bounds", "intersects",
    }
    if reserved.intersection(methods):
        raise ValueError("The scene must preserve the built-in layout and playback methods")
    if "construct" not in methods:
        raise ValueError("Begin construct with self.setup_layout(title, lines)")
    lifecycle = sorted(
        (n.lineno, n.col_offset, n.func.attr)
        for n in ast.walk(methods["construct"])
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name) and n.func.value.id == "self"
        and n.func.attr in {"setup_layout", "play", "wait"}
    )
    if not lifecycle or lifecycle[0][2] != "setup_layout":
        raise ValueError("Begin construct with self.setup_layout(title, lines) before playback")
    code = replace_base_class(code, teaching_scene)
    if "from manim import *" not in code:
        code = "from manim import *\n" + code
    return code


def replace_base_class(code: str, new_class_def: str) -> str:
    lines = code.splitlines(keepends=True)
    class_start = None
    class_end = None

    # Find the start line of class TeachingScene(Scene):
    for i, line in enumerate(lines):
        if re.match(r"^\s*class\s+TeachingScene\s*\(Scene\)\s*:", line):
            class_start = i
            break

    if class_start is not None:
        # Find the end line of the class definition
        # The class ends when a line with the same or less indentation is found
        base_indent = len(lines[class_start]) - len(lines[class_start].lstrip())
        class_end = class_start + 1
        while class_end < len(lines):
            line = lines[class_end]
            # If an empty line or a line with less indentation is found,
            # it means the class definition has ended
            if line.strip() != "" and (len(line) - len(line.lstrip()) <= base_indent):
                break
            class_end += 1

        # Replace the original TeachingScene definition with the new one
        new_block = new_class_def.strip() + "\n\n"
        return "".join(lines[:class_start]) + new_block + "".join(lines[class_end:])
    else:
        # If TeachingScene does not exist, it should be inserted before the first class definition
        for i, line in enumerate(lines):
            if re.match(r"^\s*class\s+\w+", line):
                insert_pos = i
                break
        else:
            insert_pos = 0

        new_block = new_class_def.strip() + "\n\n"
        return "".join(lines[:insert_pos]) + new_block + "".join(lines[insert_pos:])


# Save the program to the.py file
def save_code_to_file(code: str, filename: str = "scene.py"):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(code)
    print(f"Saved code to {filename}")


# Run the manim code to generate a video
def run_manim_script(filename: str, scene_name: str, output_dir: str = "videos") -> str:
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{scene_name}.mp4")

    cmd = [
        "manim",
        "-pql",  # play + low quality（can changed to -pqm or -pqh）
        str(filename),  # script path
        scene_name,  # class name
        "--output_file",
        f"{scene_name}.mp4",
        "--media_dir",
        str(output_dir),  # media output directory
    ]

    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        print("Manim error:", result.stderr.decode())
        raise RuntimeError(f"Failed to render scene {scene_name}.")

    print(f"Video saved to {output_path}")
    return output_path


# Use ffmpeg to concatenate multiple mp4 files
def stitch_videos(video_files: List[str], output_path: str = "final_output.mp4"):
    list_file = "video_list.txt"
    with open(list_file, "w") as f:
        for vf in video_files:
            f.write(f"file '{os.path.abspath(vf)}'\n")

    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", output_path]
    print("Stitching videos:", cmd)
    subprocess.run(cmd, check=True)
    print(f"Final stitched video saved to {output_path}")


def topic_to_safe_name(knowledge_point):
    # Bound both file and directory names in bytes. Keep non-Latin topics distinct.
    name = re.sub(r"\s+", "_", knowledge_point.strip())
    safe = re.sub(r"[^\w\-{}\[\]+&=]", "", name)
    if not safe or safe != name or len(safe.encode()) > 160:
        suffix = hashlib.sha256(knowledge_point.encode()).hexdigest()[:12]
        stem = safe.encode()[:144].decode("utf-8", errors="ignore").rstrip("-_")
        return f"{stem or 'topic'}-{suffix}"
    return safe


def get_output_dir(idx, knowledge_point, base_dir, get_safe_name=False):
    safe_name = topic_to_safe_name(knowledge_point)
    # Prefix with idx-
    folder_name = f"{idx}-{safe_name}"
    if get_safe_name:
        return Path(base_dir) / folder_name, safe_name

    return Path(base_dir) / folder_name


def eva_video_list(knowledge_points, base_dir):

    from fvtools.presentations import latest_cut
    from prompts.direction import treatment

    video_list = []
    for idx, kp in enumerate(knowledge_points):
        folder, safe_name = get_output_dir(idx, kp, base_dir, get_safe_name=True)

        # mp4 filename must be safe, the same
        mp4_name = f"{safe_name}.mp4"
        current = folder.with_name(f"{folder.name}--{treatment(kp)}")
        candidates = (latest_cut(current, safe_name), current / mp4_name,
                      current / f"{safe_name}.preview.mp4", folder / mp4_name)
        mp4_path = next((path for path in candidates if path and path.is_file()), folder / mp4_name)
        video_list.append({"path": str(mp4_path), "knowledge_point": kp})
    return video_list


if __name__ == "__main__":
    print(get_optimal_workers())
