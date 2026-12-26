from __future__ import annotations

import json
from copy import deepcopy
import math
import sys
import time
import tempfile
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from tkinter import END, BOTH, LEFT, RIGHT, TOP, X, Y, BooleanVar, StringVar, Tk, Toplevel, Canvas, Frame, Label, Button, Entry, Checkbutton, Listbox, messagebox
from tkinter import TclError, ttk
if sys.platform != "win32":
    from ui_compat import Tk, Button, edit_right_to_left, overlay_background, round_corners
from zoneinfo import ZoneInfo
import auto_location
import adhkar
import home_view
import desktop_widget
import salati_windows as desktop
import glass_banner
import reminder_audio

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageOps, ImageTk
except ImportError:  # pragma: no cover - the bundled EXE includes Pillow
    Image = None
    ImageDraw = None
    ImageEnhance = None
    ImageOps = None
    ImageTk = None

try:
    import winsound
except ImportError:
    winsound = getattr(desktop, "Sound", None)


APP_DIR = Path.home() / "AppData" / "Local" / "PrayerDesk" if sys.platform == "win32" else desktop.DATA
SYSTEM_AR, SYSTEM_EN = {"win32": ("ويندوز", "Windows"), "darwin": ("ماك", "macOS")}.get(sys.platform, ("النظام", "system"))
SETTINGS_FILE = APP_DIR / "settings.json"
API_ROOT = "https://api.aladhan.com/v1/timingsByCity"

METHODS = {
    "أم القرى (السعودية)": 4,
    "رابطة العالم الإسلامي": 3,
    "ISNA (أمريكا الشمالية)": 2,
    "الهيئة المصرية العامة للمساحة": 5,
    "جامعة العلوم الإسلامية - كراتشي": 1,
    "منطقة الخليج": 8,
    "لجنة رؤية الهلال": 15,
    "تركيا": 13,
}
METHOD_ALIASES = {
    "Umm Al-Qura (Saudi Arabia)": "أم القرى (السعودية)",
    "Muslim World League": "رابطة العالم الإسلامي",
    "ISNA (North America)": "ISNA (أمريكا الشمالية)",
    "Egyptian General Authority": "الهيئة المصرية العامة للمساحة",
    "University of Islamic Sciences, Karachi": "جامعة العلوم الإسلامية - كراتشي",
    "Gulf Region": "منطقة الخليج",
    "Moonsighting Committee": "لجنة رؤية الهلال",
    "Turkey": "تركيا",
}

import zipfile,unicodedata
from functools import lru_cache

def read_places(key):
    with zipfile.ZipFile(Path(__file__).with_name("places.zip")) as archive:
        return json.loads(archive.read(key))

REVIEW = read_places("review")
REGIONS = read_places("regions")
COUNTRY_OPTIONS = {ar: {"api": en, "code": code} for code, ar, en in read_places("index")}
COUNTRY_BY_API = {v["api"]: k for k,v in COUNTRY_OPTIONS.items()}

def normalized(name):
    return "".join(ch for ch in unicodedata.normalize("NFKD", name.casefold()) if ch.isalnum()).replace("ى","ي").replace("ة","ه").replace("ء","")

@lru_cache(maxsize=5)
def directory(code):
    rows = read_places(code) if code else {}
    cities = {ar: en for en,(ar,point) in rows.items()}
    return cities, rows, [(normalized(ar), normalized(en),ar,en) for ar,en in cities.items()]

def matches(entries, query, arabic):
    q = normalized(query)
    return [a if arabic else e for x,y,a,e in entries if q in x or q in y]

def region_name(code, city, arabic=True):
    name = REGIONS.get(code, {}).get(city)
    return "" if not name else ("المنطقة " if name == "الشرقية" else "منطقة ")+name if arabic else REGIONS_EN[name]

REGIONS_EN = {
    "الرياض": "Riyadh Region", "مكة المكرمة": "Makkah Region", "المدينة المنورة": "Madinah Region",
    "القصيم": "Qassim Region", "الشرقية": "Eastern Province", "عسير": "Asir Region", "تبوك": "Tabuk Region",
    "حائل": "Hail Region", "الحدود الشمالية": "Northern Borders Region", "جازان": "Jazan Region",
    "نجران": "Najran Region", "الباحة": "Al Bahah Region", "الجوف": "Al Jawf Region",
}

@lru_cache(maxsize=5)
def search_index(code):
    """Names plus the administrative region, so a region finds its governorates."""
    rows = []
    for x,y,ar,en in directory(code)[2]:
        region = normalized(region_name(code,en)+" "+region_name(code,en,False))
        rows.append(((x, x.removeprefix("ال"), y), region, ar, en))
    return rows

def search_places(code, query, limit=40):
    """Best matches first: exact, prefix, inside the name, then the region."""
    q = normalized(query)
    if not q:
        return []
    short = q.removeprefix("ال") or q
    found = []
    for order,(names,region,ar,en) in enumerate(search_index(code)):
        if q in names or short in names:
            rank = 0
        elif any(name.startswith((q,short)) for name in names):
            rank = 1
        elif any(q in name or short in name for name in names):
            rank = 2
        elif q in region:
            rank = 3
        else:
            continue
        found.append((rank, order, ar, en))
    return [(ar,en) for _,_,ar,en in sorted(found)[:limit]]


METHODS_EN = {ar: en for en, ar in METHOD_ALIASES.items()}
LANGUAGES = {"ar": "العربية", "en": "English"}
LEAD_OPTIONS = (5, 10, 15, 20, 30)
THEME_NAMES = {"ar": {"dark": "ليلي", "light": "نهاري"},
               "en": {"dark": "Dark", "light": "Light"}}

PRAYERS = [
    ("Fajr", "الفجر"),
    ("Dhuhr", "الظهر"),
    ("Asr", "العصر"),
    ("Maghrib", "المغرب"),
    ("Isha", "العشاء"),
]
IQ_PRAYERS = PRAYERS + [("Friday","الجمعة")]
IQ_AUTO = dict(Fajr=25,Dhuhr=20,Asr=20,Maghrib=10,Isha=20)
IQ_VALUES = (0, *range(5, 61))
FRIDAY_FIRST_ADHAN_MINUTES = 30
HIJRI_MONTHS_AR = [
    "محرّم", "صفر", "ربيع الأول", "ربيع الآخر", "جمادى الأولى", "جمادى الآخرة",
    "رجب", "شعبان", "رمضان", "شوّال", "ذو القعدة", "ذو الحجة",
]
GREGORIAN_MONTHS_AR = [
    "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]
GREGORIAN_MONTHS_EN = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
HIJRI_MONTHS_EN = [
    "Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Ula", "Jumada al-Thani",
    "Rajab", "Sha'ban", "Ramadan", "Shawwal", "Dhu al-Qi'dah", "Dhu al-Hijjah",
]

TEXT = {
    "ar": {
        "title": "صلاتي",
        "subtitle": "تنبيهات هادئة فوق اللعبة قبل الصلاة وعند دخول وقتها",
        "location": "الموقع",
        "city": "المدينة",
        "country": "الدولة",
        "method": "طريقة الحساب",
        "language": "اللغة",
        "theme": "المظهر",
        "save_refresh": "حفظ وتحديث",
        "next": "الصلاة القادمة",
        "schedule": "مواقيت اليوم",
        "settings": "الإعدادات",
        "settings_location_section": "ابحث بالاسم أو اختر من القوائم",
        "settings_notifications_section": "المظهر والتنبيهات",
        "home": "الرئيسية",
        "today": "تاريخ اليوم",
        "hijri": "هجري",
        "gregorian": "ميلادي",
        "lead": "مدة التنبيه قبل الصلاة",
        "enabled": "تنبيهات الصلاة مفعّلة",
        "dhikr_title": "التذكير بالأذكار",
        "dhikr_enabled": "تفعيل التذكير التلقائي",
        "dhikr_sound": "صوت خفيف مع الذكر",
        "dhikr_interval": "التكرار بالدقائق · اختر أو اكتب مدة مخصصة",
        "dhikr_duration": "مدة ظهور التذكير",
        "dhikr_preview": "تجربة تذكير الأذكار",
        "dhikr_saved": "اضغط حفظ وتحديث لاعتماد التغييرات",
        "dhikr_invalid": "أدخل عددًا صحيحًا من 1 إلى 1440 دقيقة",
        "dhikr_wait": "جرّب بعد انتهاء تنبيه الصلاة",
        "test_soon": "تجربة تنبيه قبل الصلاة",
        "prayer_sound": "تفعيل صوت الصلاة · بوب قبل الصلاة",
        "at_sound": "صوت دخول وقت الصلاة",
        "sounds": ("صوت تنبيه", "أذان"),
        "volume": "مستوى صوت الأذان",
        "stop_audio": "إيقاف الأذان",
        "test_now": "تجربة تنبيه دخول الوقت",
        "loading": "جارٍ تحديث المواقيت…",
        "ready": "جاهز",
        "error": "تعذر جلب المواقيت",
        "no_data": "أدخل المدينة والدولة ثم اضغط حفظ وتحديث.",
        "remaining": "متبقي",
        "at": "الوقت",
        "soon_title": "اقترب وقت الصلاة",
        "now_title": "تنبيه الصلاة",
        "api_note": "المواقيت تقديرية حسب طريقة الحساب المختارة؛ يمكنك تعديلها من الإعدادات.",
    },
    "en": {
        "title": "Salati",
        "subtitle": "Quiet reminders above your game before and at prayer time",
        "location": "Location",
        "city": "City",
        "country": "Country",
        "method": "Calculation method",
        "language": "Language",
        "theme": "Appearance",
        "save_refresh": "Save & refresh",
        "next": "Next prayer",
        "schedule": "Today's schedule",
        "settings": "Settings",
        "settings_location_section": "Type to search, then open the list ▾",
        "settings_notifications_section": "Appearance & reminders",
        "home": "Home",
        "today": "Today's date",
        "hijri": "Hijri",
        "gregorian": "Gregorian",
        "lead": "Reminder before prayer",
        "enabled": "Prayer notifications enabled",
        "dhikr_title": "Dhikr reminders",
        "dhikr_enabled": "Enable automatic reminders",
        "dhikr_sound": "Soft chime",
        "dhikr_interval": "Interval in minutes · choose or type a value",
        "dhikr_duration": "Display duration",
        "dhikr_preview": "Preview dhikr reminder",
        "dhikr_saved": "Press Save & refresh to apply changes",
        "dhikr_invalid": "Enter a whole number from 1 to 1440 minutes",
        "dhikr_wait": "Try again after the prayer alert ends",
        "test_soon": "Test upcoming reminder",
        "prayer_sound": "Prayer sounds · soft pop before prayer",
        "at_sound": "Sound at prayer time",
        "sounds": ("Notification sound", "Adhan"),
        "volume": "Adhan volume",
        "stop_audio": "Stop adhan",
        "test_now": "Test prayer-time reminder",
        "loading": "Updating prayer times…",
        "ready": "Ready",
        "error": "Could not fetch prayer times",
        "no_data": "Enter a city and country, then press Save & refresh.",
        "remaining": "Time left",
        "at": "Time",
        "soon_title": "Prayer time is approaching",
        "now_title": "Prayer alert",
        "api_note": "Times are estimates based on the selected calculation method; you can adjust them in settings.",
    },
}

THEMES = {
    "dark": {
        "bg": "#00251D", "panel": "#102B29", "panel2": "#183936",
        "field": "#0F2927", "border": "#648C80", "text": "#F6F2E4",
        "muted": "#BCD1C8", "accent": "#EAC782", "on_accent": "#20281B",
        "accent2": "#96DAC1", "selection": "#276354", "highlight": "#265248",
        "warning": "#F0CC8D", "danger": "#FFA69F",
    },
    "light": {
        "bg": "#FBF7EF", "panel": "#FFFCF4", "panel2": "#EEECDD",
        "field": "#FFFEF9", "border": "#929C80", "text": "#233829",
        "muted": "#505E49", "accent": "#355D38", "on_accent": "#FFFFFF",
        "accent2": "#795821", "selection": "#426747", "highlight": "#DAE7CB",
        "warning": "#815215", "danger": "#A33231",
    },
}


def polar_day(day, latitude):
    # Solar declination estimate at noon, including the standard horizon correction.
    angle = 2 * math.pi * (day.timetuple().tm_yday - 1) / 365.2422
    dec = (0.006918 - 0.399912*math.cos(angle) + 0.070257*math.sin(angle)
           - 0.006758*math.cos(2*angle) + 0.000907*math.sin(2*angle)
           - 0.002697*math.cos(3*angle) + 0.00148*math.sin(3*angle))
    lat = math.radians(latitude)
    horizon = math.sin(math.radians(-0.833))
    return abs(horizon - math.sin(lat)*math.sin(dec)) >= math.cos(lat)*math.cos(dec)


def validated_times(data, day):
    if data["date"]["gregorian"]["date"] != day.strftime("%d-%m-%Y"):
        raise ValueError("Unexpected local date")
    values = {key: data["timings"][key].split(" ")[0] for key, _ in PRAYERS}
    clocks = [datetime.strptime(v, "%H:%M") for v in values.values()]
    minutes = [v.hour * 60 + v.minute for v in clocks]
    if len(set(minutes)) != 5 or sum((b-a)%1440 for a,b in zip(minutes,minutes[1:])) >= 1440:
        raise ValueError("Invalid prayer sequence")
    return values


def prayer_data(url, day):
    import hashlib
    import ssl
    options={}
    if sys.platform=="win32":
        import truststore
        options["context"]=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    folder=APP_DIR/"times"
    cache=folder/(day.isoformat()+"-"+hashlib.sha256(url.encode()).hexdigest()+".json")
    try:
        with urllib.request.urlopen(url, timeout=12, **options) as response:
            data=json.load(response)["data"]
        validated_times(data,day)
    except (OSError,ValueError,KeyError,TypeError):
        if not cache.is_file():
            raise
        data=json.loads(cache.read_text("utf8"))
        validated_times(data,day)
        return data
    try:
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder,mode="w",encoding="utf8",delete=False) as tmp:
            json.dump(data,tmp)
        Path(tmp.name).replace(cache)
        for old in folder.glob("????-??-??-*.json"):
            if old.name[:10]<(day-timedelta(days=3)).isoformat():
                old.unlink(missing_ok=True)
    except OSError:
        pass
    return data


def fetch_day(endpoint, params, day):
    lat = params.get("latitude", 0)
    high = abs(lat) >= 60
    for estimate in ([True] if high and polar_day(day, lat) else [False, True] if high else [False]):
        query = dict(params)
        if estimate:
            query["latitude"] = math.copysign(48.5, lat)
        url = f"{endpoint}/{day:%d-%m-%Y}?{urllib.parse.urlencode(query)}"
        try:
            data=prayer_data(url,day)
            values = validated_times(data, day)
            if high and not estimate:
                sunrise, sunset = (datetime.strptime(data["timings"][k].split()[0], "%H:%M") for k in ("Sunrise","Sunset"))
                span = (sunset-sunrise).seconds // 60
                if min(span, 1440-span) < 5:
                    raise ValueError("Unresolved solar events")
            return data, values, estimate
        except (ValueError, KeyError, IndexError, AttributeError):
            if not high or estimate:
                raise


def first_launch():
    return not SETTINGS_FILE.exists()


def load_settings() -> dict:
    defaults = {
        **desktop_widget.DEFAULTS,
        "city": "Riyadh",
        "country": "Saudi Arabia",
        "method": "Umm Al-Qura (Saudi Arabia)",
        "language": "ar",
        "theme": "dark",
        "lead_minutes": 10,
        "keep_running": True,
        "auto_updates": True,
        "counter": True, "remaining": True, "hide_full": True,
        "enabled": True,
        "iq_auto": True,
        "iq_enabled": True,
        "iq_minutes": dict(Fajr=20,Dhuhr=15,Asr=15,Maghrib=10,Isha=15,Friday=0),
        "prayer_sound": True,
        "at_sound": "notes",
        "adhan_volume": 30,
        "prayer_seconds": 6,
        "adhkar_enabled": False,
        "adhkar_sound": False,
        "adhkar_minutes": 30,
        "adhkar_seconds": 8,
    }
    try:
        saved=json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        saved.pop("widget_opacity",None)
        return {**defaults, **saved}
    except (OSError, ValueError):
        return defaults


def save_settings(settings: dict) -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    temp = SETTINGS_FILE.with_suffix(".tmp")
    try:
        temp.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(SETTINGS_FILE)
    finally:
        temp.unlink(missing_ok=True)


def format_clock(value: str, lang: str) -> str:
    try:
        clock = datetime.strptime(value, "%H:%M")
    except ValueError:
        return value
    suffix = ("ص", "م") if lang == "ar" else ("AM", "PM")
    return f"{clock.hour % 12 or 12}:{clock.minute:02d} {suffix[clock.hour >= 12]}"


def minute_text(minutes: int, lang: str) -> str:
    if lang == "en":
        return f"{minutes} minute" if minutes == 1 else f"{minutes} minutes"
    if minutes == 1:
        return "دقيقة"
    if minutes == 2:
        return "دقيقتان"
    return f"{minutes} دقائق" if 3 <= minutes <= 10 else f"{minutes} دقيقة"


def calendar_text(date_info: dict, months: list[str]) -> str:
    month = int(date_info.get("month", {}).get("number") or 0)
    if not 1 <= month <= 12 or not date_info.get("day") or not date_info.get("year"):
        return ""
    return f"{date_info['day']} {months[month - 1]} {date_info['year']}"


class PrayerDesk:
    def __init__(self, root: Tk, *, start_hidden=False):
        self.root = root
        if start_hidden:
            root.withdraw()
        self.root.title("صلاتي")
        self.root.geometry("980x680")
        self.root.minsize(820, 600)
        if not start_hidden:
            self.root.state("zoomed")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.settings = load_settings()
        self.widget=desktop_widget.Widget(self)
        self.locating=False
        self.loc_seq=0
        self.loc_error=False
        self.zone_check=0
        if first_launch():
            self.settings.update(city="", country="",auto_location=True)
        self.auto_place=BooleanVar(value=self.settings.get("auto_location",False))
        self.ip_place=BooleanVar(value=self.settings.get("ip_location",False))
        self.closing = False
        self.tomorrow = None
        self.flags = {k:BooleanVar(value=self.settings[k]) for k in ("counter","remaining","hide_full")}
        self.auto_updates = BooleanVar(value=self.settings["auto_updates"])
        self.keep_running = BooleanVar(value=self.settings["keep_running"])
        self.autostart = BooleanVar()
        self.load_startup_state()
        self.previous_times = None
        self.iq_auto = BooleanVar(value=self.settings["iq_auto"])
        self.iq_enabled = BooleanVar(value=self.settings["iq_enabled"])
        self.timings: dict[str, str] = {}
        self.timezone = datetime.now().astimezone().tzinfo
        self.last_alerts: set[str] = set()
        self.loading = False

        self.city = StringVar(value=self.settings["city"])
        self.country = StringVar(value=self.settings["country"])
        saved_method = self.settings.get("method", "أم القرى (السعودية)")
        self.method = StringVar(value=METHOD_ALIASES.get(saved_method, saved_method))
        self.language = StringVar(value=self.settings["language"] if self.settings["language"] in LANGUAGES else "ar")
        self.theme = StringVar(value="light" if self.settings.get("theme") == "light" else "dark")
        self.lead_minutes = int(self.settings["lead_minutes"])
        self.enabled = BooleanVar(value=self.settings["enabled"])
        self.settings.pop("banner_style", None)
        self.prayer_sound = BooleanVar(value=self.settings["prayer_sound"])
        self.adhan_job = None
        self.audio_folder = tempfile.TemporaryDirectory(prefix="PrayerDesk-", ignore_cleanup_errors=True)
        self.fetch_date = self.now_for_location().date()
        self.retry_at = None
        self.dhikr_enabled = BooleanVar(value=self.settings["adhkar_enabled"])
        self.dhikr_sound = BooleanVar(value=self.settings["adhkar_sound"])
        self.dhikr_interval = StringVar(value=str(self.settings["adhkar_minutes"]))
        self.dhikr_schedule = adhkar.Schedule(self.settings)
        self.active_banner = None
        self.banner_kind = None
        self.status_key = "loading"
        self.status = StringVar(value="")
        self.next_name = StringVar(value="—")
        self.next_time = StringVar(value="—")
        self.next_countdown = StringVar(value="—")
        self.date_info = {}

        self.colors = dict(THEMES[self.theme.get()])
        self._main_canvas_cache_key = None
        self._build_ui()
        self.settings["method"] = self.method_key()
        self.committed = deepcopy(self.settings)
        self.apply_language()
        if self.auto_place.get():
            self.status.set("جارٍ تحديد المدينة…" if self.language.get()=="ar" else "Locating your city…")
            self.root.after(180, lambda: self.find_location() if self.auto_place.get() and not self.loc_seq else None)
        else:
            self.fetch_today()
        if not start_hidden:
            self.root.after(120, lambda: self.root.state("zoomed") if self.root.state()=="normal" else None)
        self.root.after(1000, self.tick)

    def _font(self, size: int, bold: bool = False):
        return ("Segoe UI", size, "bold" if bold else "normal")

    def display_dates(self) -> tuple[str, str]:
        ar = self.language.get() == "ar"
        months = GREGORIAN_MONTHS_AR if ar else GREGORIAN_MONTHS_EN
        gregorian = calendar_text(self.date_info.get("gregorian") or {}, months)
        if not gregorian:
            now = self.now_for_location()
            gregorian = f"{now.day} {months[now.month - 1]} {now.year}"
        hijri = calendar_text(self.date_info.get("hijri") or {}, HIJRI_MONTHS_AR if ar else HIJRI_MONTHS_EN)
        return hijri or "—", gregorian

    def _build_ui(self):
        bg=self.colors["bg"]
        self.root.configure(bg=bg)
        gold="#a57413" if self.theme.get()=="light" else "#f1c45d"
        header = self.header = Frame(self.root,bg=bg,height=74)
        header.pack(fill=X,padx=34)
        self.title_label=Label(header,bg=bg,fg=self.colors["text"],font=("Segoe UI",-36,"bold"))
        self.subtitle_label=Label(header,bg=bg,fg=self.colors["text"],font=("Segoe UI",-21,"bold"))
        self.subtitle_label.place(relx=.5,rely=.5,anchor="center")
        self.mark=Canvas(header,width=54,height=56,bg=bg,highlightthickness=0)
        self.mark.create_polygon(4,52,4,21,27,3,50,21,50,52,27,43,fill="#00533b",outline=gold,width=2)
        self.mark.create_oval(17,14,36,33,fill="#ffdd82",outline="")
        self.mark.create_oval(21,11,39,29,fill="#00533b",outline="")
        self.mark.create_line(6,51,27,37,48,51,fill="#f4d58c",width=2)
        self.nav_wrap=Frame(header,bg=gold,padx=1,pady=1)
        self.nav_button=Button(self.nav_wrap, text="",width=12,command=self.navigate,bg=bg,fg=self.colors["text"],activebackground=self.colors["selection"],activeforeground="white",relief="flat",bd=0,font=("Segoe UI",-17,"bold"),cursor="hand2")
        self.nav_button.pack(ipadx=8,ipady=4)
        self.nav_icons={}
        for key,char in (("settings","⚙"),("main","⌂")):
            badge=Image.new("RGBA",(26,26))
            from PIL import ImageFont
            try:
                face=ImageFont.truetype("seguisym.ttf",23)
                ImageDraw.Draw(badge).text((13,12),char,font=face,fill=self.colors["text"],anchor="mm")
            except OSError:
                self._draw_nav_icon(ImageDraw.Draw(badge),key)
            self.nav_icons[key]=ImageTk.PhotoImage(badge,master=self.root)
        pin=Image.new("RGBA",(24,26))
        brush=ImageDraw.Draw(pin)
        brush.ellipse((3,1,20,18),fill=gold)
        brush.polygon([(4,13),(19,13),(12,24)],fill=gold)
        brush.ellipse((8,6,15,13),fill=bg)
        self.pin=ImageTk.PhotoImage(pin,master=self.root)
        self.subtitle_label.configure(image=self.pin,padx=7)
        Frame(self.root,bg=gold,height=1).pack(fill=X,padx=34)

        body = Frame(self.root, bg=self.colors["bg"])
        body.pack(fill=BOTH, expand=True, padx=34, pady=12)

        left = Frame(body, bg=self.colors["bg"])
        left.pack(side=LEFT, fill=BOTH, expand=True, padx=0)
        settings_page = Frame(body, bg=self.colors["bg"])
        c=self.colors
        self.nav_column=Frame(settings_page,bg=c["panel"])
        self.nav_column.pack(side=RIGHT,fill=Y,padx=(14,0))
        self.nav_canvas=Canvas(self.nav_column,width=264,bg=c["panel"],highlightthickness=0,bd=0)
        self.nav_scroll=ttk.Scrollbar(self.nav_column,orient="vertical",command=self.nav_canvas.yview)
        self.nav_canvas.configure(yscrollcommand=self.nav_scroll.set)
        self.nav_canvas.pack(side=RIGHT,fill=BOTH,expand=True)
        self.nav_list=Frame(self.nav_canvas,bg=c["panel"])
        self.nav_window=self.nav_canvas.create_window(0,0,anchor="nw",window=self.nav_list)
        self.nav_canvas.bind("<Configure>",self._layout_nav)
        self.nav_list.bind("<Configure>",self._layout_nav)
        viewport=self.settings_viewport=Frame(settings_page,bg=c["bg"],height=250)
        viewport.pack(fill=X)
        viewport.pack_propagate(False)
        settings_canvas = Canvas(viewport, bg=self.colors["bg"], highlightthickness=0, bd=0)
        settings_scrollbar = ttk.Scrollbar(viewport, orient="vertical", command=settings_canvas.yview)
        settings_canvas.configure(yscrollcommand=settings_scrollbar.set)
        settings_canvas.pack(fill=BOTH, expand=True)
        right = Frame(settings_canvas, bg=self.colors["panel"])
        self.settings_panel = right
        self.settings_window = settings_canvas.create_window(0, 0, window=right, anchor="nw")
        settings_canvas.bind("<Configure>", self._layout_settings)
        def resize_details(event):
            size=(event.width,event.height)
            if getattr(right,"last_size",None)!=size:
                right.last_size=size
                self._layout_settings()
        right.bind("<Configure>",resize_details)
        settings_page.bind("<Configure>", self._layout_settings)
        self.body = body
        self.left_page = left
        self.settings_page = settings_page
        self.settings_canvas = settings_canvas
        self.settings_scrollbar = settings_scrollbar

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        c = self.colors
        field, border = c["field"], c["border"]
        for key, value in dict(background=field, foreground=c["text"],
                               selectBackground=c["selection"], selectForeground="white",
                               font=self._font(11), selectBorderWidth=0).items():
            self.root.option_add("*TCombobox*Listbox." + key, value)
        self.root.option_add("*TCombobox.font", self._font(11, True))
        edge = [("focus", c["accent2"]), ("active", c["accent2"]), ("!focus", border)]
        style.configure("Prayer.TCombobox", fieldbackground=field, background=field,
                        foreground=c["text"], arrowcolor=c["accent2"], insertcolor=c["text"],
                        bordercolor=border, lightcolor=border, darkcolor=border,
                        borderwidth=1, relief="flat", padding=(14, 11), arrowsize=16)
        style.map("Prayer.TCombobox", fieldbackground=[("!disabled", field)],
                  background=[("active", c["panel2"]), ("!disabled", field)],
                  foreground=[("!disabled", c["text"])],
                  selectbackground=[("readonly", field), ("focus", c["selection"]), ("!focus", field)],
                  selectforeground=[("readonly", c["text"]), ("focus", "white"), ("!focus", c["text"])],
                  bordercolor=edge, lightcolor=edge, darkcolor=edge)
        style.configure("Horizontal.TScale", background=c["accent"], troughcolor=field,
                        bordercolor=border, lightcolor=c["accent"], darkcolor=c["accent"])

        style.configure("Vertical.TScrollbar", background=c["border"], troughcolor=c["panel"],
                        bordercolor=c["panel"], arrowcolor=c["text"], lightcolor=c["border"], darkcolor=c["border"])
        style.map("Vertical.TScrollbar", background=[("active", c["accent"])], arrowcolor=[("active", c["on_accent"])])
        style.map("Horizontal.TScale", background=[("active", c["accent2"])])
        self.main_heading = Label(left, text="الرئيسية", bg=self.colors["bg"], fg=self.colors["accent"], font=self._font(11, True), anchor="e")
        self.main_heading.pack(fill=X, padx=4, pady=(0, 8))
        next_card = Frame(left, bg=self.colors["panel2"], height=188)
        next_card.pack(fill=X, pady=(0, 16))
        next_card.pack_propagate(False)
        self.next_heading = Label(next_card, text="", bg=self.colors["panel2"], fg=self.colors["muted"], font=self._font(11), anchor="e")
        self.next_heading.pack(fill=X, padx=24, pady=(20, 0))
        self.next_prayer_label = Label(next_card, textvariable=self.next_name, bg=self.colors["panel2"], fg=self.colors["text"], font=self._font(27, True), anchor="e")
        self.next_prayer_label.pack(fill=X, padx=24, pady=(8, 0))
        self.next_clock = Label(next_card, textvariable=self.next_time, bg=self.colors["panel2"], fg=self.colors["accent"], font=self._font(22, True), anchor="e")
        self.next_clock.pack(fill=X, padx=24, pady=(2, 0))
        self.next_remaining = Label(next_card, textvariable=self.next_countdown, bg=self.colors["panel2"], fg=self.colors["warning"], font=self._font(11), anchor="e")
        self.next_remaining.pack(fill=X, padx=24, pady=(5, 0))

        schedule_card = Frame(left, bg=self.colors["panel"])
        schedule_card.pack(fill=BOTH, expand=True)
        self.schedule_heading = Label(schedule_card, text="", bg=self.colors["panel"], fg=self.colors["text"], font=self._font(15, True), anchor="e")
        self.schedule_heading.pack(fill=X, padx=22, pady=(18, 10))
        self.schedule = Frame(schedule_card, bg=self.colors["panel"])
        self.schedule.pack(fill=BOTH, expand=True, padx=16, pady=(0, 14))

        self.settings_heading = Label(self.nav_list, text="", bg=self.colors["panel"], fg=self.colors["text"], font=self._font(15, True), anchor="e")
        self.settings_heading.pack(fill=X, padx=22, pady=(22, 14))
        self.active_section=getattr(self,"active_section","auto_location")
        self.open_cards={self.active_section}
        self.cards = {}
        auto_card = self._settings_card(right,"auto_location","الموقع التلقائي وتوقيت الجهاز","Automatic location & PC time")
        self.location_section = Label(auto_card, text="", bg=self.colors["panel2"], fg=self.colors["accent2"], font=self._font(11, True), anchor="e")
        locbar=Frame(auto_card,bg=c["panel2"])
        locbar.pack(fill=X,padx=16,pady=(10,0))
        style=dict(bg=c["panel2"],fg=c["text"],activebackground=c["panel2"],activeforeground=c["accent2"],selectcolor=c["panel"],cursor="hand2",font=self._font(10))
        self.loc_toggle=Checkbutton(locbar,variable=self.auto_place,command=self.location_switch,**style)
        self.loc_toggle.pack(side=RIGHT)
        self.loc_retry=Button(locbar,command=self.find_location,bg=c["accent2"],fg=c["panel"],font=self._font(10,True),relief="flat",cursor="hand2",padx=10)
        self.loc_retry.pack(side=LEFT)
        self.loc_ip=Checkbutton(auto_card,variable=self.ip_place,command=self.location_ip,**style)
        self.loc_ip.pack(fill=X,padx=16,anchor="e")
        self.location_section.config(wraplength=355,font=self._font(10))
        self.location_section.pack(fill=X, padx=18, pady=(4, 8))
        location_card = self._settings_card(right,"location","الاختيار اليدوي وطريقة الحساب","Manual location & calculation")
        self.manual_hint=Label(location_card,bg=c["panel2"],fg=c["accent2"],font=self._font(10),wraplength=355)
        self.manual_hint.pack(fill=X,padx=18,pady=(8,2))
        search_frame = Frame(location_card, bg=c["panel2"])
        search_frame.pack(fill=X, padx=18, pady=(2,10))
        self.search_label = Label(search_frame, bg=c["panel2"], fg=c["text"], font=self._font(10,True))
        self.search_label.pack(fill=X, pady=(0,4))
        self.search_text = StringVar(self.root)
        self.search_entry = Entry(search_frame, textvariable=self.search_text, bg=c["field"], fg=c["text"],
            insertbackground=c["text"], relief="flat", font=self._font(12), highlightthickness=1,
            highlightbackground=c["border"], highlightcolor=c["accent"])
        self.search_entry.pack(fill=X, ipady=8)
        self.search_list = Listbox(search_frame, bg=c["field"], fg=c["text"], relief="flat", bd=0,
            selectbackground=c["selection"], selectforeground="white", activestyle="none", height=1,
            highlightthickness=0, font=self._font(11), exportselection=False, cursor="hand2")
        self.search_note = Label(search_frame, bg=c["panel2"], fg=c["muted"], font=self._font(9), wraplength=355)
        self.search_hits = []
        self.search_text.trace_add("write", lambda *_: self.search_changed())
        self.search_entry.bind("<Return>", lambda e: self.search_pick())
        self.search_entry.bind("<Down>", lambda e: self.search_move(1))
        self.search_entry.bind("<Up>", lambda e: self.search_move(-1))
        self.search_entry.bind("<Escape>", lambda e: self.search_text.set(""))
        self.search_list.bind("<ButtonRelease-1>", lambda e: self.search_pick())
        Label(location_card, text="GeoNames · CC BY 4.0   /   AlAdhan", bg=c["panel2"], fg=c["muted"], font=self._font(8)).pack(side="bottom", pady=4)
        location_form = Frame(location_card, bg=self.colors["panel2"])
        location_form.pack(fill=BOTH, expand=True, padx=18, pady=(0, 8))
        location_form.grid_columnconfigure(0, weight=1, uniform="location_fields")
        location_form.grid_columnconfigure(1, weight=1, uniform="location_fields")

        appearance_card = self._settings_card(right,"appearance","المظهر واللغة","Appearance & language")
        prayer_card = self._settings_card(right,"prayers","تنبيهات الصلاة والأذان","Prayer alerts & adhan")
        appearance_form = Frame(appearance_card, bg=self.colors["panel2"])
        appearance_form.pack(fill=BOTH, expand=True, padx=18, pady=(0, 8))
        appearance_form.grid_columnconfigure(0, weight=1, uniform="appearance_fields")
        appearance_form.grid_columnconfigure(1, weight=1, uniform="appearance_fields")

        def make_field(parent):
            block = Frame(parent, bg=self.colors["panel2"])
            label = Label(block, text="", bg=self.colors["panel2"], fg=self.colors["muted"], font=self._font(10), anchor="e")
            label.pack(fill=X, pady=(0, 4))
            return block, label

        city_block, self.city_label = make_field(location_form)
        self.city_box = ttk.Combobox(city_block, textvariable=self.city, values=[], state="normal", justify="right", style="Prayer.TCombobox")
        self.city_box.pack(fill=X, ipady=4)
        country_block, self.country_label = make_field(location_form)
        self.country_box = ttk.Combobox(country_block, textvariable=self.country, state="normal", justify="right", style="Prayer.TCombobox")
        self.country_box.pack(fill=X, ipady=4)
        self.country_box.bind("<<ComboboxSelected>>", self.update_city_options)
        self.city_box.configure(postcommand=self.filter_cities)
        self.country_box.configure(postcommand=self.filter_countries)
        self.country_box.bind("<Return>", self.update_city_options)
        self.country_box.bind("<FocusOut>", lambda e: self.update_city_options(e) if self.country_info() else None)
        method_block, self.method_label = make_field(location_form)
        self.method_box = ttk.Combobox(method_block, textvariable=self.method, state="readonly", justify="right", style="Prayer.TCombobox")
        self.method_box.pack(fill=X)
        self.zone_label = Label(method_block, bg=c["panel2"], fg=c["muted"], font=self._font(10))
        self.zone_box = ttk.Combobox(method_block, state="readonly", style="Prayer.TCombobox")
        self.zone_box.bind("<MouseWheel>", self._settings_wheel)
        self.city_box.bind("<<ComboboxSelected>>", self.update_zone)
        self.city_box.bind("<FocusOut>", self.update_zone)
        self.city_box.bind("<Return>", self.update_zone)
        self.zone_key = None
        language_block, self.language_label = make_field(appearance_form)
        self.language_box = ttk.Combobox(language_block, values=list(LANGUAGES.values()), state="readonly", justify="right", style="Prayer.TCombobox")
        self.language_box.pack(fill=X)
        theme_block, self.theme_label = make_field(appearance_form)
        self.theme_box = ttk.Combobox(theme_block, state="readonly", justify="right", style="Prayer.TCombobox")
        self.theme_box.pack(fill=X)
        self.theme_box.bind("<<ComboboxSelected>>", self.change_theme)
        lead_block, self.lead_label = make_field(prayer_card)
        lead_block.pack(fill=X,padx=18,pady=(2,6))
        self.lead_box = ttk.Combobox(lead_block, state="readonly", justify="right", style="Prayer.TCombobox")
        self.lead_box.pack(fill=X)
        self.lead_box.bind("<<ComboboxSelected>>", self.change_lead)
        # Stop the default combobox wheel binding from changing a saved choice.
        for box in (self.city_box, self.country_box, self.method_box,
                    self.language_box, self.theme_box, self.lead_box):
            box.bind("<MouseWheel>", self._settings_wheel)

        self.settings_field_groups = [
            (location_form, [country_block, city_block, method_block]),
            (appearance_form, [language_block, theme_block]),
        ]
        self._settings_layout_mode = None
        self.language_box.bind("<<ComboboxSelected>>", self.change_language)
        self.enabled_box = Checkbutton(prayer_card, variable=self.enabled, text="", bg=self.colors["panel2"], fg=self.colors["text"], activebackground=self.colors["panel2"], activeforeground=self.colors["text"], selectcolor=self.colors["panel2"], anchor="e", font=self._font(10))
        self.enabled_box.pack(fill=X, padx=18, pady=(2, 8))
        actions=self.settings_actions=Frame(settings_page,bg=c["panel"])
        actions.pack(fill=X,ipady=10)
        actions.bind("<Configure>",self._layout_settings)
        self.save_hint = Label(actions,bg=c["panel"],fg=c["muted"],font=self._font(9),wraplength=162)

        self.save_button = Button(actions, text="", command=self.refresh, bg=self.colors["accent"], fg=self.colors["on_accent"], activebackground=self.colors["selection"], activeforeground="white", relief="flat", font=self._font(10, True), cursor="hand2")
        self.save_button.pack(side=RIGHT,padx=16,ipadx=40,ipady=7)
        self.save_hint.pack(side=RIGHT,padx=4)
        self.banner_controls = Frame(prayer_card, bg=self.colors["panel2"])
        self.banner_controls.pack(fill=X, padx=18)
        self.sound_toggle = Checkbutton(self.banner_controls, variable=self.prayer_sound,
                                        command=self.save_prayer_sound, font=self._font(10), cursor="hand2",
                                        bg=self.colors["panel2"], fg=self.colors["text"],
                                        activebackground=self.colors["panel2"], activeforeground=self.colors["text"],
                                        selectcolor=self.colors["panel"])
        self.sound_toggle.pack(fill=X, pady=(0, 4))
        self.at_label = Label(self.banner_controls, bg=self.colors["panel2"], fg=self.colors["text"], font=self._font(10, True))
        self.at_label.pack(fill=X, pady=4)
        sound_row = Frame(self.banner_controls, bg=self.colors["panel2"])
        sound_row.pack(fill=X)
        self.stop_audio = Button(sound_row, command=self.stop_adhan, bg=self.colors["panel"],
                                 fg=self.colors["text"], relief="flat", font=self._font(10), cursor="hand2")
        self.stop_audio.pack(side=LEFT, ipadx=14, ipady=6)
        self.sound_box = ttk.Combobox(sound_row, state="readonly", style="Prayer.TCombobox")
        self.sound_box.pack(fill=X, expand=True, padx=8)
        self.sound_box.bind("<MouseWheel>", self._settings_wheel)
        self.sound_box.bind("<<ComboboxSelected>>", self.choose_audio)
        volume_row = Frame(self.banner_controls, bg=self.colors["panel2"])
        volume_row.pack(fill=X, pady=6)
        self.volume_label = Label(volume_row, bg=self.colors["panel2"], fg=self.colors["text"], font=self._font(10))
        self.volume_label.pack(side=RIGHT)
        self.volume_slider = ttk.Scale(volume_row, from_=0, to=100, value=self.settings["adhan_volume"], command=self.adjust_volume)
        self.volume_slider.pack(fill=X, expand=True, padx=10)
        self.volume_slider.bind("<MouseWheel>", self._settings_wheel)
        self.volume_slider.bind("<ButtonRelease-1>", self.persist_volume)
        self.volume_slider.bind("<KeyRelease>", self.persist_volume)
        self.seconds_label = Label(self.banner_controls, bg=self.colors["panel2"], fg=self.colors["text"], font=self._font(10, True))
        self.seconds_label.pack(fill=X, pady=4)
        self.seconds_box = ttk.Combobox(self.banner_controls, state="readonly", style="Prayer.TCombobox")
        self.seconds_box.pack(fill=X)
        self.seconds_box.bind("<MouseWheel>", self._settings_wheel)
        self.seconds_box.bind("<<ComboboxSelected>>", self.choose_seconds)
        tests = Frame(self.banner_controls, bg=self.colors["panel2"])
        tests.pack(fill=X, pady=(8, 0))
        for col in (0, 1):
            tests.grid_columnconfigure(col, weight=1, uniform="preview")
        button_style = dict(bg=self.colors["panel"], fg=self.colors["text"], relief="flat",
                            activebackground=self.colors["panel2"], activeforeground=self.colors["accent2"],
                            font=self._font(10), cursor="hand2")
        self.test_soon_button = Button(tests, command=self.test_upcoming_alert, **button_style)
        self.test_now_button = Button(tests, command=self.test_now_alert, **button_style)
        self.build_iqama(right)
        self._build_adhkar_card(right, make_field)
        self.build_background_settings(right)
        self.minimize_button = Button(self.cards["background"][3], text="", command=lambda:self.desktop.hide() if hasattr(self,"desktop") else self.root.iconify(), bg=self.colors["field"], fg=self.colors["accent2"], activebackground=self.colors["selection"], activeforeground="white", relief="flat", font=self._font(9), cursor="hand2")
        self.minimize_button.pack(fill=X,padx=18,pady=6,ipady=7)
        panel=self._settings_card(right,"taskbar","عداد شريط المهام","Taskbar countdown")
        self.flag_boxes={}
        for key,var in self.flags.items():
            box=Checkbutton(panel, variable=var, command=lambda k=key:self.toggle_flag(k),
                bg=c["panel2"],fg=c["text"],selectcolor=c["panel"],activebackground=c["panel2"],
                activeforeground=c["text"],cursor="hand2",font=self._font(10))
            box.pack(fill=X,padx=18,pady=5)
            self.flag_boxes[key]=box
        self.widget_controls=desktop_widget.Settings(self,right)
        updates=self._settings_card(right,"updates","التحديثات والخروج","Updates & exit")
        self.auto_box = Checkbutton(updates, variable=self.auto_updates, command=lambda:self.toggle_flag("auto_updates"),
            bg=c["panel2"], fg=c["text"], selectcolor=c["panel"],
            activebackground=c["panel2"], activeforeground=c["text"],
            cursor="hand2", font=self._font(10))
        self.update_info=Label(updates,bg=c["panel2"],fg=c["text"],wraplength=580,font=self._font(10))
        self.update_info.pack(fill=X,pady=8)
        self.update_info.bind("<Configure>",lambda e:self.update_info.configure(wraplength=max(160,e.width-16)) if int(self.update_info["wraplength"])!=max(160,e.width-16) else None)
        self.notes_button=Button(updates,command=lambda:self.desktop.notes(),**button_style)
        self.download_button=Button(updates,command=lambda:self.desktop.run(True),**button_style)
        self.update_button=Button(updates,command=lambda:self.desktop.run(),**button_style)
        self.exit_button=Button(updates,command=self.close,**button_style)
        self.exit_button.pack(fill=X,padx=18,pady=6,ipady=6)
        self.status_label = Label(location_card, textvariable=self.status, bg=self.colors["panel2"], fg=self.colors["muted"], font=self._font(9), anchor="e", wraplength=260, justify="right")
        self.status_label.pack(fill=X, padx=22, pady=(0, 4))
        self.note_label = Label(location_card, text="", bg=self.colors["panel2"], fg=self.colors["muted"], font=self._font(8), anchor="e", wraplength=260, justify="right")
        self.note_label.pack(fill=X, padx=22, pady=(2, 12))

        for child in right.winfo_children():
            child.bind("<Configure>", self._layout_settings)

        # Keep every settings and home control reachable when the window is short.
        self.root.bind_all("<MouseWheel>", self._settings_wheel)
        self.root.wheel_handler = self._settings_wheel
        if sys.platform != "win32":
            for box, variable in ((self.search_entry, self.search_text), (self.city_box, self.city), (self.country_box, self.country)):
                edit_right_to_left(box, variable)
        self.main_canvas = Canvas(left, bg=self.colors["bg"], highlightthickness=0, bd=0)
        self.main_scrollbar = ttk.Scrollbar(left, orient="vertical", command=self.main_canvas.yview)
        self.main_canvas.configure(yscrollcommand=self.main_scrollbar.set)
        self.main_canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.main_canvas.bind("<Configure>", lambda _event: self.draw_main_canvas())
        self.show_page(getattr(self, "current_page", "main"))
        self.root.after_idle(self.draw_main_canvas)

    def _draw_nav_icon(self, pen, key):
        """Drawn settings and home symbols for systems without Segoe UI Symbol."""
        ink=self.colors["text"]
        if key=="main":
            pen.line([(3,13),(13,4),(23,13)],fill=ink,width=2)
            pen.line([(6,12),(6,22),(20,22),(20,12)],fill=ink,width=2)
            return
        for n in range(8):
            x,y=math.cos(n*math.pi/4),math.sin(n*math.pi/4)
            pen.line([(13+6*x,13+6*y),(13+10*x,13+10*y)],fill=ink,width=3)
        pen.ellipse((6,6,20,20),outline=ink,width=2)
        pen.ellipse((10,10,16,16),outline=ink,width=2)

    def _layout_nav(self,event=None):
        canvas=self.nav_canvas
        width=canvas.winfo_width()
        if width<10:
            return
        canvas.itemconfigure(self.nav_window,width=width)
        height=self.nav_list.winfo_reqheight()
        canvas.configure(scrollregion=(0,0,width,height))
        if height>canvas.winfo_height():
            if not self.nav_scroll.winfo_manager():
                self.nav_scroll.pack(side=LEFT,fill=Y)
        else:
            self.nav_scroll.pack_forget()
            canvas.yview_moveto(0)

    def _settings_card(self,parent,key,ar,en):
        c=self.colors
        row=Frame(self.nav_list,bg=c["panel"])
        row.pack(fill=X,padx=9,pady=2)
        sign=Frame(row,width=4,bg=c["panel"])
        sign.pack(side=RIGHT,fill=Y)
        title=Button(row,relief="flat",bd=0,highlightthickness=0,cursor="hand2",
                     activebackground=c["field"],activeforeground=c["accent2"],
                     font=self._font(10,True),padx=12,pady=8,wraplength=225,
                     command=lambda:self._toggle_card(key))
        title.pack(fill=X,expand=True)
        title.bind("<Return>",lambda e:title.invoke())
        frame=Frame(parent,bg=c["panel"])
        frame.heading=Label(frame,bg=c["panel"],fg=c["text"],font=self._font(16,True))
        frame.heading.pack(fill=X,padx=18,pady=(16,14))
        Frame(frame,height=1,bg=c["border"]).pack(fill=X,padx=18)
        body=Frame(frame,bg=c["panel2"])
        body.pack(fill=X,padx=14,pady=14,ipady=6)
        self.cards[key]=frame,title,sign,body,ar,en
        self._render_card(key)
        return body

    def _render_card(self,key):
        frame,title,sign,body,ar,en=self.cards[key]
        rtl=self.language.get()=="ar"
        selected=key==self.active_section
        c=self.colors
        caption=ar if rtl else en
        align="e" if rtl else "w"
        title.configure(text=caption,anchor=align,justify=RIGHT if rtl else LEFT,
                        bg=c["field" if selected else "panel"],
                        fg=c["accent2" if selected else "text"])
        sign.configure(bg=c["accent2" if selected else "panel"])
        frame.heading.configure(text=caption,anchor=align)
        if selected:
            frame.pack(fill=X,pady=(0,8))
        else:
            frame.pack_forget()

    def _toggle_card(self,key,show=None):
        previous=self.active_section
        self.active_section=key
        self.open_cards={key}
        self._render_card(previous)
        self._render_card(key)
        self.root.update_idletasks()
        self._layout_settings()
        self.settings_canvas.yview_moveto(0)
        row=self.cards[key][1].master
        top=row.winfo_y()
        bottom=top+row.winfo_height()
        nav=self.nav_canvas
        visible=nav.canvasy(0)
        if top<visible or bottom>visible+nav.winfo_height():
            offset=top if top<visible else bottom-nav.winfo_height()
            nav.yview_moveto(max(0,offset)/max(1,self.nav_list.winfo_reqheight()))

    def persist_fields(self, **changes):
        save_settings({**self.committed, **changes})
        self.committed.update(changes)
        self.settings.update(changes)

    def toggle_flag(self,key):
        var=self.auto_updates if key=="auto_updates" else self.flags[key]
        old=self.committed.copy()
        try:
            changes={key:var.get()}
            if key=="remaining" and var.get():
                changes["counter"]=True
            self.persist_fields(**changes)
            if "counter" in changes:
                self.flags["counter"].set(changes["counter"])
        except OSError as error:
            var.set(old[key])
            messagebox.showerror(self.root.title(),str(error))
            return
        if hasattr(self,"desktop"):
            self.desktop.preferences_changed(old)

    def load_startup_state(self):
        self.startup_available = not desktop.packaged()
        self.startup_original = None
        if self.startup_available:
            try:
                self.startup_original = desktop.startup_value()
            except OSError:
                self.startup_available = False
        self.autostart.set(bool(self.startup_original))

    def build_background_settings(self, parent):
        body = self._settings_card(parent, "background", "التشغيل في الخلفية", "Background & startup")
        c = self.colors
        style = dict(bg=c["panel2"], fg=c["text"], selectcolor=c["panel"],
                     activebackground=c["panel2"], activeforeground=c["text"],
                     font=self._font(10), cursor="hand2")
        self.startup_box = Checkbutton(body, variable=self.autostart, **style)
        if not desktop.packaged():
            self.startup_box.pack(fill=X, padx=18, pady=5)
        self.keep_running_box = Checkbutton(body, variable=self.keep_running, **style)
        self.keep_running_box.pack(fill=X, padx=18, pady=5)
        self.background_hint = Label(body, bg=c["panel2"], fg=c["muted"],
                                     font=self._font(9), wraplength=540)
        self.background_hint.pack(fill=X, padx=18, pady=(3, 8))

    def translate_background(self, rtl):
        anchor = "e" if rtl else "w"
        self.startup_box.configure(anchor=anchor, state="normal" if self.startup_available else "disabled",
            text=f"تشغيل صلاتي في الخلفية مع {SYSTEM_AR}" if rtl else "Start Salati in the background when I sign in")
        self.keep_running_box.configure(anchor=anchor,
            text="إبقاء صلاتي في الخلفية عند إغلاق النافذة" if rtl else "Keep Salati running when I close the window")
        hint = ("افتح صلاتي من أيقونته بجانب الساعة. لإيقاف التنبيهات، اختر «خروج كامل»." if rtl else
                "Open Salati from its tray icon. Choose Exit Salati to stop reminders.")
        if not self.startup_available and not desktop.packaged():
            hint = f"تعذّرت قراءة إعداد بدء التشغيل في {SYSTEM_AR}." if rtl else f"Unable to read {SYSTEM_EN} startup settings."
        self.background_hint.configure(text=hint, anchor=anchor, justify="right" if rtl else "left")

    def build_iqama(self, parent):
        card = self._settings_card(parent, "iqama", "تنبيه الإقامة", "Iqamah reminder")
        c=self.colors
        bg=c["panel2"]
        self.iq_toggle=Checkbutton(card,variable=self.iq_enabled,command=self.save_iqama,
            bg=bg,fg=c["text"],selectcolor=c["panel"],activebackground=bg,
            activeforeground=c["text"],font=self._font(11,True))
        self.iq_toggle.pack(fill=X,padx=18)
        self.auto_toggle=Checkbutton(card,variable=self.iq_auto,command=self.change_iq_mode,
            bg=bg,fg=c["text"],selectcolor=c["panel"],activebackground=bg,
            activeforeground=c["text"],font=self._font(11,True))
        self.auto_toggle.pack(fill=X,padx=18)
        self.iq_note=Label(card,bg=bg,fg=c["muted"],font=self._font(10),wraplength=620)
        self.iq_note.pack(fill=X,padx=20,pady=(4,12))
        grid=Frame(card,bg=bg)
        grid.pack(fill=X,padx=18)
        self.iq_fields={}
        for i,(code,name) in enumerate(IQ_PRAYERS):
            grid.columnconfigure(i%3,weight=1,uniform="iq")
            cell=Frame(grid,bg=bg)
            label=Label(cell,bg=bg,fg=c["text"],font=self._font(10,True))
            label.pack(fill=X,pady=(4,3))
            box=ttk.Combobox(cell,state="readonly",style="Prayer.TCombobox",width=9)
            box.pack(fill=X,pady=(0,6))
            box.bind("<<ComboboxSelected>>",self.save_iqama)
            box.bind("<MouseWheel>",self._settings_wheel)
            self.iq_fields[code]=(cell,label,box)
        self.iq_preview=Button(card,command=self.preview_iqama,bg=c["accent"],fg=c["on_accent"],
            relief="flat",font=self._font(10,True),cursor="hand2")
        self.iq_preview.pack(fill=X,padx=20,pady=10,ipady=6)

    def translate_iqama(self):
        ar=self.language.get()=="ar"
        side="e" if ar else "w"
        self.iq_toggle.configure(anchor=side,text="نبّهني قبل الإقامة بخمس دقائق" if ar else "Remind me five minutes before iqamah")
        self.auto_toggle.configure(anchor=side,text="تلقائي · مدد مقترحة للمساجد السعودية" if ar else "Automatic · suggested Saudi intervals")
        self.iq_note.configure(anchor=side,justify="right" if ar else "left",text=(
            "اختر عدد الدقائق بين الأذان والإقامة حسب مسجدك. المدد المبدئية تقديرية وتُعتمد عند الحفظ. الجمعة تُحسب من الأذان الثاني."
            if ar else "Set minutes from adhan to iqamah for your mosque. Defaults are estimates. Press Save to apply. Friday uses the second adhan."))
        if self.iq_auto.get():
            self.iq_note.configure(text="الفجر ٢٥ دقيقة، المغرب ١٠، والبقية ٢٠. الجمعة حسب ضبطك من الأذان الثاني. ألغِ التلقائي لاستعادة مددك الخاصة." if ar else "Fajr 25 min, Maghrib 10, others 20. Friday stays custom. Turn off to restore your intervals.")
        self.iq_preview.configure(text="تجربة تنبيه الإقامة" if ar else "Preview iqamah reminder")
        for i,(code,name) in enumerate(IQ_PRAYERS):
            cell,label,box=self.iq_fields[code]
            cell.grid(row=i//3,column=2-i%3 if ar else i%3,sticky="ew",padx=4)
            label.configure(text=name if ar else code,anchor=side)
            box.configure(values=["متوقف" if ar else "Off"]+[minute_text(n,self.language.get()) for n in IQ_VALUES[1:]],justify="right" if ar else "left")
            box.current(IQ_VALUES.index(self.iq_delay(code)))
            box.configure(state="disabled" if self.iq_auto.get() and code in IQ_AUTO else "readonly")

    def save_iqama(self,event=None):
        self.settings["iq_enabled"]=self.iq_enabled.get()
        for key,(_,_,box) in self.iq_fields.items():
            if not self.iq_auto.get() or key not in IQ_AUTO:
                self.settings["iq_minutes"][key]=IQ_VALUES[box.current()]
        self.update_next()

    def preview_iqama(self):
        now=self.now_for_location()
        options=[]
        for code,name in PRAYERS:
            key="Friday" if code=="Dhuhr" and self.is_friday() else code
            delay=self.iq_delay(key)
            if delay and code in self.timings:
                h,m=map(int,self.timings[code].split(":"))
                iq=now.replace(hour=h,minute=m,second=0,microsecond=0)+timedelta(minutes=delay)
                if iq>now:
                    options.append((iq,code,name))
        if options:
            iq,code,name=min(options)
        else:
            iq,code,name=now+timedelta(minutes=5),"Fajr","الفجر"
        self.show_alert(False,name,code,iqama=iq,preview_minutes=5)

    def check_iqama(self,now):
        if not self.committed["enabled"] or not self.committed["iq_enabled"]:
            return
        schedules=[(now.date(),self.timings)]
        if self.previous_times and self.previous_times[0]==now.date()-timedelta(days=1):
            schedules.append(self.previous_times)
        for day,times in schedules:
            for code,name in PRAYERS:
                if code not in times:
                    continue
                kind="Friday" if day.weekday()==4 and code=="Dhuhr" else code
                delay=self.active_delay(kind)
                if not delay:
                    continue
                adhan=self._target(datetime.combine(day,datetime.min.time(),tzinfo=now.tzinfo),times[code])
                if adhan is None:
                    continue
                iq=adhan+timedelta(minutes=delay)
                elapsed=(now-(iq-timedelta(minutes=5))).total_seconds()
                key=f"iqama:{day}:{code}"
                if 0<=elapsed<120:
                    self._deliver_once(key, delay==5,name,code,iqama=iq)


    def _build_adhkar_card(self, parent, make_field):
        bg, fg = self.colors["panel2"], self.colors["text"]
        card = self.dhikr_card = self._settings_card(parent,"adhkar","التذكير بالأذكار","Dhikr reminders")
        self.dhikr_title = self.cards["adhkar"][0].heading
        options = Frame(card, bg=bg)
        options.pack(fill=X, padx=18, pady=(0, 12))
        check_style = dict(bg=bg, fg=fg, activebackground=bg, activeforeground=fg,
                           selectcolor=bg, font=self._font(10), cursor="hand2", command=self.save_adhkar)
        self.dhikr_toggle = Checkbutton(options, variable=self.dhikr_enabled, **check_style)
        self.dhikr_sound_box = Checkbutton(options, variable=self.dhikr_sound, **check_style)
        self.dhikr_toggle.pack(side=RIGHT)
        self.dhikr_sound_box.pack(side=LEFT)
        form = Frame(card, bg=bg)
        form.pack(fill=X, padx=18)
        for col in (0, 1):
            form.grid_columnconfigure(col, weight=1, uniform="dhikr")
        interval, self.dhikr_interval_label = make_field(form)
        self.interval_box = ttk.Combobox(interval, textvariable=self.dhikr_interval,
                                         values=(*range(2, 21), 30, 60), style="Prayer.TCombobox")
        self.interval_box.pack(fill=X)
        duration, self.dhikr_duration_label = make_field(form)
        self.duration_box = ttk.Combobox(duration, state="readonly", style="Prayer.TCombobox")
        self.duration_box.pack(fill=X)
        self.settings_field_groups.append((form, [interval, duration]))
        for box in (self.interval_box, self.duration_box):
            box.bind("<MouseWheel>", self._settings_wheel)
            box.bind("<<ComboboxSelected>>", self.save_adhkar)
        self.interval_box.bind("<Return>", self.save_adhkar)
        self.interval_box.bind("<FocusOut>", self.save_adhkar)
        self.interval_box.bind("<KeyRelease>", self._interval_edited)
        bottom = Frame(card, bg=bg)
        bottom.pack(fill=X, padx=18, pady=(4, 16))
        self.dhikr_preview = Button(bottom, command=self.preview_adhkar, bg=self.colors["accent"],
                                    activebackground=self.colors["accent"], activeforeground=self.colors["on_accent"], relief="flat", fg=self.colors["on_accent"],
                                    font=self._font(11, True), cursor="hand2")
        self.dhikr_preview.pack(side=RIGHT, ipadx=20, ipady=6)
        self.dhikr_note = Label(bottom, bg=bg, fg=self.colors["muted"], font=self._font(9), wraplength=280)
        self.dhikr_note.pack(side=LEFT, padx=6)

    def choose_seconds(self, _event=None):
        self.settings["prayer_seconds"] = 5 + self.seconds_box.current()

    def adjust_volume(self, value):
        level = round(float(value))
        self.settings["adhan_volume"] = level
        self.volume_label.configure(text=f"{TEXT[self.language.get()]['volume']}  {level}%")
        if level == 0 and self.adhan_job is not None:
            self.stop_adhan()

    def persist_volume(self, _event=None):
        self.adjust_volume(self.volume_slider.get())

    def choose_audio(self, _event=None):
        self.stop_adhan()
        self.settings["at_sound"] = "adhan" if self.sound_box.current() == 1 else "notes"

    def stop_adhan(self):
        if self.adhan_job is not None:
            self.root.after_cancel(self.adhan_job)
            self.adhan_job = None
            winsound.PlaySound(None, 0)
        self.stop_audio.configure(state="disabled")

    def save_prayer_sound(self):
        if not self.prayer_sound.get():
            self.stop_adhan()
        self.settings["prayer_sound"] = bool(self.prayer_sound.get())

    def open_banner_settings(self):
        self.show_page("settings")
        self._toggle_card("prayers", True)
        self.root.update_idletasks()
        viewport = self.settings_canvas
        top = self.banner_controls.winfo_rooty() - self.settings_panel.winfo_rooty()
        offset = max(0, top - (viewport.winfo_height() - self.banner_controls.winfo_height()) // 2)
        viewport.yview_moveto(offset / max(1, self.settings_panel.winfo_height()))
        self.test_soon_button.focus_set()

    def open_adhkar(self):
        self.show_page("settings")
        self._toggle_card("adhkar", True)
        self.root.update_idletasks()
        self.settings_canvas.yview_moveto(max(0,self.cards["adhkar"][0].winfo_y()-4)/max(1,self.settings_panel.winfo_height()))
        self.dhikr_preview.focus_set()

    def _translate_adhkar(self, t, rtl):
        side, other = (RIGHT, LEFT) if rtl else (LEFT, RIGHT)
        anchor = "e" if rtl else "w"
        for widget, key in ((self.dhikr_title, "dhikr_title"), (self.dhikr_toggle, "dhikr_enabled"),
                            (self.dhikr_sound_box, "dhikr_sound"), (self.dhikr_interval_label, "dhikr_interval"),
                            (self.dhikr_duration_label, "dhikr_duration")):
            widget.configure(text=t[key], anchor=anchor)
        self.dhikr_toggle.pack_configure(side=side)
        self.dhikr_sound_box.pack_configure(side=other)
        self.dhikr_preview.configure(text=t["dhikr_preview"])
        self.dhikr_preview.pack_configure(side=side)
        self.dhikr_note.pack_configure(side=other)
        self.interval_box.configure(justify=side)
        seconds = [f"{n} " + (("ثوانٍ" if n <= 10 else "ثانية") if rtl else "seconds")
                   for n in range(5, 16)]
        self.duration_box.configure(values=seconds, justify=side)
        self.duration_box.current(self.settings["adhkar_seconds"] - 5)
        self._adhkar_note()

    def _interval_value(self):
        raw = self.dhikr_interval.get().strip()
        if raw.isdecimal() and len(raw) <= 4 and 1 <= int(raw) <= 1440:
            return int(raw)
        return None

    def _adhkar_note(self, waiting=False):
        valid = self._interval_value() is not None
        key = "dhikr_wait" if waiting else ("dhikr_saved" if valid else "dhikr_invalid")
        self.dhikr_note.configure(text=TEXT[self.language.get()][key],
                                  fg=self.colors["muted" if valid else "danger"])

    def _interval_edited(self, event):
        if event.keysym not in ("Return", "Tab", "Escape"):
            self.save_adhkar()

    def save_adhkar(self, _event=None):
        minutes = self._interval_value()
        if not minutes and self.dhikr_enabled.get() and not self.settings["adhkar_enabled"]:
            self.dhikr_enabled.set(False)
        values = dict(adhkar_minutes=minutes or self.settings["adhkar_minutes"],
                      adhkar_enabled=bool(self.dhikr_enabled.get()),
                      adhkar_seconds=5 + self.duration_box.current(),
                      adhkar_sound=bool(self.dhikr_sound.get()))
        self._adhkar_note()
        changed = {key for key, value in values.items() if self.settings[key] != value}
        if not changed:
            return
        self.settings.update(values)


    def _settings_wheel(self, event):
        canvas = self.settings_canvas if self.current_page == "settings" else self.main_canvas
        if self.current_page=="settings" and str(event.widget).startswith(str(self.nav_column)+"."):
            canvas=self.nav_canvas
        if event.delta:
            steps = max(1, abs(event.delta) // 120)
            canvas.yview_scroll(-steps if event.delta > 0 else steps, "units")
        return "break"

    def show_page(self, page: str):
        """Switch between the clean home screen and the separate settings screen."""
        self.current_page = "settings" if page == "settings" else "main"
        self.nav_button.configure(text=TEXT[self.language.get()]["home" if self.current_page == "settings" else "settings"])
        self.nav_button.configure(image=self.nav_icons["main" if self.current_page=="settings" else "settings"], compound=RIGHT if self.language.get()=="ar" else LEFT,width=122)
        self.left_page.pack_forget()
        self.settings_page.pack_forget()
        if self.current_page == "settings":
            self.body.pack_configure(pady=(12, 0))
            self.settings_page.pack(fill=BOTH, expand=True)
            self.settings_canvas.yview_moveto(0)
            self.root.after_idle(self._layout_settings)
            if hasattr(self, "main_scrollbar"):
                self.main_scrollbar.place_forget()
        else:
            self.body.pack_configure(pady=12)
            self.left_page.pack_configure(side=LEFT, fill=BOTH, expand=True)
            self.left_page.pack(fill=BOTH, expand=True)
            if self.timings:
                self.update_next()
            if hasattr(self, "main_scrollbar"):
                self.main_scrollbar.place_forget()

    def _add_background(self):
        """Place the calm Makkah/Madinah image behind the readable UI cards."""
        self.background_image = None
        self.background_layer = Frame(self.root, bg=self.colors["bg"], bd=0, highlightthickness=0)
        self.background_layer.place(relx=0, rely=0, relwidth=1, relheight=1)
        asset_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        asset = asset_root / ("prayer_day.png" if self.theme.get() == "light" else "prayer_background.png")
        if Image is None or not asset.exists():
            return
        try:
            width = max(self.root.winfo_screenwidth(), 1280)
            height = max(self.root.winfo_screenheight(), 720)
            image = Image.open(asset).convert("RGB")
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (width, height), self.colors["bg"])
            left = (width - image.width) // 2
            top = (height - image.height) // 2
            canvas.paste(image, (left, top))
            self.background_image = ImageTk.PhotoImage(canvas)
            Label(self.background_layer, image=self.background_image, bd=0, highlightthickness=0).place(x=0, y=0, relwidth=1, relheight=1)
        except Exception:
            self.background_image = None


    def _field(self, parent, key: str, variable: StringVar):
        label = Label(parent, text="", bg=self.colors["panel"], fg=self.colors["muted"], font=self._font(9), anchor="e")
        label.pack(fill=X, padx=22, pady=(0 if key == "city_label" else 12, 4))
        entry = Entry(parent, textvariable=variable, bg=self.colors["field"], fg=self.colors["text"], insertbackground=self.colors["text"], relief="flat", justify="right", font=self._font(10))
        entry.pack(fill=X, padx=22, ipady=7)
        setattr(self, key, label)

    def clock_label(self, code, lang):
        return format_clock(self.timings[code],lang) if code in self.timings else "—"

    def draw_main_canvas(self):
        if hasattr(self,"main_canvas"):
            home_view.paint(self,PRAYERS,TEXT)

    def filter_countries(self):
        ar = self.language.get() == "ar"
        query = "" if self.country_info() else self.country.get()
        entries = [(normalized(k),normalized(v),k,v) for v,k in COUNTRY_BY_API.items()]
        self.country_box["values"] = matches(entries, query, ar)

    def filter_cities(self):
        info = self.country_info()
        cities, rows, entries = directory(info.get("code"))
        query = self.city.get().strip()
        if query in cities or query in rows:
            query = ""
        self.city_box["values"] = matches(entries, query, self.language.get()=="ar")

    def search_changed(self):
        ar = self.language.get() == "ar"
        code = self.country_info().get("code")
        query = self.search_text.get().strip()
        self.search_hits = search_places(code, query)
        self.search_list.delete(0, END)
        for name,city in self.search_hits:
            region = region_name(code, city, ar)
            self.search_list.insert(END, "  "+(name if ar else city)+("  ·  "+region if region else "")+"  ")
        if self.search_hits:
            self.search_list.configure(height=min(8,len(self.search_hits)), justify="right" if ar else "left")
            self.search_list.selection_set(0)
            self.search_list.pack(fill=X, pady=(4,0), after=self.search_entry)
        else:
            self.search_list.pack_forget()
        if query and not self.search_hits:
            self.search_say("ما لقينا نتيجة. تأكد من الدولة المختارة أو جرّب جزءًا من الاسم" if ar else
                            "No match. Check the selected country or try part of the name.")
        else:
            self.search_note.pack_forget()

    def search_say(self, text):
        ar = self.language.get() == "ar"
        self.search_note.configure(text=text, anchor="e" if ar else "w", justify="right" if ar else "left")
        self.search_note.pack(fill=X, pady=(4,0))

    def search_move(self, step):
        if self.search_hits:
            now = self.search_list.curselection()
            at = min(max((now[0] if now else 0)+step, 0), len(self.search_hits)-1)
            self.search_list.selection_clear(0, END)
            self.search_list.selection_set(at)
            self.search_list.see(at)
        return "break"

    def search_pick(self):
        picked = self.search_list.curselection()
        if not self.search_hits or not picked:
            return
        name, city = self.search_hits[picked[0]]
        ar = self.language.get() == "ar"
        self.city.set(name if ar else city)
        self.update_zone()
        self.search_text.set("")
        self.search_say(f"اخترت {name}. اضغط «حفظ وتحديث» لتطبيقها" if ar else
                        f"{city} selected. Press Save & refresh to apply.")

    def update_city_options(self, event=None):
        info = self.country_info()
        cities, rows, entries = directory(info.get("code"))
        arabic = self.language.get() == "ar"
        current = self.city_api()
        if event is not None and getattr(self, "_chosen_country", None) != self.country_api():
            current = next(iter(rows), "")
        self._chosen_country = self.country_api()
        self.city.set(rows[current][0] if arabic and current in rows else current)
        self.city_box["values"] = list(cities if arabic else rows)
        self.filter_countries()
        self.update_zone()

    def update_zone(self, event=None):
        key = (self.country_info().get("code") or "") + "|" + self.city_api()
        opts = REVIEW.get(key)
        self.zone_label.configure(text="المنطقة الزمنية · الخيار الأول مقترح" if self.language.get()=="ar" else "Time zone · recommended first")
        if self.zone_key == key:
            return
        self.zone_key = key
        self.zone_label.pack_forget()
        self.zone_box.pack_forget()
        if opts:
            self.zone_label.pack(fill=X, pady=(8, 2))
            self.zone_box.configure(values=opts)
            saved = self.settings.get("zones", {}).get(key)
            self.zone_box.set(saved if saved in opts else opts[0])
            self.zone_box.pack(fill=X)


    def is_friday(self) -> bool:
        return self.now_for_location().weekday() == 4

    def display_prayer_name(self, code: str, arabic_name: str, lang: str | None = None) -> str:
        lang = lang or self.language.get()
        if code == "Dhuhr" and self.is_friday():
            return "الجمعة" if lang == "ar" else "Jumu'ah"
        return arabic_name if lang == "ar" else code

    def country_info(self) -> dict:
        selected = self.country.get().strip()
        info = COUNTRY_OPTIONS.get(COUNTRY_BY_API.get(selected, selected))
        if info:
            return info
        q = normalized(selected)
        return next((v for k,v in COUNTRY_OPTIONS.items() if q in (normalized(k),normalized(v["api"]))), {})

    def country_api(self) -> str:
        return self.country_info().get("api", self.country.get().strip())

    def city_api(self) -> str:
        city = self.city.get().strip()
        cities, rows, entries = directory(self.country_info().get("code"))
        if city in rows:
            return city
        if city in cities:
            return cities[city]
        q = normalized(city)
        return next((e for x,y,a,e in entries if q in (x,y)), city)

    def method_key(self) -> str:
        return METHOD_ALIASES.get(self.method.get(), self.method.get())

    def test_upcoming_alert(self):
        item = self.next_prayer()
        if item:
            code, ar_name, _target = item
            friday_stage = "الأذان الأول" if self.is_friday() and code == "Dhuhr" else None
            self.show_alert(False, ar_name, code, friday_stage=friday_stage, preview_minutes=self.lead_minutes)
        else:
            self.show_alert(False, preview_minutes=self.lead_minutes)

    def test_now_alert(self):
        item = self.next_prayer()
        if item:
            code, ar_name, _target = item
            friday_stage = "الأذان الثاني" if self.is_friday() and code == "Dhuhr" else None
            self.show_alert(True, ar_name, code, friday_stage=friday_stage)
        else:
            self.show_alert(True)

    def change_lead(self, _event=None):
        self.lead_minutes = LEAD_OPTIONS[self.lead_box.current()]

    def change_language(self, _event=None):
        lang = next(code for code, name in LANGUAGES.items() if name == self.language_box.get())
        self.language.set(lang)
        self.settings["language"] = lang
        self.apply_language()
        self.update_next()
        self.draw_schedule()

    def apply_language(self):
        lang = self.language.get()
        t = TEXT[lang]
        rtl = lang == "ar"
        self.widget_controls.translate(rtl)
        self.language_box.set(LANGUAGES[lang])
        self.theme_box.configure(values=list(THEME_NAMES[lang].values()))
        self.theme_box.set(THEME_NAMES[lang][self.theme.get()])
        self.lead_box.configure(values=[minute_text(n, lang) for n in LEAD_OPTIONS])
        self.lead_box.set(minute_text(self.lead_minutes, lang))
        method = self.method_key()
        self.method_box.configure(values=list(METHODS if rtl else METHODS_EN.values()))
        self.method.set(method if rtl else METHODS_EN.get(method, method))
        country = self.country_api()
        self.country_box.configure(values=list(COUNTRY_OPTIONS if rtl else COUNTRY_BY_API))
        self.country.set(COUNTRY_BY_API.get(country, country) if rtl else country)
        self.update_city_options()
        self.status.set(t[self.status_key])
        if not self.timings and self.status_key == "error":
            self.next_countdown.set(t["no_data"])
        self.root.title(t["title"])
        self.title_label.config(text=t["title"])
        location=self.settings["country"]
        town=self.settings["city"]
        if rtl:
            location=COUNTRY_BY_API.get(location,location)
            town=directory(COUNTRY_OPTIONS.get(location,{}).get("code"))[1].get(town,[town])[0]
        place=town+("، " if rtl else ", ")+location
        if not town:place="تحديد الموقع" if rtl else "Location"
        elif self.settings.get("auto_location") and self.settings.get("location_source")=="ip":
            place=town+(" · تقديري" if rtl else " · Approx.")
        self.subtitle_label.config(text=place if len(place)<31 else town[:28],compound=RIGHT if rtl else LEFT)
        self.nav_button.configure(compound=RIGHT if rtl else LEFT)
        self.mark.place(relx=1 if rtl else 0,rely=.5,anchor="e" if rtl else "w")
        self.title_label.place(relx=1 if rtl else 0,x=-61 if rtl else 61,rely=.5,anchor="e" if rtl else "w")
        self.nav_wrap.place(relx=0 if rtl else 1,rely=.5,anchor="w" if rtl else "e")
        self.main_heading.config(text="الرئيسية" if self.language.get() == "ar" else "Home")
        self.nav_button.config(text=t["home" if self.current_page == "settings" else "settings"])
        self.city_label.config(text=t["city"])
        self.country_label.config(text=t["country"])
        self.search_label.config(text="ابحث عن مدينتك أو محافظتك أو منطقتك" if rtl else "Search for a city, governorate or region",
                                 anchor="e" if rtl else "w")
        self.search_entry.config(justify="right" if rtl else "left")
        self.search_changed()
        self.method_label.config(text=t["method"])
        self.language_label.config(text=t["language"])
        self.theme_label.config(text=t["theme"])
        self.lead_label.config(text=t["lead"])
        self.enabled_box.config(text=t["enabled"])
        self.save_button.config(text=t["save_refresh"])
        self.save_hint.config(text="الرجوع دون حفظ يلغي التعديلات" if rtl else "Going back discards unsaved changes")
        self.test_soon_button.config(text=t["test_soon"])
        self.sound_toggle.config(text=t["prayer_sound"], anchor="e" if rtl else "w")
        self.at_label.config(text=t["at_sound"], anchor="e" if rtl else "w")
        if desktop.packaged():
            self.settings["at_sound"]="notes"
            self.sound_box.configure(state="disabled")
        self.sound_box.configure(values=t["sounds"], justify="right" if rtl else "left")
        self.sound_box.current(int(self.settings["at_sound"] == "adhan"))
        self.volume_label.pack_configure(side=RIGHT if rtl else LEFT, before=self.volume_slider)
        self.adjust_volume(self.settings["adhan_volume"])
        self.seconds_label.config(text="مدة تنبيه دخول الوقت ومقطع الأذان" if rtl else "Prayer-time alert and adhan duration", anchor="e" if rtl else "w")
        self.seconds_box.configure(values=[f"{n} " + (("ثوانٍ" if n <= 10 else "ثانية") if rtl else "seconds") for n in range(5, 16)], justify="right" if rtl else "left")
        self.seconds_box.current(self.settings["prayer_seconds"] - 5)
        self.stop_audio.configure(text=t["stop_audio"], state="normal" if self.adhan_job else "disabled")
        self.stop_audio.pack_configure(side=LEFT if rtl else RIGHT)
        self.test_now_button.config(text=t["test_now"])
        for i, test in enumerate((self.test_soon_button, self.test_now_button)):
            col = 1-i if rtl else i
            test.grid(row=0, column=col, sticky="ew", ipady=7, padx=(4, 0) if col else (0, 4))
        self.minimize_button.config(text="إخفاء صلاتي" if self.language.get() == "ar" else "Hide Salati")
        self.next_heading.config(text=t["next"])
        self.schedule_heading.config(text=t["schedule"])
        self.settings_heading.config(text=t["settings"])
        self.location_labels()
        for key in self.cards:
            self._render_card(key)
        self.note_label.config(text=t["api_note"])
        if hasattr(self,"desktop"): self.desktop.render()
        for key,ar,en in [
            ("counter",*{"darwin":("عرض الصلاة القادمة في شريط القوائم","Show next prayer in the menu bar"),
                         "win32":("عرض الصلاة القادمة في شريط المهام","Show next prayer by the taskbar")}.get(
                             sys.platform,("عرض عدّاد الصلاة القادمة على سطح المكتب","Show next prayer on the desktop"))),
            ("remaining","عرض الوقت المتبقي للصلاة القادمة","Show time remaining"),
            ("hide_full","إخفاء العداد عند ملء الشاشة","Hide during full-screen games and apps")]:
            self.flag_boxes[key].configure(text=ar if rtl else en,anchor="e" if rtl else "w")
        self.auto_box.configure(anchor="e" if rtl else "w",
            text="البحث تلقائيًا عن التحديثات وإشعاري عند توفرها" if rtl else "Check for updates automatically and notify me")
        self.translate_background(rtl)
        self.translate_iqama()
        self._translate_adhkar(t, rtl)
        anchor, side = ("e", RIGHT) if rtl else ("w", LEFT)


        for label in (self.settings_heading, self.location_section,
                      self.city_label, self.country_label, self.method_label, self.language_label,
                      self.theme_label, self.lead_label, self.enabled_box, self.status_label, self.note_label):
            label.configure(anchor=anchor, justify=side)
        for box in (self.city_box, self.country_box, self.method_box,
                    self.language_box, self.theme_box, self.lead_box):
            box.configure(justify=side)
        self._layout_settings()
        self.root.after_idle(self._layout_settings)

    def _layout_settings(self, _event=None):
        canvas, panel = self.settings_canvas, self.settings_panel
        rtl = self.language.get() == "ar"
        if not hasattr(self,"settings_actions"):
            return
        page=self.settings_page
        tier=2 if page.winfo_width()>=1750 else 1 if page.winfo_width()>=1150 else 0
        if getattr(self.nav_canvas,"tier",None)!=tier:
            self.nav_canvas.tier=tier
            nav_width=(254,300,380)[tier]
            self.nav_canvas.configure(width=nav_width)
            self.settings_heading.configure(font=self._font(15+tier,True))
            for frame,title,_,_,_,_ in self.cards.values():
                title.configure(font=self._font(10+tier,True),pady=(7,10,15)[tier],wraplength=nav_width-46)
                frame.heading.configure(font=self._font(16+tier,True))
            self.save_button.configure(font=self._font(10+tier,True))
            self.save_hint.configure(wraplength=(162,300,410)[tier],font=self._font(9+tier))
        available=max(1,page.winfo_height()-self.settings_actions.winfo_reqheight()-20)
        desired=min(available,max(1,panel.winfo_reqheight()))
        if int(self.settings_viewport["height"])!=desired:
            self.settings_viewport.configure(height=desired)
        wide = page.winfo_width()-int(self.nav_canvas["width"])-32 >= 760
        if self._settings_layout_mode != (wide, rtl):
            self._settings_layout_mode = (wide, rtl)
            for form, blocks in self.settings_field_groups:
                for row in range(3):
                    form.grid_rowconfigure(row, weight=int(row < 2 or not wide))
                for i, block in enumerate(blocks):
                    paired = wide and i < 2
                    col = (1 - i if rtl else i) if paired else 0
                    gap = ((10, 0) if col else (0, 10)) if paired else 0
                    block.grid(row=i // 2 if wide else i, column=col,
                               columnspan=1 if paired else 2, sticky="ew",
                               padx=gap, pady=(0, 10))
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w <= 1 or h <= 1:
            return
        width = w
        for label in (self.status_label, self.note_label):
            label.configure(wraplength=max(1, width - 48))

        height = max(h, panel.winfo_reqheight())
        canvas.itemconfigure(self.settings_window,anchor="nw",width=width,height=0)

        canvas.configure(scrollregion=(0, 0, w, height))
        bar = self.settings_scrollbar
        if height > h:
            side = LEFT if rtl else RIGHT
            if not bar.winfo_manager():
                bar.pack(before=canvas, side=side, fill=Y)
            elif bar.pack_info()["side"] != side:
                bar.pack_configure(side=side)
        else:
            bar.pack_forget()
            canvas.yview_moveto(0)

    def change_theme(self, _event=None):
        """Rebuild the compact UI with the selected light/dark palette."""
        names = THEME_NAMES[self.language.get()]
        theme_key = next(key for key, value in names.items() if value == self.theme_box.get())
        self.theme.set(theme_key)
        self.settings["theme"] = theme_key
        self.rebuild_ui()

    def navigate(self):
        if self.current_page != "settings":
            self.show_page("settings")
            return
        # Discard edits without disturbing the active schedule.
        s = self.committed
        self.settings = deepcopy(s)
        for variable,key in ((self.city,"city"),(self.country,"country"),(self.method,"method"),
                             (self.language,"language"),(self.theme,"theme"),(self.enabled,"enabled"),
                             (self.iq_auto,"iq_auto"),(self.iq_enabled,"iq_enabled"),
                             (self.prayer_sound,"prayer_sound"),(self.dhikr_enabled,"adhkar_enabled"),
                             (self.dhikr_sound,"adhkar_sound"),(self.dhikr_interval,"adhkar_minutes")):
            variable.set(s[key])
        self.auto_updates.set(s["auto_updates"])
        self.keep_running.set(s["keep_running"])
        self.autostart.set(bool(self.startup_original))
        self.lead_minutes = s["lead_minutes"]
        self.current_page = "main"
        self.rebuild_ui()

    def rebuild_ui(self):
        self.widget.stop()
        if hasattr(self,"desktop"):
            self.desktop.counter.stop()
        self.colors = dict(THEMES[self.theme.get()])
        self._close_banner()
        for child in list(self.root.winfo_children()):
            child.destroy()
        self._main_canvas_cache_key = None
        self._build_ui()
        self.apply_language()
        self.draw_schedule()
        self.update_next()

    def location_labels(self):
        ar=self.language.get()=="ar"
        self.loc_toggle.config(text="الموقع وتوقيت الجهاز تلقائيًا" if ar else "Automatic location and PC time")
        self.loc_ip.config(text="تقدير المدينة عبر ipwho.is عند الحاجة" if ar else "Allow IP estimate via ipwho.is",anchor="e" if ar else "w")
        self.loc_retry.config(text=("تحديد الآن" if ar else "Detect now"),state="disabled" if self.locating else "normal")
        hint=TEXT[self.language.get()]["settings_location_section"]
        text="التحديد التلقائي متوقف" if ar else "Automatic location is off"
        if self.locating:
            text="جارٍ تحديد موقع الجهاز…" if ar else "Detecting your location…"
        elif self.loc_error:
            hint=text="تعذّر التحديد. فعّل موقع ويندوز أو اختر مدينتك يدويًا." if ar else "Enable Windows location or select your city manually."
            if sys.platform!="win32":
                hint=text="تعذّر التحديد. اسمح بتقدير المدينة أو اخترها يدويًا" if ar else "Allow the city estimate or select your city manually."
        elif self.auto_place.get() and self.settings.get("city"):
            country=self.settings.get("country","")
            town=self.settings["city"]
            if ar:
                country=COUNTRY_BY_API.get(country,country)
                town=directory(COUNTRY_OPTIONS.get(country,{}).get("code"))[1].get(town,[town])[0]
            src=("موقع ويندوز" if ar else "Windows location") if self.settings.get("location_source")=="windows" else ("تقدير عبر الإنترنت" if ar else "IP estimate")
            text=town+("، " if ar else ", ")+country+"  ·  "+src
        self.manual_hint.config(text=hint,anchor="e" if ar else "w")
        offset=datetime.now().astimezone().strftime("%z")
        clock=offset[0]+str(int(offset[1:3]))+(":"+offset[3:5] if offset[3:5]!="00" else "")
        text+="\n"+("توقيت الجهاز  " if ar else "PC time zone  ")+"UTC"+clock
        self.location_section.config(text=text)
        self.loc_ip.config(state="normal" if not self.locating else "disabled")
        if self.auto_place.get() and not self.loc_error:
            self.zone_label.pack_forget()
            self.zone_box.pack_forget()

    def location_ip(self):
        if self.ip_place.get() and not self.ask_ip():
            self.ip_place.set(False)
            return
        self.persist_fields(ip_location=self.ip_place.get())
        if self.auto_place.get() or self.locating:self.find_location()

    def ask_ip(self):
        ar=self.language.get()=="ar"
        if sys.platform!="win32":
            return messagebox.askyesno("صلاتي" if ar else "Salati",
                "هل تسمح لصلاتي بتقدير مدينتك عبر ipwho.is؟ ستطّلع الخدمة على عنوان الإنترنت العام وقد تخطئ مع VPN. يمكنك إلغاء الإذن من الإعدادات أو اختيار المدينة بنفسك." if ar else
                "Allow Salati to estimate your city with ipwho.is? It sees your public IP and VPNs may affect accuracy. You can turn this off in settings or select a city yourself.",parent=self.root)
        return messagebox.askyesno("صلاتي" if ar else "Salati",
            "تعذّر تحديد موقع ويندوز. هل تسمح بتقدير المدينة عبر ipwho.is؟ ستطّلع الخدمة على عنوان الإنترنت العام وقد تخطئ مع VPN. يمكنك إلغاء الإذن من الإعدادات." if ar else
            "Allow ipwho.is to estimate your city when Windows location is unavailable? It sees your public IP and VPNs may affect accuracy. You can turn this off in settings.",parent=self.root)

    def location_switch(self):
        if self.auto_place.get():self.find_location()
        else:
            self.loc_seq+=1
            self.locating=self.loc_error=False
            self.persist_fields(auto_location=False)
            self.zone_key=None
            self.update_zone()
            self.location_labels()
            if self.committed.get("city"):self.fetch_today()

    def find_location(self,ip_only=False):
        if self.closing:return
        self.loc_seq+=1
        seq=self.loc_seq
        self.locating=True
        self.loc_error=False
        self.location_labels()
        allow=self.ip_place.get()
        initial=(self.country_api(),self.city_api())
        def work():
            try:result=auto_location.detect(allow,ip_only)
            except Exception:result=None
            if not self.closing:self.root.after(0,lambda:finish(result))
        def finish(result):
            if seq!=self.loc_seq or self.closing:return
            self.locating=False
            if initial!=(self.country_api(),self.city_api()):
                self.auto_place.set(False)
                self.location_labels()
                return
            if not result and not allow and "ip_location" not in self.committed and self.root.state()!="withdrawn":
                approved=self.ask_ip()
                self.ip_place.set(approved)
                self.persist_fields(ip_location=approved)
                if approved:return self.find_location(True)
            if not result:
                self.loc_error=True
                self.auto_place.set(bool(self.committed.get("auto_location")) and bool(self.committed.get("city")))
                self.location_labels()
                if self.committed.get("city"):
                    self.fetch_today()
                else:
                    self.status.set("اختر مدينتك من الإعدادات" if self.language.get()=="ar" else "Select a city in settings")
                    self.show_page("settings")
                    self._toggle_card("location",True)
                return
            result["auto_location"]=True
            if not self.committed.get("city") and result["country"]!="Saudi Arabia":
                result["method"]="رابطة العالم الإسلامي"
                self.method.set(result["method"])
            try:self.persist_fields(**result)
            except OSError as e:
                self.loc_error=True
                self.location_labels()
                messagebox.showerror(self.root.title(),str(e))
                return
            self.auto_place.set(True)
            self.country.set(result["country"])
            self.city.set(result["city"])
            self.timings,self.date_info={},{}
            self.previous_times=self.tomorrow=None
            self.status_key="loading"
            self.zone_check=time.monotonic()+60
            self.apply_language()
            self.draw_schedule()
            if hasattr(self,"desktop"):self.desktop.counter.refresh()
            self.fetch_today()
        threading.Thread(target=work,name="SalatiLocation",daemon=True).start()

    def refresh(self):
        if self._interval_value() is None:
            self._toggle_card("adhkar",True)
            self.interval_box.focus_set()
            self._adhkar_note()
            return
        self.save_adhkar()
        if self.country_api() != getattr(self, "_chosen_country", self.country_api()) and self.country_info():
            self.update_city_options(True)
        if not self.city_api() or not self.country_api():
            self.status.set(TEXT[self.language.get()]["no_data"])
            return
        self.loc_seq+=1
        self.locating=False
        if (self.settings["city"], self.settings["country"]) != (self.city_api(), self.country_api()):
            self.settings["auto_location"]=False
            self.auto_place.set(False)
            self.loc_error=False
            self.last_alerts.clear()
            self.previous_times = None
        self.update_zone()
        if self.zone_key in REVIEW:
            if self.settings.get("zones", {}).get(self.zone_key) != self.zone_box.get():
                self.last_alerts.clear()
            self.settings.setdefault("zones", {})[self.zone_key] = self.zone_box.get()
        self.settings.update({
            "keep_running": bool(self.keep_running.get()),
            "auto_updates": bool(self.auto_updates.get()),
            "city": self.city_api(),
            "country": self.country_api(),
            "method": self.method_key(),
            "language": self.language.get(),
            "theme": self.theme.get(),
            "lead_minutes": self.lead_minutes,
            "enabled": bool(self.enabled.get()),
        })
        change_startup = self.startup_available and self.autostart.get() != bool(self.startup_original)
        if change_startup:
            command = desktop.startup_command() if self.autostart.get() else None
            try:
                desktop.set_startup_value(command)
            except OSError as exc:
                self._toggle_card("background", True)
                msg = f"تعذّر تغيير التشغيل مع {SYSTEM_AR}" if self.language.get()=="ar" else f"Unable to change {SYSTEM_EN} startup"
                messagebox.showerror(self.root.title(), f"{msg}\n{exc}")
                return
        try:
            save_settings(self.settings)
        except OSError as exc:
            if change_startup:
                try:
                    desktop.set_startup_value(self.startup_original)
                except OSError:
                    self.load_startup_state()
            messagebox.showerror(self.root.title(),str(exc))
            return
        if change_startup:
            self.startup_original = command
        old=self.committed
        self.committed=deepcopy(self.settings)
        if hasattr(self, "desktop"):
            self.desktop.preferences_changed(old)
        if any(old[k]!=self.committed[k] for k in ("adhkar_enabled","adhkar_minutes")):
            self.dhikr_schedule.restart(self.committed)
        if not self.committed["adhkar_enabled"] and self.banner_kind=="adhkar":
            self._close_banner()
        changed=any(old.get(k)!=self.committed.get(k) for k in ("city","country","method","zones","auto_location"))
        self.apply_language()
        self.save_hint.configure(text="تم حفظ الإعدادات ✓" if self.language.get()=="ar" else "Settings saved ✓")
        self.root.after(2000, self.reset_save_hint)
        if changed or not self.timings:
            self.tomorrow = self.previous_times = None
            self.timings, self.date_info = {}, {}
            if hasattr(self,"desktop"):
                self.desktop.counter.refresh()
            self.status_key="loading"
            self.status.set(TEXT[self.language.get()]["loading"])
            self.fetch_today()
        else:
            self.update_next()

    def reset_save_hint(self):
        self.save_hint.configure(text="الرجوع دون حفظ يلغي التعديلات" if self.language.get()=="ar" else "Going back discards unsaved changes")

    def fetch_today(self):
        if not self.committed.get("city") or not self.committed.get("country"):
            self.fetch_date=self.now_for_location().date()
            return
        self.fetch_date = self.now_for_location().date()
        self.retry_at = None
        self.loading = True
        self.request_id=getattr(self,"request_id",0)+1
        threading.Thread(target=self._fetch_timings,args=(self.request_id,self.committed),daemon=True).start()

    def _fetch_timings(self,request_id,settings):
        try:
            country, city = settings["country"], settings["city"]
            code = COUNTRY_OPTIONS.get(COUNTRY_BY_API.get(country), {}).get("code")
            point = directory(code)[1].get(city, (None, None))[1]
            params = {"method": METHODS.get(settings["method"], 4)}
            endpoint = API_ROOT
            day = self.fetch_date
            if point:
                lat, lon, zone = point
                key = code + "|" + city
                saved = settings.get("zones", {}).get(key)
                if saved in REVIEW.get(key, []):
                    zone = saved
                if settings.get("auto_location"):
                    zone=auto_location.pc_zone() or zone
                day = datetime.now(ZoneInfo(zone)).date()
                endpoint = API_ROOT.replace("timingsByCity", "timings")
                params.update(latitude=lat, longitude=lon, timezonestring=zone)
            else:
                params.update(city=city, country=country)
            for attempt in range(2):
                data, values, estimated = fetch_day(endpoint, params, day)
                tz = ZoneInfo(zone if point else data["meta"]["timezone"])
                local_day = datetime.now(tz).date()
                if local_day == day:
                    break
                day = local_day
            else:
                raise ValueError("Local date changed twice")
            def accept():
                if request_id != self.request_id:
                    return
                self.estimated=estimated
                self.timezone=tz
                self.fetch_date=day
                self.date_info=data.get("date") or {}
                self.timings=values
                self._data_ready()
            if not self.closing:
                self.root.after(0,accept)
                # Prime the next local day once for both the home view and the counter.
                try:
                    future=day+timedelta(days=1)
                    result=fetch_day(endpoint,params,future)
                    def cache():
                        if request_id==self.request_id:
                            self.tomorrow=(future,result)
                    if not self.closing:
                        self.root.after(0,cache)
                except Exception:
                    pass
        except Exception as exc:
            if self.closing:
                return
            error_text=str(exc)
            self.root.after(0,lambda: self._data_failed(error_text) if request_id==self.request_id else None)

    def _data_ready(self):
        self.loading = False
        if hasattr(self,"desktop"):
            self.desktop.counter.refresh()
        self.status_key = "ready"
        self.status.set(TEXT[self.language.get()]["ready"])
        self.draw_schedule()
        self.update_next()

    def _data_failed(self, _error: str):
        self.retry_at = time.monotonic() + 60
        if self.timings and self.fetch_date==self.now_for_location().date():
            self._data_ready()
            return
        self.loading = False
        self.timings = {}
        self.status_key = "error"
        self.status.set(TEXT[self.language.get()]["error"])
        self.next_name.set("—")
        self.next_time.set("—")
        self.next_countdown.set(TEXT[self.language.get()]["no_data"])
        self.date_info = {}
        self.draw_schedule()

    def draw_schedule(self):
        if hasattr(self, "main_canvas"):
            self.draw_main_canvas()
        for child in self.schedule.winfo_children():
            child.destroy()
        lang = self.language.get()
        if not self.timings:
            Label(self.schedule, text=TEXT[lang]["no_data"], bg=self.colors["panel"], fg=self.colors["muted"], font=self._font(10), anchor="e").pack(fill=X, padx=10, pady=30)
            return
        for code, ar_name in PRAYERS:
            next_item = self.next_prayer()
            is_next = bool(next_item and next_item[0] == code)
            row = Frame(self.schedule, bg=self.colors["selection"] if is_next else self.colors["panel2"])
            row.pack(fill=X, pady=4)
            name = self.display_prayer_name(code, ar_name, lang)
            row_bg = self.colors["selection"] if is_next else self.colors["panel2"]
            row_fg = "#ffffff" if is_next else self.colors["text"]
            time_fg = "#ffffff" if is_next else self.colors["accent"]
            Label(row, text=name, bg=row_bg, fg=row_fg, font=self._font(11, True), anchor="e").pack(side=RIGHT, padx=16, pady=10)
            Label(row, text=format_clock(self.timings[code], lang), bg=row_bg, fg=time_fg, font=self._font(12, True), anchor="w").pack(side=LEFT, padx=16, pady=10)

    def now_for_location(self):
        return datetime.now(self.timezone)

    def active_delay(self,key):
        if self.committed["iq_auto"] and key in IQ_AUTO:
            return IQ_AUTO[key]
        return self.committed["iq_minutes"][key]

    def iq_delay(self, key):
        if self.iq_auto.get() and key in IQ_AUTO:
            return IQ_AUTO[key]
        return self.settings["iq_minutes"][key]

    def change_iq_mode(self):
        self.settings["iq_auto"]=self.iq_auto.get()
        self.translate_iqama()
        self.update_next()

    def target_clock(self, target):
        return format_clock(target.strftime('%H:%M'),self.language.get())

    def iq_clock(self, code, now):
        if code not in self.timings:
            return "—"
        key="Friday" if code=="Dhuhr" and now.weekday()==4 else code
        delay=self.iq_delay(key)
        if not delay:
            return "—"
        h,m=map(int,self.timings[code].split(":"))
        target=now.replace(hour=h,minute=m,second=0,microsecond=0)+timedelta(minutes=delay)
        return format_clock(target.strftime("%H:%M"),self.language.get())

    def home_event(self, now):
        # Keep the adhan schedule separate from the visible countdown.
        candidates=[]
        schedules=[(now.date(),self.timings)]
        if self.previous_times and self.previous_times[0]==now.date()-timedelta(days=1):
            schedules.append(self.previous_times)
        for day,times in schedules:
            for code,ar in PRAYERS:
                if code not in times:
                    continue
                hour,minute=map(int,times[code].split(":"))
                start=datetime.combine(day,datetime.min.time(),tzinfo=now.tzinfo).replace(hour=hour,minute=minute)
                kind="Friday" if code=="Dhuhr" and day.weekday()==4 else code
                end=start+timedelta(minutes=self.iq_delay(kind))
                if start<=now<end:
                    candidates.append((start,code,ar,end))
        if candidates:
            start,code,ar,end=max(candidates)
            return (code,self.display_prayer_name(code,ar),end),start
        return self.next_prayer(),None


    def counter_rows(self):
        return [(k,self.display_prayer_name(k,n),format_clock(self.timings[k],self.language.get()))
                for k,n in PRAYERS if k in self.timings]

    def next_prayer(self):
        if not self.timings:
            return None
        now = self.now_for_location()
        for code, ar_name in PRAYERS:
            if code not in self.timings:
                continue
            hour, minute = map(int, self.timings[code].split(":")[:2])
            candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if candidate > now:
                return code, self.display_prayer_name(code, ar_name), candidate
        code, ar_name = next(pair for pair in PRAYERS if pair[0] in self.timings)
        tomorrow = now + timedelta(days=1)
        times=self.tomorrow[1][1] if self.tomorrow and self.tomorrow[0]==tomorrow.date() else self.timings
        hour, minute = map(int, times[code].split(":")[:2])
        return code, self.display_prayer_name(code, ar_name), tomorrow.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def update_next(self):
        item, iq_start = self.home_event(self.now_for_location())
        if not item:
            return
        code, ar_name, target = item
        lang = self.language.get()
        self.next_name.set(ar_name)
        self.next_time.set(format_clock(target.strftime("%H:%M"), lang))
        delta = target - self.now_for_location()
        self.next_countdown.set(self.format_remaining(int(delta.total_seconds()), lang))
        if hasattr(self, "main_canvas"):
            self.draw_main_canvas()

    @staticmethod
    def format_remaining(total_seconds: int, lang: str) -> str:
        """Show the remaining time as hours and minutes, without seconds."""
        total_seconds = max(0, total_seconds)
        hours, remainder = divmod(total_seconds, 3600)
        minutes = remainder // 60
        if lang == "ar":
            parts = []
            if hours:
                if hours == 1:
                    hour_text = "ساعة"
                elif hours == 2:
                    hour_text = "ساعتان"
                elif hours <= 10:
                    hour_text = f"{hours} ساعات"
                else:
                    hour_text = f"{hours} ساعة"
                parts.append(hour_text)
            if minutes or not parts:
                parts.append(minute_text(minutes, lang))
            return f"{TEXT[lang]['remaining']}: " + " و ".join(parts)
        parts = []
        if hours:
            parts.append("1 hour" if hours == 1 else f"{hours} hours")
        if minutes or not parts:
            parts.append(minute_text(minutes, lang))
        return f"{TEXT[lang]['remaining']}: " + " and ".join(parts)

    @staticmethod
    def _target(day, value):
        try:
            h,m=map(int,value.split(":")[:2])
            return day.replace(hour=h,minute=m,second=0,microsecond=0)
        except (ValueError, AttributeError):
            return None

    def _deliver_once(self, key, *args, **kwargs):
        if key not in self.last_alerts and self.show_alert(*args, **kwargs) is not False:
            self.last_alerts.add(key)

    def tick(self):
        try:
            self._refresh_day()
            self.scheduled_alert=True
            try:
                self._scheduled_prayers()
            finally:
                self.scheduled_alert=False
            self._refresh_views()
        finally:
            if not self.closing:
                self.root.after(1000, self.tick)

    def _refresh_day(self):
        if self.committed.get("auto_location") and not self.locating and time.monotonic()>=self.zone_check:
            self.zone_check=time.monotonic()+60
            zone=auto_location.pc_zone()
            if zone and self.committed.get("pc_zone") and zone!=self.committed["pc_zone"]:
                self.persist_fields(pc_zone=zone)
                self.find_location()
        today = self.now_for_location().date()
        if not self.loading and (today != self.fetch_date or
                                 (self.retry_at is not None and time.monotonic() >= self.retry_at)):
            if today != self.fetch_date:
                self.previous_times = (self.fetch_date, self.timings.copy())
                self.timings = {}
                self.date_info = {}
                self.last_alerts.clear()
                if self.tomorrow and self.tomorrow[0]==today:
                    data,self.timings,self.estimated=self.tomorrow[1]
                    self.date_info=data.get("date") or {}
                    self.tomorrow=None
                    self.draw_schedule()
            self.fetch_today()

    def _scheduled_prayers(self):
        if self.committed["enabled"] and self.timings:
            now = self.now_for_location()
            friday = self.is_friday()
            for code, ar_name in PRAYERS:
                target = self._target(now, self.timings.get(code))
                if target is None:
                    continue
                display_name = self.display_prayer_name(code, ar_name)
                kind = "Friday" if friday and code=="Dhuhr" else code
                combined = self.committed["iq_enabled"] and self.active_delay(kind) == 5
                if friday and code == "Dhuhr":
                    first_target = target - timedelta(minutes=FRIDAY_FIRST_ADHAN_MINUTES)
                    if 0 <= (now - first_target).total_seconds() < 120:
                        key = f"friday-first:{now.date()}"
                        self._deliver_once(key, False, display_name, code, friday_stage="الأذان الأول")
                    if not combined and 0 <= (now - target).total_seconds() < 120:
                        key = f"friday-second:{now.date()}"
                        self._deliver_once(key, True, display_name, code, friday_stage="الأذان الثاني")
                    continue
                if not combined and 0 <= (now - target).total_seconds() < 120:
                    key = f"now:{now.date()}:{code}"
                    self._deliver_once(key, True, display_name, code)
                lead_target = target - timedelta(minutes=int(self.committed["lead_minutes"]))
                if now < target and 0 <= (now - lead_target).total_seconds() < 120:
                    key = f"soon:{now.date()}:{code}"
                    self._deliver_once(key, False, display_name, code)
        self.check_iqama(self.now_for_location())

    def _refresh_views(self):
        self.widget.refresh()
        if self.root.state() not in ("withdrawn","iconic") and self.current_page=="main":
            self.update_next()
        if hasattr(self,"desktop") and self.committed["counter"]:
            self.desktop.counter.tick()
        if self.dhikr_schedule.ready() and self.active_banner is None:
            self._show_adhkar()
            self.dhikr_schedule.restart(self.committed)


    def preview_adhkar(self):
        if self.banner_kind == "prayer":
            self._adhkar_note(waiting=True)
            return
        self._show_adhkar(preview=True)

    def _show_adhkar(self, preview=False):
        lang = self.language.get()
        overlay, canvas = self._new_banner("preview" if preview else "adhkar", adhkar.WIDTH, adhkar.HEIGHT)
        prefs=self.settings if preview else self.committed
        adhkar.draw_banner(canvas, self.dhikr_schedule.phrase(lang), lang)
        self._slide_banner(overlay, adhkar.WIDTH, adhkar.HEIGHT, prefs["adhkar_seconds"] * 1000)
        if prefs["adhkar_sound"] and winsound and self.adhan_job is None:
            threading.Thread(target=reminder_audio.play, args=(winsound, "adhkar"), daemon=True).start()

    @staticmethod
    def _rounded_box(canvas: Canvas, x1: int, y1: int, x2: int, y2: int, radius: int, fill: str, outline: str = "", width: int = 1):
        """Draw a rounded rectangle using Canvas primitives (no extra packages)."""
        radius = min(radius, max(1, (x2 - x1) // 2), max(1, (y2 - y1) // 2))
        canvas.create_rectangle(x1 + radius, y1, x2 - radius, y2, fill=fill, outline=outline, width=width)
        canvas.create_rectangle(x1, y1 + radius, x2, y2 - radius, fill=fill, outline=outline, width=width)
        for box, start in (
            ((x1, y1, x1 + radius * 2, y1 + radius * 2), 90),
            ((x2 - radius * 2, y1, x2, y1 + radius * 2), 0),
            ((x1, y2 - radius * 2, x1 + radius * 2, y2), 180),
            ((x2 - radius * 2, y2 - radius * 2, x2, y2), 270),
        ):
            canvas.create_arc(*box, start=start, extent=90, fill=fill, outline=outline, width=width)

    def _close_banner(self):
        overlay = self.active_banner
        if overlay is None:
            return
        self.active_banner = None
        self.banner_kind = None
        if overlay.slide_job:
            overlay.after_cancel(overlay.slide_job)
        if self.adhan_job is not None:
            self.stop_adhan()
        overlay.destroy()
        self._adhkar_note()

    def _new_banner(self, kind, width, height):
        self._close_banner()
        overlay = Toplevel(self.root)
        overlay.withdraw()
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        self.active_banner = overlay
        self.banner_kind = kind
        overlay.slide_job = None
        canvas_bg = "#010203"
        try:
            overlay.attributes("-transparentcolor", canvas_bg)
        except Exception:
            canvas_bg = "#09111f"
            if sys.platform != "win32":
                canvas_bg = overlay_background(overlay, canvas_bg)
        overlay.configure(bg=canvas_bg)
        canvas = Canvas(overlay, width=width, height=height, bg=canvas_bg, highlightthickness=0, bd=0)
        canvas.pack(fill=BOTH, expand=True)
        return overlay, canvas

    def show_alert(self, is_now: bool, prayer_ar: str | None = None, prayer_en: str | None = None,
                   friday_stage: str | None = None, preview_minutes: int | None = None, iqama=None):
        """Show a polished top banner that slides down and retracts upward."""
        lang = self.language.get()
        if not prayer_ar:
            prayer_ar = "الصلاة" if lang == "ar" else "Prayer"
            prayer_en = "Prayer"
        scheduled=getattr(self,"scheduled_alert",False)
        minutes=int((self.committed if scheduled else self.settings)["lead_minutes"])
        if scheduled and not is_now and not friday_stage and iqama is None:
            current=self.now_for_location()
            target=self._target(current,self.timings.get(prayer_en))
            if target:
                minutes=max(1,round((target-current).total_seconds()/60))
        duration = minute_text(preview_minutes or minutes, lang)
        prayer = self.display_prayer_name(prayer_en, prayer_ar, lang) if prayer_en else prayer_ar
        overlay, canvas = self._new_banner("prayer", glass_banner.WIDTH, glass_banner.HEIGHT)
        try:
            overlay.attributes("-alpha", 0.96)
            hhmm = self.timings.get(prayer_en)
            if hhmm and friday_stage == "الأذان الأول":
                first = datetime.strptime(hhmm, "%H:%M") - timedelta(minutes=FRIDAY_FIRST_ADHAN_MINUTES)
                hhmm = first.strftime("%H:%M")
            if iqama is not None:
                hhmm=iqama.strftime("%H:%M")
                left=max(1,round((iqama-self.now_for_location()).total_seconds()/60)) if scheduled else 5
                headline=f"باقي ٥ دقائق على إقامة {prayer}" if lang=="ar" else f"{prayer} iqamah in 5 minutes"
                if is_now:
                    headline=f"أذان {prayer} · الإقامة بعد ٥ دقائق" if lang=="ar" else f"{prayer} now · Iqamah in 5 min"
                if left!=5:
                    headline=headline.replace("٥",str(left)).replace("5 min",f"{left} min")
            elif friday_stage:
                stage = "First adhan" if friday_stage == "الأذان الأول" else "Second adhan"
                headline = f"{friday_stage} لصلاة الجمعة" if lang == "ar" else f"Jumu'ah · {stage}"
            elif lang == "ar":
                name = f"صلاة {prayer}" if prayer_en != "Prayer" else "الصلاة"
                headline = f"حان الآن وقت {name}" if is_now else f"تبقّى على {name} {duration}"
            else:
                headline = f"It's time for {prayer}" if is_now else f"{prayer} in {duration}"
            subline = format_clock(hhmm, lang) if hhmm else ("معاينة" if lang == "ar" else "Preview")
            if iqama is not None:
                subline=("الإقامة " if lang=="ar" else "Iqamah ")+subline
                if preview_minutes:
                    subline+= " · تجربة" if lang=="ar" else " · Preview"
            if getattr(self, "estimated", False) and self.timings:
                subline += " · تقديري" if lang == "ar" else " · Estimated"
            progress = glass_banner.draw(canvas, is_now, lang, headline, subline,
                                         hhmm or self.now_for_location().strftime("%H:%M"))
        except (OSError, ValueError, TclError):
            self._close_banner()
            return False
        self._start_prayer_banner(overlay, is_now, glass_banner.WIDTH, glass_banner.HEIGHT, progress)

    def _start_prayer_banner(self, overlay, is_now, width, height, progress=None):
        prefs=self.committed if getattr(self,"scheduled_alert",False) else self.settings
        seconds = prefs["prayer_seconds"] if is_now else 5
        if winsound and prefs["prayer_sound"]:
            self.stop_adhan()
            cue = "now" if is_now else "soon"
            if is_now and prefs["at_sound"] == "adhan":
                try:
                    level = prefs["adhan_volume"]
                    if level == 0:
                        self._slide_banner(overlay, width, height, seconds * 1000, progress)
                        return
                    clip = Path(self.audio_folder.name) / f"{seconds}.wav"
                    reminder_audio.scale_clip(glass_banner.ASSETS / "adhan_audio" / clip.name, clip, level)
                    winsound.PlaySound(str(clip),
                                       winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                    self.adhan_job = self.root.after(seconds * 1000, self.stop_adhan)
                    self.stop_audio.configure(state="normal")
                except (OSError, RuntimeError):
                    pass
            if self.adhan_job is None:
                threading.Thread(target=reminder_audio.play, args=(winsound, cue), daemon=True).start()
        self._slide_banner(overlay, width, height, seconds * 1000, progress)

    def _slide_banner(self, overlay, width, height, hold_ms, update_progress=None):
        screen_width = overlay.winfo_screenwidth()
        x = (screen_width - width) // 2
        y_end = 18
        if sys.platform.startswith("linux"):
            # One X screen can span several monitors; stay on the main one below its panel.
            try:
                left, top, right, _ = desktop.work_area()
                x, y_end = left + (right - left - width) // 2, top + 18
            except Exception:
                pass
        y_start = -height - 14
        overlay.geometry(f"{width}x{height}+{x}+{y_start}")
        overlay.deiconify()
        if sys.platform != "win32":
            overlay.update_idletasks()
            round_corners(overlay, width, height, height // 2 if height > 80 else 23)

        def move_to(y: int):
            overlay.geometry(f"{width}x{height}+{x}+{y}")

        def ease_out(progress: float) -> float:
            return 1 - (1 - progress) ** 3

        def slide_in(step: int = 0):
            total = 16
            progress = min(1.0, step / total)
            move_to(round(y_start + (y_end - y_start) * ease_out(progress)))
            if step < total:
                overlay.slide_job = overlay.after(16, lambda: slide_in(step + 1))
            elif update_progress:
                hold_until(time.monotonic() + hold_ms / 1000)
            else:
                overlay.slide_job = overlay.after(hold_ms, slide_out)

        def hold_until(deadline):
            remaining_ms = max(0, (deadline - time.monotonic()) * 1000)
            update_progress(min(1.0, remaining_ms / hold_ms))
            if remaining_ms:
                overlay.slide_job = overlay.after(min(32, math.ceil(remaining_ms)), hold_until, deadline)
            else:
                slide_out()

        def slide_out(step: int = 0):
            total = 12
            progress = min(1.0, step / total)
            move_to(round(y_end + (y_start - y_end) * ease_out(progress)))
            if step < total:
                overlay.slide_job = overlay.after(16, lambda: slide_out(step + 1))
            else:
                overlay.slide_job = None
                self._close_banner()

        slide_in()

    def close(self):
        if self.closing:
            return
        self.closing = True
        self.request_id = getattr(self,"request_id",0)+1
        # Exit must end the Tk loop even if a clip is locked or a window is already gone.
        self.root.quit()
        try:
            if hasattr(self,"desktop"):
                self.desktop.stop()
            for cleanup in (self.stop_adhan, self._close_banner, self.audio_folder.cleanup):
                try:
                    cleanup()
                except (OSError, RuntimeError, TclError):
                    pass
        finally:
            try:
                self.root.destroy()
            except TclError:
                pass


if __name__ == "__main__":
    start_hidden = "--background" in sys.argv[1:]
    event = desktop.instance(activate=not start_hidden)
    if event is None:sys.exit(0)
    if sys.platform == "win32" and not desktop.packaged():
        desktop.ct.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Salati.Desktop")
    root = Tk()
    app = PrayerDesk(root, start_hidden=start_hidden)
    app.desktop=desktop.Desktop(app,event)
    if "--prayer-style" in sys.argv:
        root.after(300, app.open_banner_settings)
    elif "--iqama" in sys.argv:
        def open_iqama():
            app.show_page("settings")
            app._toggle_card("iqama", True)
        root.after(300, open_iqama)
    elif "--auto-location" in sys.argv:
        def open_location():
            app.show_page("settings")
            app._toggle_card("auto_location",True)
        root.after(350, open_location)
    elif "--location" in sys.argv:
        root.after(300, lambda: app.show_page("settings"))
    elif "--adhkar" in sys.argv:
        root.after(300, app.open_adhkar)
    root.mainloop()
