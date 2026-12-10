"""Interactive & CLI launcher for the Taobao Keyword Scraper.

Lets you input or save your HTTP proxy (or leave blank for regular direct IP),
choose routing mode (`direct-first`, `proxy-only`, or `direct-only`), and run:
  1. Quick route / proxy test (`find_terms.py`)
  2. Single keyword full pipeline (collect -> regular-IP visual dedupe -> HTML gallery)
  3. Daily batch (`daily_processor.py`)

Bandwidth guarantee:
  - Taobao HTML requests use gzip (~35 KB/page) and extract links/metadata ONLY.
  - All product image downloads (`img.alicdn.com`) ALWAYS use your regular direct IP (0 B proxy).

Examples:
  python run_scraper.py
  python run_scraper.py --test "轻奢壁灯"
  python run_scraper.py --proxy "user:pass@resi.proxyon.io:1111" --mode proxy-only --test "轻奢壁灯"
  python run_scraper.py --daily --keywords-per-day 3 --cap 300 --target 100 --style-only
  python run_scraper.py --keyword "glam wall light" --cn "轻奢壁灯" --category "Wall Light"
"""
import argparse
import configparser
import os
import subprocess
import sys
import time
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import proxy_config  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = proxy_config.resolve_base_dir(__file__)
SETTINGS_FILE = proxy_config.resolve_settings_path()
PYTHON = sys.executable


def save_settings_proxy(proxy_line: str = "", mode: str = ""):
    cfg = configparser.ConfigParser(interpolation=None)
    if os.path.isfile(SETTINGS_FILE):
        cfg.read(SETTINGS_FILE, encoding="utf-8")
    if not cfg.has_section("proxy"):
        cfg.add_section("proxy")
    if not cfg.has_section("scraper"):
        cfg.add_section("scraper")
        cfg.set("scraper", "list_host", "auto")
        cfg.set("scraper", "keywords_per_day", "5")
        cfg.set("scraper", "cap", "300")
        cfg.set("scraper", "target", "100")
        cfg.set("scraper", "pause_seconds", "300")
        cfg.set("scraper", "style_only", "1")
    if mode:
        cfg.set("proxy", "mode", mode)
    if proxy_line:
        existing_single = cfg.get("proxy", "proxy", fallback="").strip()
        existing_multi = [
            ln.strip() for ln in cfg.get("proxy", "proxies", fallback="").splitlines() if ln.strip()
        ]
        if not existing_single and not existing_multi:
            cfg.set("proxy", "proxy", proxy_line.strip())
        else:
            if existing_single and existing_single not in existing_multi:
                existing_multi.insert(0, existing_single)
                cfg.set("proxy", "proxy", "")
            if proxy_line.strip() not in existing_multi:
                existing_multi.append(proxy_line.strip())
            cfg.set("proxy", "proxies", "\n" + "\n".join(existing_multi))
    with open(SETTINGS_FILE, "w", encoding="utf-8") as fh:
        cfg.write(fh)
    proxy_config.load_proxy_pool(force_reload=True)
    print(f"Saved proxy config to {SETTINGS_FILE}", flush=True)


def build_env(proxy: str = "", mode: str = "", extra: dict | None = None) -> dict:
    env = dict(os.environ)
    if proxy:
        env["TAOBAO_SCRAPE_PROXY"] = proxy
    if mode:
        env["TAOBAO_PROXY_MODE"] = mode
        if mode == "direct-only":
            env["TAOBAO_SCRAPE_NO_PROXY"] = "1"
        else:
            env.pop("TAOBAO_SCRAPE_NO_PROXY", None)
    if extra:
        env.update({k: str(v) for k, v in extra.items()})
    return env


def run_test(terms: list[str], env: dict) -> int:
    cmd = [PYTHON, os.path.join(BASE_DIR, "find_terms.py")] + (terms or ["轻奢壁灯"])
    print(f"\nRunning test: {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=BASE_DIR, env=env).returncode


def run_daily(env: dict, keywords_per_day: int, cap: int, target: int, pause: int, style_only: bool) -> int:
    run_env = dict(env)
    run_env.update(
        {
            "KEYWORDS_PER_DAY": str(keywords_per_day),
            "CAP": str(cap),
            "TARGET": str(target),
            "PAUSE_SECONDS": str(pause),
            "STYLE_ONLY": "1" if style_only else "0",
        }
    )
    cmd = [PYTHON, os.path.join(BASE_DIR, "daily_processor.py")]
    print(f"\nRunning daily batch: KEYWORDS_PER_DAY={keywords_per_day} CAP={cap} TARGET={target} STYLE_ONLY={int(style_only)}", flush=True)
    return subprocess.run(cmd, cwd=BASE_DIR, env=run_env).returncode


def run_single_keyword(en: str, cn: str, category: str, env: dict, cap: int, target: int) -> int:
    code = (
        "import daily_processor as dp, time; from datetime import datetime; "
        f"kw = {{'en': {en!r}, 'cn': {cn!r}, 'category': {category!r}}}; "
        "t0 = time.time(); res = dp.process_keyword(kw); res['duration_s'] = round(time.time() - t0, 1); "
        "st = dp.load_state(); "
        "st['processed'].append(kw['en']) if res['status'] == 'done' and kw['en'] not in st['processed'] else None; "
        "st['runs'].append({'date': datetime.now().strftime('%Y-%m-%d'), 'time': datetime.now().strftime('%H:%M:%S'), 'count': 1, 'results': [res]}); "
        "dp.save_state(st); "
        "print('RESULT:', res['status'], 'raw=', res.get('raw'), 'final=', res.get('final'), 'duration_s=', res['duration_s'])"
    )
    run_env = dict(env)
    run_env.update({"CAP": str(cap), "TARGET": str(target)})
    return subprocess.run([PYTHON, "-c", code], cwd=BASE_DIR, env=run_env).returncode


def prompt_proxy_setup() -> tuple[str, str]:
    pool = proxy_config.load_proxy_pool(force_reload=True)
    cur_mode = proxy_config.get_proxy_mode()
    print("\n--- Proxy Setup (settings.ini) ---")
    print(f"settings.ini path : {SETTINGS_FILE}")
    print(f"Loaded proxies    : {len(pool)} HTTP proxy session(s)")
    print(f"Current mode      : {cur_mode}")
    print("Leave blank to use settings.ini as-is (or regular direct IP = 0 B proxy).")
    p = input("Paste HTTP proxy (user:pass@host:port) or press Enter to skip: ").strip()

    print("\nChoose proxy routing mode:")
    print("  1. direct-first (Recommended: regular IP first = 0 B proxy; proxy fallback only if punished)")
    print("  2. proxy-only   (Taobao HTML via proxy only; images STILL go regular direct IP)")
    print("  3. direct-only  (Regular IP only, never uses proxy)")
    m_choice = input(f"Mode [1/2/3, Enter keeps '{cur_mode}']: ").strip()
    mode_map = {"1": "direct-first", "2": "proxy-only", "3": "direct-only", "": cur_mode}
    mode = mode_map.get(m_choice, cur_mode)

    if p or (m_choice and mode != cur_mode):
        save_ans = input("Save this to settings.ini for future runs? [Y/n]: ").strip().lower()
        if save_ans not in ("n", "no"):
            save_settings_proxy(proxy_line=p, mode=mode)
    return p, mode


def interactive_main() -> int:
    print("=" * 62)
    print("Taobao Keyword Scraper (Gzip Links-Only Proxy + Regular-IP Images)")
    print("=" * 62)
    proxy_in, mode = prompt_proxy_setup()
    env = build_env(proxy=proxy_in, mode=mode)

    print("\nWhat do you want to run?")
    print("  1. Quick search/proxy test (find_terms.py)")
    print("  2. Scrape 1 single keyword (full pipeline + HTML gallery)")
    print("  3. Run daily keyword-bank batch (daily_processor.py)")
    print("  4. Exit")
    choice = input("Choose [1-4]: ").strip()

    if choice == "1":
        raw_terms = input("Chinese test term(s) separated by space [default: 轻奢壁灯]: ").strip()
        terms = raw_terms.split() if raw_terms else ["轻奢壁灯"]
        return run_test(terms, env)
    if choice == "2":
        en = input("English keyword name (e.g. glam wall light): ").strip()
        cn = input("Chinese search term (e.g. 轻奢壁灯): ").strip()
        cat = input("Category folder [default: Wall Light]: ").strip() or "Wall Light"
        cap = int(input("Raw CAP [default: 300]: ").strip() or "300")
        target = int(input("Final deduped TARGET [default: 100]: ").strip() or "100")
        if not en or not cn:
            print("Both English name and Chinese term are required.")
            return 1
        return run_single_keyword(en, cn, cat, env, cap=cap, target=target)
    if choice == "3":
        kpd = int(input("Keywords per run [default: 1]: ").strip() or "1")
        cap = int(input("Raw CAP [default: 300]: ").strip() or "300")
        target = int(input("Final deduped TARGET [default: 100]: ").strip() or "100")
        style_only = input("Style keywords only? [Y/n]: ").strip().lower() not in ("n", "no")
        pause = int(input("Pause seconds between keywords [default: 60]: ").strip() or "60")
        return run_daily(env, keywords_per_day=kpd, cap=cap, target=target, pause=pause, style_only=style_only)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Taobao Keyword Scraper with easy proxy configuration.")
    parser.add_argument("--proxy", default="", help="Single HTTP proxy (user:pass@host:port) for this run.")
    parser.add_argument("--save-proxy", action="store_true", help="Save --proxy and --mode into settings.ini (git-ignored).")
    parser.add_argument(
        "--mode",
        choices=["direct-first", "proxy-only", "direct-only"],
        default="",
        help="Proxy routing mode (default: direct-first).",
    )
    parser.add_argument("--test", nargs="*", help="Test Taobao search route with one or more Chinese terms.")
    parser.add_argument("--keyword", default="", help="Single-keyword English name (requires --cn).")
    parser.add_argument("--cn", default="", help="Single-keyword Chinese search term.")
    parser.add_argument("--category", default="Wall Light", help="Category folder for --keyword.")
    parser.add_argument("--daily", action="store_true", help="Run daily_processor.py batch.")
    parser.add_argument("--keywords-per-day", type=int, default=5, help="Batch size for --daily.")
    parser.add_argument("--cap", type=int, default=300, help="Raw collection cap per keyword.")
    parser.add_argument("--target", type=int, default=100, help="Final deduped target per keyword.")
    parser.add_argument("--pause", type=int, default=300, help="Pause seconds between keywords in --daily.")
    parser.add_argument("--style-only", action="store_true", help="Process only ### Style sections in --daily.")
    args = parser.parse_args()

    if args.save_proxy and (args.proxy or args.mode):
        save_settings_proxy(proxy_line=args.proxy, mode=args.mode)

    has_action = (args.test is not None) or bool(args.keyword) or args.daily
    if not has_action:
        return interactive_main()

    mode = args.mode or ("proxy-only" if args.proxy else "direct-first")
    env = build_env(proxy=args.proxy, mode=mode)

    if args.test is not None:
        return run_test(args.test or ["轻奢壁灯"], env)
    if args.keyword:
        if not args.cn:
            print("ERROR: --keyword requires --cn <chinese term>")
            return 1
        return run_single_keyword(args.keyword, args.cn, args.category, env, cap=args.cap, target=args.target)
    if args.daily:
        return run_daily(
            env,
            keywords_per_day=args.keywords_per_day,
            cap=args.cap,
            target=args.target,
            pause=args.pause,
            style_only=args.style_only,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
