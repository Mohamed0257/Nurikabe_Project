# Member 6 — Memetic Local Search + MA Plots + Comparison + Discussion

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 8 + Extra 2 = 10 (أتقل جزء algorithmic، ومسؤول عن أكتر بنود الـ cover sheet قيمة)

**بنود الـ cover sheet اللي إنت الـ owner فيها:** Design of the Local Search (3 درجات)، وجزء الـ MA في "Application of GA and MA" (6 درجات مشتركة)، والـ Discussion & Analysis (6 درجات مشتركة).

---

## ملفاتك (الكود والتقرير)

| الملف | دورك فيه |
|---|---|
| `src/solvers/memetic.py` | **Owner** — الـ repairs والـ hill-climb ووقت تطبيق الـ local search |
| `src/experiments/plotter.py` | **Owner لـ** `plot_ma_convergence` (Member 5 بيمسك `plot_ga_convergence`) |
| Report | قسم "GA vs MA vs Backtracking" + الـ Discussion النهائي (6.5) |
| `context/genetic_READ_ONLY_members3_4_5.py` | للقراءة — **الـ MA بيورّث من `GeneticSolver`** وبيستخدم نفس الـ main loop والـ operators والـ fitness |
| `context/constraints_READ_ONLY_members2_3.py` / `puzzle_READ_ONLY_members1_3.py` | للقراءة |
| `context/runner_READ_ONLY_members2_4_5.py` | للقراءة — الـ benchmark والـ ablation (بيكتب `convergence_history.json`) |
| `context/test_solvers_READ_ONLY.py` | للقراءة — الـ tests الحالية للـ solvers |
| `context/convergence_history.json` + `convergence_plot.png` + `benchmark_summary.csv` | مدخلات/مخرجات الـ plotter والـ benchmark الحالية |
| `context/Nurikabe_Technical_Report.pdf` | نسخة التقرير الحالية (للقراءة قبل ما تكتب الـ Discussion) |

> الملفات اللي تحت `src/` تتحط في نفس المكان جوه المشروع الأصلي. `context/` للقراءة بس.
> ⚠️ `plotter.py` مشترك مع Member 5 — اتفقوا على نفس الأسلوب (الألوان والـ labels والـ format)، لأن الاتنين بيقروا من `convergence_history.json`.

---

## المهام (5 مهام + Shared)

### 1) [Core] Memetic repairs — `memetic.py`
الـ `_deterministic_repair` بتنفّذ (حتى `repair_passes` = 2 مرة) على الـ board بالترتيب ده، ومن غير ما تلمس أي clue:

| الـ repair | بيعمل إيه |
|---|---|
| `_repair_pools` | لكل 2x2 pool، يقلب خلية BLACK غير clue إلى WHITE، ويفضّل الخلية اللي في أكتر pools متداخلة، وبعدين الخلية اللي بتجاور island ناقصة |
| `_repair_unnumbered` | يحوّل خلايا الـ islands اللي مفيهاش clue إلى BLACK، بشرط ميعملش pool جديدة |
| `_repair_oversized` | يقص الخلايا الزيادة (الـ leaf cells بس، يعني اللي ليها جار WHITE واحد) من الـ island الأكبر من الـ clue بتاعتها |
| `_repair_undersized` | يكبّر الـ island الأصغر من الـ clue بقلب جار BLACK إلى WHITE، بشرط ميدمجش مع island تانية |

**ملاحظات من قراءة الكود (حلّلها وسجّلها في الـ report):**
- كل الـ repairs **deterministic** وبتمشي على الخلايا بترتيب الصفوف (`sorted`)، يعني نفس الـ board دايمًا بتطلع نفس النتيجة. ده بيقلل تنوّع الـ population (ممكن يكون سبب في الـ stagnation).
- **مفيش repair لاتصال الـ water** (الـ water المقسومة بتتعالج بس عن طريق الـ hill-climb والـ GA).
- الـ repairs ممكن تتعارض مع بعض: مثلًا إصلاح pool بيقلب خلية لـ WHITE ممكن يعمل island بلا clue، وبعدين `_repair_unnumbered` يرجّعها BLACK.

### 2) [Core] Hill-climb + إمتى بيتطبق الـ local search (Lamarckian)
- **`_hill_climb`:** first-improvement. ميزانية = `local_search_steps` (10) **تقييمات**، مش 10 genes ناجحة. بيجرّب قلب gene عشوائي، وبيقبله لو الـ penalty قلّت بشكل صارم، وإلا بيرجّعه.
- **`_refine_chromosome`:** repair ثم hill-climb، وبعدين بيرجّع الـ refined لو penalty أقل، أو متساوية بشرط عدد الـ pools مزادش.
- **إمتى بيتطبق:** من `genetic.py` على **الـ initial population كلها وعلى كل offspring بعد الـ mutation وقبل التقييم** (الـ elites بتتنسخ من غير refine لأنها اتعملت قبل كده).
- **Lamarckian:** النسخة اللي اتحسّنت هي اللي بتتحط في الـ population (الـ genotype نفسه بيتغير)، مش بس بتتحسب fitness بتاعتها (ده Baldwinian).
- **المطلوب منك:** pseudocode + flowchart (Fig 8.4-c) مطابقين للكود، وتجارب بتقارن:
  1. Lamarckian vs Baldwinian (خلّي الـ refine يتحسب بس للـ fitness من غير ما يتكتب في الـ chromosome).
  2. `local_search_steps` ∈ {0, 10, 30, 60}.
  3. `repair_passes` ∈ {0, 1, 2, 4}.
  4. المساهمة المنفصلة: repair بس / hill-climb بس / الاتنين.
  (ده بيجاوب مباشرة على "Design of the Local Search" في الـ cover sheet.)

### 3) [Core] إصلاح فشل الـ MA على `hard_10x10_02`
الوضع الحالي: الـ MA بيوقف عند `time_limit` وpenalty = 10.

**اللي لقيته (بيانات أولية، لازم تكرّرها عندك):**
- فكّيت الـ board النهائية (seed 42): فيها **2x2 pool واحدة بالظبط** والباقي كله صح (water متصلة، أحجام الـ islands صح، عدد WHITE صح). يعني penalty 10 = pool واحدة.
- ليه الـ hill-climb مش بيصلحها؟ لأن قلب خلية من الـ pool لـ WHITE بيزوّد `white_count_diff` وبيعمل خطأ حجم island (penalty أعلى)، فالحركة الواحدة بتتقفل. الحل محتاج **حركة مركّبة**: خلية تتحول WHITE في الـ pool + خلية WHITE تتحول BLACK في مكان تاني (يعني island بتتحرك حدودها).
- **سرعة:** الـ MA بيعمل حوالي 4 generations في الثانية عندي (46–51 generation في 12 ثانية)، والـ `time_limit` هو اللي بيوقفه، فأي تسريع = generations أكتر.

أرقام مبدئية على `hard_10x10_02` (3 seeds: 42 و1 و2، حد 12 ثانية، باقي الإعدادات زي الـ benchmark):

| الإعداد | الـ final penalty (seed 42 / 1 / 2) | اتحلت |
|---|---|---|
| الافتراضي (زي الـ report) | 10 / 14 / 20 | 0 / 3 |
| `replace_worst` | 8 / 22 / 34 | 0 / 3 |
| `bit_flip` 0.01 | 8 / 8 / 8 | 0 / 3 (ثابت حوالين 8) |
| `local_search_steps=30` | 8 / **0** / 8 | 1 / 3 |

**أفكار تجرّبها (واحدة واحدة، وقيس عدة seeds):**
1. **swap move في الـ hill-climb** (يقلب WHITE↔BLACK كزوج، ويحافظ على العدد) أو repair مخصوص لـ "pool واحدة متبقية" بيحرّك حدود island.
2. زوّد `local_search_steps` لكن **بس للأفراد اللي penalty بتاعتها صغيرة** (مثلًا ≤ 20) عشان متبطّأش الـ generation.
3. خفّض الـ mutation rate (بالتنسيق مع Member 5، الـ 0.01 كان ثابت أحسن).
4. اجعل ترتيب الـ repair عشوائي بدل row-major لزيادة التنوّع.
5. **تسريع:** cache للـ penalty، أو evaluation incremental بدل `evaluate_board` كاملة في كل خطوة hill-climb.

**نقطة قوة تقدر تكتبها بثقة:** الـ MA ثابت عبر seeds على الباقي — جرّبت 5 seeds: `medium_7x7_01` اتحلت **5/5** (في 3–9 generations)، و`hard_10x10_01` اتحلت **5/5** (16–50 generation، حوالي 4–12 ثانية).

### 4) [Extra] MA plots — `plotter.py`
- `plot_ma_convergence` بيرسم plot **منفصل** للـ MA (مطلوب في الـ cover sheet: separate plots للـ GA والـ MA).
- **ملاحظات:**
  - على الـ 5x5 الـ MA بيتحل في generation 0 فالـ plot نقطة واحدة بس — اكتب annotation واضحة ("solved at initialization") بدل ما يبان plot فاضي.
  - `MAX_CONVERGENCE_PLOTS = 6` يعني 6 من الـ 8 puzzles بس بتتعرض.
  - الـ plot بيرسم run واحد (seed واحد). الأفضل متوسط ± انحراف معياري عبر seeds.
- كمان فكّر في plot مقارنة مباشر بين الـ GA والـ MA على نفس الـ axes (موجود `plot_convergence`، راجعه).

### 5) [Extra] GA vs MA vs Backtracking + الـ Discussion النهائي (6.5)
المطلوب: جدول مقارنة نهائي + تحليل. **حاجات لازم تتصحح في الـ report الحالي بناءً على اللي لقيناه:**

1. **الـ Backtracking بيحل الـ 10x10 فعلًا:** على جهازي اتحلوا الاتنين في **6.6 و8.1 ثانية** (87,723 و115,412 node). الـ "timeout" في الجدول 6.1 بسبب حد الـ 15 ثانية وسرعة جهازكم. **أعد تشغيل الـ benchmark بحد وقت 60 ثانية** وحدّث الجدول 6.1 وFig 6.1 والجمل اللي بتقول "BT مش بيحل 10x10" ("exceeds the 15.0 s limit"، وفي الـ Conclusion "guarantees exactness up to 7x7").
2. **الـ narrative بتاع "MA أحسن scalability" محتاج إعادة صياغة:** الـ BT exact ويحل الـ 10x10 في حوالي 7–8 ثواني، والـ MA بيحل `hard_10x10_01` في حوالي 4–6 ثواني بس بيفشل أحيانًا في `hard_10x10_02`. المقارنة الصح: BT مضمون ودقيق، والـ MA أسرع في بعض الحالات لكن مش مضمون.
3. **استنتاجات جدول 6.2 بـ seed واحد:** Members 4 و5 لقوا بعدة seeds إن `replace_worst` أحسن من `elitist(2)`، وإن `bit_flip 0.01` أحسن من 0.05، وإن ترتيب الـ crossover بيتغير بين seeds. اللي في الـ report عن `elitist(5)` وعن إن 0.05 هو الأفضل محتاج يتعدل بعد ما يعيدوا التجارب. اطلب منهم الأرقام النهائية قبل ما تكتب الـ Discussion.
4. **الـ GA vs MA:** المساهمة الحقيقية للـ local search موجودة ومدعومة (الـ GA بيفشل على 7x7 #1 والـ 10x10 والـ MA بيحلهم عبر seeds)، لكن اذكر إن الـ MA أبطأ لكل generation (repair + hill-climb لكل offspring).
5. اكتب نقاط القوة والضعف والحالات الصعبة (`hard_10x10_02` تحديدًا) بالأرقام الجديدة.

### Shared) ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (memetic algorithms / local search / Lamarckian vs Baldwinian learning في الـ evolutionary computation) — القسم 4.6 + reference [6].
- اكتب قسمك في الـ report (6.3 + مقارنة 6.4 + Discussion 6.5) واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).
- لازم تفهم الـ pipeline كله بشكل عام: أي حد ممكن يتسأل في المناقشة الفردية.

---

## Benchmark Issue اللي إنت المسؤول عنه
**الـ MA بيفشل على `hard_10x10_02`** (`stopped_reason = time_limit`، `best_penalty = 10`).

---

## Definition of Done
- [ ] الـ repairs والـ hill-climb موثّقين (pseudocode + flowchart) ومطابقين للكود
- [ ] تجارب الـ local search (Lamarckian vs Baldwinian، steps، passes، مساهمة كل مرحلة) بعدة seeds
- [ ] الـ MA بيحل `hard_10x10_02` (أو تحسن واضح بالأرقام عبر seeds)
- [ ] plot الـ MA منفصل وواضح (مع annotation للـ 5x5)
- [ ] الـ benchmark اتعاد بحد وقت أكبر وجدول 6.1 اتحدّث
- [ ] الـ Discussion النهائي متعدّل بالأرقام الجديدة (ومتّسق مع نتايج Members 4 و5)
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله
