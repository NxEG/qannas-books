# RUNBOOK — قناص الكتب (ومواقع nxeg)

## كل موقع أو تطبيق جديد بيتنشر
1. **يتضاف لصفحة الدخول** `NxEG/nxeg.github.io` → `index.html`، بالاسم المأخوذ من عنوان الصفحة نفسه.
2. **يتضاف للأندكس الجذر** `sitemap.xml` كطفل جديد.
3. **يتضاف سطر `Sitemap:` فى `robots.txt`** الجذري.
4. **التحقق بعد النشر:** الصفحة ٢٠٠ · عدد لينكات الدخول زاد واحد · عدد أطفال الأندكس زاد واحد · السايتماب نفسه ٢٠٠.
**موقع حى مش متوصل بمسار اكتشاف = شغل اتدفع ومحدش شايفه.**

## المكرر
يُحلّ بـ`rel="canonical"` يشير للأصل (والأحدث مجلدًا يشير للأقدم)، **لا** بـ`noindex`: القاعدة تمنع إخفاء أى URL مفهرس.

## العنوان العربي
- لا يُنشر عنوان لاتيني بلا عنوان عربي مكتوب بيد: الجديد يُحجز حتى يُكتب.
- **بوابة `title_qa` تفشل** لو السطر العربي = عنوان المصدر، أو أقل من ٧٠٪ من حروفه عربية، أو فيه كلمة لاتينية.
- الصفحة بلا عنوان عربي تقول «كتاب بعنوانه الأصلي «…»» ولا تضع العنوان الأجنبي مكان العربي.

## الوصف
- لا وصف بلا نص. الكتاب اللي نصه غير مقروء آليًا: صفحته تقول ذلك وتحمل بيانات السجل فقط.
- **`text_quality.py`** هو الحكم: ٦ مقاييس، وفيكستشر الفشل هو `ia-waq5776_906` (موطأ مالك)، والفيكستشر النجاح `ia-zakat9iyam2011` و`ia-nccal-alam-almarifah`.
- أى وصف لازم يحتوى حاجة الكتاب نفسه قالها.

## التحقق من اللايف
- الفحص بيستنى بناء Pages **للكوميت اللى التشغيل عمله** (`git rev-parse HEAD`)، مش الكوميت اللى بدأ منه.
- إعادة المحاولة المتباعدة قبل الحكم بفشل؛ وفشل القياس يُقال إنه فشل قياس.

## البوابات
- التكرار: يحجز ويكمّل، لا يوقف اليوم.
- البناء الفاشل هو ما يوقف النشر.

## الدفع على `NxEG/*` — الطريقة الوحيدة المستخدمة
1. **التوكن مش فى git.** مفيش `git remote add`، مفيش `credential.helper`، مفيش `~/.git-credentials`. الريبو المحلى بلا remote خالص.
2. التوكن يُقرأ وقت الدفع من مخزن الأسرار فى الصندوق:
   `TOK=$(cat /home/sandbox/.vault/github-deploy-token-ahmedashour3020-c274b9/password)`
3. الدفع **بالرابط الكامل + هيدر لمرة واحدة**:
   `git -c http.extraheader="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$TOK" | base64 -w0)" push https://github.com/NxEG/<repo>.git main`
4. الـ`fetch` (اللازم قبل rebase) بنفس الهيدر:
   `git -c http.extraheader="$H" fetch https://github.com/NxEG/<repo>.git main`
5. التوكن يعيش فى متغير شل لأمر واحد؛ مفيش أى أثر بعده (لا remote، لا ملف اعتماد).
6. لو الدفع اترفض (non-fast-forward): `fetch` ← `rebase FETCH_HEAD` ← `push` تانى بنفس الهيدر. متعملش `pull` ولا merge. **ولو الـ`rebase` اتعارض، شوف القاعدة اللى تحت.**

7. التوكن له **admin** على ريبوهات `NxEG` — الوكيل التانى لو مش قادر يدفع، الأرجح إنه بيستخدم توكن تانى أو `gh` غير مسجّل، مش إن الصلاحية ناقصة.

8. **التحقق بعد الدفع: ملف فوق ١ ميجا يتأكد من `git/blobs`، مش من `contents`.**
   الـ`contents` API بيرجّع `content` **فاضي** لأى ملف فوق ١ ميجا (١٠٤٨٥٧٦ بايت)، فلو قارنت `sha256` من الـ`content` هتطلع «مختلف» والملف مطابق.
   الصح: خد `sha` من `contents` (أو من `git ls-tree`)، وبعدين `GET /repos/NxEG/<repo>/git/blobs/<sha>` ← `content` base64 ← فكّها ← `sha256` وقارن بالملف المحلى.
   تحت ١ ميجا الـ`contents` كافى، وفوقه هو اللي بيكذب.
   *(٣٠ ديسمبر ٢٠٢٦ — `data/rights_check.json` ١١١٢٢٩٥ بايت: الـ`contents` رجّع `content` فاضي، والـ`git/blobs` أثبت إن الملف مطابق. المقارنة من الـ`contents` كانت هتخلى دفع سليم يبان مكسور — أو تدفع تانى بلا سبب.)*

## هوية السجل عند الدمج
عند دمج نسختين من كتاب واحد، **السجل الموجود في الكتالوج يحتفظ بمعرّفه** (يُفضّل في `dedupe`)، وتؤخذ منه البيانات الأفضل.
السبب: تغيير المعرّف يحرّك URL حيًّا إلى عنوان جديد ويترك 404 مكانه. (٢٥ ديسمبر — ١٢٤ سجل اختفوا في تشغيل واحد بسبب دمج غيّر المعرّف.)

## الـ`rebase` اتعارض؟ متكملش من الشجرة الواقفة
**`rebase` بيفشل ⇒ ممنوع تكمل من الشجرة الواقفة. `git rebase --abort` وارجع لآخر حالة معروفة نضيفة، وبعدين ادفع الملفات اللى إنت عايزها فوقها.**
- الـ`--quit` بيسيب الشجرة فى نص الحكاية. `--abort` هو الوحيد اللى بيرجّعها.
- ممنوع `build` / `commit` / `push` وانت داخل rebase متعارض: الـHEAD بيبقى detached على كوميت النص، فأى دفع من هناك بيطلع نسخة ناقصة والدفعة بتضيع.
- بعد `--abort`: `git reset --hard FETCH_HEAD` ← `git checkout <كوميتك> -- <الملفات اللى عايزها>` ← بناء ← كوميت ← دفع. الملفات بس، مش الشجرة كلها.
- **بعد أى دفع: اتأكد من `raw.githubusercontent.com` إن اللى إنت عايزه فعلاً على `main`.** الدفع الناجح مش دليل.
- الحادثة: ٢٥ ديسمبر — rebase متعارض، كمّلت من الشجرة الواقفة، وطارت دفعة فيها إعادة بناء **من غير الفيكسين**. الـraw هو اللى مسكها. وقبلها بـ`--quit` ضاع كود صفحات التحويل.

## رقم الكتالوج نزل؟ ده مش خبر لوحده
**أى رقم نزول لازم يتقال جنبه واحد من اتنين، مش الاتنين مع بعض:**
1. **«سجلات مكررة اتقفلت، وكلها بتحويل شغال»** — ولا كتاب ضاع.
2. **«كتب ضاعت»** — وده عطل، وبيتبعت فورًا بأسمائها.

رقم نازل من غير التفسير بيفزع من غير سبب، ورقم نازل بجد بيتغطى بنفس الجملة. الاتنين غلط.

**طريقة القياس (٥ دقايق، وبتحسم السؤال):**
- قارن `data/published_ids.json` بين كوميت التشغيلين: **كام معرّف اختفى** (المفروض صفر — لو مش صفر، ده ضياع).
- قارن `data/books.json` بين الكوميتين: ids اللى خرجت، ومصدرها.
- شوف الخرجين: كام منهم **مفتاح فى `url_redirects.json`**، وكام ملف `book/<slug>.html` لسه موجود.
- افتح عيّنة من عناوينهم على اللايف: **٢٠٠ + `canonical` + الهدف منشور**.
- الحساب لازم يقفل: `بعد = قبل − اللى اتقفل + اللى دخل`. لو ميقفلش، فيه حاجة تانية بتحصل ولسه مش مفهومة.

**مثال (٢٦ ديسمبر):** ٩٢٠٥ ← ٩١٦٤ = −٥٣ مكرر + ١٢ جديد. الـ٥٣ كانوا مفاتيح تحويل من التشغيل اللى قبله، كلهم ٢٠٠، `published_ids` صفر اختفى. النتيجة: تنضيف، مش فقد.

## الكرون اتأخر؟ +٣٠ دقيقة ثم dispatch مسجّل
مواعيد `daily.yml` المقررة: **٠٠:١٠ · ٠٤:١٠ · ٠٨:١٠ · ١٢:١٠ · ١٦:١٠ · ٢٠:١٠ UTC**.
جدولة GitHub بتترنح: سجّلنا فى يوم واحد تشغيل **بدري ١٤ دقيقة**، و**متأخر ٩٣**، و**٩٦**، وموعد **ماجاش خالص**.

**الإجراء المعتاد (مش محتاج إذن كل مرة):**
1. الموعد يعدّى ⇒ **استنى لحد +٣٠ دقيقة**.
2. لسه مفيش تشغيل ⇒ **`workflow_dispatch`** على `main`.
3. **سجّل فى `data/cron_delays.json`**: الموعد · لحظة الفحص · **التأخير بالدقايق** · الإجراء. التأخير اللى بيتسجل بيبان؛ اللى بيتغطى بيتكرر من غير ما حد يعرف.
4. بعد ٥ دقايق اتأكد إن التشغيل `success`، وابعت الأرقام.

**ليه +٣٠ ومش فورًا:** dispatch فورًا بيخلّى التشغيل اليدوى هو الدليل على إن الجدولة شغالة، فمابنبقاش عارفين لو الجدولة واقفة. و+٣٠ دقيقة كفاية لأن أسوأ تأخير سجّلناه كان ٩٦ دقيقة — لو بقى ده حال يوم كامل، ده نمط يستاهل قرار مش انتظار أكتر.

**وممنوع dispatchين متزامنين:** `concurrency` مجموعة واحدة، والتشغيلين بيتخانقوا على الدفع.

## ملفات الحالة: ضم مش استبدال
فيه ملفات مش محتوى — **حالة**: `data/held_records.json` · `data/page_hashes.json` · `data/title_ar_backlog.json` · `data/published_ids.json`.
**القاعدة: البناء ما يكتبهاش باستبدال لما مش متأكد إنه شاف كل حاجة.**

- **`held_records.json` تراكمى:** سجل مش رجع من المصدر النهاردة **يفضل محجوز**. (٢٦ ديسمبر: ٦ خرجوا من الحجز لأن الملف كان بيتبنى من جديد، والعناصر نفسها لسه ٢٠٠ على archive.org.)
- **حارس:** لو الملف فيه سجلات والبناء معاه صفر ⇒ **`REFUSING to write`** وبيقفل. (٢٦ ديسمبر: بناء محلى ناقص كتب صفر فوق ٢١٨.)
- **`page_hashes.json`:** لو البناء شاف أقل من نص الصفحات اللى فى الملف ⇒ **`REFUSING`**، وإلا تاريخ الصفحات اللى ماشافهاش يضيع وكلها تاخد تاريخ جديد.
- **أى ملف حالة جديد:** اتكتب بحارس من أول يوم، مش بعد أول مرة يتمسح.

- **الكرون مش ضمان — الويك هو الضمان، والكرون بيسرّع بس.** `schedule` فى GitHub «هيحاول»، مش ساعة: 27 Dec فاتت فاتحة 00:10Z بالكامل (4س 46د) وفاتحة 04:10Z اتأخرت 46 دقيقة، ومواقيت الصلاة اتأخرت 3–4 ساعات فى نفس الليلة. أى شغل يومى لازم يكون معاه ويك بيتحقق، وdispatch مسجّل لو الفاتحة عدّت +30 دقيقة.

## Lessons from 27 Dec: numbers that measured us, not the catalogue

Four numbers were reported and then withdrawn in one day, and all four were
about the measuring, not the catalogue:

1. **URL encoding.** Fetching book text without `urllib.parse.quote` failed on
   every filename with a space or Arabic letter, and the failures were read as
   "this book has no text". Fetch with a quoted URL, or the sample is a sample
   of the ASCII filenames.
2. **400 bytes.** A scan's first page is its title page and it is rubble in most
   books. Judging `ocr_quality` from the first 400 bytes called a clean book
   garbage; the middle of the same file was readable Arabic. Sample from the
   middle and say where the sample came from.
3. **The wrong element.** Download links were measured from `class="btn sm"`
   (the related-book cards at the bottom of the page) instead of `class="btn"`
   (the record's own button), and the button's label was assumed instead of
   read. Two different records appeared to share one PDF; they did not.
4. **One thread.** Fetching twelve items back to back on a single connection
   returned 401/460 on most of them; the same items returned 200 with eight
   threads. That "25% of books are restricted" was a number about the fetching,
   not the catalogue: on 16 random records the real rate was 1/16.

**The rule.** Before a number goes into a report, ask: *did I measure this
element myself, or did I infer it from something near it?* If the answer is
"inferred", it is not ready. A number that arrives five minutes late is worth
more than a number that comes back corrected.

## Visual review: a page is never judged from `file://` (28 Dec)

A screenshot of a page opened as `file:///…/book/x.html` is not the page. The
stylesheet is linked by absolute path (`/qannas-books/assets/style.css`), so on
`file://` it 404s and the browser renders the raw HTML: no layout, the cover SVG
at its intrinsic 600×900, the nav and the breadcrumb stacked on top of each
other. Two "layout defects" were reported from exactly that — and they did not
exist. The live page was fine all along.

Rule: every visual review is taken from a served copy, with the real CSS and JS:

    mkdir -p /tmp/serve && ln -sfn /downloads/qannas-books /tmp/serve/qannas-books
    (cd /tmp/serve && python3 -m http.server 8899 &)
    google-chrome --headless --disable-gpu --hide-scrollbars \
      --window-size=1200,1300 --screenshot=/tmp/p.png \
      http://localhost:8899/qannas-books/book/<slug>.html

Before reporting a visual defect, ask where the image came from. A defect that
is only in the screenshot is a defect in the review, not in the page.

## A guard that fails on a known state is noise

A check that is red on every run for a reason everybody already knows teaches
people to skip it, and then it gets skipped when it is right. On 28 Dec
`check_merge_redirects.py` measured 35 merged records still serving their own
pages; wiring it in that day would have made every run red until `collect`
cleared them. It went in with the run that cleared them, so its first run was
green and the first red is a real red.

Same rule for the failure register: `record_failure.py` re-ran three gates that
passed and wrote `gates: exit 0` for a run that had failed somewhere else. A
failure record with no failure in it is worse than none: it makes you think you
know the cause. It now asks the Actions API which step failed and keeps that
step's log.

And for logs that are read as counts: `run_log.json` was written on the way to a
commit, so a failed run left no line and the next check read "newest run" from a
file that only knew about successes. A log that records events rather than
things is read as a count of things.

## Never dispatch on top of a running workflow

30 Dec: run 109 was dispatched while run 108 was still building. Both wrote the
same generated pages, the rebase conflicted, and 109 died at the commit step
while the site looked perfectly healthy. **A concurrent run on the same branch
costs more time than waiting for it.**

- `scripts/cron_gap.py --dispatch` refuses to dispatch when any run is
  `in_progress`, `queued` or `pending`, and says which run it is waiting for.
- Before dispatching by hand: `curl .../runs?per_page=3` and look at `status`.
- The recorder that records a failure can fail too: a failure record that never
  lands reads exactly like "no failure". It is in the failure alert now.

## حارس بيقول سبب مش مقاس بيوجّه التصليح للمكان الغلط (31 Dec)
`check_toc_health.py` كان بيطبع «the archive is throttling» مع أى نسبة فشل عالية،
فوقف جولتين وخلّى الشغل يروح على `--limit`. الحقيقة: ٦٣ فشل كانوا **401** على عناصر
**عندها ملف نصى**، والسبب عندنا: اسم الملف طالع من ميتاداتا JSON لسه مشفّر
(`\u0627\u0644...`)، فطلبنا ملف اسمه حرفيًا `\u0627...`. بعد فكّ الاسم: ٣/٣ نزّلوا 200.

**القاعدة:** الحارس يقول الرقم اللى قاسه، والسبب يتشخّص بعده.
- الطبع: `fetch-failed 28 of 33 (84.8%) — status breakdown: 401×20 · 429×3 · 5xx×5`.
- الحد الأقصى (12.8%) بيتطبّق على **429 و5xx بس** — دول اللى معناهم رفض/حجب.
- **401/404 تتسجّل وتتطبع، ومتوقفش الجولة** — غالبًا عيب عندنا (URL أو اسم ملف) مش رفض عندهم.
- أى حارس بيسمّى سبب (throttling / rights / duplicate) لازم يكون قاسه، وإلا يسمّيه «سبب غير معروف» ويطبع أرقامه.

## كيرسور على صفحة مش موجودة بيرجع صفر بهدوء (31 Dec)
مسار «undocumented» العربى كان واقف على صفحة ٩ من ١، فبيرجع ٠ مستند كل جولة،
واللوج مبيقولش حاجة: `undocumented booksbylanguage_arabic page 9/1 -> next 1 (0 docs, 0 total)`.
النتيجة: الوارد العربى صفر خمس أيام والسبب مش بوابة الحقوق ولا الاستعلام.
- **الحارس:** أى مسار بيرجع ٠ مستند وكيرسوره متقدم ⇒ سطر `WARNING: cursor page N of M returned 0 documents`.
- **القاعدة:** صفر هادى أخطر من خطأ صاخب. أى رقم متوقع > ٠ ورجع ٠ لازم يطلع فى اللوج بكلمة تحذير.
