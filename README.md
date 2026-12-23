<p align="center">
  <img src="build/store/Assets/Logo256.png" width="108" alt="شعار صلاتي">
</p>

<h1 align="center">صلاتي | Salati</h1>

<p align="center" dir="rtl">
  اعرف كم بقي على الصلاة من سطح مكتبك على ويندوز وماك ولينكس، واضبط تنبيهات الأذان والإقامة والأذكار حسب يومك.
</p>

<h2 align="center">التحميل | Download</h2>

<table align="center">
  <tr>
    <th align="center">ويندوز<br>Windows 10 / 11</th>
    <th align="center">ماك<br>macOS</th>
    <th align="center">لينكس<br>Linux x86-64</th>
  </tr>
  <tr>
    <td align="center"><strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-Setup.exe">Salati-Setup.exe</a></strong></td>
    <td align="center">
      <strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-macOS-AppleSilicon.dmg">Apple Silicon (M1 وأحدث)</a></strong><br>
      <strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-macOS-Intel.dmg">Intel</a></strong>
    </td>
    <td align="center">
      <strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-Linux-x86_64.AppImage">AppImage (كل التوزيعات)</a></strong><br>
      <strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-Linux-amd64.deb">deb (أوبنتو وديبيان)</a></strong>
    </td>
  </tr>
  <tr>
    <td align="center">العدّاد في زاوية شريط المهام</td>
    <td align="center">العدّاد في شريط القوائم أعلى الشاشة</td>
    <td align="center">العدّاد أسفل يمين سطح المكتب</td>
  </tr>
</table>

<p align="center">
  <a href="https://github.com/abujneeh/salati/releases">جميع الإصدارات</a>
  · <a href="CHANGELOG.md">سجل التغييرات</a>
  · مجاني · العربية والإنجليزية
</p>

<div dir="rtl">

## ابدأ من هنا

1. حمّل الملف المناسب لجهازك من الجدول أعلاه:
   - **ويندوز** — شغّل المثبّت واتبع الخطوات.
   - **ماك** — افتح ملف dmg واسحب صلاتي إلى مجلد التطبيقات. النسخة غير موقّعة من Apple، فإذا منعها النظام أول مرة افتح **إعدادات النظام ← الخصوصية والأمن** واضغط **فتح على أي حال**. لمعرفة نوع جهازك افتح قائمة Apple ثم **حول هذا الـ Mac**.
   - **لينكس (AppImage)** — من خصائص الملف اسمح بتشغيله كبرنامج ثم افتحه. **(deb)** — افتحه بمثبّت البرامج أو نفّذ `sudo apt install ./Salati-Linux-amd64.deb`.
2. عند أول تشغيل، راجع المدينة التي اكتشفها صلاتي تلقائيًا. يمكنك تغييرها من **الإعدادات ← الاختيار اليدوي وطريقة الحساب** ثم الضغط على **حفظ وتحديث**.
3. اضغط على **عدّاد الصلاة** لعرض مواقيت اليوم. تظهر الصلاة القادمة بلون مميّز.

في ويندوز، إذا كنت تلعب بملء الشاشة اضغط مفتاح **ويندوز** لإظهار شريط المهام ورؤية العدّاد. وعندما تضيق المساحة بجوار الأيقونات، ينتقل العدّاد إلى حافة سطح المكتب حتى لا يحجبها. في لينكس يختفي العدّاد عند ملء الشاشة، وقد لا يكتشف ذلك في جلسات Wayland.

## الموقع التلقائي وتوقيت الجهاز

يستخدم صلاتي موقع ويندوز عند أول تشغيل ويختار أقرب مدينة من دليل محلي. إذا حدّثت نسخة سابقة، تظل مدينتك محفوظة. لتفعيل التحديد التلقائي افتح **الإعدادات ← الموقع التلقائي وتوقيت الجهاز** واضغط **تحديد الآن**. يعتمد هذا الوضع على المنطقة الزمنية في ويندوز، فراجع إعدادات الساعة إذا كنت مسافرًا.

في ماك ولينكس، أو إذا تعذّر موقع ويندوز، تستطيع السماح بتقدير المدينة عبر [ipwho.is](https://ipwho.is). تطّلع الخدمة عندها على عنوان الإنترنت العام وقد تعطي نتيجة غير دقيقة مع VPN. يمكنك إلغاء الإذن من القسم نفسه. يستخدم صلاتي إحداثيات المدينة من الدليل لجلب المواقيت من AlAdhan ولا يرسل إليه إحداثيات جهازك الدقيقة.

## خصّص التنبيهات

- **قبل الأذان** — اختر قبل الموعد بكم دقيقة تريد التذكير.
- **عند دخول الوقت** — اختر صوت التنبيه وحدّد مدة ظهوره وتشغيل مقطع الأذان.
- **الإقامة** — اضبط عدد الدقائق بين الأذان والإقامة لكل صلاة حسب مسجدك. يصلك التذكير قبل الإقامة بخمس دقائق عند تفعيل تنبيهات الصلاة والإقامة.
- **الأذكار** — حدّد الفاصل بين التذكيرات بالدقائق، ومدة ظهور كل ذكر على الشاشة بالثواني.

يمكنك تغيير اللغة والمظهر، وإخفاء العدّاد أثناء اللعب بملء الشاشة. لاستمرار التنبيهات بعد إغلاق النافذة، فعّل **التشغيل في الخلفية** واترك الجهاز مستيقظًا.

## تحديث صلاتي

افتح **الإعدادات** ثم **التحديثات والخروج** واضغط **التحقق من التحديثات**. إذا ظهر إصدار جديد، احفظ تغييراتك واختر **تحميل التحديث وتثبيته**. يطلب التطبيق موافقتك قبل بدء التحديث. في ماك ولينكس يفتح التطبيق صفحة التحميل لتنزيل النسخة الجديدة بنفسك.

عند تفعيل الفحص التلقائي، يتحقق التطبيق من وجود تحديث بعد التشغيل ثم كل 24 ساعة. يمكنك تعطيله والاستمرار في الفحص يدويًا.

> النسخة المستقلة غير موقّعة رقميًا. حمّلها من [صفحة الإصدارات الرسمية](https://github.com/abujneeh/salati/releases/latest). إذا ثبّتّ التطبيق من متجر مايكروسوفت، فالتحديثات تمر عبر المتجر.

## أسئلة شائعة

<details>
<summary><strong>أي ملف أحمّل من صفحة الإصدار؟</strong></summary>

- **Salati-Setup.exe** لويندوز.
- **Salati-macOS-AppleSilicon.dmg** لأجهزة ماك بمعالجات M1 وأحدث، و**Salati-macOS-Intel.dmg** لأجهزة إنتل.
- **Salati-Linux-x86_64.AppImage** لأغلب توزيعات لينكس، و**Salati-Linux-amd64.deb** لأوبنتو وديبيان ومشتقاتهما.
- **Salati-Windows.zip** يجمع المثبّت وملفات المصدر في حزمة واحدة.
- **Salati-Source.zip** يحتوي على ملفات المشروع للمطوّرين.

</details>

<details>
<summary><strong>لماذا قد يظهر وقت الفجر كتقدير بعد العشاء؟</strong></summary>

يجلب صلاتي مواقيت اليوم والغد معًا. إذا تعذّر الحصول على مواقيت الغد، يستخدم توقيت فجر اليوم مؤقتًا حتى تتحدّث البيانات. راجع المدينة وطريقة الحساب واتصال الإنترنت إذا استمر الاختلاف.

</details>

<details>
<summary><strong>أين تُحفظ إعداداتي؟ وما البيانات التي يستخدمها التطبيق؟</strong></summary>

تُحفظ إعداداتك محليًا في `%LOCALAPPDATA%\PrayerDesk\settings.json` على ويندوز، و`~/Library/Application Support/Salati` على ماك، و`~/.config/salati` على لينكس. يستعلم التطبيق عن مواقيت المدينة من [AlAdhan](https://aladhan.com/prayer-times-api). لا يرسل فحص التحديثات إلى GitHub بيانات المدينة أو إعدادات الصلاة.

</details>

للمزيد، راجع [دليل التثبيت والاستخدام](Readme-AR.txt) أو [أبلغ عن مشكلة](https://github.com/abujneeh/salati/issues).

</div>

<details>
<summary><strong>English · Download and setup</strong></summary>

Salati is a free prayer clock for Windows, macOS and Linux with a taskbar, menu bar or desktop countdown, Adhan and Iqamah alerts, and customizable Dhikr reminders.

1. Download the file for your system from the table above. The builds are unsigned.
   - **Windows**: run the installer and follow the prompts.
   - **macOS**: open the dmg and drag Salati to Applications. If macOS blocks the first launch, open **System Settings → Privacy & Security** and choose **Open Anyway**.
   - **Linux**: allow the AppImage to run as a program and open it, or install the deb with `sudo apt install ./Salati-Linux-amd64.deb`.
2. Select your city and calculation method in Settings, then save your changes.
3. Click the countdown to see all five prayer times. Enable background operation to keep reminders active after closing the window.

To check for a new version, open **Settings → Updates & exit → Check for updates**.

</details>

<div dir="rtl">

## للمطوّرين

<details>
<summary><strong>تشغيل المشروع والاختبارات</strong></summary>

تحتاج إلى ويندوز ونسخة Python 3.15 بنواة 64 بت مع Tk. أغلق أي نسخة أخرى من صلاتي، واترك ملف `places.zip` مضغوطًا. نفّذ الأوامر التالية من جذر المشروع، وأغلق نافذة التطبيق بالكامل قبل تشغيل الاختبارات.

<div dir="ltr">

```powershell
py -3.15 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m unittest discover -v
```

</div>

راجع [دليل المصدر](START-AR.txt). يستخدم العدّاد نافذة مستقلة ومؤقّت التطبيق نفسه دون تعديل مستكشف ويندوز. راجع [تنفيذ العدّاد](taskbar.py) و[اختباراته](test_taskbar.py).

لماك ولينكس استخدم `python3 -m venv .venv` ثم `.venv/bin/pip install -r requirements-build.txt` و`.venv/bin/python main.py`. يبني `build_unix.py` ملفات التحميل، ويفحص [سير عمل الأنظمة](.github/workflows/platforms.yml) البرنامج على الأنظمة الثلاثة.

</details>

<details>
<summary><strong>بناء الإصدارات وآلية التحديث</strong></summary>

1. راجع رقم الإصدار والمستودع الرسمي في [إعدادات الإصدار](release_config.py) وحدّث [سجل التغييرات](CHANGELOG.md).
2. انشر إصدارًا مستقرًا بعلامة جديدة أعلى من السابقة، وأضف ملاحظات الإصدار وعيّنه أحدث إصدار. دفع الشيفرة وحده لا يرسل تحديثًا للمستخدمين.
3. راقب [سير عمل البناء](.github/workflows/release.yml) وتحقق من ظهور ملفات ويندوز وماك ولينكس. لا تستبدل مثبّت إصدار منشور.
4. اختبر اكتشاف التحديث من نسخة أقدم. يحتاج الفحص إلى مستودع عام وملف باسم `Salati-Setup.exe` مع حجمه وبصمته على GitHub.

يستعلم التطبيق عن `releases/latest` دون رمز وصول شخصي. قبل تشغيل المثبّت، يقارن حجم الملف وبصمة SHA-256 ببيانات الإصدار. تؤكد المطابقة سلامة التنزيل ولا تحلّ محل توقيع الناشر.

</details>

## الترخيص والمصادر

يسري [ترخيص MIT](LICENSE) على الشيفرة الأصلية للمشروع. تبقى حقوق الاسم والشعار والصور والتسجيلات والخطوط والبيانات والمكتبات لأصحابها. راجع [إشعارات الأطراف الأخرى](build/notices).

- قائمة محافظات السعودية وفق دليل المركز الوطني للوثائق والمحفوظات لعام 1448هـ، ومواقع بعضها تقريبية.
- خط [Vazirmatn](https://github.com/rastikerdar/vazirmatn) في نسختي ماك ولينكس وفق رخصة OFL.
- بيانات الأماكن من [GeoNames](https://www.geonames.org/) عبر geonamescache، عُدّلت ورُتّبت محليًا وفق [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- تسميات الدول من [Unicode CLDR](https://www.unicode.org/license.txt) عبر Babel.
- لم يُتحقق من إذن إعادة نشر تسجيل الأذان في `adhan_audio`. راجع حقوق التسجيل والصور قبل إعادة توزيعها. لا يضم بناء المتجر الحالي تسجيل الأذان.

</div>
