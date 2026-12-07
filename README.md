# ReviewMate — Editorial Manuscript Preflight & Academic Compliance Suite

**Author:** Huseyn Bozorov  
**University:** Universitas Pendidikan Indonesia (UPI) — Computer Science  
**Live Website:** [https://reviewmate-site.vercel.app](https://reviewmate-site.vercel.app)  
**Live Backend API:** [https://reviewmate-phi.vercel.app/docs](https://reviewmate-phi.vercel.app/docs)  

---

## Hi! What is ReviewMate?

**ReviewMate** is a web application built to help journal editors and researchers automatically check academic manuscripts (`.docx` and `.pdf`) before peer review.

Instead of spending 30 minutes manually checking word counts, page sizes, IMRAD structure, and references, an editor simply drops a manuscript into ReviewMate. In a few seconds, the system:
1. Audits the entire document against **11 built-in journal templates** or **195 international Mendeley CSL citation styles**.
2. Gives a **Readiness Score (0–100%)** and lists every formatting mistake with interactive checkboxes.
3. Automatically writes a ready-to-send **Editorial Decision Letter** in **English** or **Bahasa Indonesia** that updates live when you click the checkboxes.
4. Saves every review round (`Round 1`, `Round 2`, `Round 3...`) in a cloud **Neon PostgreSQL** database so editors can track revisions over time.

---

## How to Use the Website (Step-by-Step Walkthrough)

Here is how every part of the user interface works when you open **[https://reviewmate-site.vercel.app](https://reviewmate-site.vercel.app)**:

1. **Top Status Badge (`Neon Cloud PostgreSQL Connected`)**  
   Shows that the frontend is connected to the FastAPI backend and the cloud PostgreSQL database.
2. **The `Standard / Style` Dropdown (11 Journals + 195 Mendeley Styles)**  
   * **Journal Templates (11):** Pick a specific journal (e.g., *Jurnal Pencerahan*, *UPI IJoST*, *IEEE*, *Springer*). ReviewMate enforces that journal's exact abstract word limit, A4 page geometry, mandatory IMRAD sections, and literature recency rules.
   * **Mendeley CSL Citation Styles (195):** Pick any international style (e.g., *APA 6th/7th*, *Chicago 18th*, *Elsevier*, *Harvard*). ReviewMate parses the `.csl` XML file, displays a **live formatted reference example** right below the dropdown, and checks your bibliography against that style.
3. **Drag & Drop Upload Box**  
   Drop any `.docx` or `.pdf` file here (you can test with `backend/sample_bad_paper.docx` first, and then `backend/sample_fixed_paper.docx`).
4. **Interactive Checkboxes & Live Email Sync (Left & Right Panels)**  
   * On the **left**, ReviewMate shows the **Readiness Score** and lists all errors with blue checkboxes next to them.
   * **Click any checkbox:** If you uncheck a minor issue on the left, that item **immediately disappears** from the decision letter on the right. If you check it back, it reappears. This lets the editor customize the email in real time.
5. **Email Controls (Right Panel)**  
   * **Editorial Verdict:** Switch between *Accept*, *Minor Revision*, *Major Revision*, or *Desk Reject*.
   * **Letter Language:** Switch between **English (International)** and **Indonesian (OJS Standard)** — the whole letter translates instantly.
   * **Action Buttons:** Click **Copy Letter** to copy the text, **Open in Mail Client** to open your email app with the author's address pre-filled, or **Save to Cloud DB** to save your verdict and custom notes to PostgreSQL.
6. **Revision Tracking Table (`Editorial Manuscript Registry` at the Bottom)**  
   * Shows all audited manuscripts saved in the database (`R1`, `R2`, etc.).
   * Click **`+ Upload R2`** on any row to upload a revised version of that paper. ReviewMate links it to the original record and shows a green progress banner comparing Round 1 vs. Round 2.

---

## Where Is Everything in the Code? (Feature-by-Feature File Map)

If you want to inspect, modify, or extend any part of ReviewMate, here is exactly which files belong to each feature:

### 1. Where Are All the Journal Rules & 195 Citation Styles?
If you want to change word limits, add a new journal, or add a new citation style:
* **`backend/app/services/presets.py`** — **All 11 Journal Templates live here.** Each journal is a clean Python dictionary containing `abstract_min`, `abstract_max`, `title_max_words`, `required_sections`, `recency_years`, `recency_min_pct`, and `require_doi`. To change any journal's rules, just edit the numbers in this file.
* **`backend/app/csl_styles/`** — **All 195 Mendeley/Zotero `.csl` XML files live here.** To add a new international citation standard, just drop its `.csl` file into this folder — the backend detects it automatically.

### 2. Where Is the Document & Citation Checking Logic (The "Brain")?
If you want to see how ReviewMate reads `.docx`/`.pdf` files and finds mistakes:
* **`backend/app/services/docx_auditor.py`** — **Main Document & Layout Checker.** Opens `.docx` (via `python-docx`) and `.pdf` (via `pypdf`), checks page dimensions (`210 × 297 mm` A4), font family, author metadata (detects emails, ORCID, and academic degrees), abstract word count, IMRAD heading order/numbering, table/figure captions, and calculates the **Readiness Score**.
* **`backend/app/services/citation_checker.py`** — **Bibliography & `citeproc-py` Engine.** Reads the selected `.csl` XML file, generates the live reference preview, detects whether the style uses `[1]` numbers or `(Author, Year)` citations, cross-checks in-text citations against the `References` list, checks alphabetical sorting (`A–Z`), verifies active DOI links, and calculates reference recency.

### 3. Where Is the Database & Revision History (`R1` → `R2`)?
If you want to see how manuscripts and revision rounds are stored in Neon PostgreSQL:
* **`backend/app/database.py`** — **Cloud Database Connection.** Connects SQLAlchemy to **Neon Serverless PostgreSQL** (with automatic local SQLite fallback for offline development).
* **`backend/app/models.py`** — **Database Tables.** Defines the `Manuscript` table (title, author, email, status) and the `ReviewRound` table (round number, readiness score, category scores, JSON list of issues, reviewer notes).
* **`backend/app/schemas.py`** — **Data Validation.** Pydantic schemas defining the exact JSON structure sent between the database, backend API, and frontend.

### 4. Where Are the Backend API Endpoints & Server Config?
* **`backend/app/main.py`** — **FastAPI Routes.** Connects everything on the backend: `/api/presets` (sends journal list), `/api/csl-styles` & `/api/csl-preview` (sends 195 CSL styles and previews), `/api/audit` (runs file inspection and saves to DB), and `/api/manuscripts` (loads, updates, and deletes history records).
* **`backend/requirements.txt` & `backend/vercel.json`** — Lists Python packages (`fastapi`, `python-docx`, `pypdf`, `citeproc-py`, `sqlalchemy`, `psycopg2-binary`) and Vercel serverless deployment routing.

### 5. Where Is the Frontend Design, Buttons & Interactive UI?
If you want to change the visual design, colors, dropdowns, checkboxes, or email templates:
* **`frontend/src/index.css`** — **Entire Visual Design & Theme.** Controls the academic forest-green and warm parchment color palette, typography (`Newsreader`, `Plus Jakarta Sans`, `JetBrains Mono`), cards, progress bars, and responsive grid layout.
* **`frontend/src/services/api.js`** — **Frontend-to-Backend Bridge.** Contains all `fetch()` functions that send uploaded files, selected styles, and saved decisions to the FastAPI backend.
* **`frontend/src/App.jsx`** — **Main Controller.** Connects all UI components together and handles live state (selected journal/CSL style, active manuscript, and real-time sync between checked issues and the email letter).
* **`frontend/src/components/UploadDropzone.jsx`** — **Top Upload Card & Unified Dropdown.** Renders the `Standard / Style` selector (grouping 11 journals + 195 CSL styles), the live `Mendeley CSL Format Preview` box, the scanning animation, and the drag-and-drop file area.
* **`frontend/src/components/AuditReport.jsx`** — **Left Results Panel.** Renders the circular Readiness Score gauge, the 4 category progress bars, the Round 1 → Round 2 comparison banner, and the **interactive issue checkboxes**.
* **`frontend/src/components/EmailComposer.jsx`** — **Right Email Builder Panel.** Contains the verdict dropdown, English/Indonesian language switcher, custom reviewer note box, live email generator, and **Copy / Mail / Save to Cloud DB** buttons.
* **`frontend/src/components/HistoryTable.jsx`** — **Bottom Registry Table.** Displays all saved manuscripts from Neon PostgreSQL along with the **`+ Upload R2`** revision button and **Delete** button.

---

## Sample Test Files Included

* **`backend/sample_bad_paper.docx`** — Sample draft with intentional errors (wrong abstract length, missing sections, outdated references, missing DOIs) to test **Round 1**.
* **`backend/sample_fixed_paper.docx`** — Corrected version of the same manuscript to test **`+ Upload R2`** and demonstrate score improvement.
