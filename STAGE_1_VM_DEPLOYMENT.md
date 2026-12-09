# ExpiryGuard – Stage 1: Virtual Machine Deployment

## 1. Project Overview

ExpiryGuard is a web application for monitoring pharmacy inventory and expiry risk. The application and its PostgreSQL database run on the same Ubuntu virtual machine. Nginx receives HTTP requests from the host computer and forwards them to the application.

```text
Windows Host (Browser)
    localhost:8081
          |
    NAT Port Forwarding
          |
    Ubuntu VM
          |
    Nginx :80
          |
    FastAPI / Uvicorn :8000
          |
    PostgreSQL :5432
```

## 2. Virtual Machine Setup

Create an Ubuntu virtual machine using the following configuration:

| Component | Configuration used |
| --- | --- |
| Hypervisor | VMware Workstation |
| Guest OS | Ubuntu 26.04.1 LTS |
| vCPU | 2 |
| RAM | 7.2 GiB visible in Ubuntu |
| Root filesystem | 59 GiB |
| Network | NAT (VMnet8) |

Start Ubuntu and inspect the virtual machine:

```bash
hostname
hostname -I
nproc
free -h
df -h
ip addr
```

## 3. Install the Required Software

Update the package list and install the software needed to run the application:

```bash
sudo apt update
sudo apt install nginx -y
sudo apt install postgresql -y
sudo apt install python3 python3-venv -y
sudo apt install openssh-server unzip curl libgomp1 -y
```

Check the services:

```bash
sudo systemctl start nginx
sudo systemctl start postgresql
sudo systemctl start ssh
systemctl status nginx
systemctl status postgresql
```

Nginx handles web requests, PostgreSQL stores the data, and Python runs the application. OpenSSH is used to transfer the project files.

## 4. Transfer the Application and Install Dependencies

From Windows PowerShell, copy the application ZIP to the VM (replace the path, username and IP address if needed):

```powershell
scp "$env:USERPROFILE\Downloads\ExpiryGuard-App-fullstack.zip" aya@192.168.8.142:/home/aya/
```

In the Ubuntu terminal:

```bash
mkdir -p ~/project
unzip ~/ExpiryGuard-App-fullstack.zip -d ~/project
cd ~/project/ExpiryGuard-App-fullstack
```

Create a Python virtual environment and install the application dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the remaining commands from the application directory unless stated otherwise. The application source must include the `deployment/VM_Engineer/` configuration files supplied with this guide.

## 5. Configure the Database

Create a PostgreSQL user and a database for the application:

```bash
sudo -u postgres createuser --pwprompt expiryguard
sudo -u postgres createdb -O expiryguard expiryguard
psql -h localhost -U expiryguard -d expiryguard -W
```

Exit PostgreSQL using `\q`.

Create the application's environment file from its example (on a fresh installation):

```bash
cp .env.example .env
nano .env
```

Set the following values:

```dotenv
DATABASE_URL=postgresql+psycopg://expiryguard:YOUR_PASSWORD@localhost:5432/expiryguard
MODEL_PATH=models/expiryguard_model.joblib
CORS_ORIGINS=http://localhost:8000
SEED_DEMO_DATA=false
```

Replace `YOUR_PASSWORD` with the PostgreSQL password (URL-encode reserved characters if necessary). Do not upload `.env` to GitHub.

```bash
chmod 600 .env
python scripts/load_data.py --truncate
```

The data loader creates the database tables and loads the bundled dataset. Use `--truncate` only when initializing a new database, as it removes existing data.

Check the database tables:

```bash
psql -h localhost -U expiryguard -d expiryguard -W
```

Inside PostgreSQL:

```sql
\dt
\q
```

## 6. Run the Application

Start the application locally:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a second Ubuntu terminal, test the application:

```bash
curl -i http://localhost:8000/api/health
```

A successful response contains `200 OK` and confirms that the database is connected.

Stop the manually started Uvicorn process with `Ctrl+C` before starting the systemd service.

Use the supplied [expiryguard.service](expiryguard.service) file to run the application as a Linux service. If the username or project path differs, update the paths and user in the service file before copying it.

```bash
sudo cp deployment/VM_Engineer/expiryguard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable expiryguard
sudo systemctl start expiryguard
systemctl status expiryguard
```

## 7. Configure Nginx

The [nginx-single.conf](nginx-single.conf) file forwards incoming requests on port 80 to the application on port 8000.

```bash
sudo cp deployment/VM_Engineer/nginx-single.conf /etc/nginx/sites-available/expiryguard
```

On a fresh dedicated Nginx installation, remove the default site's enabled link and enable the ExpiryGuard site. Skip either command if its change is already in place.

```bash
sudo unlink /etc/nginx/sites-enabled/default
sudo ln -s /etc/nginx/sites-available/expiryguard /etc/nginx/sites-enabled/expiryguard
sudo nginx -t
```

If the configuration test succeeds:

```bash
sudo systemctl reload nginx
systemctl status nginx
curl -i http://localhost/api/health
```

## 8. Access the Application from the Host Browser

Configure NAT port forwarding in VMware Workstation under **Edit > Virtual Network Editor > VMnet8 > NAT Settings > Port Forwarding**.

| Field | Value |
| --- | --- |
| Description | ExpiryGuard Web Server |
| Protocol | TCP |
| Host port | 8081 |
| Guest IP address | 192.168.8.142 (use the current VM IP) |
| Guest port | 80 |

Open `http://localhost:8081` from the Windows browser. Direct access through `http://192.168.8.142` is also available from the host on the VM network.

![ExpiryGuard dashboard in the host browser](screenshots/host-dashboard.webp)

## 9. Additional Feature: Nginx Load Balancing

Four copies of ExpiryGuard can run on the same VM, using different ports and one PostgreSQL database. Nginx distributes requests using round robin.

```text
                    Nginx :80
                         |
       +---------+-------+-------+---------+
       |         |               |         |
     :8000     :8001           :8002     :8003
       |         |               |         |
       +---------+-------+-------+---------+
                         |
                  PostgreSQL :5432
```

The original application runs on port 8000. Use the [expiryguard-copy@.service](expiryguard-copy@.service) template to start the three additional copies. `%i` represents the port number. Update the username and paths in the file if needed.

```bash
sudo cp deployment/VM_Engineer/expiryguard-copy@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start expiryguard-copy@8001
sudo systemctl start expiryguard-copy@8002
sudo systemctl start expiryguard-copy@8003
```

Check the four copies:

```bash
sudo ss -tulpn
curl -i http://localhost:8000/api/health
curl -i http://localhost:8001/api/health
curl -i http://localhost:8002/api/health
curl -i http://localhost:8003/api/health
```

After all four respond successfully, use [nginx-load-balancer.conf](nginx-load-balancer.conf) to configure Nginx. Its `upstream` block contains the four application addresses.

```bash
sudo cp deployment/VM_Engineer/nginx-load-balancer.conf /etc/nginx/sites-available/expiryguard
sudo nginx -t
```

If the configuration test succeeds:

```bash
sudo systemctl reload nginx
```

Send 12 requests through Nginx:

```bash
for i in {1..12}; do
    curl -s -i http://localhost/api/health | grep -i X-Upstream-Addr
done
```

The `X-Upstream-Addr` header identifies which application copy received the request. All four copies received requests during the test.

![Nginx load balancing test](screenshots/load-balancing.webp)

After the test, restore the single-instance configuration:

```bash
sudo cp deployment/VM_Engineer/nginx-single.conf /etc/nginx/sites-available/expiryguard
sudo nginx -t
```

If the configuration test succeeds:

```bash
sudo systemctl reload nginx
curl -i http://localhost/api/health
```

After verifying the original application is healthy, stop the additional copies:

```bash
sudo systemctl stop expiryguard-copy@8001 expiryguard-copy@8002 expiryguard-copy@8003
curl -i http://localhost/api/health
```

The application is left running as one instance behind Nginx, with PostgreSQL on the same virtual machine.
