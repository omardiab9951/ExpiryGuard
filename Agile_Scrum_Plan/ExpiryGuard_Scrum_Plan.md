# ExpiryGuard: Scrum Plan (Sprint 1 and Sprint 2)

**Course:** CET 322, Introduction to Cloud Computing
**Team size:** 7 members

| Sprint | Dates | Days | Goal in one line |
|---|---|---|---|
| **Sprint 1** | Saturday 05-12-2026 to Wednesday 09-12-2026 | 5 days (Day 1 to Day 5) | Everything finished **up to and including Stage 1 (VM)** |
| **Sprint 2** | Thursday 10-12-2026 to Wednesday 16-12-2026 | 7 days (Day 6 to Day 12) | **The whole project finished:** Stages 2, 3, 4, measurements, report, demo |

> **READ THIS FIRST (everyone).** This file is our single source of truth. Find your role in Section 3, read your tasks for **both sprints**, and update the task board daily. If something is unclear, ask in the daily stand-up, not after the deadline.

---

## 1. Sprint Goals

### Sprint 1 goal (ends Wed 09-12)

> **ExpiryGuard works end to end on a Virtual Machine (Stage 1):** clean Egyptian-like data is in PostgreSQL, a trained forecasting model is inside a FastAPI app, the app is served through Nginx on an Ubuntu VM, and a pharmacist can open the dashboard and see batches ranked by EGP at risk. Stage 1 measurements are recorded.

### Sprint 2 goal (ends Wed 16-12)

> **The whole project is finished and demo-ready:** Stage 2 (Docker), Stage 3 (Kubernetes), Stage 4 (Hybrid), the full comparison table of the four stages, the final report, and the final demo.

### What finishes when

| Item | Sprint |
|---|---|
| Data cleaning, Egypt mapping, synthetic expiry, PostgreSQL database | **Sprint 1** |
| Forecasting model (`model.joblib`) | **Sprint 1** |
| FastAPI app and dashboard | **Sprint 1** (small improvements in Sprint 2) |
| **Stage 1: VM** and its measurements | **Sprint 1** |
| Stage 2: Docker containers | Sprint 2 (Day 6 to 7) |
| Stage 3: Kubernetes | Sprint 2 (Day 7 to 8) |
| Stage 4: Hybrid | Sprint 2 (Day 9) |
| Comparison table (Table 7 of the project brief) | Sprint 2 (Day 10) |
| Final report, demo rehearsal, final demo | Sprint 2 (Day 11 to 12) |

### Assumptions (change them in the first planning meeting if needed)

1. **Every day from 05-12 to 16-12 is a working day.** Friday 11-12 (Day 7) is planned as a **lighter day** (report writing, testing, catch-up), but it is not a free day. If your team cannot work on Friday, tell the Scrum Master on Day 1 so we move its tasks.
2. **Sprint 1 is very short (5 days).** To make it possible we **limit the data work to the top 50 products by sales** (see Section 6, scope cuts). The model and the demo only need these.
3. Roles are fixed as agreed by the team (Section 3).
4. We use **only two datasets**: IRPD (trains the model) and the Egyptian Drug Database (names and prices only).
5. All data is synthetic or openly published. The tool never encourages selling expired medicine.

---

## 2. How We Work (Scrum Rules)

### 2.1 Scrum roles

| Scrum role | Who | Job |
|---|---|---|
| **Scrum Master** | Role 7 (Hybrid), because this role has the lightest load early | Runs the planning, stand-ups, review and retro, keeps the board updated, removes blockers, owns the GitHub repo settings |
| **Product Owner** | The whole team agrees; Scrum Master records decisions | Decides what is "Done" for each feature |
| **Development Team** | All 7 members | Do the tasks |

**Scrum events:** Sprint Planning on Day 1 and Day 6, a short Daily Stand-up every day (max 10 minutes: what I did, what I will do, what blocks me), Sprint Review and Retrospective on Day 5 and Day 12. The exact days are in the task tables in Section 3.

### 2.2 Task board

Use **GitHub Projects** (or Trello) with these columns:

`Backlog` -> `To Do (this sprint)` -> `In Progress` -> `In Review` -> `Done`

- Every task below has an ID (for example `D1-03`). Create one card per task with the same ID.
- **Limit:** each person has at most **2 cards in "In Progress"** at the same time.
- Move your card the moment its status changes.

### 2.3 Definition of Done (a task is Done only if ALL are true)

- [ ] The deliverable file or feature exists and works.
- [ ] It is **pushed to GitHub** (code, notebooks, notes).
- [ ] **One other teammate reviewed it** (pull request approved, or checked in person).
- [ ] A **short note or README** explains how to use or reproduce it.
- [ ] The card is moved to "Done".

### 2.4 Git rules

- Branches: `main` (stable, always works), `dev` (integration), and one branch per task, named like `feature/D2-03-mapping`.
- **Never push directly to `main`.** Open a pull request into `dev`; the Scrum Master merges `dev` into `main` at the end of each sprint.
- **Never edit the original dataset files.** Always save new copies in a new folder.
- **Never commit large raw datasets or passwords** to GitHub. Put big files in a shared drive and add a link in the README. Use a `.gitignore`.

### 2.5 Suggested repository structure

```
expiryguard/
  README.md
  data/
    raw/                 # original IRPD + Egyptian DB (NOT committed, shared drive link only)
    interim/             # sales_clean.csv, stock_clean.csv, daily_sales.csv
    processed/           # sales_egypt_like.csv, stock_egypt_like.csv, product_mapping.csv
  notebooks/
    01_eda.ipynb
    02_cleaning.ipynb
    03_forecasting.ipynb
  ml/
    train.py
    model.joblib
    features.md          # list of features the model expects
  app/
    main.py              # FastAPI
    risk.py              # Step 2 arithmetic
    rules.py             # Step 3 recommendation rules
    db.py                # PostgreSQL connection
    static/              # dashboard (HTML/JS)
  db/
    schema.sql
    expiryguard_dump.sql
    test_queries.sql
  deploy/
    vm/                  # Stage 1: nginx.conf, systemd service
    docker/              # Stage 2: Dockerfile, compose or run commands
    k8s/                 # Stage 3 and 4: YAML files
  docs/
    data_notes.md
    vm_install_steps.md
    docker_steps.md
    k8s_steps.md
    hybrid_steps.md
    measurement_method.md
    measurements.md
    report_sections/
```

---

## 3. Roles and Tasks (the main part)

> **Task ID prefixes:** `D1` Data Eng 1, `D2` Data Eng 2, `ML` ML Engineer, `APP` App Developer, `VM` VM, `DK` Docker & Kubernetes, `HY` Hybrid.
> **Day numbers (used everywhere in this file):**
> **Sprint 1:** Day 1 = Sat 05-12, Day 2 = Sun 06-12, Day 3 = Mon 07-12, Day 4 = Tue 08-12, Day 5 = Wed 09-12.
> **Sprint 2:** Day 6 = Thu 10-12, Day 7 = Fri 11-12 (lighter day), Day 8 = Sat 12-12, Day 9 = Sun 13-12, Day 10 = Mon 14-12, Day 11 = Tue 15-12, Day 12 = Wed 16-12.

---

### ROLE 1: Data Engineer 1 (EDA and Cleaning)

**Mission:** Turn the raw IRPD files into clean, trustworthy files fast, then support deployment testing and the report.

#### Sprint 1 tasks

| ID | Task | Details (what exactly to do) | Output | Due |
|---|---|---|---|---|
| D1-01 | Download and inspect IRPD | Download from https://data.mendeley.com/datasets/w6zjtdjk9m. List every column of `sales_processed.csv` (35 columns) and `stock_processed.csv` (21 columns). **Answer in `docs/data_notes.md`:** Does the stock file have batch or expiry columns? What is the date column? The product ID column? The quantity column? Also write the license and the citation (DOI: 10.17632/w6zjtdjk9m.2). | `docs/data_notes.md` | **Day 1** |
| D1-02 | Quick EDA | In `01_eda.ipynb`: rows, date range, missing values, duplicates, number of unique products, top 20 best-selling products, sales per month and per day of week, outliers (negative or huge quantities). Make 5 to 6 clear charts. **Keep it quick (one day max).** | `notebooks/01_eda.ipynb` | Day 2 (midday) |
| D1-03 | **Early sample and top-50 list for ML and Data Eng 2** | Make a small daily sales sample for the **top 50 products by sales volume**, and a list of these 50 product IDs. **This unblocks the ML Engineer and Data Eng 2. Send it the moment it exists.** | `data/interim/sales_sample.csv`, `data/interim/top50_products.csv` | **Day 2 (midday)** |
| D1-04 | Decide cleaning rules | Write the rules before cleaning (remove duplicates, drop negative quantities, fix date format, handle missing product names). Get a quick OK from Data Eng 2 and the ML Engineer. | "Cleaning rules" in `docs/data_notes.md` | Day 2 |
| D1-05 | Clean sales and stock files | Apply the rules in `02_cleaning.ipynb`. Save **new** files; keep originals untouched. Log how many rows were removed per rule. | `data/interim/sales_clean.csv`, `data/interim/stock_clean.csv` | **Day 3 (afternoon)** |
| D1-06 | Daily aggregated sales table | One row per `product_id` per `date` with total quantity sold (fill missing days with 0). **The model trains on this.** | `data/interim/daily_sales.csv` | **Day 3 (evening)** |
| D1-07 | Handoff | 15-minute call with Data Eng 2 and the ML Engineer: confirm they can open and use the files. | Confirmation on the board | Day 3 |
| D1-08 | Review and support | Review Data Eng 2's mapping and the app's README. Then help the VM person test the installation steps (follow them on a fresh VM snapshot if possible). | Review comments | Days 4 to 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| D1-09 | Test Stage 2 as a newcomer | Follow `docs/docker_steps.md` on **your own laptop** exactly as written. Report anything unclear to the Docker & Kubernetes person. | Review notes | Day 7 |
| D1-10 | Report: data section | What dataset, why chosen, cleaning steps, limits (Indonesian behavior, synthetic expiry). | `docs/report_sections/data.md` | Day 8 |
| D1-11 | Test Stage 4 steps | Follow `docs/hybrid_steps.md` and report problems. Take screenshots of each step. | Screenshots + notes | Day 9 to 10 |
| D1-12 | Report assembly | Merge all report sections into one document, check formatting, references, figures, and table numbering. | Draft of the full report | Day 11 |
| D1-13 | Proofread | Final proofreading of the report. | Final report | Day 12 (morning) |

**Definition of Done (Sprint 1):** another person can re-run `02_cleaning.ipynb` from scratch and get the same clean files.

---

### ROLE 2: Data Engineer 2 (Validation and Egypt Mapping)

**Mission:** Validate the data, make it "Egyptian-like", create expiry dates, and load everything into PostgreSQL.

#### Sprint 1 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| D2-01 | Inspect the Egyptian Drug Database | Get it from https://github.com/karem505/egyptian-drug-database (about 25,000 records: Arabic name, English name, active ingredient, manufacturer, route, EGP price). Check columns, missing prices, duplicates. | Notes in `docs/data_notes.md` | Day 1 |
| D2-02 | **Design the PostgreSQL schema and share it** | Write `schema.sql` with tables: `medicines` (id, **irpd_product_id**, name_ar, name_en, active_ingredient, price_egp), `batches` (id, medicine_id, quantity, purchase_date, expiry_date, purchase_price), `sales` (id, medicine_id, sale_date, quantity), `predictions` (batch_id, forecast_demand, predicted_unsold, egp_at_risk, action, created_at). Keeping `irpd_product_id` lets the model (trained on IRPD IDs) work with the Egyptian names. **Share with the App Developer by end of Day 1.** | `db/schema.sql` | **Day 1** |
| D2-03 | Spot-check prices | Manually check **10 to 15 medicines** (names and prices) against https://www.edaegypt.gov.eg. Table: medicine, price in our list, price on the official site, difference. **Manual check only; do not download the EDA website as data.** | `docs/price_spot_check.md` | Day 2 |
| D2-04 | Build the product mapping (top 50) | Using `top50_products.csv` from Data Eng 1 (Day 2 midday), map each of the 50 IRPD products to a similar Egyptian medicine. Match **by type or use first** (pain reliever to pain reliever), and **by active ingredient where possible**. One table: `irpd_product_id -> egyptian_drug_id`. | `data/processed/product_mapping.csv` | Day 2 to 3 |
| D2-05 | Validate the cleaned data | When files arrive (Day 3): no negative quantities, dates make sense, product IDs in sales exist in stock, totals match. Report problems to Data Eng 1 **immediately**. | Validation notes | Day 3 |
| D2-06 | Synthetic expiry dates | If the stock file has no real expiry column, generate expiry dates per batch. Suggested rule: shelf life between 6 and 36 months after the purchase date, with about 10 to 15% of batches short-dated (under 6 months) so there are risky batches to detect. **Write the rule and the random seed** so it is reproducible. | "Synthetic expiry" in `docs/data_notes.md` | Day 3 to 4 |
| D2-07 | Apply the mapping and load the database | Replace Indonesian names with Egyptian names (Arabic + English), attach EGP prices, use the **same mapping in sales and stock**. Save new copies. Create the PostgreSQL database, run `schema.sql`, load the data, **export a dump**. | `data/processed/sales_egypt_like.csv`, `stock_egypt_like.csv`, `db/expiryguard_dump.sql` | **Day 4 (by afternoon)** |
| D2-08 | Test queries | Write 5 test queries (for example: top 10 batches expiring within 60 days). | `db/test_queries.sql` | Day 4 |
| D2-09 | Honest wording and VM support | Make sure every document says **"Egyptian-like"**, never "Egyptian". Help the VM person restore the dump. | Checked docs | Day 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| D2-10 | Database init for Docker | Prepare the database file so the PostgreSQL container loads the data automatically at first start (init script in the `docker-entrypoint-initdb.d` folder). Test it with the Docker & Kubernetes person. | `db/init.sql` (or the dump copied for init) | Day 6 |
| D2-11 | Data in Kubernetes | Help the Docker & Kubernetes person load the data into the PostgreSQL used in Stage 3. | Working data in K8s | Day 8 |
| D2-12 | Report: mapping and dataset limits | How the mapping was done, spot-check results, why "Egyptian-like", synthetic expiry rule. | `docs/report_sections/mapping.md` | Day 8 |
| D2-13 | **Stage 4 data test** | After Stage 4 is running: add a new batch through `POST /batches`, delete **all** app Pods, wait for new Pods, confirm the batch is still there (data survives Pod deletion). Screenshots. | Test evidence | **Day 9 to 10** |
| D2-14 | Measurement help | Help collect measurements for Stages 2 to 4 (run each measurement 3 times). | Raw numbers in `docs/measurements.md` | Day 10 |
| D2-15 | Report review | Review the data, mapping, and deployment sections for mistakes. | Review comments | Day 11 |

**Definition of Done (Sprint 1):** someone else can run `schema.sql` and the dump on a fresh PostgreSQL and run the 5 test queries successfully.

---

### ROLE 3: ML Engineer

**Mission:** Build **one** demand-forecasting model and save it as `model.joblib`. (Steps 2 and 3 of the system are arithmetic and rules, not ML.) After that, support the Docker and Kubernetes work.

#### Sprint 1 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| ML-01 | Study and agree the model interface | Read about time-series forecasting for daily sales (lag features, rolling averages, time-based split, MAE). Agree in writing with the App Developer: **input** = product ID + start date + number of days; **output** = predicted units per day. List the features. | `ml/features.md` | **Day 1** |
| ML-02 | Prototype and baselines | Use `sales_sample.csv` (Day 2). Measure two simple baselines first: (a) yesterday's sales, (b) 7-day moving average. Record their MAE. **Your model must beat these.** | Notebook draft with baseline MAE | Day 2 |
| ML-03 | Feature engineering | Day of week, month, `lag_1`, `lag_7`, rolling mean over 7 and 28 days, product ID. Use **only past information** (no leakage from the future). | Feature code | Day 3 |
| ML-04 | Train and evaluate | When `daily_sales.csv` is ready (Day 3 evening): one model for all 50 products. Start with scikit-learn (RandomForest or GradientBoosting). **Split by time** (for example test = last 60 days). Never shuffle randomly. Report MAE for the model and both baselines, plus one chart (actual vs predicted for 3 products). | Results table + chart | Day 4 (morning) |
| ML-05 | Save the model | Retrain on all data, save `ml/model.joblib` and a `train.py` that reproduces it. Note the library versions (they must match in the VM and Docker). | `ml/model.joblib`, `ml/train.py` | **Day 4 (midday)** |
| ML-06 | Connect to the app | Provide `predict_daily(product_id, start_date, days)`. Test it together with the App Developer. | Working function inside the app | Day 4 (afternoon) |
| ML-07 | Support | Help the App Developer fix integration bugs. Help the VM person if the model fails to load on the VM (usually a version mismatch). | Board updates | Day 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| ML-08 | Model inside Docker | Check the model loads correctly inside the container (same library versions, model file included in the image or mounted). Note the image size. | Working container | Day 6 |
| ML-09 | Help with Kubernetes | Review the YAML, help with environment variables (ConfigMap and Secret for DB settings), and write a **small test script** that calls `/risk` many times, so scaling and load balancing can be shown. | `deploy/k8s/test_requests.sh` (or `.py`) | Day 7 to 8 |
| ML-10 | Report: model section | Features, split, MAE vs baselines, limits. **State clearly that the training data is Indonesian.** | `docs/report_sections/model.md` | Day 8 |
| ML-11 | Measurement scripts | Write a simple script that measures **time to start the service** (from start command to the first successful `/health`), so the same method is used on all four stages. | `deploy/measure_start.sh` | Day 9 |
| ML-12 | Report and demo help | Review the report, help rehearse the demo. | Review comments | Days 11 to 12 |

**Definition of Done (Sprint 1):** `python ml/train.py` reproduces `model.joblib`, and the MAE table shows the model compared with both baselines.

**Keep it simple:** one model, one metric (MAE). Do not tune for days.

---

### ROLE 4: App Developer

**Mission:** Build the FastAPI backend (model loading, Step 2 arithmetic, Step 3 rules, API) and the simple dashboard, then keep the app working in every deployment stage.

#### Sprint 1 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| APP-01 | Project skeleton, **pushed early** | FastAPI project in `app/`, virtual environment, `requirements.txt` (**pin versions**), `GET /health` returning `{"status": "ok"}`. Push to `dev` so the VM and Docker & Kubernetes people can practice with it. | Running skeleton on GitHub | **Day 1 (end of day)** |
| APP-02 | Agree contracts and DB connection | Agree on the model interface (ML-01) and the schema (D2-02). Write `db.py` using environment variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` (**never hard-code passwords**). | `app/db.py` | Day 2 |
| APP-03 | Step 2: risk calculation | In `risk.py`: for each batch, forecast demand from today until expiry, then `unsold = max(0, quantity_on_hand - forecast_demand)` and `egp_at_risk = unsold * price`. Start with a **fake forecast** (fixed number per day) so you can test without the model. Add unit tests. | `app/risk.py` + tests | Day 2 |
| APP-04 | Step 3: rules | In `rules.py`: choose an action from days to expiry and unsold amount (for example: more than 30 days left and unsold > 0 -> "Return to distributor or discount"; fewer days -> "Move to front shelf, discount now"; no unsold -> "Monitor"). Thresholds are variables at the top. **Safety rule:** never suggest selling expired medicine; show "Decision support only. The pharmacist makes the final decision." | `app/rules.py` + tests | Day 3 |
| APP-05 | API endpoints | `GET /health`, `GET /batches`, `GET /risk` (all batches ranked by EGP at risk), `GET /risk/{batch_id}`, `POST /sales`, `POST /batches`. Use the auto docs at `/docs`. | Working endpoints | Day 3 |
| APP-06 | Dashboard | Simple HTML page (or Streamlit): Medicine, Batch qty, Days to expiry, Predicted unsold, EGP at risk, Suggested action, sorted by EGP at risk, safety sentence visible. English first. | `app/static/` | Day 3 to 4 |
| APP-07 | Connect real model and real database | Load `model.joblib` once at startup, use `predict_daily()`, connect to the loaded PostgreSQL. | App uses real model and data | **Day 4 (afternoon)** |
| APP-08 | **Code freeze v1.0** | Final local test, `README` with exact run commands, tag `v1.0-sprint1`. After the freeze only critical bug fixes. | Tag on GitHub | **Day 5 (12:00)** |
| APP-09 | Support VM deployment | Fix any bug found while deploying on the VM. | Fixes pushed | Day 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| APP-10 | Make the app cloud-friendly | Add `GET /ready` (checks the database connection), add `GET /info` returning the **hostname** (so we can show different Pods answering requests), log to the console (stdout), read all settings from environment variables. | Updated app | **Day 6 (morning)** |
| APP-11 | Bug fixes for Stages 2 to 4 | Fix problems found by the Docker, Kubernetes, and Hybrid people. Answer questions quickly; these people are blocked until you reply. | Fixes pushed | Days 6 to 9 |
| APP-12 | Dashboard polish | Clean layout, readable on a projector, Arabic/English labels if time allows, screenshots for the report. | Final dashboard | Day 9 to 10 |
| APP-13 | Report: application section | Architecture of the app, endpoints, Step 2 and Step 3 logic, safety rule. | `docs/report_sections/app.md` | Day 10 |
| APP-14 | **Final freeze v2.0** | No new features. Tag `v2.0-final`. | Tag on GitHub | **Day 11 (12:00)** |
| APP-15 | Demo | Prepare the demo script for the app part and present it. | Demo | Day 12 |

**Definition of Done (Sprint 1):** `GET /risk` returns batches ranked by EGP at risk using the real model and real database, and the dashboard displays it.

---

### ROLE 5: VM (Stage 1)

**Mission:** Deploy the full system on an Ubuntu Server VM in Sprint 1, write installation steps anyone can follow, then support Stage 4 (the database stays on your VM).

#### Sprint 1 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| VM-01 | Create the VM and networking | Install VirtualBox, create an Ubuntu Server (LTS) VM (suggested 2 CPU, 2 to 4 GB RAM, 20 GB disk). Take a **snapshot** of the clean VM. Make it reachable from your computer (bridged network, or NAT with port forwarding for ports 22, 80, 5432). Enable SSH, a normal user, and the `ufw` firewall. **Write down the VM IP; the Hybrid stage needs it.** | VM running, notes in `docs/vm_install_steps.md` | **Day 1 to 2** |
| VM-02 | Practice with the dummy app | Install Python, create a venv, run the skeleton from APP-01 with `uvicorn`. Confirm `GET /health` works from outside the VM. | Working dummy | Day 2 |
| VM-03 | Nginx and systemd | Configure Nginx as a reverse proxy (port 80 to FastAPI on port 8000). Create a `systemd` service so the app starts after reboot and restarts if it crashes. Save both files in the repo. | `deploy/vm/nginx.conf`, `deploy/vm/expiryguard.service` | Day 3 |
| VM-04 | Install PostgreSQL | Install PostgreSQL on the VM, create the database and user. Note how remote access can be enabled (needed in Stage 4). | Steps in the docs | Day 3 |
| VM-05 | Restore the database | Use `expiryguard_dump.sql` from Data Eng 2 (ready Day 4). Run the test queries. | Database restored | **Day 4** |
| VM-06 | Deploy the real app | After the code freeze (Day 5, 12:00): copy the app, install requirements, copy `model.joblib`, set environment variables, start the service. | App running on the VM | **Day 5 (afternoon)** |
| VM-07 | Test | Open the dashboard from another computer through the VM's IP. **Reboot the VM:** app and database must come back automatically. | Test checklist ticked | Day 5 |
| VM-08 | **Stage 1 measurements** | Record: **(1) time to start the service**, **(2) disk space used** (`df -h`, VM disk file size), **(3) idle memory** (`free -m`), **(4) behavior when the app is stopped** (`systemctl stop`, then also kill the process and see if it restarts), **(5) effort to run four copies** (see VM-12; can be done in Sprint 2). Take 3 measurements and average. | `docs/measurements.md` (Stage 1 column) | **Day 5** |
| VM-09 | Written installation steps | Clear enough that someone else can rebuild the VM from zero. **A teammate must test it** (Data Eng 1 does this in D1-08). | `docs/vm_install_steps.md` | Day 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| VM-10 | **Prepare the VM database for Stage 4** | Make PostgreSQL accept connections from other machines: set `listen_addresses`, edit `pg_hba.conf`, allow port 5432 in `ufw`. Test from your own computer with `psql` using the VM IP. Take a **VM snapshot** before changing anything. | Remote access working, steps in `docs/hybrid_steps.md` | **Day 6** |
| VM-11 | Help test a container connecting to the VM database | With the Hybrid person: run the Stage 2 app container with `DB_HOST` = VM IP and confirm it reads the VM database. | Test evidence | Day 7 |
| VM-12 | **Effort to run four copies on a VM** | Run 4 instances of the app (ports 8001 to 8004) behind Nginx. Record how many steps and how much time it took, and what is manual. | Row in `docs/measurements.md` | Day 7 to 8 |
| VM-13 | Stage 4 support | Keep the VM running and the database healthy during Stage 4; help debug network problems. | Support | Day 9 |
| VM-14 | Report: Stage 1 and database section | Installation summary, problems met, measurements, screenshots. | `docs/report_sections/vm.md` | Day 10 |
| VM-15 | Final VM check | Make sure the VM, database, and snapshot are working before the demo. | Checked | Day 11 |

**Definition of Done (Sprint 1):** a teammate who has never seen the VM can open the dashboard through its IP, and the document lets another person rebuild it.

**Tip:** take VM snapshots at each milestone so one mistake does not cost you a whole day.

---

### ROLE 6: Docker & Kubernetes

**Mission:** Prepare in Sprint 1 using the dummy app. Deliver Stage 2 and Stage 3 in Sprint 2. **This is the heaviest role in Sprint 2, so others will help you.**

#### Sprint 1 tasks (preparation)

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| DK-01 | Install tools | Docker, kubectl, minikube. Verify with `docker run hello-world` and `minikube start`. | Tools working | Day 1 |
| DK-02 | Containerize the dummy app | Write a first Dockerfile for the skeleton (APP-01) with a `.dockerignore`. Database settings come from environment variables. | `deploy/docker/Dockerfile` (draft) | Day 2 |
| DK-03 | Docker network and volume practice | Run **PostgreSQL in one container** and the dummy app in another on one Docker network, with a **volume** so the data survives container deletion. | Draft commands or Compose file | Day 3 |
| DK-04 | Kubernetes practice | On minikube with the dummy image: Deployment with 2 replicas, Service, delete a Pod and watch it come back, scale 2 to 4. Enable metrics for `kubectl top` (`minikube addons enable metrics-server`). | Practice notes | Day 4 |
| DK-05 | Measurement method | Write exactly how Docker and Kubernetes will be measured: start time, disk (`docker system df`, image size), idle memory (`docker stats`, `kubectl top`), behavior when the app stops, effort to run four copies. **Same method as the VM measurements.** | `docs/measurement_method.md` | Day 5 |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| DK-06 | **Stage 2: build and run** | Final Dockerfile with the real app and `model.joblib`. Build the image. Run app and PostgreSQL as **two containers on one Docker network**, with a **volume** for the database; load the data with the init file from D2-10. Test the dashboard. | Stage 2 working | **Day 6** |
| DK-07 | Stage 2 tests and measurements | **Volume test:** delete the database container, recreate it, check the data is still there. Stop the app container and note what happens (with and without a restart policy). **Four copies:** run 4 app containers (different ports, or Compose `--scale`). Record all five measurements. | `docs/docker_steps.md`, Stage 2 column in `docs/measurements.md` | Day 7 |
| DK-08 | **Stage 3: Kubernetes deployment** | Load the image into minikube (`minikube image load`). Write YAML: app **Deployment with 2 replicas**, app **Service**, and a PostgreSQL Deployment + PersistentVolumeClaim + Service (+ Secret for the password). Load the data (D2-11). Verify the dashboard works. | `deploy/k8s/*.yaml` | **Day 7 to 8** |
| DK-09 | Stage 3 demos and measurements | **Self-healing:** delete a Pod, show a new one appears. **Scaling:** 2 to 4 replicas with `kubectl scale`, show with the test script (ML-09) that different Pods answer (`/info`). Record all five measurements. **Four copies = one command.** | `docs/k8s_steps.md`, Stage 3 column | **Day 8** |
| DK-10 | Hand over to Hybrid | Give the Hybrid person the image, the YAML files, and a 20-minute walkthrough. Stay available for Stage 4 questions. | Handover done | Day 8 |
| DK-11 | YAML cleanup and README | Comments in every YAML, one README in `deploy/k8s/` and `deploy/docker/` with exact commands. | Clean files | Day 10 |
| DK-12 | Report: Stages 2 and 3 | What was done, commands, screenshots, problems, measurements. | `docs/report_sections/docker_k8s.md` | Day 10 to 11 |
| DK-13 | Demo | Rehearse and present Stage 2 and Stage 3. | Demo | Day 11 to 12 |

**Definition of Done (Sprint 1):** the dummy app runs in a container, and you demonstrated a Pod being deleted and recreated on minikube.

**Support for this role in Sprint 2:** Data Eng 1 (tests your steps), Data Eng 2 (database init), ML Engineer (YAML review, test script), App Developer (quick fixes).

---

### ROLE 7: Hybrid (and Scrum Master)

**Mission:** Run Scrum for the team, write early report sections, prepare Stage 4 in Sprint 1, deliver Stage 4 and the final comparison in Sprint 2.

#### Sprint 1 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| HY-01 | Set up the repository and board | Create the GitHub repo with the structure in Section 2.5, `.gitignore`, protect `main`, invite all 7 members, create the board and cards from this plan. | Repo and board ready | **Day 1 (before the planning meeting)** |
| HY-02 | Run Sprint Planning and stand-ups | Lead the Day 1 planning (60 min). Agree on a stand-up time. Keep every stand-up under 10 minutes. Write blockers on the board and chase them the same day. | Meeting notes, updated board | Day 1 and every day |
| HY-03 | Contact pharmacists | Contact **3 to 5 pharmacists** now so interviews can happen in the next days. Questions: How much stock expires each month? What do you do with it? How do you track expiry dates today? Do distributors accept returns? | Interview appointments | Day 1 to 2 |
| HY-04 | Report: problem and evidence | Use the sources in the project overview. **Read each source yourself before quoting any number.** | `docs/report_sections/problem.md` | Day 2 to 3 |
| HY-05 | Report: existing alternatives | Honest comparison: PharmaClick, Pharmasyst, Dawatech, SofTech Smart Business, Cluster (self-reported figures). State carefully that we found no tool clearly advertising prediction of unsold batches, **but we cannot prove none exists**. | `docs/report_sections/alternatives.md` | Day 3 to 4 |
| HY-06 | Learn Kubernetes with an external database | Understand how a Pod reaches a database on a VM by IP (`DB_HOST` set to the VM IP through a ConfigMap, what must be open on the VM). | `docs/hybrid_notes.md` | Day 4 |
| HY-07 | Architecture diagram (draft) | Stage 4: database on the VM, app on Kubernetes (minikube), connected by IP. | `docs/architecture.png` (draft) | Day 5 |
| HY-08 | Merge, tag, **Sprint 1 Review and Retro** | Merge `dev` into `main`. Run the Sprint 1 review and a 20-minute retrospective. Write notes. | `docs/sprint1_review_retro.md` | **Day 5 (evening)** |

#### Sprint 2 tasks

| ID | Task | Details | Output | Due |
|---|---|---|---|---|
| HY-09 | Sprint 2 Planning | 30-minute meeting at the start of Day 6: confirm the tasks and owners below. | Updated board | **Day 6 (morning)** |
| HY-10 | Finish interviews | Interviews must be completed and written up (3 to 5 pharmacists). | `docs/interviews.md` | Day 7 |
| HY-11 | Prepare Stage 4 early | With the VM person: test that a **container** (the Stage 2 image) reads the VM database by IP (VM-11). | Test evidence | Day 7 |
| HY-12 | **Stage 4: Hybrid deployment** | After the Docker & Kubernetes handover (Day 8): in minikube, app Deployment (2 replicas) with `DB_HOST` = VM IP (ConfigMap + Secret); **no PostgreSQL inside the cluster in this stage**. Verify the dashboard shows data from the VM database. | `deploy/k8s/hybrid/*.yaml`, `docs/hybrid_steps.md` | **Day 9** |
| HY-13 | Stage 4 tests | **Data survives Pod deletion** (with Data Eng 2, D2-13). Hybrid measurements: start time, memory, behavior when the app stops, effort for four copies. | Evidence + numbers | Day 9 to 10 |
| HY-14 | Final architecture diagram | One clear diagram of Stage 4 (and, if possible, a small one per stage). | `docs/architecture.png` | Day 9 |
| HY-15 | **Comparison table** | Collect every stage's numbers into **Table 7**: time to start, disk, idle memory, behavior when stopped, effort for four copies, for VM, Docker, Kubernetes, Hybrid. Write 5 to 8 honest lines: what the numbers mean. | `docs/measurements.md` (final) | **Day 10** |
| HY-16 | Final report and demo script | With Data Eng 1: complete the report. Write the demo script (who says what, in which order, how many minutes). | Report draft, demo script | Day 11 |
| HY-17 | Demo rehearsal | Full rehearsal on Day 11 afternoon, with a stopwatch. | Rehearsal notes | Day 11 |
| HY-18 | Final review, retro, submission | Run the final demo on Day 12, a short final retrospective, and submit. | Submission | **Day 12** |

**Definition of Done (Sprint 1):** all cards are on the board, the repo is organized, and the review and retro notes are written.

---

## 4. Dependencies (who waits for whom)

```
SPRINT 1
D1 top-50 list + sample (Day 2) ---> D2 mapping (Days 2-3) and ML prototype (Day 2)
D1 clean files + daily_sales (Day 3) ---> ML training (Day 4 morning) ---> model.joblib (Day 4 midday) ---> App integration (Day 4 afternoon)
D2 schema (Day 1) ---> App DB code (Day 2)
D2 mapping + database dump (Day 4) ---> VM restore (Day 4) ---> VM deployment (Day 5)
APP dummy skeleton (Day 1) ---> VM, Docker/K8s practice (Days 2-4)
APP code freeze (Day 5, 12:00) ---> VM deployment (Day 5 afternoon)

SPRINT 2
APP cloud-friendly update (Day 6) + VM DB remote access (Day 6) ---> Stage 2 (Days 6-7)
Stage 2 image (Day 6) ---> Stage 3 (Days 7-8) ---> Stage 4 (Day 9) ---> Comparison table (Day 10) ---> Final report (Day 11) ---> Demo (Day 12)
```

**Critical path of Sprint 1:** clean data (Day 3) -> database and model (Day 4) -> freeze (Day 5 noon) -> VM deployment (Day 5). There is **no spare day** in Sprint 1, so a delay of more than half a day must be reported at that day's stand-up.

**Critical path of Sprint 2:** Stage 2 (Day 6) -> Stage 3 (Day 8) -> Stage 4 (Day 9) -> measurements (Day 10). Days 11 and 12 are the only buffer.

---

## 5. Interface Contracts (agree on Day 1 to 2 and do not change without telling the team)

| Contract | Between | What is agreed | Where written |
|---|---|---|---|
| **Database schema** | Data Eng 2 and App Developer | Table names, column names, types (including `irpd_product_id`) | `db/schema.sql` |
| **Model interface** | ML Engineer and App Developer | `predict_daily(product_id, start_date, days)` returns predicted units per day; list of features | `ml/features.md` |
| **Clean file format** | Data Eng 1, Data Eng 2, ML Engineer | File names, columns, date format (`YYYY-MM-DD`), separator | `docs/data_notes.md` |
| **Environment variables** | App, VM, Docker & K8s, Hybrid | `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `MODEL_PATH` | `app/README.md` |
| **Measurement method** | VM, Docker & K8s, Hybrid | Same method for all four stages | `docs/measurement_method.md` |

---

## 6. Risks and Scope Cuts

| Risk | How likely | What we do |
|---|---|---|
| IRPD stock file has no batch or expiry columns | Likely | Generate synthetic expiry dates (D2-06) and document the rule honestly |
| **Sprint 1 is only 5 days** | High | Work on the **top 50 products only**; send partial files early; no gold-plating |
| Cleaning not finished by Day 3 | Medium | Data Eng 1 sends partial files; Data Eng 2 and ML start on the top-50 sample |
| Model not better than the baseline | Medium | Report it honestly; try one more feature set; do not spend more than half a day |
| App not frozen by Day 5 noon | Medium | The VM person already has a working dummy deployment; just swap the code. Deploy whatever works at noon |
| Docker or Kubernetes falls behind in Sprint 2 | Medium | Data Eng 1, Data Eng 2, and the ML Engineer take over tasks (see Role 6 support). Use Friday (Day 7) |
| Pod cannot reach the VM database in Stage 4 | Medium | Test the connection from a container on Day 7 (HY-11); check `listen_addresses`, `pg_hba.conf`, `ufw`, and the VM network mode |
| Version problems (Python, scikit-learn) between laptop, VM, and Docker | High | Pin versions in `requirements.txt`; use the same Python version everywhere |
| Passwords or big files pushed to GitHub | Medium | `.gitignore`, environment variables, never commit `.env` |
| Someone is sick or unavailable | Medium | Each task has a reviewer who knows the work; the Scrum Master reassigns |

### Scope cuts (do these **in this order** if the team is behind)

1. Map only **30** products instead of 50.
2. Skip the Arabic/English toggle (English only on the dashboard).
3. Use the simplest model that beats the baseline (no LightGBM, no Prophet).
4. Drop the `predictions` table: calculate results on the fly in the app.
5. Reduce pharmacist interviews to 3.
6. Use plain `docker run` commands instead of Docker Compose.

**Never cut:** the four deployments, the measurements, the safety sentence, and the honest "Egyptian-like" wording.

---

## 7. Quick Reference: Who Does What

| # | Role | Sprint 1 (to Day 5) | Sprint 2 (Day 6 to 12) |
|---|---|---|---|
| 1 | Data Engineer 1 | Clean files, `daily_sales.csv`, EDA, data notes | Tests Docker and Hybrid steps as a newcomer, data report section, **assembles and proofreads the report** |
| 2 | Data Engineer 2 | Mapping, synthetic expiry, `schema.sql`, database dump | DB init for Docker, data in K8s, **data-survives-deletion test**, measurement help, mapping report section |
| 3 | ML Engineer | `model.joblib`, `train.py`, MAE vs baselines | Model in container, **K8s help and test script**, start-time script, model report section |
| 4 | App Developer | FastAPI app, risk math, rules, dashboard, freeze v1.0 | `/ready` and `/info`, bug fixes for all stages, dashboard polish, **freeze v2.0** |
| 5 | VM | **Stage 1 on the VM**, install steps, Stage 1 measurements | **VM database ready for remote access**, four copies on VM, Stage 4 support, VM report section |
| 6 | Docker & Kubernetes | Practice with dummy app, measurement method | **Stage 2 and Stage 3**, demos, measurements, YAML and README |
| 7 | Hybrid / Scrum Master | Repo, board, interviews, report sections, draft diagram, Sprint 1 review | **Stage 4**, final diagram, **comparison table**, final report coordination, demo, submission |

> **Golden rules:** (1) Push to GitHub every day. (2) Update your card every day. (3) Tell the team about a blocker the same day. (4) Never edit original data. (5) Always write "Egyptian-like", not "Egyptian". (6) Same measurement method for all four stages.
