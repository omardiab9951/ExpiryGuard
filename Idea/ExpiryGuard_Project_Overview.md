# ExpiryGuard: AI Expiry-Risk Predictor for Egyptian Pharmacies

**Course:** CET 322, Introduction to Cloud Computing (Course Project: *One Service, Four Ways*)
**Track:** C, Healthcare (synthetic and openly published data only)
**Team size:** 7 members

---

## 1. The Problem

Egyptian pharmacies buy medicine in batches, and some of it expires before it sells. The pharmacy absorbs the loss, which ties up scarce cash in a business with thin margins.

**Evidence from Egypt:**

- Egypt has more than 80,000 pharmacies.
- The Egyptian Drug Authority (EDA) ran a national expired-medicine withdrawal initiative. Its first phase, which ended in July 2024, withdrew about 10 million expired units.
- In that initiative, 22,645 pharmacies registered (about 51.4% of pharmaceutical establishments), which shows how widespread the problem is.
- Pharmacists report that returns are hard. One pharmacist said distributors accept returns of only about 1% of a pharmacy's monthly purchases, which pushes pharmacists to buy less to avoid losses.
- One pharmacist estimated his personal losses from expired stock at 100,000 to 120,000 EGP.

**Sources (read them yourself before quoting any number):**

- https://zawia3.com/en/expired-medications/
- https://zawia3.com/en/expired-medicines/
- https://www.cairo.gov.eg/en/news/news-eng/2025/b05bd950c63d41f2bf7a9b3aa510381c
- https://egyptindependent.com/egypt-withdraws-17-million-expired-drug-packages

> **Validation task:** Interview 3 to 5 pharmacists. Ask how much stock expires each month, what they do with it, and how they track expiry dates today. Put the answers in the proposal and the report.

---

## 2. The Proposed Solution

**ExpiryGuard** is a web application that predicts which medicine batches will **not sell before they expire**, and recommends an action.

**What the pharmacist does:**

1. Enters stock (medicine, batch, quantity, expiry date, purchase price).
2. Records daily sales.

**What the system returns:**

| Medicine | Batch qty | Days to expiry | Predicted unsold | EGP at risk | Suggested action |
|---|---|---|---|---|---|
| Item A | 40 | 60 | 28 | 1,400 | Return or discount now |
| Item B | 100 | 200 | 5 | 150 | Monitor |

*(Illustrative example only. All data in this project is synthetic or openly published.)*

**How the AI works (simple version):**

1. **Demand forecasting.** A model learns how fast each medicine sells, using past daily sales.
2. **Expiry-risk calculation.** For each batch, compare the forecast demand until the expiry date with the quantity on hand. If forecast demand is lower than the quantity on hand, the batch is at risk.
3. **Recommendation.** The system ranks batches by EGP at risk and suggests an action: return to the distributor while it is still accepted, discount, move to the front shelf, or order less next time.

**Safety rule:** The tool supports stock decisions only. It must never encourage selling expired medicine, which is illegal and dangerous. The pharmacist makes the final decision.

---

## 3. Existing Alternatives (be honest about them in the report)

Alternatives exist in Egypt, mostly as pharmacy management software with batch tracking, FEFO (sell the earliest-expiry batch first) and near-expiry alerts. Examples found: PharmaClick, Pharmasyst (Ibnsina Pharma), Dawatech, SofTech Smart Business, and an AI inventory startup called Cluster (its figures are self-reported).

**Our angle:** Most of these tools list *what is about to expire*. ExpiryGuard adds a **predictive layer**: it forecasts which batches will stay unsold and recommends what to do. We did not find a tool clearly advertising this, but we cannot prove none exists, so state it carefully.

---

## 4. Datasets: We Use Only Two

We use **two datasets only**. Each has one clear job, so the project stays simple and focused.

| # | Dataset | Its job | Used to train the model? |
|---|---|---|---|
| 1 | **IRPD** (Indonesian Retail Pharmacy) | The **engine**: real sales and stock behavior | **Yes** |
| 2 | **Egyptian Drug Database** (GitHub) | The **paint**: Egyptian medicine names and EGP prices | **No** (lookup table only) |

### 4.1 Dataset 1: IRPD (Indonesian Retail Pharmacy)

**What it is:** A public dataset of sales and stock transactions from a retail pharmacy, covering 2023 to 2025.

**Link:** https://data.mendeley.com/datasets/w6zjtdjk9m
**DOI:** 10.17632/w6zjtdjk9m.2

**What it contains (from the dataset page):**

| File | Rows | Columns | Meaning |
|---|---|---|---|
| `sales_processed.csv` | 627,389 | 35 | Sales transactions |
| `stock_processed.csv` | 775,560 | 21 | Stock transactions |

It also includes an exploratory analysis notebook and a script (`generate_processed.py`) that rebuilds the processed files from the raw data. The page states that personal names are anonymized.

**Why we chose it:** It is one of the few open datasets with **both sales and stock records**, which is what an expiry-risk system needs. The sales file shows how fast each medicine sells, and the stock file shows how much is on the shelf.

**What we do with it:** Train the demand forecasting model on the sales data, and use both files as the base of our project database.

**Things to check after downloading (we have not verified these):**

- The exact column names, and whether the stock file has batch or expiry columns.
- The dataset's license, and how to cite it.

### 4.2 Dataset 2: Egyptian Drug Database (GitHub)

**Link:** https://github.com/karem505/egyptian-drug-database

**What it is, in simple words:** A big list of real medicines sold in Egypt. Think of it as a phone book of Egyptian medicines.

**What it contains:** About 25,000 records. Each record has the medicine's Arabic name, English name, scientific (active ingredient) name, manufacturer, route (for example tablet or syrup), and its price in Egyptian pounds (EGP).

**Why we need it:** IRPD is Indonesian, so its products and prices are not Egyptian. This list lets us make the data look and work Egyptian.

**What we do with it (simple steps):**

1. **Match.** For each Indonesian product in IRPD, we pick a similar Egyptian medicine from this list. We match by type or use (a pain reliever to a pain reliever) and by active ingredient where possible.
2. **Replace.** We replace the Indonesian product name with the Egyptian medicine name (Arabic and English).
3. **Add price.** We attach the EGP price, so we can calculate **EGP at risk** (unsold quantity x price).
4. **Keep it consistent.** We use the same mapping in both `sales_processed.csv` and `stock_processed.csv`, so sales and stock still line up. We save new copies of the files and never edit the originals.

**What we do NOT do with it:** We do **not** train the model on it. It has no sales and no expiry dates, so it cannot teach the model anything about demand. It only gives names and prices.

**Important cautions:**

- It is a **community project, not an official EDA file**. Prices can be outdated or contain mistakes. We cite it clearly and spot-check a few names and prices manually against the official EDA website (https://www.edaegypt.gov.eg). We do not download or use the EDA website as a dataset.
- Replacing names and prices changes how the data *looks*. The real demand behavior still comes from Indonesia, so we describe the final result as **"Egyptian-like"**, not Egyptian.

### 4.3 Why only these two

- **They cover what the project needs:** IRPD gives real sales and stock behavior, and the Egyptian list gives the local names and prices. Nothing else is required for the system to work.
- **Simpler is better for this course:** Marks come from the four deployments, the measurements, and the explanation, not from using many datasets. Fewer datasets means less cleaning, fewer mistakes, and more time for the VM, Docker, Kubernetes, and hybrid stages.
- **We left out** the Kaggle *Pharma Sales Data* (it was only for practice, and IRPD already serves that purpose) and we do not use the EDA website as a dataset (it is only a manual spot-check).

### 4.4 How the two datasets fit together

```
IRPD sales + stock  (real behavior, Indonesian products)
        |
        |  map each product to a similar Egyptian medicine
        v
Egyptian Drug Database  (Egyptian names + EGP prices)
        |
        v
Egypt-like sales + stock tables
        |
        |  + Egyptian features + synthetic expiry dates
        v
Final project database (PostgreSQL) -> model -> ExpiryGuard app
```

---

## 5. Technologies

| Layer | Technology |
|---|---|
| Language | Python |
| Data and ML | pandas, NumPy, scikit-learn (optionally LightGBM or Prophet for forecasting) |
| Backend / API | FastAPI |
| Web interface | Simple HTML dashboard (or Streamlit) with an Arabic/English option |
| Database | PostgreSQL |
| Web server | Nginx |
| Virtual machine | Oracle VirtualBox with Ubuntu Server |
| Containers | Docker (Docker Compose optional) |
| Orchestration | Kubernetes with minikube and kubectl |
| Version control | Git and GitHub |
| Editor | Visual Studio Code |

All tools are free, as the course requires.

---

## 6. System Architecture (two components)

1. **Application:** FastAPI app with the trained model saved inside it (for example as a `joblib` file). The app is stateless, so it scales easily.
2. **Database:** PostgreSQL storing medicines, batches, sales, and predictions.

The model is trained offline and loaded by the app, so no extra training service is needed.

---

## 7. Mapping to the Four Deployment Stages

| Stage | Week | What we deploy |
|---|---|---|
| **1. Virtual machine** | 10 | Ubuntu VM on VirtualBox. FastAPI app served through Nginx, PostgreSQL on the same VM or a second one. Written installation steps. |
| **2. Containers** | 10 | Dockerfile for the app. App and database as two containers on the same Docker network, with a volume for the data. |
| **3. Kubernetes** | 11 | minikube cluster. App as a Deployment with **2 replicas** behind a Service. Show self-healing (delete a Pod) and scaling (2 to 4 replicas). YAML files in the repository. |
| **4. Hybrid** | 12 | Database on the VM (Stage 1), app image from Stage 2, app running on Kubernetes (Stage 3) and connecting to the VM database by IP address. Data survives Pod deletion. One architecture diagram. |

### Comparison measurements (Table 7 of the project brief)

We will measure and compare VM, containers, Kubernetes, and hybrid on:

- Time to start the service
- Disk space used
- Memory used when idle
- Behavior when the application is stopped
- Effort to run four copies of the application
