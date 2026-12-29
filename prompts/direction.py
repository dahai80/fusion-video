import os
import re


def treatment(topic=""):
    value = os.environ.get("C2V_STYLE", "auto").strip().lower()
    if value == "auto":
        promo = (
            r"\b(promo|promotional video|teaser|trailer|brand film|launch video|product ad)\b"
            r"|宣传片|宣传短片|预告片|品牌片|发布短片|产品广告"
        )
        return "promo" if re.search(promo, topic, re.IGNORECASE) else "explainer"
    if value not in ("explainer", "promo"):
        raise ValueError("C2V_STYLE must be auto, explainer or promo")
    return value


def direction(style):
    pace = (
        "Promo. Lead on the product doing its job, cut to the mechanism, then land the payoff. "
        "Use the shortest wording that preserves the claim. A single close-up can carry a beat."
        if style == "promo"
        else "Explainer. Follow one concrete example as it changes. Show the cause, the change and "
        "the consequence. Let the viewer inspect the result before moving on."
    )
    return f"""{pace}
Keep the requested language in every title, label and line of speech. Preserve product names.
Show a specific object or relationship in action from the first shot. No logo opener, agenda,
list of benefits, repeated recap, decorative panels or arbitrary effects. Keep each object,
direction of travel, term, and color role consistent across cuts. Never invent a measurement,
product claim, user quote, or comparison. Keep example data clearly identified as examples."""


def requested_count(brief):
    words = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
    pattern = r"\b(\d{1,2}|" + "|".join(words) + r")[ -]+(?:shots?|sections?|scenes?)\b"
    en = re.search(pattern, brief.lower())
    if en:
        n = en[1]
        return int(n) if n.isdigit() else words.index(n) + 1
    zh = re.search(
        r"(?<![零一两二三四五六七八九十\d])([一两二三四五六七八九十]|\d{1,2})\s*个?\s*(?:小节|章节|场景|镜头|幕|镜(?!头|片|面|子))",
        brief,
    )
    if zh:
        n = zh[1].replace("两", "二")
        return int(n) if n.isdigit() else "零一二三四五六七八九十".index(n)
    return None


def brief_rules(brief, count=None):
    count = count or requested_count(brief)
    rules = []
    if count:
        rules.append(f"EXACTLY {count} section(s), no additional introduction or conclusion.")
    if re.search(r"[\u4e00-\u9fff]", brief) and not re.search(r"英文|英语|in English", brief, re.IGNORECASE):
        rules.append("Use Simplified Chinese throughout, including all titles and labels.")
    if re.search(r"示例|演示数据|假设数据|举例|illustrative|example (?:data|values)", brief, re.IGNORECASE):
        rules.append("Identify example data as illustrative in the title of its chart.")
    rules.append(
        "Every label for stage, scene, route, cycle or layers must appear verbatim in the brief text "
        "(case-insensitive substring). If the brief is a short question or phrase, reuse its content "
        "words as labels and draw finer details inside design.art instead of inventing new labels."
    )
    return " ".join(rules)
