from .direction import brief_rules, direction, treatment
from .design import DESIGN_EN, DESIGN_ZH, direct_prompt, fact_prompt


def get_prompt1_outline(knowledge_point, duration=None, reference_image_path=None, style=None):
    style = style or treatment(knowledge_point)
    length = "2-4 short beats" if style == "promo" else "3-5 concise visual beats"
    if duration:
        length = f"about {duration} minutes"
    ref = "Use the supplied reference for the main visual relationship." if reference_image_path else ""
    return f"""Plan a film for the following brief:
{knowledge_point}

{direction(style)}
{ref}
Default only if no length or count is specified: {length}. Each section needs a
distinct visible event. Name the event in a short title, describe what happens to the
subject, and carry the same example forward. Keep supplied numbers and units verbatim.
Preserve the exact order and direction of each operation in the brief. When two observations
are given without a causal link, keep them separate and leave the cause unknown.
{brief_rules(knowledge_point)}
No section numbers in titles. IDs must be section_1, section_2, ... in order.
Return JSON only, following this structure:
{{"topic":"...", "target_audience":"...", "sections":[
  {{"id":"section_1", "title":"...", "content":"...", "example":"..."}}
]}}"""


def get_prompt_beats(brief, draw=False, draft=None):
    import re

    from .direction import requested_count

    count = requested_count(brief)
    zh = bool(re.search(r"[\u4e00-\u9fff]", brief)) and not re.search(r"英文|英语|in English", brief, re.I)
    if draft and not draw:
        return fact_prompt(brief, draft["sections"], zh)
    # Ordinary briefs still need only short nouns and an action. Ask for topology
    # only when reducing a split or join to one ordered list would lose information.
    branching = re.search(r"分支|汇总|汇聚|合流|分头|分发|分流|并发|\b(?:split|branch|merge|join|in parallel)\b", brief, re.I)
    if branching and not re.search(r"\d\s*(?:ms|MB|GB|毫秒|%|％)", brief):
        if re.search(r"[\u4e00-\u9fff]", brief) and not re.search(r"英文|英语|in English", brief, re.I):
            return f"""按原文的发送和接收关系，写成{count or 1}个镜头的 JSON 数组。
每镜用 title 写简短标题，events 按原文顺序列动作。只用原文中的对象名，同一对象同名。
同时分发的写法是 {{"from":"甲","to":["乙","丙"]}}，汇合用 {{"from":["乙","丙"],"to":"丁"}}。
只保留原文有的动作，不补步骤，不写坐标或代码。只输出 JSON 数组。
原文：{brief}"""
        return f"""Return a JSON array of {count or 1} shots. Each shot has a short title and ordered events.
Use the exact names from the brief. A split is {{"from":"A","to":["B","C"]}}.
A join is {{"from":["B","C"],"to":"D"}}. Only include stated operations.
No coordinates or code. Return the array alone. Brief: {brief}"""
    if draw:
        return direct_prompt(brief, count, zh)
    if re.search(r"[\u4e00-\u9fff]", brief) and not re.search(r"英文|英语|in English", brief, re.IGNORECASE):
        return f"""将下面的内容按原意和原顺序拆为{count or "2至4"}个镜头。只输出JSON数组，每个镜头包含：
"title"：这一镜发生了什么，不超过12个汉字。
"objects"：这一镜的关键物件名称数组，按出现顺序，使用原文的1到6个短名词。
"action"：用一句中文说明物件如何变化。不得添加原文没有的数字、原因或结论。
可选 "intent"：选一个最能讲清这镜的观察重点。跟随物件 follow、并发 parallel、全貌 overview、耗时 duration、差距 gap、变化 change、分配 parts、内部 inside、操作 action、回到起点 return、证明 proof。不确定就省略。
{DESIGN_ZH}
原文：{brief}
请直接输出{count or "2至4"}个镜头的JSON数组，中文。"""
    return f"""Split the following brief into {count or "2 to 4"} shots in the original order.
Return only a JSON array. Each object contains:
"title": a short action title.
"objects": an array of 1 to 6 short nouns from the brief in order of appearance.
"action": describe the change in one sentence. Do not add numbers or claims.
Optional "intent": what should the viewer notice? Pick follow, parallel, overview,
duration, gap, change, parts, inside, action, return or proof. Omit if unsure.
{DESIGN_EN}
Brief: {brief}
Return only the array of {count or "2 to 4"} shots."""
