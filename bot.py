# Бот «Артем»: ответы клиентов (почта, Fiverr), новости для сессионного гитариста и удалённые заказы -> Telegram.
import html as html_mod, os, json, re, time, imaplib, email, email.utils, urllib.request, urllib.parse, urllib.error, xml.etree.ElementTree as ET
from email.header import decode_header, make_header

# DRY_RUN=1: сухой прогон для проверки. Ничего не шлёт в Telegram, не трогает файлы,
# показывает в логе всё, что нашёл бы сейчас (без учёта «уже видел»).
DRY_RUN = os.environ.get("DRY_RUN") == "1"
TOKEN = os.environ.get("TG_TOKEN", "")
CHAT = os.environ.get("TG_CHAT", "")

# ---- ВКЛЮЧЕНО / ВЫКЛЮЧЕНО ----
# Доска AirGigs: отклик там стоит платных кредитов, поэтому по умолчанию выключена.
# Письма от AirGigs (если заказчик пишет сам) по-прежнему приходят через почту.
AIRGIGS_BOARD = False
REDDIT_ON = True      # Reddit через архив Arctic Shift (прямой Reddit блокирует серверы GitHub)
KWORK_ON = False      # Kwork: продавцом можно быть только гражданину РФ с ИП или самозанятостью — выключен
FH_ON = True          # Freelancehunt (читаем их канал @FreelancehuntProjects): без Plus 5 бесплатных ставок в день
JAMHUB_ON = False     # JamHub.kz: выключен 24.12 — там местные группы Казахстана, а не удалённая запись
FREELANCER_ON = False # Freelancer.com: выключен 24.12 — бесплатных откликов 6 в месяц, дальше платно
NEWS_ON = True        # Утренняя подборка новостей для сессионного гитариста (на русском)

# ---- ГДЕ ИСКАТЬ (можно дописывать свои строки) ----
SUBS = ["SunoAI", "udiomusic", "WeAreTheMusicMakers", "musicians",
        "songwriters", "makingmusic", "HireAMusician", "forhire"]
# Вторая лента: отдельным запросом, чтобы не вытеснять посты из основной (лимит 100 записей на ленту)
SUBS2 = ["Songwriting", "singersongwriter", "recordingstudio", "makinghiphop", "musicproduction"]
# Поиск на других языках (es, pt, de, fr, tr, it)
SEARCH2 = ["busco guitarrista", "necesito guitarrista", "guitarrista para grabar",
           "procuro guitarrista", "preciso de guitarrista", "guitarrista para gravar",
           "suche Gitarristen", "Gitarrist gesucht", "Gitarrist für Aufnahme",
           "cherche guitariste", "guitariste pour enregistrer", "gitarist aranıyor",
           "cerco chitarrista"]
# Поиск на китайском, корейском и японском
SEARCH3 = ["找吉他手", "招募吉他手", "需要吉他手", "吉他手录音",
           "기타리스트 구함", "기타리스트 구합니다", "기타 녹음", "기타리스트 찾습니다",
           "ギタリスト募集", "ギタリストを探して", "ギター録音", "ギター 弾いてくれる"]
SEARCH = ["need guitarist", "session guitarist", "real guitar suno",
          "live guitar ai song", "hire guitar player"]

# ---- ЧТО ИСКАТЬ ----
# Нужны люди, которые хотят ЗАПИСАТЬ гитару в свой трек (не уроки, не "в группу", не концерт).
GUITAR = ["guitar", "гитар", "gitar", "chitar",   # en/es/pt/fr, de/tr, it
          "吉他", "기타리스트", "기타 녹음", "기타 연주", "기타 파트", "ギター", "ギタリスト"]   # zh, ko, ja
# Ищут именно гитариста / гитарную партию
SEEK_RE = re.compile(r"guitarists?\b|guitar players?\b|someone to play guitar|play (?:the |some )?guitars? on|"
                     r"guitar parts?\b|guitar tracks?\b|real guitars?\b|live guitars?\b|human guitar|"
                     r"гитарист|живую гитару|живая гитара|партию гитары|гитарную партию|"
                     r"guitarrista|guitariste|gitarrist|gitarist|chitarrista|guitarra real|guitarra en vivo|"
                     r"吉他手|吉他演奏|吉他录音|吉他錄音|录吉他|錄吉他|기타리스트|기타 연주자|ギタリスト|ギター録音|ギター演奏")
# Признаки записи в трек (а не выступления)
REC_RE = re.compile(r"\brecord(?:ing|ed)?\b|re-?record|\btracks?\b|my song|my demo|my album|\bep\b|"
                    r"\bsuno\b|\budio\b|\bai[- ](?:song|track|music|generated)|\bstems?\b|\bremote(?:ly)?\b|"
                    r"\bonline\b|\bsolo on\b|\breplace\b|"
                    r"запис|трек|удал[её]нн|онлайн|"
                    r"grabar|grabaci[oó]n|gravar|grava[cç][aã]o|aufnehm|aufnahme|enregistr|"
                    r"kay[ıi]t|registrare|registrazione|pista|faixa|spur|"
                    r"录音|錄音|录制|歌曲|编曲|녹음|곡 |録音|レコーディング|楽曲")
# Кто-то ИЩЕТ (а не предлагает и не рассказывает)
ASK_RE = re.compile(r"\blooking for\b|\bneed\b|\bneeded\b|\bwanted\b|\bhire\b|\bhiring\b|"
                    r"\banyone (?:who|here|that|able|willing|can|could|want)|"
                    r"\bwho can\b|\bcan someone\b|\bwould someone\b|\bsearching for\b|"
                    r"ищу|ищем|нужен|нужна|требуется|кто может|кто сможет|"
                    r"\bbusco\b|\bbuscamos\b|\bnecesito\b|\bprocuro\b|\bpreciso\b|\bprocuramos\b|"
                    r"\bsuche\b|\bsuchen\b|\bgesucht\b|\bbrauche\b|\bcherche\b|\bcherchons\b|"
                    r"\bcerco\b|\bcerchiamo\b|aran[ıi]yor|\barıyorum\b|\bnecesitamos\b|"
                    r"找|招募|需要|寻找|尋找|征|求|구함|구합니다|구해요|찾습니다|찾아요|필요|"
                    r"募集|探して|探しています|求む|必要")
# Признаки живых выступлений / набора в группу
LIVE_RE = re.compile(r"乐队|樂隊|演出|婚礼|밴드|공연|합주|バンド|ライブ|\bband\b|\bbanda\b|\bgruppe\b|\bgroupe\b|\bgruppo\b|bandmates|band members|\bgigs?\b|private event|tonight|"
                     r"live opportunit|cover band|wedding|audition|в группу|кавер|концерт|выступлен")
# Признаки оплаты (целые слова, чтобы "rate" не ловилось в "generated")
MONEY_RE = re.compile(r"\$\s?\d|\d\s?\$|\bpaid\b|\bpay\b|\bpaying\b|\bbudget\b|\busd\b|€|£|"
                      r"\bfee\b|\brates?\b|\bcompensat|\bhire\b|\bhiring\b|"
                      r"оплат|заплач|бюджет|гонорар|за деньги|платн|₽|\bруб|тенге|\bтг\b|"
                      r"\bpago\b|\bpagar\b|\bpagamos\b|remunerad|bezahl|\bpay[eé]\b|r[eé]mun[eé]r|"
                      r"\bücret|\bpagato\b|\bcompenso\b|"
                      r"报酬|有偿|付费|预算|费用|¥|\d元|보수|유료|예산|사례비|\d원|페이|報酬|有償|有料|予算|謝礼|\d円")
# Мусор в ЗАГОЛОВКЕ: сами предлагают услуги, просят отзыв, показывают своё, реклама
SKIP_TITLE = ["for hire", "[offer]", "portfolio", "feedback", "review", "rate my", "check out",
              "my new song", "my new track", "tutorial", "how do i", "how to ",
              "plugin", "preset", "free download", "giveaway", "kontakt", "sale",
              "looking for gigs", "who needs a", "izotope", "de-noiser", "denoiser", "alternatives", "what amp", "pedal", " vs ", "tone"]
# Мусор в ЛЮБОМ месте: уроки, без денег, предложение своих услуг
SKIP = ["available for", "my services", "i offer", "i'm offering", "i am offering",
        "i am a session", "i'm a session", "guitar lessons", "guitar teacher", "teach guitar",
        "[for hire]", "my name is", "i'm a producer", "i am a producer", "i'm an independent",
        "hmu if you need", "if you need a guitarist", "i'm a guitarist", "i am a guitarist",
        "years of experience", "my portfolio",
        "i'm a professional", "i am a professional", "i specialize in", "i specialise in",
        "my setup", "my gear", "my studio", "professional session", "pro session",
        "session musician and producer", "my rates", "dm me for", "get in touch for",
        "unpaid", "no budget", "for exposure", "rev share", "revenue share",
        "teach the new", "teach him", "teach them", "replacing me", "replace me",
        "leaving a band", "leaving the band", "leaving my band", "joining a band", "my bandmates",
        "finally finished", "wanted to post", "wanted to share", "lyrics below", "lyrics:", "sorry for the rough",
        "rough recording", "just finished my", "here's my new", "here is my new", "my first song", "i wrote this",
        "教学", "课程", "培训", "레슨", "강습", "レッスン", "講師",
        "ищу группу", "ищу коллектив", "преподавател", "педагог",
        "уроки", "бесплатно", "без оплаты"]
# Для старой проверки Telegram-каналов
HIRE = []

# Посты старше стольки дней не присылаем: на старые отклик почти никогда не окупается
REDDIT_MAX_DAYS = 7
# Заказчик уже нашёл гитариста / набор закрыт
CLOSED_RE = re.compile(r"update\s*:\s*(?:i |we |found|got|filled|solved|done|no longer|thanks)|"
                       r"\bi now have (?:a |the )?(?:solo|guitarist|player)|\bi(?:'ve| have) found\b|\bwe(?:'ve| have) found\b|"
                       r"\bfound (?:a|my|the) guitarist|\bgot (?:a|my) guitarist|\bno longer (?:looking|need|searching)|"
                       r"\bposition (?:is )?filled|\bfilled\b.{0,15}\bthanks|\bi'?m good for now|\bim good for now|"
                       r"\[(?:closed|filled|found|solved)\]|\bthread closed|\bproblem solved|уже нашёл|уже нашел|нашли гитариста|"
                       r"закрыт[оа]?\b|ничего не нужно")
# Рубрики Reddit, где нет заказчиков: уроки, поиск группы «вживую», обсуждения
SKIP_SUBS = {"guitarlessons", "learnguitar", "guitar", "acousticguitar", "classicalguitar",
             "findaband", "thatswhatihear", "jeffbuckley", "guitarpedals", "guitarcirclejerk"}
# Для поисковых лент: нужен намёк на УДАЛЁННУЮ работу / ИИ-трек, иначе это чаще всего местная группа
REMOTE_RE = re.compile(r"\bremote(?:ly)?\b|\bonline\b|\bsuno\b|\budio\b|\bai\b|\bstems?\b|\bwav\b|\bmp3\b|"
                       r"\bsend (?:me|you|us)\b|\bfiverr\b|\bairgigs\b|\bdaw\b|\bsession (?:player|musician|guitar)|"
                       r"\bsolo on\b|\bguitar (?:part|track|solo)s?\b|удал[её]нн|онлайн|дистанц|"
                       r"remotamente|a distancia|à distance|aus der ferne|uzaktan|a distanza|远程|遠距|원격|リモート")

def sub_of(link):
    m = re.search(r"/r/([^/]+)/", link or "")
    return m.group(1).lower() if m else ""

# Живое выступление на месте (вечеринка, свадьба, ресторан): удалённо такое не сделать.
# Только явные признаки «приехать и сыграть»; просто «живой звук» в заказе на запись не мешает.
ONSITE_RE = re.compile(
    r"\bin[- ]person\b|\bon[- ]?site\b|"
    r"\b(?:at|during) (?:my|our|the|a|an|his|her) (?:\w+ )?(?:party|wedding|event|venue|restaurant|bar|cafe|caf[eé]|"
    r"club|hotel|celebration|birthday|ceremony|reception|gathering|dinner|function)\b|"
    r"\bparty (?:performer|singer|guitarist|musician|band|entertainer)\b|"
    r"\bwedding (?:singer|guitarist|musician|band|ceremony|reception|gig)\b|"
    r"\blive (?:music|performance|performer|entertainment|act|set|gig) (?:for|at) (?:my|our|the|a|an)\b|"
    r"\bperform(?:ing)? live (?:at|for|during)\b|\bevent ?planning\b|\beventplanning\b|"
    r"корпоратив|на свадьб|на мероприяти|на праздник|на юбилей|на день рождени|в ресторан|в кафе|"
    r"живое выступлен|живая музыка на|выступить на|выступление на|сыграть на (?:свадьб|празднике|вечеринк|мероприяти)")
# Но если просят прислать запись — это всё-таки удалённая работа
ONSITE_OK_RE = re.compile(r"\brecord|\bstems?\b|\bremote(?:ly)?\b|\bwav\b|\bmp3\b|\bsend (?:me |us )?(?:the |a )?(?:track|file|recording)|"
                          r"запис|удал[её]нн|дистанц")

# Местный заказ: указан город или надо приехать в студию. Это решает сразу, даже если в тексте есть «запись».
LOCAL_RE = re.compile(
    r"\((?:м\.|г\.)?\s*(?:київ|киев|kyiv|kiev|львів|львов|одес+а|харків|харьков|дніпро|днепр|москва|мск|спб|питер|"
    r"санкт|алматы|астана|минск|ташкент|london|nyc|los angeles|new york|nashville|atlanta|toronto)[^)]*\)|"
    r"\b(?:м|г)\.\s?(?:київ|киев|москва|алматы|астана|минск)|приїхати|приехать|подъехать|у студію|в студию|"
    r"в москве|по москве|в києві|в киеве|in[- ]studio\b|local (?:musician|guitarist|players?)|must be (?:located|based|local)|"
    r"\blocals? only\b|near (?:me|us)\b")

def onsite(t):
    """Фраза про выступление на месте, если заказ требует приехать и сыграть вживую; иначе пусто."""
    m = LOCAL_RE.search(t)
    if m:
        return m.group(0)
    m = ONSITE_RE.search(t)
    if m and not ONSITE_OK_RE.search(t):
        return m.group(0)
    return ""

def why_not(title, body, link="", feed="subs", age=None):
    """Пусто, если пост подходит; иначе причина, почему отброшен.
    link/feed/age: только для Reddit-лент (ссылка поста, ключ ленты, возраст в днях)."""
    tl = title.lower()
    t = (title + " " + body).lower()
    if not any(g in t for g in GUITAR):
        return "нет гитары"
    if age is not None and age > REDDIT_MAX_DAYS:
        return "старый: %d дн." % age
    if CLOSED_RE.search(t):
        return "уже закрыт / нашли гитариста"
    if onsite(t):
        return "живое выступление на месте: " + onsite(t)
    sub = sub_of(link)
    if sub in SKIP_SUBS:
        return "рубрика не про заказы: r/" + sub
    if sub.startswith("u_"):
        return "личная страница пользователя (реклама), r/" + sub
    if re.search(r"\bcollab|\bcolab|collaborat|\bcolabora", t) and not MONEY_RE.search(t):
        return "коллаборация без оплаты"
    # С 24.12 для всех лент: без намёка на удалённую работу это обычно местная группа
    if not REMOTE_RE.search(t):
        return "нет намёка на удалённую запись (скорее местная группа)"
    for x in SKIP_TITLE:
        if x in tl:
            return "заголовок: " + x
    for x in SKIP:
        if x in t:
            return "мусор: " + x
    seek = bool(SEEK_RE.search(t))
    rec = bool(REC_RE.search(t))
    # Заголовок-вопрос без денег и без «ищу/нужен» в самом заголовке: это обсуждение, а не заказ
    if tl.rstrip().endswith("?") and not MONEY_RE.search(t) and not ASK_RE.search(tl):
        return "вопрос / обсуждение"
    if ("[hiring]" in tl or "[paid]" in tl) and seek:
        return ""
    if not ASK_RE.search(t):
        return "никто не ищет"
    if feed == "subs2" and not ASK_RE.search(tl + " " + body.lower()[:300]):
        return "никто не ищет (слово «ищу» только в тексте песни)"
    # Архив Reddit отдаёт пост целиком: в длинных рассуждениях «need» и «guitarist» встречаются случайно.
    # Просьба должна быть в заголовке или в начале поста.
    if feed == "subs" and len(body) > 700 and not ASK_RE.search(tl + " " + body.lower()[:700]):
        return "никто не ищет (длинное рассуждение)"
    if not seek:
        return "ищут не гитариста"
    if LIVE_RE.search(tl):
        return "группа / концерт"
    if LIVE_RE.search(t) and not rec:
        return "группа / концерт"
    if feed in ("search2", "search3") and LIVE_RE.search(t):
        return "группа / концерт"
    if rec or MONEY_RE.search(t):
        return ""
    return "не про запись"

def match(text, body=""):
    return why_not(text, body) == ""

# ---- TELEGRAM-КАНАЛЫ (публичные, читаем веб-версию t.me/s/...) ----
# spbmuzpoisk и bandlinksoundcheck убраны: это чаты, их посты нельзя читать без входа (всегда было 0 постов)
# musician_msk убран 24.12: московский канал, там почти всегда нужно приехать
TG_CHANNELS = ["musiclance", "rdm_channel"]
# В каналах нужна именно запись/сессия, а не "ищем гитариста в группу"
TG_WORK = ["запис", "сессион", "студи", "трек", "партию", "партии", "удалён", "удален",
           "онлайн", "дистанц", "аранжиров", "session", "record", "remote"]

SEEN_FILE = "seen.json"
REPORT_FILE = "report.json"
UA = {"User-Agent": "Mozilla/5.0 (guitar-leads-bot by chasb1974)"}
A = "{http://www.w3.org/2005/Atom}"

AS_BASE = "https://arctic-shift.photon-reddit.com/api/posts/search?"

def reddit_posts(sub):
    """Свежие посты рубрики через архив Arctic Shift: [(id, заголовок, текст, ссылка, возраст в днях)].
    Архив иногда отвечает «Timeout. Maybe slow down a bit» (422) — тогда ждём и пробуем ещё."""
    url = AS_BASE + urllib.parse.urlencode({"subreddit": sub, "after": "4d", "limit": 100, "sort": "desc"})
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8")).get("data") or []
            break
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (301, 422, 429, 500, 502, 503):   # 301 «на себя же» у архива бывает при нагрузке
                raise
            if e.code == 301 and attempt >= 1:
                raise
            time.sleep(10 * (attempt + 1))
    else:
        raise last
    out = []
    for d in data:
        if d.get("removed_by_category") or d.get("selftext") in ("[removed]", "[deleted]"):
            continue
        age = int((time.time() - (d.get("created_utc") or time.time())) // 86400)
        out.append(("t3_" + d["id"], html_mod.unescape(d.get("title") or ""),
                    clean(d.get("selftext") or ""), "https://www.reddit.com" + (d.get("permalink") or ""), age))
    return out

def feeds():
    for sub in SUBS:
        yield "subs", "Reddit r/" + sub, sub
    for sub in SUBS2:
        yield "subs2", "Reddit r/" + sub, sub

REDDIT_BLOCKED = False   # Reddit отдаёт 403/404/429 серверам GitHub: после первой такой ошибки в этом запуске к нему больше не ходим

def get(url):
    global REDDIT_BLOCKED
    is_reddit = "reddit.com" in url
    if is_reddit and REDDIT_BLOCKED:
        raise RuntimeError("Reddit пропущен (блокировка)")
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if is_reddit and e.code in (403, 404, 429):
                REDDIT_BLOCKED = True
                raise
            if e.code != 429 or attempt == 2:
                raise
            time.sleep(30)

def entry_age_days(en):
    """Возраст записи Atom-ленты в днях (None, если дату не удалось прочитать)."""
    ds = en.findtext(A + "published") or en.findtext(A + "updated") or ""
    try:
        t = time.mktime(time.strptime(ds[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
        return max(0, int((time.time() - t) // 86400))
    except Exception:
        return None

# Посты-анкеты «ищу группу» / «группа ищет музыканта» — это набор в коллектив, не запись
TG_BAND_RE = re.compile(r"ищет группу|ищу группу|ищу коллектив|ищет коллектив|группа ищет|"
                        r"коллектив ищет|ищем в (?:группу|состав|коллектив)|в состав|"
                        r"название группы|кавер|концерт|выступлен|репетиц|репбаз|"
                        r"корпоратив|свадьб|кабак|ресторан|по выходным|"
                        r"собираю (?:новую |свою )?(?:группу|проект|команду|коллектив)|нов(?:ую|ый) (?:группу|проект)|"
                        r"барабанщик|баранщик|клавишник|вокалист|басист|"
                        r"имя\s*:|возраст\s*:|город\s*:|\bжанры\s*:|в проект\b")
# Нужна именно запись партии (одно из этих слов обязательно)
TG_REC_RE = re.compile(r"запис|сессион|удал[её]нн|дистанц|онлайн|в трек|для трека|"
                       r"на трек|в песню|для песни|session|record|remote")
# Кого ищут: строка «Кого ищете: ...» должна упоминать гитару
TG_WHO_RE = re.compile(r"кого ищ[её]те\s*:?\s*([^0-9\n]{0,80})")

def tg_why_not(text):
    """Пусто, если пост из канала подходит; иначе причина."""
    t = text.lower()
    if not any(g in t for g in GUITAR):
        return "нет гитары"
    for x in SKIP:
        if x in t:
            return "мусор: " + x
    if TG_BAND_RE.search(t):
        return "группа / концерт"
    if onsite(t):
        return "живое выступление на месте: " + onsite(t)
    who = TG_WHO_RE.search(t)
    if who and "гитар" not in who.group(1):
        return "ищут не гитариста"
    if not SEEK_RE.search(t):
        return "ищут не гитариста"
    if not TG_REC_RE.search(t):
        return "не про запись"
    return ""

def tg_match(text):
    return tg_why_not(text) == ""

def tg_posts(ch):
    """Последние посты публичного канала: (id, текст, ссылка)."""
    html = get("https://t.me/s/" + ch).decode("utf-8", "replace")
    out = []
    for part in html.split('data-post="')[1:]:
        post = part[:part.index('"')]
        m = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', part, re.S)
        if m:
            txt = clean(m.group(1).replace("<br/>", " ").replace("<br>", " "))
            out.append(("tg:" + post, txt, "https://t.me/" + post))
    return out

def clean(html):
    # Сначала убираем теги, потом раскрываем HTML-коды (&#39; &amp; и т.п.),
    # иначе фразы-фильтры вроде "i'm a producer" не находятся в тексте.
    txt = re.sub(r"(?is)<(style|script|head)[^>]*>.*?</\1>", " ", html or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", html_mod.unescape(txt)).strip()

def _tr_google(text, host):
    if host == "gtx":
        url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ru&dt=t&q="
               + urllib.parse.quote(text))
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode("utf-8"))
        return "".join(p[0] for p in r[0] if p[0]).strip()
    url = ("https://clients5.google.com/translate_a/t?client=dict-chrome-ex&sl=auto&tl=ru&q="
           + urllib.parse.quote(text))
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode("utf-8"))
    if isinstance(r, list):
        r = r[0]
    if isinstance(r, list):
        r = r[0]
    return str(r).strip()

def _tr_mymemory(text):
    src = "uk" if re.search("[іїєґ]", text.lower()) else "en"
    parts, out = [], []
    for para in re.split(r"(?<=[.!?\n])\s+", text):
        if parts and len(parts[-1]) + len(para) < 450:
            parts[-1] += " " + para
        else:
            parts.append(para[:450])
    for chunk in parts[:6]:
        url = "https://api.mymemory.translated.net/get?" + urllib.parse.urlencode({"q": chunk, "langpair": src + "|ru"})
        r = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode("utf-8"))
        t = (r.get("responseData") or {}).get("translatedText") or ""
        if r.get("responseStatus") not in (200, "200") or not t:
            raise RuntimeError("MyMemory: %s" % r.get("responseDetails"))
        out.append(html_mod.unescape(t))
    return " ".join(out).strip()

def is_russian(text):
    """Текст по-русски, если кириллицы больше латиницы и нет украинских букв.
    (Строка бота «бюджет … · откликов уже: N» перед английским описанием не должна мешать переводу.)"""
    t = (text or "").lower()
    if re.search("[іїєґ]", t):
        return False
    return len(re.findall("[а-яё]", t)) > len(re.findall("[a-z]", t))

def ru(text):
    """Перевод на русский. Google иногда отвечает серверам GitHub «слишком много запросов» (429),
    поэтому пробуем несколько раз и через запасные переводчики. При полной неудаче возвращает None."""
    text = (text or "")[:1500]
    if not text.strip():
        return ""
    tries = [("clients5", 0), ("gtx", 0), ("mymemory", 0), ("clients5", 10), ("gtx", 20), ("mymemory", 10)]
    for how, pause in tries:
        if pause:
            time.sleep(pause)
        try:
            t = _tr_mymemory(text) if how == "mymemory" else _tr_google(text, how)
            if t:
                time.sleep(2)
                return t
        except Exception as e:
            print("Ошибка перевода", how, e)
    return None

# Сообщения, которые не удалось перевести, не уходят без перевода: ждут следующего запуска
PENDING_FILE = "pending.json"

def load_pending():
    try:
        return json.load(open(PENDING_FILE, encoding="utf-8"))
    except Exception:
        return []

def save_pending(items):
    if DRY_RUN:
        return
    json.dump(items, open(PENDING_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def send_tr(msg, src, link=""):
    """Отправить сообщение с русским переводом src. Если перевод не получился — отложить.
    Возвращает перевод ("" — перевод не нужен или отложено)."""
    tr = ru(src)
    if tr is None:
        print("Перевод не получился, сообщение отложено до следующего запуска")
        items = load_pending()
        items.append({"msg": msg, "src": src, "link": link, "at": time.time()})
        save_pending(items)
        return ""
    send((msg + (f"\n\n🇷🇺 ПЕРЕВОД:\n{tr}" if tr else "") + (f"\n\n{link}" if link else ""))[:4000])
    return tr

def flush_pending():
    """Досылаем отложенные сообщения; если перевода нет больше двух суток — шлём как есть."""
    items = load_pending()
    if not items:
        return
    keep = []
    for it in items:
        tr = ru(it["src"])
        if tr is None and time.time() - it.get("at", 0) < 2 * 86400:
            keep.append(it)
            continue
        note = f"\n\n🇷🇺 ПЕРЕВОД:\n{tr}" if tr else "\n\n🇷🇺 Перевод не получился."
        send((it["msg"] + note + (f"\n\n{it['link']}" if it.get("link") else ""))[:4000])
    save_pending(keep)
    print("Отложенные сообщения: отправлено", len(items) - len(keep), "ждут", len(keep))

def send(text):
    if DRY_RUN:
        print("\n----- [в Telegram ушло бы] -----\n" + text + "\n")
        return
    data = urllib.parse.urlencode({"chat_id": CHAT, "text": text,
                                   "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen("https://api.telegram.org/bot%s/sendMessage" % TOKEN,
                           data, timeout=30)

# ---- ПОЧТА: письма от площадок ----
MAIL_USER = os.environ.get("GMAIL_USER", "")
MAIL_PASS = os.environ.get("GMAIL_PASS", "").replace(" ", "")
MAIL_SITES = {"airgigs.com": "AirGigs", "fiverr.com": "Fiverr",
              "cafeohouse@gmail.com": "Cafe au Label (Токио)",
              "dublinstudiohub.com": "Dublin Studio Hub",
              "supremetracks.com": "Supreme Tracks",
              "nashvilledemofactory@gmail.com": "Nashville Demo Factory",
              "selsyncsound.com": "Sel Sync Sound",
              "onlinerecordingstudio.com": "Online Recording Studio",
              "musicnotationhub.com": "Music Notation Hub (Канада)",
              "sjw5911@naver.com": "Tobi Studio (Корея)",
              "taguchimusic.com": "TAGUCHI (Япония)",
              "jonrezin.com": "Jon Rezin (США)",
              "dan.pandaproductions@gmail.com": "Panda Productions (Нашвилл)",
              "backwoodsrecordingstudio.com": "Backwoods Recording Studio (Нашвилл)",
              "gcmusic111@gmail.com": "GC Music (Нашвилл)",
              "therecordshop1@gmail.com": "The Record Shop (Нашвилл)",
              "mky22mky22@gmail.com": "Yu Project (Япония)",
              "kimcopelandproductions.com": "Kim Copeland Productions (Нашвилл)",
              "josquindespres@cox.net": "Track Star Studios (Калифорния)",
              "simonreidmusic.com": "Simon Reid Music (Нашвилл)",
              "kiesemusic.de": "KieseMusic (Германия)",
              "newettstudios.com": "Newett Music Studios (Филадельфия)",
                   "soundshed.com.au": "Soundshed (Австралия)",
                   "g7studio.de": "G7 Studio (Берлин)",
                   "tonstudiopark.de": "Studio Park (Штутгарт)",
                   "soundandgroove.de": "Sound And Groove (Нюрнберг)",
                   "todmoses@msn.com": "Boarding Gate Studio (США)",
                   "rockgardenstudio@gmail.com": "Rock Garden Studio (США)",
                   "burncounty.com": "Ty Weathers / Burn County (США)",
                   "lukemunnsmusic.com": "Luke Munns Music (Австралия)",
                   "ximountainstudios.at": "Xi Mountain Studios (Австрия)",
                   "bandrecording.at": "Band Recording Wien (Австрия)",
                   "billsathrum.com": "Bill Sathrum / High Edge (Австрия)",
                   "musikandfilm.com": "Musik and Film Productions (Нашвилл)",
                   "jamboxstudios@gmail.com": "JAMBOX Studios (Нью-Йорк)",
                   "octavestudio-sa.com": "Octave Studio (Эр-Рияд)",
                   "soundrise-records.ru": "Soundrise Records (Москва)",
                   "solfegemusic-uae.com": "Solfege Music (ОАЭ)",
                   "marburg-records.de": "Marburg Records",
                   "wavestudiohamburg.com": "Wave Studio Hamburg",
                   "jb-tonstudio.de": "JB Tonstudio",
                   "studio-nord.net": "Studio Nord (Бремен)",
                   "igortsuman953@gmail.com": "Igor Tsuman (ITs Studio)",
                   "ArturMkrtchyan01@gmail.com": "Allgorhythm Records (Ереван)",
                   "vahagnstepanyan.com": "Vahagn Stepanyan Studios (Армения)",
                   "bahcekat.com": "Bahçekat Müzik (Стамбул)",
                   "imakemusic.co": "imakemusic, Tomasz Kruszewski (Варшава)",
                   "songproduzent.de": "Songproduzent.de",
                   "tonhoehle@web.de": "Tonhöhle (Heiko Mürkens)",
                   "tonquelle-selters.de": "Tonquelle Selters",
                   "offbeat-studio.at": "OffBeat Tonstudio (Австрия)",
                   "studio5b.fr": "Studio 5B (Тулуза)",
                   "studiocompresso.com": "Studiocompresso (Рим)",
                   "21vstudio.com": "21vStudio (Тур)",
                   "waveroot.com": "Waveroot (Ливан)", "peter@thefarm-music.com": "The Farm Music (Дания)", "dearworldstudio.nl": "Dearworld (НЛ)", "aladidstudios.com": "Aladid (Испания)", "hellsoundrecords.com": "Hell Sound (Колумбия)", "mteestudios.com": "Mtee Studios", "audiolineastudio@gmail.com": "Audio Linea", "contact.studiovova@gmail.com": "Studio Vova",
                   "mattgreger-studio.de": "Matt Greger (DE)", "musikdesign.at": "musikdesign (Вена)", "hayknavasardyan@mail.ru": "H&A Records (Армения)", "staticstudio.com": "Static Studios (Амман)",
                   "hirtemusic.com": "Hirte Music", "pianologstudio.com": "Pianolog (Корея)", "xl-studio.fr": "XL Studio (Франция)", "aprodagence@gmail.com": "A-Prod (Франция)", "shamanstudio.com": "Shaman Studio (Бордо)", "s-spaceship.com": "Spaceship (Ташкент)", "platinumstudioby@gmail.com": "Platinum Records (Минск)", "vibe.musicspace@gmail.com": "Vibe Studio (Минск)", "foxxstudios.office@gmail.com": "Foxxstudios (Киев)", "timbremer.de": "Tim Bremer (Дюссельдорф)", "aidabrandesmusic.com": "Aida Brandes-Hargrove (Нью-Йорк)", "curleylambmusic@gmail.com": "Ria Curley (Нью-Йорк)", "chenxipan.music@gmail.com": "Chenxi Pan (Нью-Йорк)", "ilcantierelab.it": "Il Cantiere / Luigi Russo (Италия)", "simonmf2001@outlook.com": "Simón Martínez (США)", "mhstudiosllc@gmail.com": "MH Studios / Marcus Haney (США)", "gprecordingstudio.com": "Midi Magic / Gerry Peters (Нашвилл)", "shiftedrecording.com": "Shifted Recording (Бруклин)", "musicgoalsnyc.com": "Music Goals NYC (Нью-Йорк)", "sarahpowermusic.com": "Sarah Power (Дублин)", "krmusicstudio.com": "KR Music Studio / Kenny Keys (Атланта)", "megella.net": "Meg Ella (Лондон)", "anna.rebecka@gmail.com": "Rebecka Larsdotter (Лос-Анджелес)", "technocinema.com": "Danny Burns / Techno Cinema (США)", "emilymargaretkim@gmail.com": "Emily Margaret Kim (Нью-Йорк)", "jennirudolph.com": "Jenni Rudolph (Калифорния)", "ddomeproductions.com": "Day Tai / d dome (Гонконг)", "parklandmusic.com.hk": "Parkland Music (Гонконг)", "zendyll.com": "Zendyll (Сингапур)", "redlightstudio.red": "Redlight Studio / Red Liu (Шанхай)", "damien.chierici@gmail.com": "Damien Chierici (Бельгия)", "peter-rahe.com": "Peter Rahe (Берлин)", "acousticrecords.ru": "Acoustic Records (Москва)", "Vastmanors@gmail.com": "Vast Manor (Дубай)", "blackkeystudios.com": "Black Key Studios (Сеул)", "info@rachaelschroeder.com": "Rachael Schroeder (Ванкувер)", "yuhkikurihara@gmail.com": "Yuhki Kurihara (Токио)", "Aj.aljubair@gmail.com": "Abdulrahman Aljubair (Эр-Рияд)", "peeken03@gmail.com": "Peeken (Стокгольм)", "antonmikhailov.p@gmail.com": "Anton Mikhailov (Тбилиси)", "we-make-music.com": "Emile Bode (Роттердам)", "jorgeavendano.com": "Jorge Avendaño (Мексика)", "gregagar@hotmail.com": "Greg Agar (Австралия)", "patricioamaro.com": "Patricio Amaro (Мексика)", "bvmusic.com.ar": "Beto Vilchez BVMusic (Аргентина)"}

def hdr(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""

def body_text(msg):
    part = None
    for p in msg.walk():
        if p.get_content_type() == "text/plain":
            part = p
            break
    if part is None:
        for p in msg.walk():
            if p.get_content_type() == "text/html":
                part = p
                break
    if part is None:
        return ""
    raw = part.get_payload(decode=True) or b""
    txt = raw.decode(part.get_content_charset() or "utf-8", "replace")
    return clean(txt)

# Рекламные рассылки площадок (Fiverr шлёт рекламу с announce.fiverr.com).
# Важно: уведомления о сообщениях и заказах Fiverr приходят с noreply@e.fiverr.com — это НЕ реклама.
MAIL_PROMO_FROM_RE = re.compile(r"@(?:announce|news|newsletter|marketing|promo|offers?)\.(?:fiverr|airgigs)\.com")
# Письма площадок, которые касаются клиента: сообщение, заказ, отзыв, предложение
MAIL_CLIENT_SUBJ_RE = re.compile(r"messag|order|review|offer|request|hired?\b|\btip\b|deliver|complet|brief|quote|"
                                 r"invit|inquir|enquir|сообщени|заказ|отзыв|предложени", re.I)
# Роботы и автоответы: не ответы людей
MAIL_ROBOT_FROM_RE = re.compile(r"no-?reply|do-?not-?reply|mailer-daemon|postmaster|notifications?@|bounce", re.I)
MAIL_AUTO_SUBJ_RE = re.compile(r"automatic reply|auto(?:matic)?[- ]?reply|autoreply|out of (?:the )?office|"
                               r"undeliver|delivery status|не доставлено|автоответ|abwesenheit|r[ée]ponse automatique|"
                               r"respuesta autom|risposta automatica|autosvar", re.I)
# Где в ответе начинается цитата моего письма
MAIL_QUOTE_RE = re.compile(r"\bOn .{5,120}? wrote:|\bAm .{5,80}? schrieb|\bLe .{5,80}? a écrit|\bEl .{5,80}? escribió|"
                           r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}.{0,60}?<[^>]+@[^>]+>|-{3,}\s*Original Message|"
                           r"\bFrom:\s.{3,120}?\bSent:|\bВ .{3,80}? пишет:|\bОт:\s|________________")

def mail_all_box(m):
    """Папка «Вся почта» (её имя зависит от языка Gmail, ищем по флагу \\All)."""
    typ, boxes = m.list()
    for b in boxes or []:
        line = b.decode("utf-8", "replace")
        if "\\All" in line:
            mm = re.search(r'"([^"]+)"\s*$', line) or re.search(r"(\S+)\s*$", line)
            return '"%s"' % mm.group(1).strip('"')
    return '"[Gmail]/All Mail"'

def mail_raw(m, q, *extra):
    typ, data = m.search(None, *extra, "X-GM-RAW", '"%s"' % q)
    return data[0].split() if data and data[0] else []

def short_reply(txt):
    """Текст ответа без процитированного моего письма."""
    mm = MAIL_QUOTE_RE.search(txt)
    if mm and mm.start() > 20:
        txt = txt[:mm.start()]
    return txt.strip()

def fiverr_text(subj, txt):
    """Из уведомления Fiverr берём само сообщение клиента или суть заказа."""
    mm = re.search(r"(\S+) (?:messaged you|left you messages?[^:]*):\s*(.+?)(?:Go to your inbox|\[View link|View message|$)", txt)
    if mm:
        return "%s пишет: %s" % (mm.group(1), mm.group(2).strip())
    mm = re.search(r"Hi [^,]{1,40},\s*(.+?)(?:twitter facebook|This email was intended|$)", txt)
    return (mm.group(1) if mm else txt).strip()

def check_mail(seen, quiet):
    """Новые письма, важные для работы: [(вид, кто, тема, текст)].
    вид = "site" (сообщение/заказ на Fiverr или AirGigs) или "reply" (ответ человека, которому писал Сергей).
    В лог (он публичный) пишем только счётчики, без адресов и тем."""
    out = []
    if not MAIL_USER or not MAIL_PASS:
        return out, False
    me = MAIL_USER.lower()
    m = imaplib.IMAP4_SSL("imap.gmail.com")
    m.login(MAIL_USER, MAIL_PASS)
    m.select(mail_all_box(m), readonly=True)
    nums = mail_raw(m, "in:inbox newer_than:2d -category:promotions -category:social")
    stat = {}
    def note(k):
        stat[k] = stat.get(k, 0) + 1
    for num in nums[-60:]:
        typ, d = m.fetch(num, "(X-GM-THRID BODY.PEEK[])")
        head = d[0][0].decode("utf-8", "replace")
        thr = re.search(r"X-GM-THRID (\d+)", head)
        msg = email.message_from_bytes(d[0][1])
        mid = "mail:" + (msg.get("Message-ID") or num.decode())
        if mid in seen and not DRY_RUN:
            continue
        seen.add(mid)
        name, addr = email.utils.parseaddr(msg.get("From") or "")
        addr = addr.lower()
        subj = hdr(msg.get("Subject"))
        if not addr or addr == me:
            note("моё"); continue
        site = next((n for k, n in MAIL_SITES.items() if k.lower() in addr), "")
        domain = addr.split("@")[-1]
        if domain.endswith(("fiverr.com", "airgigs.com")):
            if MAIL_PROMO_FROM_RE.search(addr) or not MAIL_CLIENT_SUBJ_RE.search(subj):
                note("площадка: не про клиента"); continue
            note("площадка: клиент")
            txt = body_text(msg)
            if "fiverr" in domain:
                txt = fiverr_text(subj, txt)
            if not quiet:
                out.append(("site", "Fiverr" if "fiverr" in domain else "AirGigs", subj, txt[:700]))
            continue
        auto = (msg.get("Auto-Submitted") or "no").lower() != "no" or msg.get("X-Autoreply") or MAIL_AUTO_SUBJ_RE.search(subj)
        if MAIL_ROBOT_FROM_RE.search(addr) or auto:
            note("робот / автоответ"); continue
        # Ответ на рассылку: адресат из списка, или я сам когда-то писал на этот адрес, или в этой переписке есть моё письмо
        is_reply = bool(site) or bool(mail_raw(m, "in:sent to:%s" % addr)) or \
            bool(thr and mail_raw(m, "in:sent", "X-GM-THRID", thr.group(1)))
        if not is_reply:
            note("не ответ на рассылку"); continue
        note("ответ на рассылку")
        if not quiet:
            who = site or (hdr(name) + " <" + addr + ">" if name else addr)
            out.append(("reply", who, subj, short_reply(body_text(msg))[:900]))
    m.logout()
    print("Почта за 2 дня:", len(nums), "писем;", ", ".join("%s: %d" % kv for kv in sorted(stat.items())) or "нового нет")
    return out, True

# ---- НОВОСТИ ДЛЯ СЕССИОННОГО ГИТАРИСТА: раз в день, утром по Алматы ----
NEWS_FEEDS = [
    ("Gearnews", "https://www.gearnews.com/feed/"),
    ("MusicRadar", "https://www.musicradar.com/feeds.xml"),
    ("Guitar World", "https://www.guitarworld.com/feeds.xml"),
    ("Guitar Player", "https://www.guitarplayer.com/feeds.xml"),
    ("Premier Guitar", "https://www.premierguitar.com/feeds/feed.rss"),
    ("Guitar.com", "https://guitar.com/feed/"),
    ("MusicTech", "https://musictech.com/feed/"),
    ("Music Business Worldwide", "https://www.musicbusinessworldwide.com/feed/"),
]
NEWS_MAX = 4            # новостей в одной утренней подборке
NEWS_TODAY_FILE = "news_today.json"   # сегодняшняя подборка для подробного пересказа
NEWS_MAX_DAYS = 3
NEWS_HOUR = 7           # не раньше 7 утра по Алматы
ALMATY = 5 * 3600
# Про работу сессионного гитариста: запись, удалёнка, студия, звук гитары в компьютере, ИИ-музыка
NEWS_PRO_RE = re.compile(r"session (?:guitar|musician|player)|sessionman|\brecording\b|\brecord (?:guitars?|parts?|tracks?|at home|remotely)|home studio|\bstudio\b|"
                         r"audio interface|\binterface\b|\bplug-?ins?\b|amp (?:sim|modell?er|modell?ing|capture)|modell?er|"
                         r"\bcapture\b|impulse response|\bIRs?\b|\bDI\b|re-?amp|\bdaw\b|cubase|logic pro|ableton|pro tools|"
                         r"neural dsp|quad cortex|kemper|helix|fractal|tonex|tone ?x\b|neural amp modeler|\bnam\b|"
                         r"microphone|\bmics?\b|fiverr|airgigs|soundbetter|remote|royalt|\bsuno\b|\budio\b|ai music|"
                         r"ai-generated|generative ai|musicians? union", re.I)
# Новинка гитарного железа тоже интересна
NEWS_GEAR_RE = re.compile(r"\b(?:launch|launches|unveil|unveils|announce[sd]?|introduce[sd]?|debut|new|release[sd]?)\b.{0,60}"
                          r"\b(?:guitar|pedal|amp|amplifier|acoustic|nylon|classical|strings|pickups?|multi-?effects?)", re.I)
# Не надо: скидки, рейтинги «лучшее», уроки, светская хроника
NEWS_SKIP_RE = re.compile(r"\bdeals? (?:of|on|for|alert)\b|\bdeal:|\bsale\b|save \$|\$\d+ off|% off|price drop|discount|black friday|cyber monday|"
                          r"prime day|\bbest\b|\bvs\.?\b|gift guide|lesson|how to play|chords?\b|tab\b|quiz|"
                          r"\bdies\b|\bdead at\b|passed away|tribute|setlist|tour dates|reunion|"
                          r"\bpodcast\b|competition|win an?\b|giveaway|sponsored", re.I)

def news_items(name, url):
    """[(id, заголовок, описание, ссылка, возраст в днях)] из RSS/Atom."""
    root = ET.fromstring(get(url))
    out = []
    items = root.findall(".//item") or root.findall(A + "entry")
    for it in items[:40]:
        title = clean(it.findtext("title") or it.findtext(A + "title") or "")
        link = (it.findtext("link") or "").strip()
        if not link:
            lk = it.find(A + "link")
            link = lk.get("href") if lk is not None else ""
        desc = clean(it.findtext("description") or it.findtext(A + "summary") or "")
        desc = re.sub(r"The post .{0,200} appeared first on .*$", "", desc).strip()
        ds = it.findtext("pubDate") or it.findtext(A + "published") or it.findtext(A + "updated") or ""
        age = None
        try:
            t = email.utils.parsedate_to_datetime(ds).timestamp() if "," in ds else \
                time.mktime(time.strptime(ds[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
            age = max(0, int((time.time() - t) // 86400))
        except Exception:
            pass
        gid = (it.findtext("guid") or it.findtext(A + "id") or link).strip()
        if title and link:
            out.append(("news:" + gid[-200:], title, desc, link, age))
    return out

def news_score(title, desc, link=""):
    t = title + " " + desc
    if NEWS_SKIP_RE.search(title) or re.search(r"/artists?/|/interviews?/|/lessons?/|/deals?/|/buying-guide", link):
        return 0
    s = 0
    if NEWS_PRO_RE.search(title):
        s += 3
    elif NEWS_PRO_RE.search(desc):
        s += 1
    if NEWS_GEAR_RE.search(t):
        s += 2
    if re.search(r"guitar", t, re.I):
        s += 1
    return s

def news_digest(seen, quiet):
    """Утренняя подборка: (текст для Telegram или "", id новостей, которые вошли)."""
    cand = []
    for name, url in NEWS_FEEDS:
        try:
            items = news_items(name, url)
        except Exception as e:
            print("Новости: ошибка", name, e)
            continue
        good = 0
        for nid, title, desc, link, age in items:
            if nid in seen and not DRY_RUN:
                continue
            if age is not None and age > NEWS_MAX_DAYS:
                continue
            sc = news_score(title, desc, link)
            if sc >= 3:
                good += 1
                cand.append((sc, -(age or 0), name, nid, title, desc, link))
        print("Новости:", name, "записей", len(items), "подходит", good)
        time.sleep(1)
    if quiet:
        return "", [], []
    cand.sort(reverse=True)
    picked, per_src = [], {}
    for sc, _, name, nid, title, desc, link in cand:
        if per_src.get(name, 0) >= 2:
            continue
        picked.append((name, nid, title, desc, link))
        per_src[name] = per_src.get(name, 0) + 1
        if len(picked) >= NEWS_MAX:
            break
    parts, ids, items = [], [], []
    for name, nid, title, desc, link in picked:
        rt = title if is_russian(title) else ru(title)
        rd = desc[:600] if is_russian(desc) else (ru(desc[:600]) if desc else "")
        if rt is None or rd is None:
            print("Новости: перевод не получился, новость отложена:", title[:60])
            continue
        parts.append("%d. %s\n%s\n%s: %s" % (len(parts) + 1, rt, rd, name, link))
        ids.append(nid)
        items.append({"source": name, "title": title, "title_ru": rt, "link": link})
    if not parts:
        return "", [], []
    day = time.strftime("%d.%m", time.gmtime(time.time() + ALMATY))
    return ("📰 Новости для сессионного гитариста, " + day + "\n\n" + "\n\n".join(parts))[:4000], ids, items

# ---- AIRGIGS: доска проектов «Artists Wanted», категория Guitar (открыта без входа) ----
AG_BASE = "https://www.airgigs.com"
AG_MAX_DAYS = 3        # проекты старше стольки дней не присылаем: отклик на AirGigs стоит кредитов, на старые заказы он почти не окупается
AG_PAGES = 3          # сколько страниц категории Guitar смотреть (пока там всего 5 проектов)
# Не наше: уроки, расшифровка нот, набор в группу, работа без оплаты
AG_SKIP_TITLE_RE = re.compile(r"transcri|sheet music|\btabs?\b|tablature|lead sheet|\blessons?\b")
AG_SKIP_RE = re.compile(r"\blessons?\b|\bteach|\btutor|"
                        r"join (?:my|our|a) band|band member|cover band|wedding|audition|"
                        r"\bunpaid\b|no budget|for exposure|rev(?:enue)?[- ]share|royalt(?:y|ies) only|"
                        r"\bfree\b.{0,20}\b(?:collab|project)")

def ag_allowed():
    """Уважаем robots.txt: если сайт запретил роботам доску, не читаем."""
    try:
        import urllib.robotparser
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(get(AG_BASE + "/robots.txt").decode("utf-8", "replace").splitlines())
        return rp.can_fetch("*", AG_BASE + "/job_board?page=1")
    except Exception as e:
        print("AirGigs robots.txt не прочитан, продолжаю:", e)
        return True

AG_GUITAR_CAT = "44"   # категория «Guitar» (галочка слева на доске проектов)

def ag_list(page):
    """Проекты категории Guitar, как при нажатии галочки на сайте: [(id, заголовок)]."""
    data = urllib.parse.urlencode({"catIds[]": AG_GUITAR_CAT, "page": page}).encode()
    req = urllib.request.Request(AG_BASE + "/filter_jobs.php", data=data, headers={
        **UA, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    return [(i, clean(t)) for i, t in re.findall(
        r"job/(\d+)'>([^<]*)</a></h4>", html)]

def ag_job(jid):
    """Полный проект: (заголовок, жанры, описание)."""
    html = get(f"{AG_BASE}/job/{jid}").decode("utf-8", "replace")
    m = re.search(r"Posted On\s*<span>([^<]+)</span>", html)
    posted = m.group(1).strip() if m else ""
    m = re.search(r'<h2 style="word-wrap: break-word;">(.*?)</h2>', html, re.S)
    title = clean(m.group(1)) if m else ""
    m = re.search(r'<p class="item_label">(.*?)</p>', html, re.S)
    genres = ", ".join(clean(x) for x in re.findall(r"<small[^>]*>(.*?)</small>", m.group(1), re.S)) if m else ""
    m = re.search(r'id="description"[^>]*>(.*?)id="audio_play"', html, re.S)
    body = m.group(1).replace("<br>", " ").replace("<br/>", " ") if m else ""
    body = re.sub(r"</div>\s*<div class=\"tab-block\".*$", " ", body, flags=re.S)
    body = html_mod.unescape(clean(body))
    body = re.sub(r"https?://\S+", "", body)                       # ссылки на YouTube и диски не нужны в тексте
    body = re.sub(r"Read (?:More|Less)|prop-read-(?:more|less)|<div class=\"tab-block\"", " ", body)
    body = re.sub(r"\s+", " ", body).strip()
    if title and body.startswith(title):
        body = body[len(title):].strip()
    return title, genres, body, posted

def ag_age_days(posted):
    """Сколько дней назад опубликован проект (None, если дату не удалось прочитать)."""
    try:
        d = time.strptime(posted, "%b %d, %Y")
        return int((time.time() - time.mktime(d)) // 86400)
    except Exception:
        return None

def ag_why_not(title, body):
    t = (title + " " + body).lower()
    m = AG_SKIP_TITLE_RE.search(title.lower()) or AG_SKIP_RE.search(t)
    if m:
        return "мусор: " + m.group(0)
    return ""

# ---- KWORK: биржа проектов, рубрика «Музыка и песни» (30 бесплатных откликов в месяц) ----
KWORK_CATS = ["23"]          # 23 = Музыка и песни
KWORK_PAGES = 3
KWORK_MAX_DAYS = 3
# Рубрика уже музыкальная, поэтому берём всё, кроме явно чужого: генерация в нейросетях, только текст, озвучка, уроки
KW_SKIP_RE = re.compile(r"suno|udio|нейросет|сгенерир|нагенерир|\bии[- ]|только текст|текст(?:а)? (?:песни|для песни)|"
                        r"\bстих|озвуч|диктор|\bурок|обучени|научить|репетитор")

def kwork_list(cat, page):
    data = urllib.parse.urlencode({"c": cat, "page": page}).encode()
    req = urllib.request.Request("https://kwork.ru/projects", data=data, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
        "X-Requested-With": "XMLHttpRequest", "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8")).get("data", {}).get("wants") or []

def kwork_age_days(w):
    try:
        t = time.mktime(time.strptime(w.get("date_create", "")[:19], "%Y-%m-%d %H:%M:%S"))
        return max(0, int((time.time() - t) // 86400))
    except Exception:
        return None

def kwork_why_not(w):
    t = (w.get("name", "") + " " + w.get("description", "")).lower()
    m = KW_SKIP_RE.search(t)
    if m:
        return "не наше: " + m.group(0)
    age = kwork_age_days(w)
    if age is not None and age > KWORK_MAX_DAYS:
        return "старый: %d дн." % age
    return ""

def kwork_check(seen, quiet):
    out = []
    for cat in KWORK_CATS:
        for page in range(1, KWORK_PAGES + 1):
            wants = kwork_list(cat, page)
            if not wants:
                break
            for w in wants:
                pid = "kw:%s" % w["id"]
                why = kwork_why_not(w)
                print("Kwork", w["id"], w.get("name", "")[:50], "->", why or "ОК")
                if pid in seen and not DRY_RUN:
                    continue
                seen.add(pid)
                if quiet or why:
                    continue
                price = w.get("priceLimit") or ""
                price = ("до %s ₽" % price.split(".")[0]) if price else ""
                offers = w.get("kwork_count")
                info = " · ".join(x for x in [price, ("предложений уже: %s" % offers) if offers is not None else ""] if x)
                body = (info + "\n\n" if info else "") + clean(w.get("description", ""))[:600]
                out.append(("Kwork", w.get("name", ""), body, "https://kwork.ru/projects/%s" % w["id"]))
            time.sleep(2)
    return out

# ---- FREELANCEHUNT: сайт закрыт для серверов GitHub, поэтому читаем их открытый канал
# @FreelancehuntProjects с поиском по рубрике (веб-версия t.me/s/... с ?q=) ----
FH_TAGS = ["#музыка"]
FH_MAX_DAYS = 4
FH_SKIP_RE = re.compile(r"suno|udio|нейросет|\bші\b|\bai\b|\bии\b|згенер|сгенер|озвуч|диктор|подкаст|"
                        r"\bурок|навчан|обучени|репетитор|викладач|преподава|вокалістк|вокалистк|"
                        r"налашту|настро[йи]|монтаж відео|монтаж видео", re.I)

FH_NO_AI_RE = re.compile(r"(?:без|не|ні|no|not|without|заборонен\w*|запрещен\w*)\s+(?:\S+\s+){0,2}?"
                         r"(?:ші|ии|ai|нейрос\w*|suno|udio|генерац\w*)", re.I)

def fh_posts(tag):
    """Посты канала Freelancehunt по хештегу: (id, текст, ссылка на проект, возраст в днях)."""
    html = get("https://t.me/s/FreelancehuntProjects?q=" + urllib.parse.quote(tag)).decode("utf-8", "replace")
    out = []
    for part in html.split('data-post="')[1:]:
        post = part[:part.index('"')]
        m = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', part, re.S)
        if not m:
            continue
        raw = m.group(1)
        txt = clean(raw.replace("<br/>", " ").replace("<br>", " "))
        lm = re.search(r'href="(https://freelancehunt\.com/project/[^"?#]+)', raw) or \
             re.search(r'href="(https://freelancehunt\.com/project/[^"?#]+)', part)
        link = lm.group(1) if lm else "https://t.me/" + post
        dm = re.search(r'<time[^>]*datetime="([^"]+)"', part)
        age = None
        if dm:
            try:
                t = time.mktime(time.strptime(dm.group(1)[:19], "%Y-%m-%dT%H:%M:%S")) - time.timezone
                age = max(0, int((time.time() - t) // 86400))
            except Exception:
                pass
        out.append(("fh:" + post, txt, link, age))
    return out

def fh_check(seen, quiet):
    out = []
    for tag in FH_TAGS:
        posts = fh_posts(tag)
        print("Freelancehunt", tag, "постов:", len(posts))
        for pid, txt, link, age in posts:
            why = ""
            # «без ИИ», «не ШІ», «no AI» — это запрет нейросетей, такой заказ нам как раз подходит
            t2 = FH_NO_AI_RE.sub(" ", txt)
            if FH_SKIP_RE.search(t2):
                why = "не наше: " + FH_SKIP_RE.search(t2).group(0)
            elif onsite(t2.lower()):
                why = "живое выступление на месте: " + onsite(t2.lower())
            elif age is not None and age > FH_MAX_DAYS:
                why = "старый: %d дн." % age
            print("Freelancehunt", pid, txt[:60], "->", why or "ОК")
            if pid in seen and not DRY_RUN:
                continue
            seen.add(pid)
            if quiet or why:
                continue
            out.append(("Freelancehunt", "", txt[:500], link))
    return out

# ---- JAMHUB.KZ: доска музыкантов Казахстана. Берём только объявления, где нужна гитара
# и есть признаки работы (запись, студия, оплата), а не набор в любительскую группу ----
JH_MONTHS = {"января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6, "июля": 7,
             "августа": 8, "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12}
JH_MAX_DAYS = 7
JH_WORK_RE = re.compile(r"запис|студи|сессион|аранжир|композит|оплат|гонорар|платн|коммерч|за деньги|"
                        r"корпоратив|свадьб|ресторан|банкет", re.I)

def jh_posts():
    html = get("https://jamhub.kz/bands").decode("utf-8", "replace")
    out, done = [], set()
    for part in html.split('href="/bands/')[1:]:
        slug = part[:part.index('"')]
        if slug in done or slug.startswith(("v-", "?")) or "/" in slug:
            continue
        chunk = part[:4000]
        h = re.search(r"<h3[^>]*>(.*?)</h3>", chunk, re.S)
        if not h:
            continue
        done.add(slug)
        title = clean(h.group(1))
        texts = [clean(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", chunk, re.S)]
        body = " · ".join(x for x in texts if x)
        age = None
        dm = re.search(r"(\d{1,2}) (" + "|".join(JH_MONTHS) + r") (\d{4})", body)
        if dm:
            t = time.mktime((int(dm.group(3)), JH_MONTHS[dm.group(2)], int(dm.group(1)), 12, 0, 0, 0, 0, -1))
            age = max(0, int((time.time() - t) // 86400))
        out.append(("jh:" + slug, title, body, "https://jamhub.kz/bands/" + slug, age))
    return out

def jh_check(seen, quiet):
    out = []
    posts = jh_posts()
    print("JamHub объявлений:", len(posts))
    for pid, title, body, link, age in posts:
        t = (title + " " + body).lower()
        why = ""
        if "гитар" not in t:
            why = "нет гитары"
        elif onsite(t):
            why = "живое выступление на месте: " + onsite(t)
        elif not JH_WORK_RE.search(t):
            why = "любительская группа"
        elif age is not None and age > JH_MAX_DAYS:
            why = "старое: %d дн." % age
        print("JamHub", pid, title[:50], "->", why or "ОК")
        if pid in seen and not DRY_RUN:
            continue
        seen.add(pid)
        if quiet or why:
            continue
        out.append(("JamHub.kz", title, body[:500], link))
    return out

# ---- FREELANCER.COM: открытый поиск проектов (6 бесплатных откликов в месяц) ----
FL_QUERIES = ["guitar", "guitarist"]
FL_MAX_DAYS = 3
FL_SKIP_RE = re.compile(r"\blessons?\b|\bteach|\btutor|\bpaint|airbrush|luthier|repair|setup|physical artist|"
                        r"\bpickups?\b|\bpedal|\bamp\b|\bfor sale\b|\bbuy\b|logo|\bunpaid\b|no budget")
FL_REC_RE = re.compile(r"record|track|song|demo|produc|session|solo|arrang|stem|remote|album|\bep\b|melod|riff|"
                       r"acoustic|electric|backing|cover", re.I)

def fl_check(seen, quiet):
    out = []
    for q in FL_QUERIES:
        url = ("https://www.freelancer.com/api/projects/0.1/projects/active/?" + urllib.parse.urlencode(
            {"query": q, "limit": 30, "full_description": "true", "sort_field": "time_updated"}))
        res = json.loads(get(url).decode("utf-8")).get("result", {})
        for p in res.get("projects") or []:
            pid = "fl:%s" % p["id"]
            title = p.get("title") or ""
            desc = clean(p.get("description") or "")
            t = (title + " " + desc).lower()
            age = int((time.time() - (p.get("time_submitted") or time.time())) // 86400)
            why = ""
            if "guitar" not in t:
                why = "нет гитары"
            elif FL_SKIP_RE.search(t):
                why = "не наше: " + FL_SKIP_RE.search(t).group(0)
            elif onsite(t + " " + (p.get("seo_url") or "").lower()):
                why = "живое выступление на месте: " + onsite(t + " " + (p.get("seo_url") or "").lower())
            elif not FL_REC_RE.search(t):
                why = "не про запись"
            elif age > FL_MAX_DAYS:
                why = "старый: %d дн." % age
            print("Freelancer", p["id"], title[:50], "->", why or "ОК")
            if pid in seen and not DRY_RUN:
                continue
            seen.add(pid)
            if quiet or why:
                continue
            b = p.get("budget") or {}
            cur = (p.get("currency") or {}).get("code", "")
            budget = "бюджет %s–%s %s" % (int(b.get("minimum") or 0), int(b.get("maximum") or 0), cur) if b.get("minimum") else ""
            bids = (p.get("bid_stats") or {}).get("bid_count")
            info = " · ".join(x for x in [budget, ("откликов уже: %s" % bids) if bids is not None else ""] if x)
            body = (info + "\n\n" if info else "") + desc[:600]
            out.append(("Freelancer.com", title, body, "https://www.freelancer.com/projects/" + p.get("seo_url", str(p["id"]))))
        time.sleep(2)
    return out

LEADS_FILE = "leads.json"

def save_leads(items):
    """Добавляет новые заказы в leads.json (последние 150). Письма сюда НЕ пишем: репозиторий публичный."""
    try:
        old = json.load(open(LEADS_FILE, encoding="utf-8"))
    except Exception:
        old = []
    have = {x.get("link") for x in old}
    new = [x for x in items if x["link"] not in have]
    json.dump((new + old)[:150], open(LEADS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=0)

def ag_check(seen, quiet):
    """Новые проекты AirGigs про гитару: [(заголовок, жанры, текст, ссылка)]."""
    out = []
    if not ag_allowed():
        print("AirGigs: robots.txt запрещает, пропускаю")
        return out, False
    items = []
    for p in range(1, AG_PAGES + 1):
        got = ag_list(p)
        if not got:
            break
        items += got
        time.sleep(2)
    fresh = [(i, t) for i, t in items if "ag:" + i not in seen]
    for i, t in fresh:
        seen.add("ag:" + i)
    if quiet:
        return out, True
    for i, t in fresh[:40]:
        try:
            title, genres, body, posted = ag_job(i)
        except Exception as e:
            print("AirGigs проект", i, e)
            continue
        time.sleep(2)
        why = ag_why_not(title or t, body)
        age = ag_age_days(posted)
        if not why and age is not None and age > AG_MAX_DAYS:
            why = f"старый: {age} дн."
        print("AirGigs", i, (title or t)[:50], "->", why or "ОК")
        if not why:
            out.append((title or t, genres, body[:700], f"{AG_BASE}/job/{i}", posted))
    return out, True

def main():
    if not DRY_RUN:
        try:
            flush_pending()
        except Exception as e:
            print("Ошибка отложенных сообщений", e)
    try:
        st = json.load(open(SEEN_FILE, encoding="utf-8"))
    except Exception:
        st = {"ids": [], "err_day": ""}
    first = not st["ids"]
    known = set(st.get("feeds", []))
    seen = set(st["ids"])
    found, ok, fails = [], 0, 0
    report = []
    leads = []
    nowz = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    for key, name, sub in (feeds() if REDDIT_ON else []):
        try:
            posts = reddit_posts(sub)
            ok += 1
        except Exception as e:
            fails += 1
            print("Ошибка", name, e)
            continue
        fkey = "as:" + sub     # новый ключ: в первый раз только запоминаем, чтобы не прислать пачку старого
        quiet = fkey not in known and not DRY_RUN
        known.add(fkey)
        for pid, title, body, link, age in posts:
            reason = why_not(title, body, link, key, age)
            if reason != "нет гитары":
                report.append({"id": pid, "src": name, "title": title[:200],
                               "text": body[:400], "link": link,
                               "ok": reason == "", "why": reason})
            if pid in seen and not DRY_RUN:
                continue
            seen.add(pid)
            if not quiet and reason == "":
                found.append((name, title, body[:300], link))
        print(name, "постов:", len(posts))
        time.sleep(3)

    switches = {"kwork": KWORK_ON, "freelancer": FREELANCER_ON, "freelancehunt": FH_ON, "jamhub": JAMHUB_ON}
    for src, fn, fkey in (("Kwork", kwork_check, "kwork"), ("Freelancer.com", fl_check, "freelancer"),
                          ("Freelancehunt", fh_check, "freelancehunt"), ("JamHub.kz", jh_check, "jamhub")):
        if not switches[fkey]:
            print(src, "выключен")
            continue
        try:
            quiet = fkey not in known and not DRY_RUN
            for item in fn(seen, quiet):
                found.append(item)
            known.add(fkey)
        except Exception as e:
            print("Ошибка", src, e)

    tg_ok = 0
    for ch in TG_CHANNELS:
        try:
            posts = tg_posts(ch)
            tg_ok += 1
        except Exception as e:
            print("Ошибка Telegram", ch, e)
            continue
        quiet = ("tg:" + ch) not in known and not DRY_RUN
        known.add("tg:" + ch)
        for pid, txt, link in posts:
            if pid in seen and not DRY_RUN:
                continue
            seen.add(pid)
            if not quiet and tg_match(txt):
                found.append(("Telegram @" + ch, "", txt[:500], link))
        print("Канал", ch, "постов:", len(posts))
        time.sleep(3)

    try:
        if not AIRGIGS_BOARD:
            raise StopIteration
        aquiet = "airgigs" not in known
        ag_jobs, ag_on = ag_check(seen, aquiet)
        if ag_on:
            known.add("airgigs")
            if aquiet:
                send("🎯 Подключил доску проектов AirGigs. Буду присылать новые заказы про гитару.")
        for title, genres, body, link, posted in ag_jobs[:10]:
            msg = f"🎯 AirGigs: {title}" + (f"\nОпубликовано: {posted}" if posted else "") + (f"\nЖанры: {genres}" if genres else "") + f"\n\n{body}"
            tr = send_tr(msg, f"{title}\n\n{body}", link)
            leads.append({"src": "AirGigs", "title": title, "body": body[:500], "tr": tr, "link": link, "at": nowz})
    except StopIteration:
        print("Доска AirGigs выключена (AIRGIGS_BOARD = False)")
    except Exception as e:
        print("Ошибка AirGigs", e)
        if st.get("ag_err_day") != time.strftime("%Y-%m-%d"):
            send("⚠️ Не получается прочитать доску AirGigs. Напиши Claude.")
            st["ag_err_day"] = time.strftime("%Y-%m-%d")

    if "v3_intro" not in known and not DRY_RUN:
        send("🎸 Артем обновился.\n\n"
             "Теперь присылаю:\n"
             "• ответы людей, которым ты писал письма, и сообщения/заказы с Fiverr (из почты);\n"
             "• каждое утро до 4 новостей для сессионного гитариста на русском;\n"
             "• заказы только с удалённой записью, где откликаться бесплатно.\n\n"
             "Больше не присылаю: Freelancer.com (там отклики платные), JamHub и московский канал (местные группы), доску AirGigs.")
        known.add("v3_intro")

    # Почта: ответы на рассылку и сообщения/заказы Fiverr. Ключ "mail3": при первом запуске новой версии
    # старые письма только запоминаем, чтобы не прислать пачку уже прочитанного.
    mails = []
    try:
        mquiet = "mail3" not in known and not DRY_RUN
        mails, mail_on = check_mail(seen, mquiet)
        if mail_on and not DRY_RUN:
            known.add("mail3")
    except Exception as e:
        print("Ошибка почты", type(e).__name__)
        if not DRY_RUN and st.get("mail_err_day") != time.strftime("%Y-%m-%d"):
            send("⚠️ Не получается проверить почту Gmail. Напиши Claude.")
            st["mail_err_day"] = time.strftime("%Y-%m-%d")
    for kind, who, subj, txt in mails[:10]:
        if kind == "site":
            head = f"🟢 {who}: {subj}"
        else:
            head = f"📨 Ответ на твоё письмо\nОт: {who}\nТема: {subj}"
        if DRY_RUN:
            print("[почта] ушло бы:", kind, "| длина текста", len(txt))   # лог публичный: без содержимого
            continue
        if is_russian(subj + " " + txt):
            send(f"{head}\n\n{txt}"[:4000])
        else:
            send_tr(f"{head}\n\n{txt}", f"{subj}\n\n{txt}")

    # Новости: одна подборка в день, не раньше NEWS_HOUR утра по Алматы
    almaty_day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + ALMATY))
    almaty_hour = int(time.strftime("%H", time.gmtime(time.time() + ALMATY)))
    if NEWS_ON and (DRY_RUN or (st.get("news_day") != almaty_day and almaty_hour >= NEWS_HOUR)):
        try:
            text, ids, items = news_digest(seen, False)
            if text:
                send(text)
            if text and not DRY_RUN:
                # Для подробного пересказа: Claude по расписанию читает этот файл, пишет пересказ
                # и кладёт его в outbox/ (оттуда он уходит в Telegram).
                json.dump({"day": almaty_day, "items": items}, open(NEWS_TODAY_FILE, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
            if not DRY_RUN:
                seen.update(ids)
                st["news_day"] = almaty_day
        except Exception as e:
            print("Ошибка новостей", e)

    if first and not DRY_RUN:
        send(f"✅ Бот запущен. Слежу за {ok} лентами. Новые посты буду присылать сюда.")
    else:
        if DRY_RUN:
            print("Найдено всего:", len(found), "(в Telegram ушли бы первые 15)")
        for name, title, body, link in found[:15]:
            icon = "💼" if name.startswith(("Kwork", "Freelancer", "Freelancehunt", "JamHub")) else "🎸"
            msg = f"{icon} {name}\n{title}\n\n{body}".replace("\n\n\n", "\n\n")
            if is_russian(title + " " + body):
                tr = ""
                send(f"{msg}\n\n{link}"[:4000])
            else:
                tr = send_tr(msg, f"{title}\n\n{body}", link)
            leads.append({"src": name, "title": title, "body": body, "tr": tr, "link": link, "at": nowz})
        for name, title, body, link in found[15:40]:
            leads.append({"src": name, "title": title, "body": body, "tr": "", "link": link, "at": nowz})

    if DRY_RUN:
        print(f"СУХОЙ ПРОГОН: Reddit-рубрик прочитано {ok}, ошибок {fails}, найдено {len(found)}. Файлы не меняю.")
        return
    save_leads(leads)
    today = time.strftime("%Y-%m-%d")
    if ok == 0:
        print("Reddit не отвечает боту (блокировка серверов GitHub); предупреждение в Telegram отключено по просьбе Сергея")

    # Отчёт для Claude: все посты про гитару из последних лент и решение бота
    try:
        old = json.load(open(REPORT_FILE, encoding="utf-8"))
    except Exception:
        old = []
    ids = {r["id"] for r in report}
    report = (report + [r for r in old if r["id"] not in ids])[:300]
    json.dump(report, open(REPORT_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    st["feeds"] = sorted(known)
    st["ids"] = list(seen)[-3000:]
    json.dump(st, open(SEEN_FILE, "w", encoding="utf-8"))
    print(f"Лент: {ok}, ошибок: {fails}, каналов: {tg_ok}, найдено: {len(found)}")

# ---- ПОСТЫ ДЛЯ КОММЕНТАРИЕВ (для кармы на Reddit) ----
# Бот ничего не пишет на Reddit. Он только собирает свежие посты в файл,
# а Claude по просьбе Сергея выбирает подходящие и пишет черновики ответов.
COMMENT_SUBS = ["Guitar", "acousticguitar", "classicalguitar"]
COMMENTS_FILE = "comments.json"

def collect_comment_posts():
    posts = {}
    for sort in ("rising", "hot"):
        url = ("https://www.reddit.com/r/" + "+".join(COMMENT_SUBS)
               + "/" + sort + ".json?limit=60&raw_json=1")
        try:
            data = json.loads(get(url))
        except Exception as e:
            print("Ошибка сбора постов", sort, e)
            continue
        for ch in data.get("data", {}).get("children", []):
            d = ch.get("data", {})
            if d.get("stickied") or d.get("over_18") or d.get("locked"):
                continue
            pid = d.get("name")
            posts[pid] = {
                "id": pid,
                "sub": d.get("subreddit"),
                "title": d.get("title", "")[:300],
                "flair": d.get("link_flair_text") or "",
                "text": (d.get("selftext") or "")[:1500],
                "author": d.get("author"),
                "created_utc": d.get("created_utc"),
                "score": d.get("score"),
                "comments": d.get("num_comments"),
                "is_image": bool(d.get("post_hint") == "image" or d.get("is_gallery")),
                "link": "https://www.reddit.com" + d.get("permalink", ""),
                "from": sort,
            }
        time.sleep(5)
    if not posts:
        # запасной путь: RSS (без числа лайков и комментариев)
        for sort in ("rising", "hot"):
            try:
                root = ET.fromstring(get("https://www.reddit.com/r/" + "+".join(COMMENT_SUBS)
                                         + "/" + sort + "/.rss?limit=60"))
            except Exception as e:
                print("Ошибка RSS для комментариев", sort, e)
                continue
            for en in root.findall(A + "entry"):
                pid = en.findtext(A + "id")
                cat = en.find(A + "category")
                posts[pid] = {"id": pid, "sub": cat.get("term") if cat is not None else "",
                              "title": (en.findtext(A + "title") or "")[:300], "flair": "",
                              "text": clean(en.findtext(A + "content"))[:1500],
                              "author": en.findtext(A + "author/" + A + "name"),
                              "created": en.findtext(A + "published"),
                              "created_utc": None, "score": None, "comments": None,
                              "is_image": False, "link": en.find(A + "link").get("href"),
                              "from": sort + "-rss"}
            time.sleep(5)
    if not posts:
        return
    out = sorted(posts.values(), key=lambda x: -(x["created_utc"] or 0))
    json.dump({"updated_utc": int(time.time()), "posts": out},
              open(COMMENTS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Постов для комментариев:", len(out))

# ---- МОЯ АКТИВНОСТЬ НА REDDIT: ответы на мои комментарии и новое в ветках ----
# Читает только публичные RSS-ленты. Ничего не пишет на Reddit.
WATCH_USER = "SergeyCha"         # ник Сергея на Reddit
WATCH_POSTS = ["1xeh5a7"]          # посты, под которыми Сергей ответил: Martin D-28
ACTIVITY_FILE = "activity.json"
ACTIVITY_SEEN = "activity_seen.json"

def feed_entries(url):
    root = ET.fromstring(get(url))
    out = []
    for en in root.findall(A + "entry"):
        lk = en.find(A + "link")
        out.append({"id": en.findtext(A + "id") or "",
                    "title": (en.findtext(A + "title") or "")[:200],
                    "author": (en.findtext(A + "author/" + A + "name") or "").replace("/u/", ""),
                    "text": clean(en.findtext(A + "content"))[:800],
                    "updated": en.findtext(A + "updated") or en.findtext(A + "published") or "",
                    "link": lk.get("href") if lk is not None else ""})
    return out

def watch_activity():
    try:
        seen = json.load(open(ACTIVITY_SEEN, encoding="utf-8"))
    except Exception:
        seen = None
    first = seen is None
    seen = set(seen or [])
    act = {"updated_utc": int(time.time()), "user": WATCH_USER, "user_feed_ok": False,
           "my_comments": [], "replies": [], "threads": {}}
    me = WATCH_USER.lower()
    new_msgs = []

    try:
        mine = feed_entries("https://www.reddit.com/user/" + WATCH_USER + "/comments/.rss?limit=25")
        act["user_feed_ok"] = True
    except Exception as e:
        print("Ошибка ленты пользователя", e)
        mine = []
    act["my_comments"] = mine
    time.sleep(5)

    for c in mine[:6]:
        if not c["link"]:
            continue
        try:
            ents = feed_entries(c["link"].rstrip("/") + "/.rss?limit=50")
        except Exception as e:
            print("Ошибка ветки комментария", e)
            continue
        for r in ents:
            if r["id"] == c["id"] or r["author"].lower() == me:
                continue
            r["reply_to"] = c["id"]
            r["in_post"] = c["title"]
            act["replies"].append(r)
            if r["id"] not in seen:
                seen.add(r["id"])
                new_msgs.append(("Ответ вам", r))
        time.sleep(4)

    for pid in WATCH_POSTS:
        try:
            ents = feed_entries("https://www.reddit.com/comments/" + pid + "/.rss?limit=100&sort=new")
        except Exception as e:
            print("Ошибка ветки поста", pid, e)
            continue
        act["threads"][pid] = ents
        for r in ents[1:]:
            if r["id"] not in seen:
                seen.add(r["id"])
                if r["author"].lower() != me:
                    new_msgs.append(("Новый комментарий в ветке", r))
        time.sleep(4)

    json.dump(act, open(ACTIVITY_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(sorted(seen)[-2000:], open(ACTIVITY_SEEN, "w", encoding="utf-8"))
    if first:
        print("Активность: первый запуск, уведомления пропущены")
        return
    shown = set()
    for kind, r in new_msgs[:8]:
        if r["id"] in shown:
            continue
        shown.add(r["id"])
        send_tr(f"💬 {kind}\n{r['in_post'] or r['title']}\nu/{r['author']}: {r['text']}", r["text"], r["link"])
    print("Активность: новых ответов", len(new_msgs))

main()
if DRY_RUN:
    raise SystemExit(0)
try:
    watch_activity()
except Exception as e:
    print("Ошибка активности", e)
try:
    collect_comment_posts()
except Exception as e:
    print("Ошибка сбора постов", e)
