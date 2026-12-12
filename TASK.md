# Member 5 — Variation Operators + GA Plots + CLI

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 4 + Extra 6 = 10

---

## ملفاتك (الكود)

| الملف | دورك فيه |
|---|---|
| `src/solvers/genetic.py` | **Owner لـ** الـ crossover (`_uniform_crossover`, `_point_crossover`, `_crossover`) والـ mutation (`_mutate`, `_swap_mutation`, `_inversion_mutation`). (Member 3 بيمسك `compute_penalty`، وMember 4 بيمسك الـ main loop والـ selection والـ survivors في نفس الملف) |
| `src/experiments/runner.py` | **Owner لتجارب** crossover / mutation (الـ ablation) — مشترك مع Member 4 في نفس الملف |
| `src/experiments/plotter.py` | **Owner لـ** `plot_ga_convergence` (Member 6 بيمسك `plot_ma_convergence`) |
| `cli.py` | **Owner** — الـ CLI |
| `context/puzzle_READ_ONLY_members1_3.py` | للقراءة — الـ encoding (الـ chromosome = الخلايا الـ unknown بترتيب الصفوف) |
| `context/constraints_READ_ONLY_members2_3.py` | للقراءة — `evaluate_board` |
| `context/memetic_READ_ONLY_member6.py` | للقراءة — **الـ MA بيورّث من `GeneticSolver`** فبيستخدم نفس الـ operators |
| `context/convergence_history.json` + `convergence_plot.png` | مدخلات ومخرجات الـ plotter الحالية |
| `context/benchmark_summary.csv` | نتايج الـ benchmark الحالية |

> الملفات اللي تحت `src/` وكمان `cli.py` تتحط في نفس المكان جوه المشروع الأصلي (`cli.py` في الجذر). `context/` للقراءة بس.
> ⚠️ `genetic.py` و`runner.py` مشتركين مع ناس تانية — اتفقوا مين بيعدّل أنهي دالة، وكل واحد يشتغل على نسخة وبعدين تدمجوا.

---

## المهام (5 مهام + Shared)

### 1) [Core] Crossover — `genetic.py`
- الأنواع: `uniform` (mask عشوائي 50%)، و`single_point` / `two_point` / `multi_point` (3 cut points) عن طريق `CUT_POINTS`. بيتطبّقوا باحتمال `crossover_rate` (0.85)، وإلا الـ parents بتتنسخ زي ما هي.
- **ملاحظة تصميمية:** الـ chromosome 1D بترتيب الصفوف (row-major) للخلايا الـ unknown، فـ point crossover بيقطع الـ board بشكل أفقي في الغالب، بينما uniform مفيهوش bias لموضع معين. ده أساس شرح النتايج في الـ Discussion.
- **اسم موحّد:** الكود بيسمّيه `single_point` والـ runner والـ report بيكتبوا `1_point` — وحّدوه.

### 2) [Core] Mutation + rates — `genetic.py`
الأنواع: `bit_flip` / `swap` / `inversion`.

**⚠️ نقطة مهمة (مقارنة غير عادلة في التجارب الحالية):** الـ `mutation_rate` معناه حاجة مختلفة في كل نوع:

| النوع | معنى `mutation_rate` | مثال (N = 85) |
|---|---|---|
| `bit_flip` | احتمال قلب **كل gene** لوحده | بـ 0.05 → حوالي 4 genes في كل طفل |
| `swap` | عدد الـ swaps = `max(1, round(N × rate / 2))` | بـ 0.05 → 2 swaps (والـ swap بيحافظ على عدد الـ BLACK) |
| `inversion` | احتمال حدوث **عكس مقطع واحد** في الطفل كله | بـ 0.15 → 15% من الأطفال بس بيتغيّروا |

يعني مقارنة `bit_flip 0.15` بـ `inversion 0.15` في الـ report مقارنة بين شدّتين مختلفتين جدًا، وده بيفسّر جزء من الفرق في النتايج. **المطلوب:** عرّف "شدّة الـ mutation" بوحدة موحّدة (مثلًا متوسط عدد الـ genes المتغيّرة لكل طفل)، وقارن الأنواع عند نفس الشدّة. وجرّب معدلات bit_flip حوالين `1/N` (حوالي 0.012 للـ 10x10 و0.024 للـ 7x7).

### 3) [Extra] تجارب crossover / mutation — `runner.py`
- الـ `ABLATION_PLAN` الحالي بـ **seed واحد (42)**. اتفق مع Member 4 على دعم عدة seeds في الـ runner (هو بيضيفه)، وبعدين تحط تجاربك فوقه.
- **دليل مبدئي جمعته بـ 5 seeds (3 للـ 10x10)** — `GeneticSolver` بإعدادات الـ ablation نفسها (`population_size=80`, `max_generations=150`, `mutation_rate=0.05` إلا لو مذكور، `time_limit=15`)، والأرقام هي الـ final penalty:

| الإعداد | medium_7x7_01 (متوسط، اتحلت) | hard_10x10_01 (متوسط) |
|---|---|---|
| crossover `single_point` | 6.4 (2/5) | 60.7 |
| crossover `two_point` | 8.8 (1/5) | 64.0 |
| crossover `multi_point` | **3.2 (4/5)** | 70.7 |
| crossover `uniform` | 8.8 (0/5) | 77.3 |
| `bit_flip` 0.01 | **3.2 (3/5)** | **10.7** |
| `bit_flip` 0.05 | 8.8 (0/5) | 77.3 |
| `bit_flip` 0.15 | 42.0 (0/5) | 189.3 |
| `swap` 0.05 | 4.0 (3/5) | 22.7 |
| `inversion` 0.15 | 9.6 (0/5) | 45.3 |

**الخلاصة المبدئية (عيّنة صغيرة، مش نهائية):**
- **`bit_flip 0.01` أحسن بوضوح من 0.05** على الاتنين، عكس اللي مكتوب في الـ report (إن 0.05 هو الأفضل). الإعداد الافتراضي 0.05 غالبًا عالي.
- ترتيب الـ crossover **بيتغيّر مع الـ seeds**: الـ report بيقول إن uniform أحسن على الـ 10x10 وإن multi_point الأسوأ على 7x7، وبـ 5 seeds اتعكس الوضع. ده بيأكد إن استنتاجات الـ seed الواحد مش موثوقة، فلازم تتعاد بـ seeds أكتر قبل ما تتكتب في الـ Discussion.
- الأرقام من جهازي (والـ penalties هي المهمة مش التوقيتات). كرّرها بنفسك بـ 5–10 seeds وسجّل المتوسط والانحراف المعياري.

### 4) [Extra] GA plots — `plotter.py`
- `plot_ga_convergence` بيرسم plot **منفصل** للـ GA (مطلوب في الـ cover sheet: separate plots للـ GA والـ MA). موجود وبيشتغل.
- **ملاحظات على الوضع الحالي:**
  - `MAX_CONVERGENCE_PLOTS = 6` فبيعرض 6 puzzles من الـ 8 بس (بيختار توزيع متوازن بين الأحجام).
  - بيرسم run واحد لكل puzzle (seed واحد) من `results/convergence_history.json`.
- **تحسينات مقترحة:** رسم كل الـ 8 puzzles، ومتوسط ± انحراف معياري عبر seeds، وعلامة واضحة على نقطة الحل، وhighlight لـ stagnation plateau، وتوحيد الـ y-axis بين الـ subplots لو بتقارن.
- ⚠️ الـ plot بيقرا من `convergence_history.json` اللي بيكتبه الـ `runner.py` — لو غيّرت الـ format، نسّق مع Member 4 (الـ runner) وMember 6 (`plot_ma_convergence` بيقرا نفس الملف).

### 5) [Extra] CLI — `cli.py`
- **الموجود:** `--file --id --solver {backtracking,genetic,memetic,all} --time-limit --population --generations --seed` + وضع interactive (`run_interactive`) + جدول مقارنة.
- **الناقص:** مفيش flags للـ operators والـ rates، يعني من الـ CLI مينفعش تجرّب غير الإعدادات الافتراضية.
- **المطلوب:** ضيف `--selection --crossover --mutation --survivor --mutation-rate --crossover-rate --elitism --tournament-size --stagnation-limit` (مع `choices=` من الثوابت في `genetic.py`: `SELECTION_METHODS`, `CROSSOVER_METHODS`, `MUTATION_METHODS`, `SURVIVOR_METHODS`)، ومرّرهم لـ `GeneticSolver`/`MemeticSolver` في `run_solver`، وراجع الـ interactive menu لو محتاج يعرضهم.
- ⚠️ الـ GUI (Members 1 و2) هو اللي بيحتاج نفس الـ operators في الـ inputs — شارك معاهم نفس الأسماء.

### Shared) ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (crossover / mutation operators في الـ GA للـ constraint satisfaction أو binary-coded GAs) — القسم 4.5 + reference [5].
- اكتب قسمك في الـ report (الـ operators في 6.2 + جزء crossover/mutation في الـ Discussion 6.5) واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).
- لازم تفهم الـ pipeline كله بشكل عام: أي حد ممكن يتسأل في المناقشة الفردية.

---

## Benchmark Issue اللي إنت شريك فيه
**الـ GA بيفشل على `medium_7x7_01` وعلى الـ 10x10** (مع Members 3 و4). الدليل المبدئي فوق بيقول إن خفض الـ mutation rate من 0.05 لـ 0.01 أو استخدام `swap` يحسّن النتيجة كتير، وده أسرع طريق للتحسين.

---

## Definition of Done
- [ ] الـ crossover والـ mutation موثّقين، واسم `single_point`/`1_point` موحّد
- [ ] مقارنة الـ mutation بشدّة موحّدة (مش rate مختلف المعنى)
- [ ] تجارب crossover/mutation بعدة seeds (متوسط + انحراف معياري)، والـ Discussion متعدّل حسب النتايج الجديدة
- [ ] تحسين واضح بالأرقام في فشل الـ GA (7x7 #1 على الأقل)
- [ ] plot الـ GA منفصل وواضح
- [ ] الـ CLI بيدعم الـ operators والـ rates
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله
