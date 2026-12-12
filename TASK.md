# Member 4 — GA Core: Population / Selection / Survivors / Elitism

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 6 + Extra 4 = 10

---

## ملفاتك (الكود)

| الملف | دورك فيه |
|---|---|
| `src/solvers/genetic.py` | **Owner لـ** الـ initial population، الـ main loop (`solve`)، الـ parent selection، الـ survivors/elitism، الـ stopping criteria. (Member 3 بيمسك `compute_penalty`، وMember 5 بيمسك الـ crossover/mutation في نفس الملف) |
| `src/experiments/runner.py` | **Owner لتجارب** selection / elitism / population size (الـ ablation) |
| `context/puzzle_READ_ONLY_members1_3.py` | للقراءة — الـ encoding |
| `context/constraints_READ_ONLY_members2_3.py` | للقراءة — `evaluate_board` |
| `context/memetic_READ_ONLY_member6.py` | للقراءة — **الـ MA بيورّث من `GeneticSolver`**، يعني أي تغيير في الـ main loop بيأثر عليه |
| `context/plotter_READ_ONLY_members5_6.py` | للقراءة — الـ plots اللي بتقرا نتايج الـ runner |
| `context/test_solvers_READ_ONLY.py` | للقراءة — الـ tests الحالية للـ solvers |
| `context/benchmark_summary.csv` | نتايج الـ benchmark الحالية |

> الملفات اللي تحت `src/` تتحط في نفس المكان جوه المشروع الأصلي. `context/` للقراءة بس.
> ⚠️ `genetic.py` فيه 3 أشخاص شغالين عليه (3 و4 و5) — اتفقوا على مين بيعدّل أنهي دالة، وكل واحد يشتغل على branch/نسخة وبعدين تدمجوا.

---

## المهام (5 مهام + Shared)

### 1) [Core] GA core: initial population + stopping criteria + main loop — `solve`
- **الـ initial population:** كل فرد random بكثافة BLACK = `total_water_cells / N` مقيّدة بين 0.15 و0.85 (`_initialize_population`).
- **الـ loop:** كل generation: (1) اختيار elites، (2) توليد offspring بالـ selection + crossover + mutation (+ `_refine_chromosome` اللي في الـ GA بترجّع نفس الـ chromosome وفي الـ MA بتعمل repair + local search)، (3) تقييم الأطفال، (4) تكوين الـ population الجديدة حسب `survivor_method`.
- **الـ stopping criteria الأربعة:** حل (`solved`)، `max_generations`، `stagnation` (بعد `stagnation_limit` generation من غير تحسّن، والعداد بيتصفّر بس لو في تحسن صارم)، `time_limit`.
- **اللي تعمله:** وثّق الـ pseudocode والـ flowchart (Fig 8.4-b في الـ report) وراجع إنه بيطابق الكود، وإنت المسؤول عن شرحه في المناقشة.

### 2) [Core] Parent selection — `genetic.py`
- `tournament` (حجم 3 افتراضيًا) / `roulette` (احتمال ∝ `1/(1+penalty)`) / `ranking` (احتمال ∝ الـ rank).
- **ملاحظة تفسّر نتايج الـ report:** الـ roulette بيستخدم `1/(1+penalty)`، فلما الـ penalties كبيرة (زي الـ 10x10) الفروق بين الأفراد بتتسطح تقريبًا والـ selection pressure بتضعف — ده سبب أداؤه الضعيف على الـ 10x10 (138 مقابل 52 للـ tournament). جرّب fitness scaling بسيط لو حابب تثبت التفسير ده بالأرقام.

### 3) [Core] Survivors selection + elitism — `genetic.py`
الأنماط التلاتة (`survivor_method`):
| النمط | بيعمل إيه |
|---|---|
| `elitist` | يحتفظ بأفضل `elitism_count` أفراد (2 افتراضيًا) ويكمّل باقي الـ population من الـ offspring |
| `replace_population` | generational كامل (من غير elites) |
| `replace_worst` | يدمج الـ population القديمة مع الـ offspring ويحتفظ بأفضل `population_size` (يعني (μ+λ))، و`elitism_count` مش بيتستخدم معاه |

### 4) [Extra] تجارب: selection / elitism / population size — `runner.py`
- الـ `runner.py` الحالي بيشغّل الـ benchmark ثم الـ ablation (`ABLATION_PLAN`) على `medium_7x7_01` و`hard_10x10_01` بـ **seed واحد (42)**، وبيكتب `results/ablation_study.csv`.
- **مشكلة:** الـ `results/` اللي في الـ zip مفيهاش `ablation_study.csv` ولا plots الـ GA/MA/ablation (Fig 6.3–6.5)، فلازم تشغّل `python -m src.experiments.runner` (أو `python src/experiments/runner.py`) وبعدين `plotter` عشان تتولّد.
- **المطلوب:** ضيف دعم لعدة seeds (مثلًا `--seeds 1 2 3 4 5` أو `--num-seeds`) وسجّل المتوسط والانحراف المعياري ونسبة الـ puzzles اللي اتحلت. السطر "الاستنتاجات indicative مش statistically conclusive" في الـ report محتاج يتحول لأرقام فعلية.
- الجداول المطلوبة منك: selection (3 قيم)، survivors/elitism (5 إعدادات في `ABLATION_PLAN`)، population size (30 / 80 / 150). ممكن تضيف elitism counts تانية (1 و3 و10).

### 5) [Extra] Tuning الـ GA لحل الفشل (مع Members 3 و5)
الأرقام الحالية: `medium_7x7_01` بيقف عند 16 (stagnation)، و`hard_10x10_01` عند 52، و`hard_10x10_02` عند 90.

**دليل مبدئي جمعته (بيانات أولية، لازم تكرّرها عندك):** `GeneticSolver` عادي، `population_size=80`، `max_generations=150`، seeds من 1 لـ 5 (3 للـ 10x10):

| Puzzle | الإعداد | الـ final penalties | اتحلت |
|---|---|---|---|
| medium_7x7_01 | elitist(2) الافتراضي | 8, 8, 12, 8, 8 | 0 / 5 |
| medium_7x7_01 | elitist(5) | 8, 8, **0**, 8, 8 | 1 / 5 |
| medium_7x7_01 | **replace_worst** | **0**, 8, **0**, **0**, **0** | **4 / 5** |
| hard_10x10_01 | elitist(2) | 68, 66, 98 | 0 / 3 |
| hard_10x10_01 | elitist(5) | 58, 48, 68 | 0 / 3 |
| hard_10x10_01 | **replace_worst** | **16**, 34, **12** | 0 / 3 |

الخلاصة المبدئية: `replace_worst` أحسن بوضوح في الـ GA عبر seeds مختلفة، و`elitist(5)` اللي ظهر إنه بيحل 7x7 #1 في الـ report كان على الأرجح حظ الـ seed 42. (الأرقام دي من جهازي، فالتوقيتات عندكم هتختلف، لكن الـ penalties هي الأهم.)

أفكار للتحسين تقيسها (واحدة واحدة):
1. **الـ default يبقى `replace_worst`** (أو تتأكد إنه أحسن على الـ 8 puzzles).
2. **Restart / random immigrants** لما الـ stagnation تعدّي 30–50 generation بدل ما الـ GA يقف عند 100.
3. **Diversity:** منع الأفراد المتطابقة في الـ population.
4. **Adaptive mutation:** رفع الـ mutation rate تدريجيًا لما الـ penalty ما يتحسنش (بالاتفاق مع Member 5).
5. **حجم الـ tournament** (2 / 3 / 5) كجزء من الـ selection pressure.

⚠️ أي تغيير في الـ main loop هيأثر على الـ MA كمان، فشغّل `tests/test_solvers.py` وقارن الـ MA قبل وبعد. وأي تغيير في الأوزان بيتم مع Member 3.

### Shared) ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (selection schemes / elitism / replacement strategies في الـ GA) — القسم 4.4 + reference [4].
- اكتب قسمك في الـ report (6.2 جزء الـ selection والـ survivors + جزء selection/elitism/population في الـ Discussion 6.5) واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).
- لازم تفهم الـ pipeline كله بشكل عام: أي حد ممكن يتسأل في المناقشة الفردية.

---

## Benchmark Issue اللي إنت شريك فيه
**الـ GA بيفشل على `medium_7x7_01` وعلى الـ 10x10** (مع Members 3 و5).

---

## Definition of Done
- [ ] الـ GA main loop موثّق ومطابق للـ flowchart
- [ ] الـ 3 selection methods والـ 3 survivor methods موثّقين مع تبرير نتايجهم
- [ ] تجارب selection/elitism/population بعدة seeds (متوسط + انحراف معياري)
- [ ] تحسين واضح بالأرقام في فشل الـ GA (7x7 #1 على الأقل)
- [ ] `ablation_study.csv` والـ plots متولّدين ومتحطين في `results/`
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله
