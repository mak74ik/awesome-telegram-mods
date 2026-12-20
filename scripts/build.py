"""Builds docs/catalog.json and the README lists. Standard library only.

Usage: GITHUB_TOKEN=... python scripts/build.py
Sources: data/projects.txt and data/curated.json (picked by hand), GitHub, public web pages of Telegram channels, PackIt.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODES = {"w": "windows", "m": "macos", "l": "linux", "b": "web", "a": "android", "i": "ios", "o": "other"}
BASES = {"A": "android", "D": "desktop", "I": "ios", "X": "tgx", "M": "macos", "W": "web", "S": "own"}
MODS = {"E": "exteragram", "Y": "ayugram", "L": "exteraless", "P": "ayudesktop", "T": "tenseigram"}

# What a client can do, looked up in its description and README. curated.json overrides this with "fn".
FEATURES = {
    "ghost": r"ghost ?mode|режим\w* призрака|隐身模式|幽灵模式",
    "deleted": r"anti-?(delet\w+|recall|revoke)|(sav\w+|ke(ep|pt)\w*|view\w*|recover\w*|show\w*|see|preserv\w+|history of)[ -](\w+ ){0,3}(deleted|unsent)|"
               r"deleted (and|&) edited|(удал[её]нн\w+|удалени\w+) сообщени|防撤回|消息防删",
    "restrict": r"(restricted|protected) (content|chats?|channels?)|no-?forwards?|forward(ing)? restrict|restrict\w* sav|"
                r"запрет\w* (на )?(пересылк|копирован)|защищ[её]нн\w+ чат",
    "plugins": r"plugins? (system|support|engine|runtime|sdk|manager|api)|(python|lua|js|javascript|exteragram)[ -]plugins?|"
               r"supports? (\w+ ){0,2}plugins|(поддержк\w+|систем\w+) плагинов",
    "noads": r"(no|without|hid(e|ing)|remov\w+|disabl\w+|block\w*|zero|free of) (\w+ ){0,3}(ads|adverti\w+|sponsored)|без рекламы|"
             r"(скры\w+|отключ\w+|убра\w+) (\w+ ){0,2}реклам",
    "translate": r"translator|translat(e|ing) (\w+ ){0,3}(messages?|chats?|text)|(message|chat|auto)-? ?translat|переводчик|перевод (сообщени|чат)",
    "proxy": r"ws-?proxy|fake-?tls|vless|sing-?box|\bwarp\b|xray|built-?in (vpn|proxy)|(proxy|vpn) (core|module|tools?|server)|"
             r"обход блокиров|встроенн\w+ (прокси|vpn)",
    "accounts": r"(multi|multiple|several|unlimited|up to \d+)[ -]accounts?|мультиаккаунт|несколько аккаунтов",
    "look": r"material (you|design|3)|\bmonet\b|icon packs?|liquid glass|customi[sz]able|appearance tweaks|кастомизаци",
    "ai": r"\bai[ -](summar\w+|assistant|translat\w+|features|tools|chat|providers?|services)|chatgpt|openai|\bgemini\b|\bollama\b",
    "foss": r"de-?googled?|foss-friendly|(no|without|free of) (google|gms|proprietary)|unifiedpush|без (google|gms)",
}
FEATURE_RE = {k: re.compile(v, re.I) for k, v in FEATURES.items()}
# These let you do what Telegram or the other person did not allow.
RISKY = {"ghost", "deleted", "restrict"}
RISK_RE = re.compile(r"\bghost\b|призрак|невидим|anti-?(delete|recall|revoke)|deleted messages|удал[её]нн\w+ сообщени|без прочтения|"
                     r"fake (status|balance|gift|premium|stars|device|data)|фейков|spoof|подмен\w+ (устройств|данн|номер)|re:?extera|restrict\w+ content|запрет\w* (на )?(пересыл|копир|скрин)|noforward|"
                     r"free premium|local premium|локальн\w+ (премиум|premium)|накрут", re.I)
REFUSED_RE = re.compile(r"spammer|спаммер|\braid|\bрейд|mass ?(dm|report|message)|stealer|стилер|взлом|session ?grab", re.I)

PLUGIN_TYPES = {
    "tools": r"tools?\b|utilit|manager|backup|calculat|timer|clock|reminder|download|search|id\b|proxy|translat|settings",
    "appearance": r"appearance|custom|theme|font|icon|glass|blur|colou?r|animation|interface|ui\b|background|hide|header|avatar|tweaks|badge|widget|tabs?\b|seekbar|outline|screen\b",
    "chats": r"chats?\b|messages?|repl(y|ies)|text|typing|folder|forward|sticker|reaction|quote",
    "media": r"music|video|audio|photo|voice|player|gif|image|camera|media|lyrics|track",
    "integrations": r"github|spotify|last\.?fm|steam|weather|api\b|openai|gemini|chatgpt|ai\b|youtube|discord|minecraft|currency",
    "fun": r"fun\b|game|play (the|for)|joke|meme|troll|prank|doom|flappy|clicker|sudoku|emulator|3d\b|anime|character|blast|pop the",
    "privacy": r"privacy|encrypt|security|password|lock\b|anonym|metadata|protect",
    "libraries": r"librar(y|ies)|developers?|devtools|sdk\b",
}
PLUGIN_RE = {k: re.compile(r"\b(?:" + v + ")", re.I) for k, v in PLUGIN_TYPES.items()}


def fetch(url, data=None, tries=4):
    headers = {"User-Agent": "Mozilla/5.0 (awesome-telegram-mods)", "Accept-Language": "en"}
    if url.startswith("https://api.github.com/"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except (urllib.error.URLError, TimeoutError) as e:
            limited = isinstance(e, urllib.error.HTTPError) and e.code in (403, 429)
            if attempt == tries - 1:
                raise
            time.sleep(62 if limited else 5)


REPO = """fragment R on Repository{nameWithOwner name description url stargazerCount pushedAt createdAt isArchived isFork
owner{login avatarUrl(size:96)} primaryLanguage{name} licenseInfo{spdxId} repositoryTopics(first:20){nodes{topic{name}}}
latestRelease{tagName url publishedAt releaseAssets(first:1){totalCount}}
a:object(expression:"HEAD:README.md"){...on Blob{text}} b:object(expression:"HEAD:readme.md"){...on Blob{text}}
c:object(expression:"HEAD:.github/README.md"){...on Blob{text}} d:object(expression:"HEAD:README.rst"){...on Blob{text}}}"""


def graphql(query):
    for _ in range(4):
        d = json.loads(fetch("https://api.github.com/graphql", json.dumps({"query": query}).encode()))
        if d.get("data"):  # a missing repository gives null for it and an error next to the data
            return d["data"]
        time.sleep(10)
    sys.exit(f"GitHub answered with errors only: {d.get('errors')}")


def get_repos(names):
    found = {}
    for i in range(0, len(names), 20):
        part = names[i:i + 20]
        fields = " ".join('r%d:repository(owner:"%s",name:"%s"){...R}' % (j, *n.split("/")) for j, n in enumerate(part))
        data = graphql("query{" + fields + "}" + REPO)
        for j, n in enumerate(part):
            if data.get(f"r{j}"):
                found[n] = data[f"r{j}"]
            else:
                print("warning: listed repository not found:", n, file=sys.stderr)
    return found


def search_repos(text):
    q = json.dumps(text + " sort:stars")
    nodes = graphql("query{search(type:REPOSITORY,first:50,query:" + q + "){nodes{...R}}}" + REPO)["search"]["nodes"]
    return [n for n in nodes if n]


def readme_of(r):
    return next((r[k]["text"] for k in "abcd" if r.get(k) and r[k].get("text")), "")


def listed():
    for line in (ROOT / "data/projects.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            repo, group, codes, base, flags, name = ([p.strip() for p in line.split("|")] + [""] * 5)[:6]
            yield {"repo": repo, "group": group, "codes": codes, "base": base, "flags": flags, "name": name or repo.split("/")[1]}


def features(text):
    return [k for k, rx in FEATURE_RE.items() if rx.search(text)]


IMAGE_SKIP = re.compile(r"badge|shields\.io|\.svg|logo|banner|icon|avatar|google-?play|f-?droid|app-?store|button|star-history|contrib|"
                        r"download|donat|sponsor|crowdin|telegramdesktop/tdesktop|/(actions|workflows)/|/[0-9a-f]{6}\.png|hits|visitor|header|deploy|jetbrains|ic_launcher|_1024\.|/drawable|/mipmap", re.I)
IMAGE_GOOD = re.compile(r"screen|preview|shot|demo|example|image|photo|user-attachments|user-images|\d\.(png|jpe?g|webp)", re.I)
IMAGE_HOST = re.compile(r"https://(raw\.githubusercontent\.com|user-images\.githubusercontent\.com|github\.com/user-attachments/|"
                        r"github\.com/[^/]+/[^/]+/assets/)")


def screenshot(repo, text):
    """The first picture in the README that looks like a screenshot."""
    refs = {k.lower(): v for k, v in re.findall(r"^\s*\[([^\]]+)\]:\s*(\S+)", text, re.M)}
    pictures = re.findall(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)", text)
    pictures += [(alt, refs.get(ref.lower(), "")) for alt, ref in re.findall(r"!\[([^\]]*)\]\[([^\]]+)\]", text)]
    for tag in re.findall(r"<img\b[^>]*>", text, re.I):
        if m := re.search(r"src\s*=\s*[\"']([^\"']+)", tag):
            pictures.append((tag.replace(m[0], ""), m[1]))
    for alt, url in pictures:
        url = html.unescape(url)
        if not url or url.startswith("data:") or IMAGE_SKIP.search(url) or not IMAGE_GOOD.search(url + " " + alt):
            continue
        if not re.match(r"https?://", url):
            path = re.sub(r"^\.?/", "", urllib.parse.unquote(url).split("?")[0])
            url = f"https://raw.githubusercontent.com/{repo}/HEAD/" + urllib.parse.quote(path)
        url = re.sub(r"^https://github\.com/([^/]+/[^/]+)/(?:blob|raw)/", r"https://raw.githubusercontent.com/\1/", url).replace("?raw=true", "")
        if IMAGE_HOST.match(url):
            return url


def page_gone(url):
    try:
        urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).close()
    except urllib.error.HTTPError as e:
        return e.code in (404, 410)
    except (urllib.error.URLError, TimeoutError, OSError):
        pass
    return False


def image_works(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            return r.headers.get("Content-Type", "").startswith(("image/", "application/octet-stream"))
    except urllib.error.HTTPError:
        return False
    except (urllib.error.URLError, TimeoutError, OSError):
        return True  # our network, not the picture


# The official apps are left out here: many forks keep the links of the README they were forked from.
STORES = [
    ("play", r"https?://play\.google\.com/store/apps/details\?id=(?!org\.telegram\.messenger\b|org\.thunderdog)[\w.]+"),
    ("appstore", r"https?://(?:apps|itunes)\.apple\.com/[\w/.%-]*id(?!686449807|747648890)\d+"),
    ("fdroid", r"https?://(?:f-droid\.org/(?:\w\w(?:_\w\w)?/)?packages/[\w.]+|apt\.izzysoft\.de/fdroid/index/apk/[\w.]+)"),
    ("microsoft", r"https?://(?:apps\.microsoft\.com/(?:store/)?detail/[\w/-]+|(?:www\.)?microsoft\.com/(?:[\w-]+/)?(?:store|p)/[\w/-]+)"),
    ("flathub", r"https?://flathub\.org/(?:[\w-]+/)?apps/(?:details/)?(?!org\.telegram\.desktop|details\b)[\w.-]+"),
    ("telegram", r"https?://t\.me/(?!s/)\w*(?:apk|release|download|build)s?\w*"),
]


def downloads(r, text):
    found = [[k, m[0]] for k, rx in STORES if (m := re.search(rx, text, re.I))]
    if r["latestRelease"] and r["latestRelease"]["releaseAssets"]["totalCount"]:
        found.insert(0, ["github", r["latestRelease"]["url"]])
    return found


# New projects are added without a person looking at them, so the description has to say it is a Telegram client,
# and anything that looks like a bot, a library or a way to abuse accounts is refused.
IS_CLIENT = re.compile(r"telegram[\w\s,()/.'’-]{0,40}\b(client|fork|messenger app)\b|\b(client|fork)\b[\w\s,()/.-]{0,40}\btelegram\b|"
                       r"(клиент|форк)\w*[\w\s-]{0,30}(telegram|телеграм)|telegram[\w\s-]{0,20}(клиент|форк)", re.I)
NOT_CLIENT = re.compile(r"\b(\w*bots?|librar(y|ies)|api|sdk|framework|wrappers?|bindings?|mcp|agents?|gateway|bridge|mtproto (proxy|client|library)|"
                        r"prox(y|ies)|vpn|download\w*|upload\w*|cloud|storage|scrap\w+|parser|crawler|export\w*|archiv\w+|backup|forward\w*|repost\w*|"
                        r"spam\w*|mass|bulk|marketing|promo\w*|adder|invit\w+|report\w*|raid\w*|accounts? (creator|generator|checker)|sessions?|"
                        r"tokens?|grabber|steal\w*|rat|crack\w*|hack\w*|exploit\w*|free premium|undetected|cheats?|airdrop|tap|claim\w*|farm\w*|"
                        r"trading|crypto|wallet|awesome|collection|curated|tutorial|template|boilerplate|examples?|demo|course|docs|notif\w+|stickers?|"
                        r"async|php|spring|support teams|themes?|plugins?|modules?|userbots?|docker|server|website|landing|skill|component)\b", re.I)


def is_new_client(r, rules, names, today):
    text = r["description"] or ""
    old_enough = (today - dt.date.fromisoformat(r["createdAt"][:10])).days >= rules["min_age_days"]
    return bool(r["stargazerCount"] >= rules["min_stars"] and old_enough and not r["isFork"] and not r["isArchived"]
                and r["primaryLanguage"] and r["licenseInfo"]  # fakes tend to have neither source code nor a licence
                and r["name"].lower() not in names  # same name as a known project, other owner
                and IS_CLIENT.search(text) and not NOT_CLIENT.search(re.sub(r"[-_]", " ", r["name"]) + "\n" + text))


def guess(r):
    """Platforms, base and terminal flag of a project nobody has reviewed yet."""
    text = f"{r['name']} {r['description']} {' '.join(t['topic']['name'] for t in r['repositoryTopics']['nodes'])}".lower()
    words = {"w": r"windows|winui|desktop", "m": r"mac ?os|macs?\b|desktop", "l": r"linux|gtk|desktop", "b": r"\bweb\b|browser",
             "a": r"android", "i": r"\bios\b|iphone|ipad", "o": r"watch|wear ?os|\btv\b|kaios|harmony|sailfish|symbian"}
    fork = re.search(r"\bfork|based on|форк|на основе|на базе", text)
    base = "S" if not fork else "X" if "telegram x" in text else "A" if "android" in text else "I" if "ios" in text else "D" if "desktop" in text else ""
    return {"repo": r["nameWithOwner"], "group": "client", "codes": "".join(k for k, w in words.items() if re.search(w, text)),
            "base": base, "flags": "t" if re.search(r"\btui\b|terminal|ncurses|command.line", text) else "", "name": r["name"], "auto": True}


# Forks often keep the description of the official repository, which says nothing about the fork.
EMPTY_DESC = re.compile(r"^(telegram for android source.*|telegram desktop messaging app|desktop telegram client with good customization and ghost mode.*|"
                        r"unofficial telegram desktop messaging app|the (main|third-party) .{0,60}|some client for telegram)?\.?$", re.I)
FORK_OF = {"android": ("A fork of Telegram for Android.", "Форк Telegram для Android."), "desktop": ("A fork of Telegram Desktop.", "Форк Telegram Desktop."),
           "ios": ("A fork of Telegram for iOS.", "Форк Telegram для iOS."), "tgx": ("A fork of Telegram X.", "Форк Telegram X."),
           "macos": ("A fork of Telegram for macOS.", "Форк Telegram для macOS.")}


def from_github(curated, today):
    entries = list(listed())
    names = [e["repo"].lower() for e in entries]
    if len(set(names)) != len(names):
        sys.exit(f"listed twice: {sorted({n for n in names if names.count(n) > 1})}")
    for repo in curated["clients"]:
        if repo.lower() not in names:
            sys.exit(f"{repo} has a description in curated.json but is missing in projects.txt")
    repos = get_repos([e["repo"] for e in entries])
    known = set(names) | {r["nameWithOwner"].lower() for r in repos.values()} | {b.lower() for b in curated["blocked"]}
    taken = {n for e in entries for n in (e["name"].lower(), e["repo"].split("/")[1].lower())}
    for query in curated["auto"]["queries"]:
        for r in search_repos(f"{query} stars:>={curated['auto']['min_stars']}"):
            key = r["nameWithOwner"].lower()
            if key not in known and is_new_client(r, curated["auto"], taken, today):
                known.add(key)
                entries.append(guess(r))
                repos[r["nameWithOwner"]] = r
                print("auto-added:", r["nameWithOwner"], "|", r["description"])
    cutoff = (today - dt.timedelta(days=curated["max_age_days"])).isoformat()
    for e in entries:
        r = repos.get(e["repo"])
        if not r:
            continue
        own, kind, text = curated["clients"].get(e["repo"], {}), e["group"], readme_of(r)
        desc = " ".join((r["description"] or "").split())
        base = BASES.get(e["base"], "") if kind in ("client", "official") else ""
        if kind == "official":
            fn = []
        elif kind in ("client", "tool"):
            fn = own.get("fn", features(f"{desc}\n{text}"))
            if base == "own" and "noads" in fn:  # they mean "we show no ads", not "we remove Telegram's"
                fn.remove("noads")
        elif kind == "plugin":
            fn = plugin_types(f"{r['name']} {desc}")
        elif kind == "theme":
            fn = ["maker"] if e["repo"] in curated["theme_makers"] else [
                k for k in ("dark", "light") if re.search(rf"\b{k}\b", f"{e['name']} {desc}", re.I)]
        else:
            fn = []
        about = {"en": own["en"], "ru": own["ru"]} if "en" in own else None
        if not about and base in FORK_OF and EMPTY_DESC.match(desc):
            about = dict(zip(("en", "ru"), FORK_OF[base]))
        release, pushed = "", dt.date.fromisoformat(r["pushedAt"][:10])
        if r["latestRelease"] and (pushed - dt.date.fromisoformat(r["latestRelease"]["publishedAt"][:10])).days < 365:
            release = r["latestRelease"]["tagName"]  # an older one says nothing about the project as it is now
        version = re.sub(r"^[a-z_-]*(?=\d)", "", release, flags=re.I)
        chosen = own.get("get", [])
        get = chosen + [g for g in downloads(r, text) if g[0] not in [o[0] for o in chosen]]
        version = version if re.fullmatch(r"\d+([.,]\d+)+\S*|\d{1,4}", version) and len(version) <= 16 else ""
        old = "archived" if r["isArchived"] else "stale" if "a" in e["flags"] or r["pushedAt"][:10] < cutoff else None
        if kind in ("userbot", "modules") or own.get("alert"):
            get = []
        elif kind == "tool" or old and not own.get("alive"):  # old README files point to stores the app has left
            get = [g for g in get if g[0] == "github"]
        yield {
            "id": "gh-" + e["repo"], "name": e["name"], "kind": kind, "source": "github", "desc": desc, "about": about,
            "author": r["owner"]["login"], "logo": r["owner"]["avatarUrl"], "image": screenshot(r["nameWithOwner"], text),
            "stars": r["stargazerCount"], "updated": r["pushedAt"][:10], "url": r["url"], "fn": fn, "base": base,
            "version": version,
            "platforms": [CODES[c] for c in e["codes"]], "works": [MODS[c] for c in e["base"]] if kind == "plugin" else [],
            "get": get,
            "terminal": "t" in e["flags"], "auto": e.get("auto", False), "alert": own.get("alert"),
            "old": None if own.get("alive") else old,
            "risk": bool(own.get("risk") or "r" in e["flags"] or RISKY & set(fn) or kind in ("userbot", "modules")
                         or kind == "plugin" and RISK_RE.search(f"{r['name']} {desc}")),
        }


def from_closed(rows):
    for c in rows:
        yield {"id": "closed-" + c["name"], "name": c["name"], "kind": "client", "source": "closed", "closed": True, "desc": c["en"],
               "about": {"en": c["en"], "ru": c["ru"]}, "author": c["author"], "url": c["url"], "platforms": c["platforms"], "base": c["base"],
               "fn": c["fn"], "works": [], "get": c["get"], "installs": c.get("installs"), "risk": bool(c.get("risk")), "alert": c.get("alert")}


def plugin_types(text, tags=()):
    tags = {t.strip().lower() for t in tags}
    return [k for k in PLUGIN_TYPES if k in tags] or [k for k, rx in PLUGIN_RE.items() if rx.search(text)][:3] or ["other"]


def plain(fragment):
    text = re.sub(r"<br ?/?>|</?blockquote[^>]*>", "\n", fragment)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


LABELS = {"name": "Название|Title|Name", "author": "Авторы?|Authors?", "desc": "Описание|Description", "use": "Использование|Usage",
          "set": "Настройки|Settings", "type": "Категори[ияй]|Categor(?:y|ies)", "min": r"Минимальная версия|Min\. ?version|Minimum version",
          "check": "Проверено на|Tested on|Checked on|Verified on"}
LABEL_RE = re.compile(r"^[^\w\n]*(?:" + "|".join(f"(?P<{k}>{v})" for k, v in LABELS.items()) + r")\s*:", re.M | re.I)


def fields(text):
    """'Title: X' and 'Description: Y' lines -> {'name': 'X', 'desc': 'Y'}"""
    marks, out = list(LABEL_RE.finditer(text)), {}
    for m, after in zip(marks, marks[1:] + [None]):
        out.setdefault(m.lastgroup, " ".join(text[m.end():after.start() if after else len(text)].split()))
    return out


def amount(text):
    return round(float(text.rstrip("KM")) * {"K": 1e3, "M": 1e6}.get(text[-1], 1))


def likes(post):
    """Sum of the reactions. Ordinary posts get up to a few hundred of one kind, so thousands mean bought ones and are left out."""
    return sum(amount(n) for n in re.findall(r'class="tgme_reaction[^"]*">.*?</i>([\d.]+[KM]?)</span>', post) if n[-1] not in "KM")


def parse_posts(page, channel):
    """Plugins from the web page of the catalog channel: a post is one file with a Russian and an English description."""
    for post in page.split("tgme_widget_message_wrap")[1:]:
        number = re.search(rf'data-post="{channel}/(\d+)"', post)
        file = re.search(r"document_title[^>]*>([^<]+\.(?:plugin|elyx|eaf))<", post)
        body = re.search(r"tgme_widget_message_text js-message_text[^>]*>(.*?)</div>", post, re.S)
        if not (number and file and body):
            continue
        ru, _, en = plain(body[1]).partition("[EN]")
        a, b = (fields(re.split(r"\n\s*#", part)[0]) for part in (ru, en))
        name, desc = b.get("name") or a.get("name"), b.get("desc") or a.get("desc")
        if not name or not desc:
            continue
        date = re.search(r'<time datetime="(\d{4}-\d\d-\d\d)', post)
        bot = re.search(r"https://t\.me/exteraPluginsRobot\?start=(?!submit)[\w-]+", post)
        version = re.search(r"\d+(\.\d+)+", b.get("min") or a.get("min") or "")
        yield {"post": int(number[1]), "file": file[1], "name": name[:60], "en": desc, "ru": a.get("desc") or desc,
               "author": (b.get("author") or a.get("author") or channel)[:60], "date": date[1] if date else "",
               "likes": likes(post),
               "bot": bot[0] if bot else None, "min": version[0] if version else "", "types": re.split(r"[,/|]", b.get("type", ""))}


def cut(text, limit=260):
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


def key_of(name):
    return re.sub(r"[^a-zа-яё0-9]", "", name.lower())


def from_channel(channel):
    before, latest = None, {}
    while True:
        page = fetch(f"https://t.me/s/{channel}" + (f"?before={before}" if before else ""))
        ids = [int(n) for n in re.findall(rf'data-post="{channel}/(\d+)"', page)]
        if not ids or before and min(ids) >= before:
            break
        for p in sorted(parse_posts(page, channel), key=lambda p: -p["post"]):  # new to old, so the newest post of a plugin stays
            latest.setdefault(key_of(p["name"]) or p["file"], p)
        before = min(ids)
        if before <= 2:
            break
        time.sleep(0.5)
    for p in latest.values():
        text = f"{p['name']} {p['en']} {p['ru']}"
        if REFUSED_RE.search(text):
            print("refused plugin:", p["name"])
            continue
        yield {"id": f"tg-{p['post']}", "name": p["name"], "kind": "plugin", "source": "channel", "desc": cut(p["en"]),
               "about": {"en": cut(p["en"]), "ru": cut(p["ru"])}, "author": p["author"], "works": ["exteragram", "ayugram"],
               "platforms": ["android"], "fn": plugin_types(f"{p['name']} {p['en']}", p["types"]), "likes": p["likes"], "updated": p["date"],
               "min": p["min"], "url": f"https://t.me/{channel}/{p['post']}", "get": [["bot", p["bot"]]] if p["bot"] else [],
               "risk": bool(RISK_RE.search(text))}


def from_packit(data, names):
    types = {"utility": "tools", "system": "tools", "tweaks": "appearance", "customization": "appearance", "devtools": "libraries",
             "library": "libraries", "fun": "fun"}
    for p in data["plugins"]:
        desc = " ".join((p.get("description") or "").split())
        if key_of(p["name"]) in names or p.get("suspicious") == "true" or REFUSED_RE.search(f"{p['name']} {desc}"):
            continue
        tags = [types[t[0].lower()] for t in p.get("tags", []) if t and t[0].lower() in types]
        link = next((s[2] for s in p.get("social", []) if len(s) > 2 and s[2].startswith("https://")), "https://github.com/shareui/packit")
        yield {"id": "pk-" + p["id"], "name": p["name"], "kind": "plugin", "source": "packit", "desc": cut(desc), "about": None, "author": p["author"],
               "works": ["exteragram", "ayugram"], "platforms": ["android"], "fn": list(dict.fromkeys(tags)) or plugin_types(f"{p['name']} {desc}"),
               "version": p.get("version", ""), "min": p.get("min_version", ""), "url": link,
               "get": [["file", p["link"]]] if p.get("link", "").startswith("https://") else [], "risk": bool(RISK_RE.search(f"{p['name']} {desc}"))}


def from_channels(rows):
    for c in rows:
        page = fetch("https://t.me/s/" + c["channel"])

        def meta(prop):
            m = re.search(rf'property="og:{prop}" content="([^"]*)"', page)
            return " ".join(html.unescape(m[1]).split()) if m else ""

        subs = re.search(r'counter_value">([^<]+)</span> <span class="counter_type">subscriber', page)
        dates = re.findall(r'<time datetime="(\d{4}-\d\d-\d\d)', page)
        yield {"id": "ch-" + c["channel"], "name": c.get("name") or meta("title") or c["channel"], "kind": c["kind"], "source": "telegram",
               "channel": True, "desc": cut(meta("description")), "about": {"en": c["en"], "ru": c["ru"]} if "en" in c else None,
               "author": "@" + c["channel"], "works": ["exteragram", "ayugram"] if c["kind"] == "plugin" else [], "platforms": [], "fn": [], "get": [],
               "subs": amount(subs[1]) if subs else None, "updated": max(dates) if dates else "",
               "url": c.get("url", "https://t.me/" + c["channel"]), "risk": False}


PLATFORMS = {"windows": "Windows", "macos": "macOS", "linux": "Linux", "web": "Web", "android": "Android", "ios": "iOS", "other": "Other"}


def md(text, limit=130):
    return cut(" ".join(re.sub(r"[|<>\[\]*_`]", " ", text or "").split()), limit)


def readme_lists(items, ru):
    t = (lambda en, r: r) if ru else (lambda en, r: en)
    out = []

    def about(i):
        return md(i["about"]["ru" if ru else "en"] if i.get("about") else i["desc"], 240 if i["source"] in ("github", "closed") else 130)

    def marks(i):
        return "".join(m for k, m in (("alert", " 🚨"), ("risk", " ⚠️"), ("closed", " 🔒"), ("auto", " 🤖")) if i.get(k))

    def stars(i):
        return -(i.get("stars") or 0)

    def table(title, rows, platforms=True):
        if not rows:
            return
        if title:
            out.extend([f"### {title}", ""])
        out.append(t("| Name | Stars |", "| Название | Звёзды |") + (t(" Platforms |", " Платформы |") if platforms else "") + t(" About |", " Описание |"))
        out.append("|---|--:|" + ("---|" if platforms else "") + "---|")
        for i in rows:
            where = f" {', '.join(PLATFORMS[p] for p in i['platforms'])} |" if platforms else ""
            out.append(f"| [{md(i['name'])}]({i['url']}){marks(i)} | {i.get('stars', '')} |{where} {about(i)} |")
        out.append("")

    def group(i):
        p = set(i["platforms"])
        if i.get("terminal"):
            return "terminal"
        if p == {"ios"}:
            return "ios"
        if p and p <= {"android"}:
            return "android"
        if p == {"other"}:
            return "devices"
        if p and p <= {"windows", "macos", "linux"}:
            return "desktop"
        return "web" if "web" in p else "several"

    live = sorted((i for i in items if i["source"] in ("github", "closed") and not i.get("old")), key=stars)
    table(t("Official apps", "Официальные приложения"), [i for i in live if i["kind"] == "official"])
    for k, title in {"android": "Android", "desktop": t("Desktop", "Компьютер"), "ios": "iPhone", "web": t("Browser", "Браузер"),
                     "terminal": t("Terminal", "Терминал"), "several": t("Several platforms", "Несколько платформ"),
                     "devices": t("Watches, TVs and other devices", "Часы, телевизоры и другие устройства")}.items():
        table(title, [i for i in live if i["kind"] == "client" and group(i) == k])
    table(t("Modules and patches", "Модули и патчи"), [i for i in live if i["kind"] == "tool"])
    out.extend([f"### {t('Plugins', 'Плагины')}", "", t("The ten plugins of each type with the most reactions in their channel. They are made for exteraGram and AyuGram on Android.",
                "По десять плагинов каждого типа, у которых больше всего реакций в канале. Сделаны для exteraGram и AyuGram на Android."), ""])
    for fn, title in {"tools": t("Tools", "Инструменты"), "appearance": t("Appearance", "Внешний вид"), "chats": t("Chats", "Чаты"), "media": t("Media", "Медиа"),
                      "integrations": t("Integrations", "Интеграции"), "fun": t("Fun", "Развлечения"), "privacy": t("Privacy", "Приватность")}.items():
        rows = sorted((i for i in items if i["source"] == "channel" and fn in i["fn"]), key=lambda i: -i.get("likes", 0))[:10]
        out.extend([f"**{title}**", "", t("| Name | Reactions | About |", "| Название | Реакции | Описание |"), "|---|--:|---|"])
        out.extend([*(f"| [{md(i['name'])}]({i['url']}){marks(i)} | {i.get('likes', 0)} | {about(i)} |" for i in rows), ""])
    for kind, title in (("plugin", t("Plugin channels", "Каналы с плагинами")), ("theme", t("Theme channels", "Каналы с темами"))):
        rows = sorted((i for i in items if i.get("channel") and i["kind"] == kind), key=lambda i: -(i.get("subs") or 0))
        out.extend([f"### {title}", "", *(f"- [{md(i['name'])}]({i['url']})" + (f": {about(i)}" if about(i) else "") for i in rows), ""])
    table(t("Themes", "Темы"), [i for i in live if i["kind"] == "theme"])
    table(t("Userbots", "Юзерботы"), [i for i in live if i["kind"] == "userbot"], False)
    table(t("Userbot modules", "Модули для юзерботов"), [i for i in live if i["kind"] == "modules"], False)
    old = sorted((i for i in items if i.get("old")), key=stars)
    out.extend([f"### {t('Archive', 'Архив')}", "", t("Archived, or no updates for two years. They may not work any more.",
                "В архиве или без обновлений два года. Могут уже не работать."), "",
                f"<details><summary>{t('Show', 'Показать')} ({len(old)})</summary>", ""])
    table("", old)
    out.extend(["</details>", ""])
    return "\n".join(out)


def slim(item):
    """Leaves out empty values: the site treats a missing key the same way."""
    return {k: v for k, v in item.items() if k in ("desc", "fn", "platforms", "works", "get") or v not in (None, "", False, [])}


def main():
    if not os.environ.get("GITHUB_TOKEN"):
        sys.exit("Set GITHUB_TOKEN: the GitHub GraphQL API does not work without it")
    curated = json.loads((ROOT / "data/curated.json").read_text(encoding="utf-8"))
    today = dt.datetime.now(dt.timezone.utc).date()
    # Any failed source raises before a file is touched, so a bad run never publishes a half-empty list.
    github, channel = list(from_github(curated, today)), list(from_channel(curated["plugin_channel"]))
    names = {key_of(i["name"]) for i in channel + github if i["kind"] == "plugin"}
    items = [*github, *from_closed(curated["closed"]), *channel, *from_packit(json.loads(fetch(curated["packit"])), names),
             *from_channels(curated["channels"])]
    for source, least in (("github", 350), ("channel", 300), ("packit", 10), ("telegram", 15)):
        n = sum(i["source"] == source for i in items)
        print(f"{source}: {n}")
        if n < least:
            sys.exit(f"{source} returned only {n} entries, nothing was written")
    pictures = [i for i in items if i.get("image")]
    with ThreadPoolExecutor(8) as pool:
        for i, ok in zip(pictures, pool.map(lambda i: image_works(i["image"]), pictures)):
            if not ok:
                i["image"] = None
        stores = [(i, g) for i in items for g in i["get"] if g[0] in ("play", "appstore", "fdroid", "microsoft", "flathub")]
        for (i, g), gone in zip(stores, pool.map(lambda x: page_gone(x[1][1]), stores)):
            if gone:
                print("store page is gone:", i["name"], g[1])
                i["get"].remove(g)
    items = [slim(i) for i in items]
    catalog = {"updated": today.isoformat(), "items": items}
    (ROOT / "docs/catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for name, ru in (("README.md", False), ("README.ru.md", True)):
        path = ROOT / name
        if path.exists():
            block = f"<!-- list:start -->\n{readme_lists(items, ru)}\n<!-- list:end -->"
            text = re.sub(r"<!-- list:start -->.*<!-- list:end -->", lambda _: block, path.read_text(encoding="utf-8"), flags=re.S)
            path.write_text(text, encoding="utf-8", newline="\n")
    print("total:", len(items))


if __name__ == "__main__":
    main()
