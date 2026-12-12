# Member 3 — Encoding + Fitness Function + Tests + Dataset

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 5 + Extra 5 = 10

---

## ملفاتك (الكود)

| الملف | دورك فيه |
|---|---|
| `src/puzzle.py` | **Owner لـ** `encode_board` / `decode_chromosome` فقط (Member 1 بيمسك الباقي) |
| `src/constraints.py` | **Owner لـ** `evaluate_board` + `BoardEvaluation` (Member 2 بيمسك الـ pruning) |
| `src/solvers/genetic.py` | **Owner لـ** `compute_penalty` / `evaluate_chromosome` / `fitness_from_penalty` (Member 4 و5 بيمسكوا باقي الـ GA) |
| `tests/test_constraints.py` | **Owner** — unit tests |
| `data/*.json` | **Owner** — الـ dataset ومستويات الصعوبة |
| `context/runner_READ_ONLY_members2_4_5.py` | للقراءة — الـ benchmark والـ ablation |
| `context/memetic_READ_ONLY_member6.py` | للقراءة — الـ MA بيورّث من `GeneticSolver` فبيستخدم نفس الـ fitness |
| `context/benchmark_summary.csv` | نتايج الـ benchmark الحالية |

> الملفات اللي تحت `src/` و`tests/` و`data/` تتحط في نفس المكان جوه المشروع الأصلي. `context/` للقراءة بس.
> ⚠️ تعديل أي وزن في `compute_penalty` بيأثر على الـ GA والـ MA كلهم (الـ MA بيورّث نفس الـ fitness) — فأي تغيير لازم تقيسه على الـ 8 puzzles وتبلّغ Members 4 و5 و6.

---

## المهام (4 مهام + Shared)

### 1) [Core] Encoding: chromosome <-> board — `puzzle.py`
- **الـ chromosome:** vector طوله `N = len(unknown_positions)`، كل gene إما `0 (WHITE)` أو `1 (BLACK)`. الـ clue cells مش جوه الـ chromosome.
- `decode_chromosome(chromosome)`: بيعمل board فيها الـ clues = WHITE وبيحط الـ genes في خلايا الـ unknown. بيرمي `ValueError` لو الطول غلط أو القيم مش 0/1.
- `encode_board(board)`: العكس، وبيرفض board فيها UNKNOWN في خلية non-clue.
- **حجم الـ state space `2^N`** لكل puzzle في الـ dataset:

| Puzzle | N (unknown) | 2^N |
|---|---|---|
| easy_5x5_01 / 02 / 03 | 20 / 20 / 19 | ≈ 1.05×10⁶ / 1.05×10⁶ / 5.2×10⁵ |
| medium_7x7_01 / 02 / 03 | 41 / 40 / 43 | ≈ 2.2×10¹² / 1.1×10¹² / 8.8×10¹² |
| hard_10x10_01 / 02 | 85 / 84 | ≈ 3.9×10²⁵ / 1.9×10²⁵ |

**اللي تعمله:**
- وثّق ليه ده encoding مناسب (مفيش chromosome بتكسر قاعدة الـ clue، وكل chromosome بتتحول لـ board كاملة فيمكن تتقيّم مباشرة) وإيه عيبه (مش بيضمن عدد WHITE الصح، فبيحتاج الـ penalty).
- ⚠️ الـ report بيقول إن حجم الـ state space للـ Backtracking هو `3^N` — راجع الجملة دي مع Member 1، لأن الـ assignment النهائي binary وحجمه `2^N`، والـ `3^N` ده تقدير نظري للـ partial states.

### 2) [Core] Fitness function + penalty weights
`evaluate_board` بترجّع `BoardEvaluation` فيه المقاييس، و`GeneticSolver.compute_penalty` بتحوّلها لـ penalty، وبعدين `fitness = 1 / (1 + penalty)`.

| العنصر | الوزن في الـ penalty |
|---|---|
| 2x2 water pools | 10 × عدد الـ pools |
| water غايبة تمامًا (والمفروض موجودة) | 20 |
| water متقسمة | 5 × (components − 1) + 3 × الخلايا المعزولة |
| خطأ حجم island | 6 × الفرق |
| merged clues | 12 × عدد الـ merges |
| island من غير clue | 8 × العدد + 4 × الخلايا |
| clue cell اتلونت BLACK | 50 × العدد |
| فرق عدد WHITE الكلي | 2 × الفرق |

**اللي تعمله:**
- برّر كل وزن (ليه الـ clue violation 50 والـ merge 12 مثلًا).
- **Ablation على الأوزان:** غيّر وزن واحد في المرة (×0.5 و×2) وقيس تأثيره على الـ GA والـ MA على الـ 8 puzzles، وسجّل النتايج لـ report (ده أقوى دليل على "Design of the Fitness Function").
- **حاجة تحقق منها:** `compute_penalty` بترجّع `1.0` لو الـ board مش valid لكن الـ penalty طلعت 0 (آخر سطر في الدالة). افهم إمتى ده بيحصل وإن كان ده قصد.
- **مرتبط بـ Benchmark Issue:** الـ GA بيفشل في `medium_7x7_01` (stagnation عند 16) و`hard_10x10_01` (52) و`hard_10x10_02` (90). فك الـ best board اللي واقف عندها وشوف أنهي أجزاء `BoardEvaluation` هي اللي بتكوّن الـ penalty، وبعدين اتفق مع Members 4 و5 هل المشكلة في الأوزان ولا في الـ operators.

### 3) [Extra] Constraint unit tests — `tests/test_constraints.py`
الحالة الحالية: الملف + `test_solvers.py` = **56 test بينجحوا**. لكن:
- `DatasetTests` بتحمّل ملف الـ 5x5 بس، وبتتأكد إن فيه 3 puzzles. **الـ 7x7 والـ 10x10 مش متغطيين.**
- `ChromosomeTests` فيها test واحد بس (round trip). مفيش tests لـ: طول غلط، قيم غلط، clue cells بعد الـ decode.
- مفيش tests لـ `compute_penalty` / `fitness_from_penalty` (كل بند من الجدول فوق + إن الـ valid board penalty = 0 و fitness = 1).
- `python -m unittest discover` بيفشل لأن `tests/` مفيهاش `__init__.py`. ضيف الملف الفاضي ده (أو شغّل `python -m unittest tests.test_constraints tests.test_solvers`).

### 4) [Extra] Dataset + مستويات الصعوبة + قسم Dataset في الـ report
**اللي اتحقق منه فعلًا (بتشغيل بحث شامل بالـ pruning الحالي):**
- الـ `expected_solution` صح في **الـ 8 puzzles**.
- **كل puzzle ليها حل واحد بالظبط** (unique)، حتى الـ 10x10 (الأولى خدت حوالي 46 ثانية للإثبات). ضيف الجملة دي في الـ report، وممكن تحوّلها لـ test للـ 5x5 والـ 7x7 (بتخلص في أقل من ثانية).

| Puzzle | Clues | أحجام الـ clues | N (unknown) |
|---|---|---|---|
| easy_5x5_01 / 02 / 03 | 5 / 5 / 6 | 1–3 / 1–4 / 1–2 | 20 / 20 / 19 |
| medium_7x7_01 / 02 / 03 | 8 / 9 / 6 | 1–4 / 1–4 / 1–5 | 41 / 40 / 43 |
| hard_10x10_01 / 02 | 15 / 16 | 1–5 / 1–6 | 85 / 84 |

- أرقام الـ report في 5.1 مطابقة للملفات.

**المطلوب:**
- اكتب قسم Dataset كامل (5.1 و5.2 موجودين، راجعهم، و5.3 مع Member 1).
- **عرّف مقياس صعوبة** بالأرقام، مش بس بالحجم: مثلًا عدد الـ nodes اللي الـ Backtracking محتاجها (من الـ benchmark: 5x5 حوالي 37–151 node، و7x7 من 295 لـ 2,520، والـ 10x10 فوق 70 ألف).
- فكّر تضيف puzzle تالتة لمستوى الـ hard (حاليًا اتنين بس)، ولو عملت puzzle جديدة تأكد إنها unique (استخدم نفس طريقة البحث الشامل).

> ⚠️ **ملحوظة مهمة للـ report:** لما شغّلت الـ Backtracking الحالي على الـ 10x10 بحد وقت 90 ثانية، الاتنين اتحلوا (**6.6 و8.1 ثانية**، بحوالي 87 ألف و115 ألف node). يعني الـ "timeout" في الـ benchmark معتمد على سرعة الجهاز وحد الـ 15 ثانية، مش على إن الـ solver مش قادر يحلها. أعد تشغيل الـ benchmark على جهازكم بحد وقت أكبر (60 ثانية مثلًا) قبل ما التقرير يتكتب، وبلّغ Members 1 و2 و6.

### Shared) ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (تصميم الـ fitness / constraint handling في الـ GA / penalty functions) — القسم 4.3 + reference [3].
- اكتب قسمك في الـ report (6.2 جزء الـ encoding والـ fitness + قسم Dataset) واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).
- لازم تفهم الـ pipeline كله بشكل عام: أي حد ممكن يتسأل في المناقشة الفردية.

---

## Benchmark Issue اللي إنت شريك فيه
**الـ GA بيفشل على `medium_7x7_01` وعلى الـ 10x10** (مع Members 4 و5): الأرقام موجودة في `context/benchmark_summary.csv`.

---

## Definition of Done
- [ ] الـ encoding موثّق ومبرر
- [ ] كل وزن في الـ penalty له تبرير + ablation على الأوزان بالأرقام
- [ ] tests جديدة لـ `compute_penalty` والـ dataset (7x7 و10x10) والـ chromosome، و`tests/__init__.py` مضاف
- [ ] قسم Dataset في الـ report مراجَع + مقياس صعوبة بالأرقام + ذكر إن كل puzzle unique
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله
