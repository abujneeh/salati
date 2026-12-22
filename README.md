<p align="center">
  <img src="build/store/Assets/Logo256.png" width="108" alt="شعار صلاتي">
</p>

<h1 align="center">صلاتي | Salati</h1>

<p align="center" dir="rtl">
  اعرف كم بقي على الصلاة من شريط مهام ويندوز، واضبط تنبيهات الأذان والإقامة والأذكار حسب يومك.
</p>

<p align="center">
  <strong><a href="https://github.com/abujneeh/salati/releases/latest/download/Salati-Setup.exe">تحميل صلاتي لويندوز (64 بت)</a></strong>
  · <a href="https://github.com/abujneeh/salati/releases">جميع الإصدارات</a>
  · <a href="CHANGELOG.md">سجل التغييرات</a>
</p>

<p align="center">Windows 10 / 11 · مجاني · العربية والإنجليزية</p>

<div dir="rtl">

## ابدأ من هنا

1. حمّل [المثبّت الرسمي](https://github.com/abujneeh/salati/releases/latest/download/Salati-Setup.exe) وشغّله، ثم اتبع خطوات التثبيت.
2. عند أول تشغيل، راجع المدينة التي اكتشفها صلاتي تلقائيًا. يمكنك تغييرها من **الإعدادات ← الاختيار اليدوي وطريقة الحساب** ثم الضغط على **حفظ وتحديث**.
3. اضغط على **عدّاد الصلاة** بجوار أيقونات النظام لعرض مواقيت اليوم. تظهر الصلاة القادمة بلون مميّز.

إذا كنت تلعب بملء الشاشة، اضغط مفتاح **ويندوز** لإظهار شريط المهام ورؤية العدّاد. وعندما تضيق المساحة بجوار الأيقونات، ينتقل العدّاد إلى حافة سطح المكتب حتى لا يحجبها.

## الموقع التلقائي وتوقيت الجهاز

يستخدم صلاتي موقع ويندوز عند أول تشغيل ويختار أقرب مدينة من دليل محلي. إذا حدّثت نسخة سابقة، تظل مدينتك محفوظة. لتفعيل التحديد التلقائي افتح **الإعدادات ← الموقع التلقائي وتوقيت الجهاز** واضغط **تحديد الآن**. يعتمد هذا الوضع على المنطقة الزمنية في ويندوز، فراجع إعدادات الساعة إذا كنت مسافرًا.

إذا تعذّر موقع ويندوز، تستطيع السماح بتقدير المدينة عبر [ipwho.is](https://ipwho.is). تطّلع الخدمة عندها على عنوان الإنترنت العام وقد تعطي نتيجة غير دقيقة مع VPN. يمكنك إلغاء الإذن من القسم نفسه. يستخدم صلاتي إحداثيات المدينة من الدليل لجلب المواقيت من AlAdhan ولا يرسل إليه إحداثيات جهازك الدقيقة.

## خصّص التنبيهات

- **قبل الأذان** — اختر قبل الموعد بكم دقيقة تريد التذكير.
- **عند دخول الوقت** — اختر صوت التنبيه وحدّد مدة ظهوره وتشغيل مقطع الأذان.
- **الإقامة** — اضبط عدد الدقائق بين الأذان والإقامة لكل صلاة حسب مسجدك. يصلك التذكير قبل الإقامة بخمس دقائق عند تفعيل تنبيهات الصلاة والإقامة.
- **الأذكار** — حدّد الفاصل بين التذكيرات بالدقائق، ومدة ظهور كل ذكر على الشاشة بالثواني.

يمكنك تغيير اللغة والمظهر، وإخفاء العدّاد أثناء اللعب بملء الشاشة. لاستمرار التنبيهات بعد إغلاق النافذة، فعّل **التشغيل في الخلفية** واترك الجهاز مستيقظًا.

## تحديث صلاتي

افتح **الإعدادات** ثم **التحديثات والخروج** واضغط **التحقق من التحديثات**. إذا ظهر إصدار جديد، احفظ تغييراتك واختر **تحميل التحديث وتثبيته**. يطلب التطبيق موافقتك قبل بدء التحديث.

عند تفعيل الفحص التلقائي، يتحقق التطبيق من وجود تحديث بعد التشغيل ثم كل 24 ساعة. يمكنك تعطيله والاستمرار في الفحص يدويًا.

> النسخة المستقلة غير موقّعة رقميًا. حمّلها من [صفحة الإصدارات الرسمية](https://github.com/abujneeh/salati/releases/latest). إذا ثبّتّ التطبيق من متجر مايكروسوفت، فالتحديثات تمر عبر المتجر.

## أسئلة شائعة

<details>
<summary><strong>أي ملف أحمّل من صفحة الإصدار؟</strong></summary>

- **Salati-Setup.exe** هو المثبّت الذي تحتاجه للاستخدام العادي.
- **Salati-Windows.zip** يجمع المثبّت وملفات المصدر في حزمة واحدة.
- **Salati-Source.zip** يحتوي على ملفات المشروع للمطوّرين.

</details>

<details>
<summary><strong>لماذا قد يظهر وقت الفجر كتقدير بعد العشاء؟</strong></summary>

يجلب صلاتي مواقيت اليوم والغد معًا. إذا تعذّر الحصول على مواقيت الغد، يستخدم توقيت فجر اليوم مؤقتًا حتى تتحدّث البيانات. راجع المدينة وطريقة الحساب واتصال الإنترنت إذا استمر الاختلاف.

</details>

<details>
<summary><strong>أين تُحفظ إعداداتي؟ وما البيانات التي يستخدمها التطبيق؟</strong></summary>

تُحفظ إعداداتك محليًا في `%LOCALAPPDATA%\PrayerDesk\settings.json`. يستعلم التطبيق عن مواقيت المدينة من [AlAdhan](https://aladhan.com/prayer-times-api). لا يرسل فحص التحديثات إلى GitHub بيانات المدينة أو إعدادات الصلاة.

</details>

للمزيد، راجع [دليل التثبيت والاستخدام](Readme-AR.txt) أو [أبلغ عن مشكلة](https://github.com/abujneeh/salati/issues).

</div>

<details>
<summary><strong>English · Download and setup</strong></summary>

Salati is a free Windows prayer clock with a taskbar countdown, Adhan and Iqamah alerts, and customizable Dhikr reminders.

1. [Download the Windows x64 installer](https://github.com/abujneeh/salati/releases/latest/download/Salati-Setup.exe) and follow the setup prompts. The standalone installer is unsigned.
2. Select your city and calculation method in Settings, then save your changes.
3. Click the taskbar countdown to see all five prayer times. Enable background operation to keep reminders active after closing the window.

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

</details>

<details>
<summary><strong>بناء الإصدارات وآلية التحديث</strong></summary>

1. راجع رقم الإصدار والمستودع الرسمي في [إعدادات الإصدار](release_config.py) وحدّث [سجل التغييرات](CHANGELOG.md).
2. انشر إصدارًا مستقرًا بعلامة جديدة أعلى من السابقة، وأضف ملاحظات الإصدار وعيّنه أحدث إصدار. دفع الشيفرة وحده لا يرسل تحديثًا للمستخدمين.
3. راقب [سير عمل البناء](.github/workflows/release.yml) وتحقق من ظهور ملفات الإصدار الثلاثة. لا تستبدل مثبّت إصدار منشور.
4. اختبر اكتشاف التحديث من نسخة أقدم. يحتاج الفحص إلى مستودع عام وملف باسم `Salati-Setup.exe` مع حجمه وبصمته على GitHub.

يستعلم التطبيق عن `releases/latest` دون رمز وصول شخصي. قبل تشغيل المثبّت، يقارن حجم الملف وبصمة SHA-256 ببيانات الإصدار. تؤكد المطابقة سلامة التنزيل ولا تحلّ محل توقيع الناشر.

</details>

## الترخيص والمصادر

يسري [ترخيص MIT](LICENSE) على الشيفرة الأصلية للمشروع. تبقى حقوق الاسم والشعار والصور والتسجيلات والخطوط والبيانات والمكتبات لأصحابها. راجع [إشعارات الأطراف الأخرى](build/notices).

- بيانات الأماكن من [GeoNames](https://www.geonames.org/) عبر geonamescache، عُدّلت ورُتّبت محليًا وفق [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- تسميات الدول من [Unicode CLDR](https://www.unicode.org/license.txt) عبر Babel.
- لم يُتحقق من إذن إعادة نشر تسجيل الأذان في `adhan_audio`. راجع حقوق التسجيل والصور قبل إعادة توزيعها. لا يضم بناء المتجر الحالي تسجيل الأذان.

</div>
