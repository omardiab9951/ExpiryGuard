# ExpiryGuard: Stage 2 (Docker) Steps

## 1. What we did

We packaged ExpiryGuard into containers and ran it as **two containers** on one Docker network:

```
Browser -> app container (FastAPI, port 8000) -> db container (PostgreSQL) -> volume (data)
```

| Part | Name | Job |
|---|---|---|
| App image | `expiryguard:v1` | FastAPI app + LightGBM model |
| Database container | `db` | PostgreSQL 17 |
| Network | `expiryguard-net` | Lets the app find the database by the name `db` |
| Volume | `expiryguard-pgdata` | Keeps the database data if the container is deleted |

**Environment:** Ubuntu 26.04 VM (VMware), Docker 29.1.3, Python 3.14 base image.

---

## 2. Files we created (in the project root)

### `requirements.txt` (pinned, with `lightgbm` added)

The original file had no `lightgbm` and no pinned versions. Without `lightgbm`, the model silently falls back to a weaker mode.

```text
fastapi==0.168.0
uvicorn[standard]==0.56.0
SQLAlchemy==2.1.10
psycopg[binary]==3.3.10
pydantic==2.14.4
python-dotenv==1.2.4
joblib==1.6.0
scikit-learn==1.10.0
jinja2==3.1.6
numpy==2.5.5
pandas==3.1.2
lightgbm==4.7.0
```

### `.dockerignore`

Keeps big files and passwords out of the image.

```text
.venv
.env
.git
.gitignore
data/
deployment/
__pycache__/
*.pyc
*.md
requirements.txt.original
```

### `Dockerfile`

```dockerfile
FROM python:3.14-slim

# LightGBM needs this system library
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install packages first (Docker caches this step)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ml/ and models/ must travel together with app/
COPY app/ ./app/
COPY ml/ ./ml/
COPY models/ ./models/
COPY scripts/ ./scripts/
COPY sql/ ./sql/

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 3. How to run it (for anyone)

**Requirements:** Docker installed, the project folder (with `data/` containing the 3 `.csv.gz` files), internet access.

### Step 1: Free the ports (only if the VM services are running)

```bash
sudo systemctl stop expiryguard nginx postgresql
```

### Step 2: Build the app image (about 4 to 5 minutes)

```bash
cd ~/ExpiryGuard
docker build -t expiryguard:v1 .
```

### Step 3: Create the network and the volume

```bash
docker network create expiryguard-net
docker volume create expiryguard-pgdata
```

### Step 4: Start the database container

Choose your own password (letters and numbers only) and use the same one everywhere below.

```bash
docker run -d --name db \
  --network expiryguard-net \
  -v expiryguard-pgdata:/var/lib/postgresql/data \
  -e POSTGRES_USER=expiryguard \
  -e POSTGRES_PASSWORD=ChangeMe123 \
  -e POSTGRES_DB=expiryguard \
  postgres:17
```

Wait about 10 seconds, then check: `docker logs db 2>&1 | tail -3` should say `ready to accept connections`.

### Step 5: Load the data (one time only, about 3 minutes)

A temporary container runs the loader and deletes itself when done.

```bash
docker run --rm \
  --network expiryguard-net \
  -e DATABASE_URL=postgresql+psycopg://expiryguard:ChangeMe123@db:5432/expiryguard \
  -e DATA_DIR=/data \
  -v ~/ExpiryGuard/data:/data:ro \
  expiryguard:v1 \
  python scripts/load_data.py --truncate
```

Expected table counts: medicines 3,935, batches 37,759, sales 618,201, stock_movements 766,108, predictions 3,254.

### Step 6: Start the app container

```bash
docker run -d --name app1 \
  --network expiryguard-net \
  --restart unless-stopped \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql+psycopg://expiryguard:ChangeMe123@db:5432/expiryguard \
  -e MODEL_PATH=models/expiryguard_model.joblib \
  -e SEED_DEMO_DATA=false \
  expiryguard:v1
```

### Step 7: Check that it works

```bash
curl -s http://localhost:8000/api/health
```

You should see `"database":"connected"` and `"model":"trained_model"`. Then open `http://localhost:8000` in a browser.

**From Windows:** the VM's NAT network is not reachable directly in our setup, so we added a VMware port forwarding rule (Virtual Network Editor > VMnet8 > NAT Settings > Add): host port 8000 -> VM IP (`hostname -I`) port 8000. Then open `http://localhost:8000` on Windows.

---

## 4. Tests we ran

### Volume test (data survives deleting the database)

```bash
docker exec db psql -U expiryguard -d expiryguard -c "INSERT INTO warehouses (name) VALUES ('VOLUME-TEST-MARKER');"
docker rm -f db
# start the db container again with the same command as Step 4
docker exec db psql -U expiryguard -d expiryguard -c "SELECT name FROM warehouses;"
```

**Result:** the marker row and all 618,201 sales rows were still there. The volume kept the data.

### Stop and crash test

| Test | Result |
|---|---|
| `docker kill app1` with restart policy `no` | Stayed dead (`Exited (137)`) |
| `docker kill app1` with `unless-stopped` | Stayed dead (Docker treats `docker kill` as a manual stop) |
| `sudo kill -9 <app process PID>` with `unless-stopped` | **Restarted automatically** within about 9 seconds |

```bash
docker update --restart=unless-stopped app1
PID=$(docker inspect -f '{{.State.Pid}}' app1)
sudo kill -9 $PID
```

### Four copies

```bash
for i in 2 3 4; do
  docker run -d --name app$i \
    --network expiryguard-net \
    --restart unless-stopped \
    -p 800$((i-1)):8000 \
    -e DATABASE_URL=postgresql+psycopg://expiryguard:ChangeMe123@db:5432/expiryguard \
    -e MODEL_PATH=models/expiryguard_model.joblib \
    -e SEED_DEMO_DATA=false \
    expiryguard:v1
done
```

**Result:** copies on ports 8000, 8001, 8002, 8003 all answered `/api/health`. The three extra copies started in 11.92 seconds. There is no load balancing: each copy has its own port.

---

## 5. Measurements

| Measurement | Result |
|---|---|
| Time to start the app container (3 runs) | 4.97 s, 4.46 s, 4.76 s (average **4.73 s**) |
| Image build time | 4 min 22 s |
| App image size | 844 MB (196 MB compressed) |
| All images | 1.40 GB |
| Database volume | 1.34 GB |
| Idle memory, app container | about 175 MiB |
| Idle memory, database container | about 168 MiB |
| Four copies | one loop, 11.92 s, different ports, no load balancing |

---

## 6. Problems we met and how we fixed them

| Problem | Cause | Fix |
|---|---|---|
| VM disk too small (5.9 GB free) | 20 GB disk | Expanded to 40 GB (`growpart`, `resize2fs`) |
| No internet in the VM (`Network is unreachable`) | Network adapter was `DOWN` and the VM was set to Bridged | Set the adapter to NAT, then `sudo ip link set ens33 up` |
| Chrome on Windows could not open the VM IP | Windows had no VMnet8 adapter | VMware NAT port forwarding, then use `http://localhost:8000` |
| `lightgbm` missing from `requirements.txt` | It was installed by hand in the VM `.venv` | Added it, and pinned all versions |
| `docker kill` did not trigger the restart policy | Docker treats it as a manual stop | Killed the process with `kill -9` instead |

---

## 7. Safety notes

- Never commit `.env` or passwords to GitHub. The password in this file is an example only.
- The tool supports stock decisions only. The pharmacist makes the final decision.
- The data is "Egyptian-like": the demand behavior comes from the Indonesian IRPD dataset.
