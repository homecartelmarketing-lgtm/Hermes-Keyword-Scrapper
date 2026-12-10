"""Keyword generator: creates additional search keywords based on category gaps.
Analyzes existing keyword files and generates new combinations (style × material × fixture)
that are not yet in the keyword bank.

Usage: python keyword_generator.py
Output: taobao-scrape/Lighting Fixtures/keyword bank/Generated Keywords.md
"""
import json
import os
import re
import sys
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def resolve_base_dir() -> str:
    env_dir = os.environ.get("TAOBAO_SCRAPE_DIR", "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir

    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [here]
    cur = here
    for _ in range(4):
        parent = os.path.dirname(cur)
        if not parent or parent == cur:
            break
        candidates.append(os.path.join(parent, "taobao-scrape"))
        cur = parent
    candidates.append(os.getcwd())
    candidates.append(r"C:\Users\HC Development\taobao-scrape")

    for cand in candidates:
        if os.path.isdir(cand) and (
            os.path.isdir(os.path.join(cand, "Lighting Fixtures"))
            or os.path.isfile(os.path.join(cand, "collect_raw.py"))
            or os.path.isfile(os.path.join(cand, "daily_state.json"))
        ):
            return cand
    return r"C:\Users\HC Development\taobao-scrape"


def resolve_kb_dir(base_dir: str) -> str:
    primary = os.path.join(base_dir, "Lighting Fixtures", "keyword bank")
    if os.path.isdir(primary):
        return primary
    legacy = os.path.join(base_dir, "keyword bank")
    if os.path.isdir(legacy):
        return legacy
    return primary


D = resolve_base_dir()
KB_DIR = resolve_kb_dir(D)
KB = os.path.join(KB_DIR, "Lighting Keywords.md")
OUTPUT = os.path.join(KB_DIR, "Generated Keywords.md")

# Style keywords from the bank (16 styles)
STYLES = [
    "boho", "modern", "farmhouse", "retro", "Scandinavian", "Japandi",
    "midcentury", "Bauhaus", "minimalism", "traditional", "Art Deco",
    "contemporary", "Victorian", "coastal", "wabi sabi", "glam",
]

# Material keywords (13 materials)
MATERIALS = [
    "metal", "glass", "crystal", "stone", "ceramic", "wood",
    "rattan", "fabric", "paper", "plastic", "acrylic", "resin", "shell",
]

# Fixture types with their Chinese terms and category mapping
FIXTURES = [
    {"en": "wall light", "cn": "壁灯", "category": "Wall Light"},
    {"en": "ceiling light", "cn": "吸顶灯", "category": "Ceiling Light"},
    {"en": "floor lamp", "cn": "落地灯", "category": "Floor Lamp"},
    {"en": "table lamp", "cn": "台灯", "category": "Table Lamp"},
    {"en": "pendant light", "cn": "单头吊灯", "category": "Pendant Light"},
    {"en": "chandelier", "cn": "吊灯", "category": "Chandelier"},
    {"en": "cluster chandelier", "cn": "挑空吊灯", "category": "Cluster Chandelier"},
]

# Chinese style translations (synced with Dec 2026 Lighting Keywords.md)
STYLE_CN = {
    "boho": "波西米亚风",
    "modern": "现代",
    "farmhouse": "美式乡村",
    "retro": "美式复古",
    "Scandinavian": "北欧",
    "Japandi": "日式原木风",
    "midcentury": "中古风",
    "Bauhaus": "包豪斯",
    "minimalism": "极简",
    "traditional": "欧式古典",
    "Art Deco": "Art Deco",
    "contemporary": "后现代",
    "Victorian": "维多利亚风",
    "coastal": "美式海岸风",
    "wabi sabi": "侘寂风",
    "glam": "轻奢",
}

# Chinese material translations
MATERIAL_CN = {
    "metal": "金属",
    "glass": "玻璃",
    "crystal": "水晶",
    "stone": "大理石",
    "ceramic": "陶瓷",
    "wood": "实木",
    "rattan": "藤编",
    "fabric": "布艺",
    "paper": "纸艺",
    "plastic": "塑料",
    "acrylic": "亚克力",
    "resin": "树脂",
    "shell": "贝壳",
}


def load_existing_keywords():
    """Load existing keywords from the bank."""
    with open(KB, encoding="utf-8") as f:
        content = f.read()

    existing = set()
    for line in content.split("\n"):
        kw_match = re.match(r"^- (.+?)\s*—\s*(.+)$", line)
        if kw_match:
            en = kw_match.group(1).strip().lower()
            existing.add(en)

    return existing


def load_processed_from_state():
    """Load already processed keywords from daily state."""
    state_path = os.path.join(D, "daily_state.json")
    if os.path.exists(state_path):
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
        return set(kw.lower() for kw in state.get("processed", []))
    return set()


def generate_combinations():
    """Generate style × material × fixture combinations not yet in the bank."""
    existing = load_existing_keywords()
    processed = load_processed_from_state()
    done = existing | processed

    generated = []

    for fixture in FIXTURES:
        for style in STYLES:
            for material in MATERIALS:
                en = f"{style} {material} {fixture['en']}"
                cn = f"{STYLE_CN[style]}{MATERIAL_CN[material]}{fixture['cn']}"

                if en.lower() not in done:
                    generated.append({
                        "en": en,
                        "cn": cn,
                        "category": fixture["category"],
                        "type": "style × material",
                    })

    return generated


def main():
    print("Keyword Generator")
    print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Keyword bank: {KB}")

    existing = load_existing_keywords()
    processed = load_processed_from_state()
    print(f"Existing in bank: {len(existing)}")
    print(f"Already processed: {len(processed)}")

    generated = generate_combinations()
    print(f"New combinations generated: {len(generated)}")

    if not generated:
        print("\nNo new combinations to generate.")
        return

    by_category = {}
    for kw in generated:
        by_category.setdefault(kw["category"], []).append(kw)

    lines = [
        "---",
        "title: Generated Keywords",
        "project: LF Scraper Keywords - Generated",
        f"tags: [lighting, keywords, generated, {datetime.now().strftime('%Y-%m-%d')}]",
        "---",
        "",
        f"# Generated Keywords ({datetime.now().strftime('%Y-%m-%d')})",
        "",
        "Auto-generated style × material combinations not in the original keyword bank.",
        f"Total: {len(generated)} new keywords",
        "",
    ]

    for cat in [
        "Wall Light", "Ceiling Light", "Floor Lamp", "Table Lamp",
        "Pendant Light", "Chandelier", "Cluster Chandelier",
    ]:
        if cat not in by_category:
            continue
        kws = by_category[cat]
        lines.append(f"## {cat} ({len(kws)} keywords)")
        lines.append("")
        for kw in kws:
            lines.append(f"- {kw['en']} — {kw['cn']}")
        lines.append("")

    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\nWritten: {OUTPUT}")
    print("\nGenerated by category:")
    for cat, kws in by_category.items():
        print(f"  {cat}: {len(kws)} new keywords")


if __name__ == "__main__":
    main()
