# Member 1 — State Representation + Backtracking Search + GUI (Inputs) + Report

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 5 + Extra 5 = 10 (يعني 1/6 من الشغل)

---

## ملفاتك (الكود)

| الملف | دورك فيه |
|---|---|
| `src/puzzle.py` | **Owner** — State representation, actions, state space |
| `src/solvers/backtracking.py` | **Owner** — Cell ordering + DFS (`_search`) |
| `src/gui/app.py` | **Owner للجزء الخاص بالـ inputs فقط** (Member 2 بيمسك الـ outputs في نفس الملف) |
| `context/constraints_READ_ONLY_member2.py` | للقراءة بس — ده بتاع Member 2، الـ backtracking بتاعك بينادي عليه |
| `context/benchmark_summary.csv` | نتايج الـ benchmark الحالية |

> الملفات اللي تحت `src/` لازم تتحط في نفس المكان جوه المشروع الأصلي (`nurikabe_ai_solver`) — متشغّلهاش لوحدها.

---

## المهام (5 مهام من الاكسيل)

### 1) [Core] State representation, actions and state space — `puzzle.py`
- **الـ State:** لوحة `rows x cols` بقيم `UNKNOWN=-1` / `WHITE=0` / `BLACK=1`. الكلوز بتبدأ `WHITE`.
- **الـ Actions:** تلوين خلية unknown بـ WHITE أو BLACK.
- **الـ State space:** `2^(عدد الخلايا الـ unknown)` — احسب الرقم ده لكل dataset (5x5 / 7x7 / 10x10) عشان يتحط في الـ report.
- **اللي تعمله:**
  - افهم كل function في `NurikabePuzzle` (`create_initial_board`, `neighbors`, `is_clue_cell`, `format_board`, `from_grid`, load/save JSON).
  - اكتب docstrings واضحة (الكود حاليًا من غير docstrings).
  - ارسم diagram للـ state / action / transition للـ report.
- ⚠️ `decode_chromosome` / `encode_board` موجودين في نفس الملف بس **بتوع Member 3** — إنت بتراجع معاه بس ومتعدّلش فيهم من غير ما تتفقوا.

### 2) [Core] Backtracking: cell ordering + DFS — `solvers/backtracking.py`
- الترتيب الحالي: الخلايا بتترتب بأقرب مسافة Manhattan لأي clue.
- الـ DFS الحالي: بيجرب `WHITE` بعدين `BLACK` لكل خلية، وبيعمل prune بـ `is_partial_board_consistent`.
- **اللي تعمله:**
  - وثّق الـ algorithm (pseudocode + complexity) للـ report.
  - **حسّن الـ ordering** عشان تحل مشكلة الـ timeout (شوف "Benchmark Issue" تحت). أفكار: الأقرب لـ clue كبيرة الأول، الخلايا الأكتر قيودًا (most-constrained) الأول، أو ترتيب بيكبّر الـ islands بشكل متصل.
  - احتفظ بنفس الـ interface: `BacktrackingResult` و`solve_backtracking(...)` لأن الـ GUI والـ experiments بيستخدموهم.

### 3) [Extra] GUI — input side — `gui/app.py`
المطلوب (حسب الـ cover sheet: بيتخصم 3 درجات لو مفيش design مناسب للـ inputs):
- **الموجود حاليًا:** اختيار puzzle من الـ combobox، Browse JSON، Custom Puzzle dialog، اختيار الـ solver (Radio)، parameters (Time Limit / Population / Max Generations / Seed).
- **الناقص / اللي تحسّنه:**
  - ربط `save_puzzle_to_json` بزرار "Save Puzzle" (الدالة موجودة في `puzzle.py` بس مش مستخدمة في الـ GUI).
  - تعديل puzzle موجود (Edit) مش بس إنشاء جديد.
  - validation أحسن للـ inputs (مثلًا: تحذير لو مجموع الـ clues أكبر من عدد الخلايا).
  - إظهار/إخفاء parameters الـ GA/MA لما تختار Backtracking.
- ⚠️ الجزء الخاص بعرض النتايج والـ plots (`draw_board`, `format_metrics`, `show_results`, ...) بتاع **Member 2** — نسّقوا عشان متعملوش merge conflict في نفس الملف.

### 4) [Extra] Report: Problem Definition + Similar Applications
- **Problem Definition:** قواعد Nurikabe (islands مرقمة، water واحدة متصلة، من غير 2x2 pools، كل island فيها clue واحدة بحجمها).
- **Similar Applications:** ألغاز constraint-satisfaction شبهها (Sudoku, Hashiwokakero, Akari, ...)، وتطبيقات حقيقية لنفس النوع من المشاكل (scheduling, layout, ...).
- كمان اشرح Representation of States/Actions/State Space (درجة من الـ cover sheet — Main owner: إنت).

### 5) [Shared] ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (backtracking / CSP / puzzle solving).
- اكتب قسمك في الـ report واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).

---

## Benchmark Issue اللي إنت شريك فيه (مع Member 2)

**Backtracking بيعمل timeout على الـ 10x10:**
- `hard_10x10_01` و`hard_10x10_02`: `timed_out` عند 15 ثانية (حوالي 71 ألف node في الأولى).
- إنت: تحسين ترتيب الخلايا والـ DFS.
- Member 2: تقوية الـ pruning في `constraints.py`.
- اتفقوا مع بعض عشان كل واحد يجرّب لوحده وبعدين تدمجوا.

---

## Definition of Done
- [ ] `puzzle.py` موثّق ومفهوم بالكامل
- [ ] الـ backtracking بيحل 10x10 في وقت معقول (أو على الأقل تحسّن واضح بالأرقام قبل/بعد)
- [ ] الـ GUI inputs كاملة (load / edit / save / choose solver / parameters)
- [ ] قسم Problem Definition + Similar Applications مكتوب
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله بشكل عام (أي حد ممكن يتسأل في المناقشة)
