"""A model describes the picture and motion. No source code is requested."""

DESIGN_EN = """Direct the action yourself. For a new subject give the shot a "design" with an ordered
"beats" array. Each beat maps exact object names to simultaneous moves. Use only objects
from the brief. A move can be "rise", "fall", "spin", "pulse", "assemble", "scan", "tilt"
or combine to:[x,y], optional via:[x,y], turn (degrees), scale and effect. Coordinates
run from 0 to 100, with [0,0] at top left. Example syntax, replace all subjects:
"design":{"start":{"A":[20,50]},"beats":[{"A":{"to":[70,40],"via":[35,5],"turn":60},"B":"pulse","seconds":1.2},{"B":"scan"}]}.
For an unfamiliar object draw its parts inside design.art using its name as key.
Layer format [shape,x,y,width,height,color,optional angle] within the object's own 0–100 box.
Use box, oval, circle, triangle, diamond, ring or ["polygon",[[x,y],...],color].
Colors: blue, ink, teal, amber, coral, mint, violet, ice, paper, slate. Animate a part
with {"part":2,"turn":90,"pivot":[50,50]}. Layers count from 1. Use filled, recognizable
parts. Skip art for known devices. Never write code. Use designs for alternative complete timelines. Preserve given measurements,
transfers and steps. You may interleave {"show":"clocks"} then {"show":"difference"}
for durations, or journey and dispatch for a route. Use only relevant actions.
Change separate layers in one move with parts:[{part:1,turn:50},{part:2,by:[3,8]}].
A selected polygon can morph to vertices with the same point count. Use intent alone if sufficient."""

DESIGN_ZH = """请自己设计动画。新题材在每镜写 design，beats 数组按先后编排，同一拍里的物件同时动。物件名用原文里的短名词。
动作可用“上升”“下降”“旋转”“摆动”“组装”“扫描”“跳跃”“高亮”，也可组合 to 终点、via 曲线控制点、turn 旋转度数和 scale 缩放。位置用 0 到 100，左上角为 [0,0]。
语法示例（替换物件与动作）："design":{"start":{"甲":[20,50]},"beats":[{"甲":{"to":[70,40],"via":[35,5],"turn":60},"乙":"高亮","seconds":1.2},{"乙":"扫描"}]}。
遇到新物件，在 design.art 里用物件名作键，值为多个实心部件组成的数组。部件写成 [形状,中心x,中心y,宽,高,颜色,可选角度]，物件内部也用 0 到 100。
形状用 box、oval、circle、triangle、diamond、ring 或 ["polygon",[[x,y],...],颜色]。颜色用 blue、ink、teal、amber、coral、mint、violet、ice、paper、slate。
可用 {"part":2,"turn":90,"pivot":[50,50]} 单独转动第2个部件。常见设备可省略 art。同拍不同部件可用 parts 数组，选中多边形后可写 vertices 改变轮廓，前后顶点数量相同。
禁止代码。保留数据、传输关系和步骤。可把多拍编排和符合原文的动作穿插起来，如耗时先 {"show":"clocks"} 再 {"show":"difference"}，运输可用 journey、dispatch。有不同演法可给出 designs 数组。只需说明重点时也可只写 intent。"""


def direct_prompt(brief, count, zh):
    import json

    from fvtools.acting import find_actors, fragments
    from fvtools.illustrations import identity

    groups = [find_actors(t) for t in fragments(brief, count or 1)]
    if groups and all(g and all(identity(n) != "node" for n in g) for g in groups):
        cast = json.dumps(groups[0] if len(groups) == 1 else groups, ensure_ascii=False)
        first = groups[0][0]
        if zh:
            return f"""为这段文字设计动作。{brief}
共{count or 1}镜，已画好物件 {cast}。保留原文物件。只返回 JSON 数组，每镜有 title、objects、design，design 里是 beats 数组。每拍用物件名作键，动作作值，同一拍的动作同时发生。未动的物件省略。
可自由组合终点 to:[x,y]、曲线途经点 via:[x,y]、转过 turn 度、缩放 scale、effect。左上角 [0,0]，右下角 [100,100]。按内容选择动作和秒数。程序会检查避让。
单拍语法举例 {{"{first}":{{"turn":45}},"seconds":1.2}}。请自己编排多拍。如有另一种演法可用 designs 数组。可自画 art 部件。不要解释或代码。原文：{brief}"""
        return f"""Animate this brief: {brief}
Return a JSON array of {count or 1} shots with title, objects and design. Actors already drawn: {cast}. Keep the subjects from the brief.
Invent the beats array inside design. Map actor names to moves within each beat. Simultaneous moves share a beat. Omit still actors. Combine to:[x,y], via:[x,y], turn in degrees, scale and effect. Top left [0,0], bottom right [100,100]. One beat example: {{"{first}":{{"turn":45}},"seconds":1.2}}. Choose the actual moves yourself. For different readings use designs. Optional art may draw new parts. No prose or code. Brief: {brief}"""
    if zh:
        return f"""画「{brief}」。你是动画师。只返回 {count or 1} 镜 JSON 数组，每镜 title 是中文短标题，objects 是原文物件名。design 里写 art 和 beats。
art 为每个物件设计4至8个不同的有名字的部件，先主体再细节。每个部件 [形状,中心x,中心y,宽,高,颜色]，左上0右下100。形状 box oval triangle diamond，颜色 ink blue teal amber coral violet ice mint paper。
beats 每拍按部件名写变化。同拍同时发生，物件名代表整体。可组合 turn 旋转度数、pivot 支点、by 位移、to 终点、via 曲线控制点、scale 倍数、color 颜色。轮廓可用 ["polygon",顶点数组,颜色] 和等长 vertices 变形。可用 designs 给出多种演法。单拍例如 {{"摇杆":{{"turn":35,"pivot":[50,80]}}}}。
格式参考，按题目重新设计：
[{{"title":"抽屉拉开","objects":["柜子"],"design":{{"art":{{"柜子":{{"柜身":["box",50,52,86,72,"ink"],"柜面":["box",50,22,94,12,"teal"],"抽屉":["box",50,46,76,29,"ice"],"拉手":["oval",50,47,16,8,"amber"]}}}},"beats":[{{"抽屉":{{"by":[-15,8]}},"拉手":{{"by":[-15,8]}},"seconds":1.3}}]}}}}]
只给出「{brief}」的结果。"""
    return f"""Animate "{brief}". Return only a JSON array of {count or 1} shots with title, objects from the brief, and a design containing art and beats.
In art draw each actor from 4 to 8 distinct named parts. Start with a large silhouette, then details. Each part is [shape,centerX,centerY,width,height,color]. Top left 0, bottom right 100. Shapes box oval diamond triangle. Colors ink blue teal amber coral violet ice mint paper.
In each beat give simultaneous changes by part name. Use the actor name to move the whole actor. Combine turn (degrees), pivot, by, to, via (curve control), scale and color. For contours use ["polygon",points,color] with same-length vertices for shape changes. For alternatives use designs. Example: {{"lever":{{"turn":35,"pivot":[50,80]}}}}.
Example syntax. Invent your own artwork:
[{{"title":"Open drawer","objects":["cabinet"],"design":{{"art":{{"cabinet":{{"case":["box",50,52,86,72,"ink"],"top":["box",50,22,94,12,"teal"],"drawer":["box",50,46,76,29,"ice"],"handle":["oval",50,47,16,8,"amber"]}}}},"beats":[{{"drawer":{{"by":[-15,8]}},"handle":{{"by":[-15,8]}},"seconds":1.3}}]}}}}]
Now animate only this: {brief}"""


def fact_prompt(brief, sections, zh):
    """Supply the model only with the actor names and fact views that are valid here."""
    import json

    from fvtools.choreography import subjects
    from fvtools.composition import allowed_layouts
    from fvtools.motion import motion_options

    outline = []
    for section in sections:
        visual = section["visual"]
        views = [name for name, _, _ in motion_options(visual)] + list(allowed_layouts(visual))
        outline.append(dict(title=section["title"], objects=subjects(visual), views=views))
    context = json.dumps(outline, ensure_ascii=False, separators=(",", ":"))
    if zh:
        return f"""为原文编排动画，按分镜顺序只输出含{len(outline)}镜的 JSON 数组。保留每镜的 title、objects，补充 intent 观察重点，design 为自主设计的动作数组。
原文：{brief}
各镜事实和可用的演示：{context}
每镜自己决定动作、先后和同时关系。如果两拍能分别说明过程与结果，可写 "design":[{{"show":"第一种演示"}},{{"show":"第二种演示"}}]。show 只能用本镜 views 中的词。简单内容可省略 design，避免重复。不要改写数字或添加因果。
也可在演示前后自由组合物件动作，一拍里各物件同时动。用物件名作键，动作用 turn、to、via、scale、effect。需要自画时 design 写成含 art 和 beats 的对象。只输出结果。"""
    return f"""Direct the following brief: {brief}
Return a JSON array of exactly {len(outline)} shots. Keep title and objects. Add an intent for the viewer and invent the animation in design.
Grounded shots: {context}
When distinct actions explain a process then its result, compose "design":[{{"show":"first view"}},{{"show":"second view"}}]. Use only the views supplied for that shot. Simple shots can omit design. Do not repeat information, infer causality or change values.
You may freely interleave those views with beats mapping actor names to simultaneous moves using to, via, turn, scale, effect. Use a design object with art and beats to draw new parts. JSON only."""
