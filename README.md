# VidFetch 🚀

[English](#english) | [العربية](#العربية)

---

## English

VidFetch is a modern desktop application for downloading videos and audio from various platforms (like YouTube, TikTok, Vimeo, and Instagram) and extracting high-quality thumbnails. It is built using **CustomTkinter** for a beautiful modern GUI and powered by **yt-dlp**.

### 🌟 Features
* **Video & Audio Downloads:** High-quality downloads with format and quality selection.
* **Thumbnail Extractor:** View and save video thumbnails in high resolution.
* **Auto Cookie Extractor:** Automatically bypasses YouTube's bot detection block ("Sign in to confirm you're not a bot") by extracting session cookies from your browsers (Chrome, Firefox, Brave, etc.) with one click.
* **Download History:** Access and clear your past download logs.
* **Multi-language Support:** Dynamic UI language switching (supporting Arabic and English).

---

### 👤 For Regular Users

#### 1. Prerequisites
You need to have **Python 3.10 or higher** installed on your system. You can download it from [python.org](https://www.python.org/downloads/).

#### 2. Running the Application

> **⚠️ Important:** Before running, make sure you have set up the virtual environment and installed dependencies. See [#### 2. Local Environment Setup](#2-local-environment-setup) for instructions.

To run the application, follow these simple steps:
1. Open your terminal or command prompt in the project folder.
2. Activate the virtual environment and run the application:
   ```bash
   # On Linux/macOS
   .venv/bin/python main.py

   # On Windows
   .venv\Scripts\python main.exe
   ```



#### 3. Bypassing YouTube "Bot Detection" (Sign in block)
If you paste a YouTube link and get the error `Sign in to confirm you're not a bot`:
1. Go to the **Settings** (الإعدادات) tab in the sidebar.
2. Go to the **Files** (الملفات) section.
3. Click the **Extract from Browser** (استخراج من المتصفح) button. 
4. The application will automatically find your browser's logged-in session for YouTube, import the cookies, and allow you to analyze and download videos immediately!

---

### 💻 For Developers

#### 1. Directory Structure
```
VidFetch/
├── main.py              # Entry point to launch the application
├── pyproject.toml       # Project metadata and setuptools configuration
├── requirements.txt     # Python package dependencies
├── vidfetch/            # Main application source code package
│   ├── __init__.py      # Package initializer
│   ├── app.py           # Main GUI implementation (CustomTkinter)
│   ├── extractor.py     # Thumbnail panel implementation
│   ├── worker.py        # Background threads for downloading
│   ├── utils.py         # Utility functions (cookies extraction, JSON storage, etc.)
│   ├── strings.py       # Translation dictionaries for localization
│   ├── ui.py            # Reusable UI component wrappers
│   ├── i18n.py          # Internationalization helper
│   └── assets/          # Application theme styling configurations

```

#### 2. Local Environment Setup
To set up a local development environment:
1. Clone the repository and navigate into the project directory:
   ```bash
   cd VidFetch
   ```
2. Recreate or configure the virtual environment:
   ```bash
   python3 -m venv .venv
   ```
3. Activate the environment:
   * **Linux/macOS:** `source .venv/bin/activate`
   * **Windows:** `.venv\Scripts\activate`
4. Install dependencies in editable/development mode:
   ```bash
   pip install -r requirements.txt
   ```

#### 3. Code Validation
Before committing changes, check for syntax or compilation errors:
```bash
python -m py_compile vidfetch/*.py
```


For crypto wallet addresses and donation details, please check our [Support Guide](SUPPORT.md).

---

## ⚖️ License

This project is licensed under the **MIT License**. For more details, please see the [LICENSE](LICENSE) file included in the repository.

* **Disclaimer**: This software is provided "as is", without warranty of any kind. Use it responsibly and in accordance with the terms of service of the platforms you are downloading from.

---

## العربية

برنامج **VidFetch** هو تطبيق مكتبي حديث لتحميل الفيديوهات والملفات الصوتية من مختلف المنصات (مثل يوتيوب، تيك توك، فيميو، وإنستغرام) بالإضافة إلى استخراج صور الغلاف (Thumbnails) بجودة عالية. تم تطوير التطبيق باستخدام **CustomTkinter** لتقديم واجهة مستخدم عصرية وأنيقة ومبني على مكتبة **yt-dlp** القوية.

### 🌟 المميزات
* **تحميل الفيديو والصوت:** إمكانية التحميل بجودة وصيغ مختلفة.
* **مستخرج صور الغلاف:** عرض وحفظ صور غلاف الفيديوهات بجودات عالية.
* **مستخرج الكوكيز التلقائي:** تجاوز حظر البوتات في يوتيوب ("سجل الدخول لإثبات أنك لست روبوت") تلقائياً عن طريق استخراج الكوكيز من متصفحك (كروم، فايرفوكس، بريف، إلخ) بضغطة زر واحدة.
* **سجل التحميلات:** حفظ ومسح سجل عمليات التحميل السابقة.
* **دعم اللغات:** واجهة تدعم التبديل الديناميكي بين اللغتين العربية والإنجليزية.

---

### 👤 للمستخدم العادي

#### 1. متطلبات التشغيل
يجب أن يكون لديك لغة **Python 3.10 أو أحدث** مثبتة على جهازك. يمكنك تحميلها من الموقع الرسمي [python.org](https://www.python.org/downloads/).

#### 2. تشغيل التطبيق

> **⚠️ مهم:** قبل تشغيل التطبيق، تأكد من إعداد البيئة الافتراضية وتثبيت المتطلبات. راجع [#### 2. إعداد بيئة التطوير المحلية](#2-%D8%A5%D8%B9%D8%AF%D8%A7%D8%AF-%D8%A8%D9%8A%D8%A6%D8%A9-%D8%A7%D9%84%D8%AA%D8%B7%D9%88%D9%8A%D8%B1-%D8%A7%D9%84%D9%85%D8%AD%D9%84%D9%8A%D8%A9) للتعليمات.

لتشغيل التطبيق، اتبع الخطوات البسيطة التالية:
1. افتح مبدل الأوامر (Terminal / Command Prompt) في مجلد المشروع.
2. قم بتفعيل البيئة الافتراضية وتشغيل التطبيق:
   * **على أنظمة لينكس وماك (Linux/macOS):**
     ```bash
     .venv/bin/python main.py
     ```
   * **على نظام ويندوز (Windows):**
      ```cmd
      .venv\Scripts\python.exe main.py
      ```



#### 3. تخطي حظر يوتيوب (طلب تسجيل الدخول)
إذا قمت بلصق رابط يوتيوب وظهر لك خطأ يطلب تسجيل الدخول للتأكد من أنك لست روبوت:
1. توجه إلى تبويب **الإعدادات** من القائمة الجانبية.
2. اذهب إلى قسم **الملفات**.
3. اضغط على زر **استخراج من المتصفح**.
4. سيقوم التطبيق تلقائياً بالبحث عن متصفحك الذي قمت بتسجيل الدخول فيه إلى يوتيوب، واستخراج الكوكيز وتفعيلها تلقائياً. يمكنك الآن العودة لصفحة التحميل وتنزيل أي فيديو مباشرة!

---

### 💻 للمطورين

#### 1. هيكل المشروع
```
VidFetch/
├── main.py              # ملف تشغيل التطبيق الأساسي
├── pyproject.toml       # بيانات المشروع وإعدادات الحزم
├── requirements.txt     # المكتبات البرمجية المطلوبة
├── vidfetch/            # المجلد البرمجي للتطبيق
│   ├── __init__.py      # تهيئة الحزمة البرمجية
│   ├── app.py           # واجهة التطبيق الأساسية (CustomTkinter)
│   ├── extractor.py     # واجهة مستخرج صور الغلاف
│   ├── worker.py        # عمليات التحميل في الخلفية (Threads)
│   ├── utils.py         # الدوال المساعدة (استخراج الكوكيز، تخزين الإعدادات)
│   ├── strings.py       # ملف الترجمة وتوطين النصوص (عربي/إنجليزي)
│   ├── ui.py            # مكونات الواجهة المخصصة
│   ├── i18n.py          # محرك إدارة اللغات والتراجم
│   └── assets/          # ثيمات وألوان التطبيق

```

#### 2. إعداد بيئة التطوير المحلية
لإعداد بيئة التطوير والبدء في التعديل على الكود:
1. افتح مجلد المشروع:
   ```bash
   cd VidFetch
   ```
2. قم بإنشاء بيئة افتراضية جديدة:
   ```bash
   python3 -m venv .venv
   ```
3. قم بتفعيل البيئة الافتراضية:
   * **لينكس/ماك:** `source .venv/bin/activate`
   * **ويندوز:** `.venv\Scripts\activate`
4. قم بتثبيت المكتبات المطلوبة:
   ```bash
   pip install -r requirements.txt
   ```

#### 3. التحقق من سلامة الكود
قبل إرسال أو دمج أي تعديلات، تأكد من عدم وجود أخطاء برمجية أو نحوية عن طريق تشغيل:
```bash
python -m py_compile vidfetch/*.py
```

بالنسبة لعناوين محفظات العملات الرقمية وتفاصيل التبرع، يرجى الاطلاع على دليل الدعم (SUPPORT.md).

---

## ⚖️ الرخصة

هذا المشروع مرخص تحت **رخصة MIT**. لمزيد من التفاصيل، يرجى الاطلاع على ملف [LICENSE](LICENSE) المرفق في المستودع.

* **إخلاء مسؤولية**: هذا البرنامج يُقدم "كما هو"، دون أي ضمان من أي نوع. يرجى استخدامه بمسؤولية ووفقاً لشروط الخدمة الخاصة بالمنصات التي تقوم بالتحميل منها.
