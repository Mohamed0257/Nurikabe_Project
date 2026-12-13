# Member 2 — Pruning + GUI (Outputs) + Backtracking Experiments

**المشروع:** Nurikabe Solver (Backtracking + GA + MA)
**وزنك في التقسيم:** Algorithm 7 + Extra 3 = 10 (أتقل جزء algorithmic في الفريق مع Member 6)

---

## ملفاتك (الكود)

| الملف | دورك فيه |
|---|---|
| `src/constraints.py` | **Owner للـ pruning** (`is_partial_board_consistent`, `_islands_consistent`, `_water_still_connectable`, `_clue_reachable`) |
| `src/gui/app.py` | **Owner للجزء الخاص بالـ outputs فقط** (Member 1 بيمسك الـ inputs في نفس الملف) |
| `src/experiments/runner.py` | **Owner** — تجارب الـ Backtracking (nodes/time مقابل حجم الـ puzzle) |
| `context/backtracking_READ_ONLY_member1.py` | للقراءة — بتاع Member 1، بينادي على الـ pruning بتاعك |
| `context/puzzle_READ_ONLY_member1.py` | للقراءة — الـ state representation |
| `context/plotter_READ_ONLY_members5_6.py` | للقراءة — دوال الـ plots الموجودة (ممكن تستلهم منها للـ GUI) |
| `context/benchmark_summary.csv` | نتايج الـ benchmark الحالية |

> الملفات اللي تحت `src/` تتحط في نفس المكان جوه المشروع الأصلي. الملفات اللي في `context/` للقراءة بس.
> ⚠️ `evaluate_board` و`compute_penalty` جوه `constraints.py` بتوع **Member 3** — متعدّلش فيهم من غير اتفاق. إنت بتمسك فقط دوال الـ partial board (الـ pruning).

---

## المهام (4 مهام + Shared)

### 1) [Core] Pruning — `constraints.py`
`is_partial_board_consistent(puzzle, board, last_move)` بتفحص الـ board الجزئية وبترجع `False` لو الـ branch مستحيل يوصل لحل. الشروط الحالية بالترتيب:

| الفحص | الدالة | بيعمل إيه |
|---|---|---|
| الـ clues تفضل WHITE | داخل `is_partial_board_consistent` | clue بقت BLACK → مرفوض |
| حدود العدد الكلي | داخل `is_partial_board_consistent` | WHITE > `total_island_cells` أو BLACK > `total_water_cells` → مرفوض |
| 2x2 pool | `has_2x2_water_pool_at` / `count_2x2_water_pools` | نافذة محلية حوالين آخر حركة |
| حجم الـ island | `_islands_consistent` | أكتر من clue في island، أو island أكبر من clue، أو island مقفولة (sealed) وحجمها غلط |
| اتصال الـ water | `_water_still_connectable` | BFS من BLACK عبر BLACK+UNKNOWN، لو خلية BLACK مش واصلة → الـ water اتقسمت |
| وصول الـ clue | `_clue_reachable` | كل clue لازم تقدر توصل لعدد خلايا non-BLACK = حجمها |

**اللي تعمله:**
- وثّق كل شرط بالـ pseudocode، **وبرهن إنه sound**: عمره ما بيرفض branch فيها حل صحيح (ده اللي بيتسأل عليه في المناقشة).
- اكتب unit tests لكل دالة (بالتنسيق مع Member 3 على `tests/test_constraints.py`).

### 2) [Core] تقوية الـ pruning لحل timeout الـ 10x10 (مع Member 1)
الأرقام الحالية من `results/benchmark_summary.csv` (الـ Backtracking):

| Puzzle | Nodes | Pruned | النتيجة |
|---|---|---|---|
| easy_5x5_01 / 02 / 03 | 151 / 66 / 37 | 74 / 31 / 18 | solved |
| medium_7x7_01 / 02 / 03 | 2434 / 295 / 2520 | 1213 / 144 / 1256 | solved |
| hard_10x10_01 | 71,022 | 35,504 | **timed out (15s)** |
| hard_10x10_02 | 77,307 | 38,646 | **timed out (15s)** |

ملاحظات من قراءة الكود:
- **التكلفة لكل node عالية:** ~71 ألف node في 15 ثانية = حوالي 4.7 ألف node/ثانية. كل node بيعمل 3 فلود كاملة (`_islands_consistent` + `_water_still_connectable` + `_clue_reachable` لكل clue). يعني فيه مجالين للتحسين: **تقليل عدد الـ nodes** (pruning أقوى) و**تقليل تكلفة الـ node** (فحص incremental حوالين آخر حركة بس).
- `_clue_reachable` بتفحص كل clue لوحدها وبتتجاهل إن الخلايا ممكن تتشارك بين clues.

أفكار تجرّبها (واحدة واحدة وقيس الفرق):
1. **Preprocessing قبل الـ search:** كل الخلايا المجاورة لـ clue-1 تبقى BLACK، وأي خلية مجاورة لـ islands مختلفتين تبقى BLACK.
2. **Unreachable cells:** أي خلية UNKNOWN مفيش clue تقدر توصلها (حسب المسافة وحجم الـ clue) تبقى BLACK.
3. **Look-ahead للـ 2x2:** 2x2 فيها 3 BLACK و1 UNKNOWN → الـ UNKNOWN لازم تبقى WHITE (forced move).
4. **Water bottleneck:** لو خلية UNKNOWN هي الطريق الوحيد بين جزأين من الـ water → لازم تبقى BLACK.
5. **Incremental checks:** فلود محلي حوالين `last_move` بدل فلود على الـ board كلها.

⚠️ **أي pruning جديد لازم يكون sound.** تأكد بإنك تشغّل الـ solver على الـ 8 puzzles وتقارن إن الحل نفس `expected_solution` (والـ unique solution).
اتفق مع Member 1: هو بيشتغل على ترتيب الخلايا، وإنت على الـ pruning، وكل واحد يجرّب لوحده وبعدين تدمجوا وتقيسوا مع بعض.

### 3) [Extra] GUI — output side — `gui/app.py`
المسؤول عنه: عرض الحل والإحصائيات والـ plots.
- **الموجود:** `draw_board` (الـ canvas)، `format_metrics` + `verification_text` + `show_results` (نص النتايج + جدول المقارنة)، `on_preview_change` (التبديل بين BT/GA/MA).
- **الناقص:** مفيش أي plot جوه الـ GUI (convergence curve أو chart للأوقات). ده الاحتمال الأكبر لخصم الـ 3 درجات بتاعة تصميم الـ outputs.
- **المطلوب:** ضيف tab أو panel بـ convergence plot للـ GA/MA (من `penalty_history` الموجودة في `EvolutionaryResult`) وchart مقارنة الأوقات. ممكن تستخدم matplotlib مع `FigureCanvasTkAgg` أو ترسم على Tk Canvas بنفسك. مفيش حاجة تمنع تستلهم من `plotter.py`.
- ⚠️ الجزء الخاص بالـ inputs (`build_ui`, `read_parameters`, `CustomPuzzleDialog`, ...) بتاع Member 1 — نسّقوا عشان متعملوش merge conflict في `app.py`.

### 4) [Extra] Backtracking experiments — `experiments/runner.py`
- `runner.py` الحالي بيشغّل benchmark كامل (BT + GA + MA) وablation للـ GA/MA، **لكن مفيش تجربة مخصصة للـ Backtracking**.
- **المطلوب:** دالة جديدة (مثلًا `run_backtracking_scaling`) بتطلّع CSV فيه `nodes_explored` و`pruned_branches` والوقت مقابل حجم الـ puzzle (5x5 → 7x7 → 10x10 وكمان أحجام وسطية مولّدة لو تقدر، مثلًا 6x6 / 8x8 / 9x9).
- قارن **قبل/بعد** تحسين الـ pruning (مهمة 2) — ده أهم رقم للـ report. وسجّل الـ chart (nodes vs size بـ log scale).
- حافظ على الـ interface الحالي للـ CSV الأساسي (`benchmark_summary.csv`) لأن `plotter.py` بيقراه.

### Shared) ورقة بحثية + قسمك في الـ report + دورك
- ورقة literature واحدة عن جزئك (constraint propagation / pruning في CSP أو حل Nurikabe) — القسم 4.2 + reference [2].
- اكتب قسمك في الـ report (الـ pruning engine في 6.1 + تجارب الـ BT) واذكر دورك صراحة (الـ cover sheet بيخصم 70–100% من اللي مشاركش).
- لازم تفهم الـ pipeline كله بشكل عام: أي حد ممكن يتسأل في المناقشة الفردية.

---

## Benchmark Issue اللي إنت شريك فيه
**Backtracking بيعمل timeout على الـ 10x10** (مع Member 1): `hard_10x10_01` و`hard_10x10_02` عند 15 ثانية.

---

## Definition of Done
- [ ] كل شرط pruning موثّق ومبرهن إنه sound
- [ ] الـ 8 puzzles لسه بتتحل بنفس الحل الصح بعد أي تعديل
- [ ] الـ 10x10 بيتحل في وقت معقول، أو تحسن واضح بالأرقام (nodes + وقت) قبل/بعد
- [ ] الـ GUI outputs فيها plots (على الأقل convergence + مقارنة الأوقات)
- [ ] تجارب الـ BT متسجلة (CSV + chart) في `results/`
- [ ] ورقة literature + قسمك + دورك في الـ report
- [ ] تقدر تشرح الـ pipeline كله
