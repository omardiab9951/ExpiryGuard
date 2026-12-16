# ExpiryGuard – Hybrid Cloud Deployment

## 1. Project Overview

ExpiryGuard is a web-based application developed using **FastAPI** and deployed using a **Hybrid Cloud Architecture** that combines Virtual Machine infrastructure, Docker containerization, and Kubernetes orchestration.

Version 3 introduces the updated application architecture, including a trained Machine Learning model, PostgreSQL database integration, and a dedicated data-loading process.

The deployment separates application hosting from database hosting:

- **Ubuntu Virtual Machine:** Hosts PostgreSQL and Nginx.
- **Docker:** Packages the application, Python dependencies, and runtime components.
- **Kubernetes (Minikube):** Runs and manages the application containers inside Pods.
- **Nginx:** Acts as a reverse proxy and provides browser access to the application.
- **PostgreSQL:** Stores application data outside the Kubernetes cluster.
- **Machine Learning Model:** Provides the trained model used by the application.

The main objective is to deploy the updated ExpiryGuard application while reusing the existing infrastructure and network configuration.

## 2. System Architecture

### 2.1 Architecture Diagram

The following diagram illustrates the deployment architecture:

```text
                 User / Web Browser
                         |
                         |
              http://<VM_LAN_IP>
                         |
                      HTTP :80
                         |
                         v
              +----------------------+
              |     Ubuntu VM        |
              |                      |
              |       Nginx          |
              |   Reverse Proxy      |
              +----------------------+
                         |
                         |
                Proxy to Minikube
             <MINIKUBE_NODE_IP>:30080
                         |
                         v
              +----------------------+
              | Kubernetes Cluster   |
              |      Minikube        |
              |                      |
              |  NodePort: 30080     |
              |          |           |
              |          v           |
              |  ExpiryGuard Service |
              |       Port 5000      |
              |          |           |
              |     Load Balancing   |
              |          |           |
              |    +-----+-----+     |
              |    |           |     |
              |    v           v     |
              |  Pod 1       Pod 2   |
              |    |           |     |
              |    +-----+-----+     |
              |          |           |
              +----------|-----------+
                         |
                  Database Connection
                         |
                         v
              +----------------------+
              |   PostgreSQL         |
              |   Ubuntu VM Host     |
              |                      |
              | Host: <VM_DATABASE_IP>|
              | Port: 5432            |
              | Database: expiryguard|
              +----------------------+
```

### 2.2 Architecture Components

| Component | Responsibility |
|---|---|
| User / Browser | Sends HTTP requests to the application. |
| Ubuntu VM | Hosts the infrastructure services. |
| Nginx | Receives HTTP requests and forwards them to Kubernetes. |
| Docker | Builds the application image and packages its dependencies. |
| Minikube | Provides the Kubernetes cluster. |
| Kubernetes Deployment | Maintains the application replicas. |
| Pods | Run the FastAPI application containers. |
| Kubernetes Service | Provides a stable endpoint and distributes requests between Pods. |
| ConfigMap | Stores non-sensitive database configuration. |
| Secret | Stores the database password. |
| PostgreSQL | Stores application data persistently. |
| Machine Learning Model | Provides the trained model used by ExpiryGuard. |
| Kubernetes Job | Executes the data-loading process. |

### 2.3 Request Flow

When a user accesses the application:

1. The user opens `http://<VM_LAN_IP>` in a web browser.
2. Nginx receives the HTTP request on port 80.
3. Nginx forwards the request to the Minikube NodePort endpoint at `<MINIKUBE_NODE_IP>:30080`.
4. The Kubernetes Service receives the request on port 5000.
5. The Service forwards the request to one of the available application Pods.
6. The FastAPI application processes the request using Uvicorn.
7. When database access is required, the application connects to PostgreSQL using the configured environment variables.
8. The application can use the trained Machine Learning model for prediction-related operations.
9. The response is returned through Kubernetes and Nginx to the browser.

**Important:** The Ubuntu VMs used during the project are separate deployment environments with equivalent configurations. The architecture above describes the components inside each deployment environment.

## 3. Ubuntu Virtual Machine Preparation

The Ubuntu Virtual Machine was prepared as the main deployment environment.

### Tasks Performed

- Prepared the Ubuntu VM.
- Transferred and extracted the project files.
- Allocated system resources for Docker and Kubernetes.
- Installed and configured the required infrastructure services.
- Verified Docker, Minikube, PostgreSQL, and Nginx.

### Service Verification

```bash
systemctl is-active docker minikube postgresql nginx
```

The required services were verified as active.

## 4. PostgreSQL Database Configuration

PostgreSQL runs directly on the Ubuntu VM, outside the Kubernetes cluster.

This architecture keeps the database independent of the application Pods and allows its data to persist across Pod restarts.

### 4.1 Database Setup

The updated application uses a separate database named:

```text
expiryguard
```

The existing PostgreSQL installation and application database user were reused.

To inspect the available databases:

```bash
sudo -u postgres psql -c '\l'
```

The database is owned by or accessible to a dedicated application user.

### 4.2 Database User and Permissions

A dedicated PostgreSQL user is used by the application instead of the PostgreSQL administrator account.

Example database grants:

```sql
GRANT CONNECT ON DATABASE expiryguard TO <DB_USER>;

GRANT USAGE ON SCHEMA public TO <DB_USER>;

GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public
TO <DB_USER>;

GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public
TO <DB_USER>;
```

Replace `<DB_USER>` with the PostgreSQL application username configured in the deployment environment.

### 4.3 PostgreSQL Network Configuration

PostgreSQL is configured to accept connections from the Minikube network.

The PostgreSQL host address is represented by:

```text
<VM_DATABASE_IP>
```

The PostgreSQL port is:

```text
5432
```

The PostgreSQL configuration files are typically located under:

```text
/etc/postgresql/<VERSION>/main/postgresql.conf
/etc/postgresql/<VERSION>/main/pg_hba.conf
```

The listening configuration should include the PostgreSQL interface address:

```ini
listen_addresses = 'localhost,<VM_DATABASE_IP>'
```

The client authentication configuration allows the application user to connect from the Minikube node:

```ini
host expiryguard <DB_USER> <MINIKUBE_NODE_IP>/32 scram-sha-256
```

Replace the placeholders with the actual addresses and username configured in the deployment environment.

After configuration changes, restart PostgreSQL using the appropriate cluster version:

```bash
sudo pg_ctlcluster <VERSION> main restart
```

### 4.4 Database Connectivity

The application connects to PostgreSQL using environment variables provided through Kubernetes ConfigMaps and Secrets.

| Variable | Description |
|---|---|
| DB_HOST | PostgreSQL host address |
| DB_PORT | PostgreSQL port |
| DB_NAME | Application database name |
| DB_USER | PostgreSQL application user |
| DB_PASSWORD | Application database password |

## 5. Application Architecture – Version 3

Version 3 uses FastAPI as the backend framework.

The application runs using Uvicorn, an ASGI server designed for Python web applications.

### 5.1 Main Technologies

| Technology | Purpose |
|---|---|
| FastAPI | Backend web framework and API development. |
| Uvicorn | Runs the FastAPI application. |
| SQLAlchemy | Database interaction and ORM functionality. |
| Psycopg | PostgreSQL database connectivity. |
| Pydantic | Data validation and settings management. |
| Joblib | Loading and using the trained Machine Learning model. |
| Scikit-learn | Machine Learning utilities and model support. |
| LightGBM | Gradient boosting Machine Learning framework. |
| NumPy | Numerical operations. |
| Pandas | Data processing and manipulation. |
| Jinja2 | Template rendering. |
| Python-dotenv | Environment variable management. |

### 5.2 Application Entry Point

The application starts from:

```text
app.main:app
```

Uvicorn runs the application on:

```text
0.0.0.0:5000
```

The application listens on all container interfaces so Kubernetes can route requests to it.

### 5.3 Machine Learning Model

The trained model is stored inside the project:

```text
models/expiryguard_model.joblib
```

The application receives the model path through the environment variable:

```text
MODEL_PATH=models/expiryguard_model.joblib
```

This allows the application to load the trained model from the container filesystem.

### 5.4 Demo Data Configuration

The application is configured with:

```text
SEED_DEMO_DATA=false
```

This disables automatic demo-data seeding during application startup.

## 6. Python Dependencies

The application dependencies are defined in `requirements.txt`.

The following packages are used:

```text
fastapi>=0.115,<1.0
uvicorn[standard]>=0.30,<1.0
SQLAlchemy>=2.0,<3.0
psycopg[binary]>=3.2,<4.0
pydantic>=2.8,<3.0
python-dotenv>=1.0,<2.0
joblib>=1.4,<2.0
scikit-learn>=1.5,<2.0
jinja2>=3.1,<4.0
numpy>=1.26
pandas>=2.0
lightgbm>=4.0
```

The dependencies are installed during the Docker image build process.

## 7. Docker Containerization

The updated FastAPI application is packaged into a Docker image.

### 7.1 Dockerfile

The Dockerfile uses Python 3.12 slim as its base image.

```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends libgomp1 && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install \
    --no-cache-dir \
    --default-timeout=300 \
    --retries=10 \
    -r requirements.txt

COPY . .

EXPOSE 5000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5000"]
```

### 7.2 Dockerfile Explanation

| Instruction | Purpose |
|---|---|
| `FROM` | Selects the Python 3.12 slim base image. |
| `WORKDIR` | Sets the working directory inside the container. |
| `RUN apt-get` | Installs `libgomp1`, required by relevant numerical and Machine Learning libraries. |
| `COPY requirements.txt` | Copies the dependency list into the image. |
| `RUN pip install` | Installs the required Python packages. |
| `COPY . .` | Copies the application source code and project files. |
| `EXPOSE 5000` | Documents the application port. |
| `CMD` | Starts FastAPI using Uvicorn. |

The Docker build uses extended pip timeout and retry settings to make dependency installation more resilient.

### 7.3 Docker Ignore

The `.dockerignore` file excludes unnecessary files from the Docker build context:

```text
.env
.git
.venv
venv
__pycache__
*.pyc
```

This helps reduce the build context and prevents local environment files from being copied into the image.

### 7.4 Building the Version 3 Image

The updated application image was built inside Minikube:

```bash
minikube image build -t expiryguard:v3 .
```

The image tag used by the Kubernetes resources is:

```text
expiryguard:v3
```

Using Minikube's image build process makes the image available to the cluster without pulling it from an external registry.

## 8. Kubernetes Configuration Management

The existing Kubernetes cluster and configuration resources were reused.

Database settings are managed through a ConfigMap, while the database password is stored in a Kubernetes Secret.

### 8.1 ConfigMap

The ConfigMap is named:

```text
expiryguard-db-config
```

It contains the non-sensitive database configuration:

| Variable | Value |
|---|---|
| DB_HOST | `<VM_DATABASE_IP>` |
| DB_PORT | `5432` |
| DB_NAME | `expiryguard` |
| DB_USER | `<DB_USER>` |

These are placeholders. The actual values are configured in the deployment environment and should not be replaced with real internal addresses in this public documentation.

### 8.2 Secret

The Kubernetes Secret is named:

```text
expiryguard-db-secret
```

It stores the database password under the key:

```text
DB_PASSWORD
```

The application retrieves the password from the Secret instead of hardcoding it in the Deployment configuration.

**Security Note:** Kubernetes Secrets should be protected with suitable RBAC permissions and encryption at rest. They should not be committed to a public GitHub repository.

## 9. Kubernetes Data Loading Job

Version 3 includes a Kubernetes Job for loading application data into PostgreSQL.

The Job uses the same Docker image as the application:

```text
expiryguard:v3
```

### 9.1 Job Configuration

The Job is named:

```text
expiryguard-load-data
```

Its configuration includes:

- `backoffLimit: 0`
- `restartPolicy: Never`
- The Version 3 application image.
- Database configuration from the existing ConfigMap.
- Database credentials from the existing Secret.
- The trained model path.
- Demo-data seeding disabled.

### 9.2 Data Loading Commands

The Job executes:

```bash
python scripts/load_data.py --dry-run
```

If the dry run succeeds, it executes:

```bash
python scripts/load_data.py --truncate
```

The dry run checks the loading process before the actual data operation.

The `--truncate` option is used for the intended initial loading process into the new, empty application database.

**Important:** The truncate operation can remove existing records from the target tables. It should only be used when the target database is intended to be reset and reloaded.

### 9.3 Job Environment Variables

| Variable | Value |
|---|---|
| MODEL_PATH | `models/expiryguard_model.joblib` |
| SEED_DEMO_DATA | `false` |
| DB_HOST | Provided by ConfigMap |
| DB_PORT | Provided by ConfigMap |
| DB_NAME | Provided by ConfigMap |
| DB_USER | Provided by ConfigMap |
| DB_PASSWORD | Provided by Secret |

The Job uses the SQLAlchemy PostgreSQL connection URL with the Psycopg 3 dialect:

```text
postgresql+psycopg://
```

### 9.4 Applying and Monitoring the Job

Apply the Job:

```bash
kubectl apply -f load-data-job.yaml
```

Follow the Job logs:

```bash
kubectl logs -f job/expiryguard-load-data
```

Check the Job status:

```bash
kubectl get jobs
```

The Job should complete successfully before considering the data-loading stage finished.

## 10. Kubernetes Deployment

The existing Kubernetes Deployment was updated to run the Version 3 application image.

The Deployment is named:

```text
expiryguard
```

### 10.1 Deployment Configuration

| Setting | Value |
|---|---|
| Deployment name | expiryguard |
| Replicas | 2 |
| Container image | expiryguard:v3 |
| Image pull policy | Never |
| Container port | 5000 |
| Model path | models/expiryguard_model.joblib |
| Demo data seeding | false |

### 10.2 Deployment Environment Variables

The Deployment uses the following application settings:

```yaml
- name: MODEL_PATH
  value: "models/expiryguard_model.joblib"

- name: SEED_DEMO_DATA
  value: "false"
```

Database environment variables are loaded from the existing ConfigMap and Secret.

The application container receives:

- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DATABASE_URL`

The database connection URL uses the Psycopg 3 dialect:

```text
postgresql+psycopg://
```

### 10.3 Applying the Deployment

The updated Deployment configuration is applied using:

```bash
kubectl apply -f deployment.yaml
```

Check rollout progress:

```bash
kubectl rollout status deployment/expiryguard
```

Check the application Pods:

```bash
kubectl get pods -o wide
```

The Deployment maintains two application replicas.

## 11. Kubernetes Service and NodePort

The existing Kubernetes Service was reused to expose the updated application.

The Service is named:

```text
expiryguard-service
```

### 11.1 Service Configuration

```yaml
apiVersion: v1
kind: Service
metadata:
  name: expiryguard-service
spec:
  type: NodePort
  selector:
    app: expiryguard
  ports:
    - port: 5000
      targetPort: 5000
      nodePort: 30080
```

### 11.2 Understanding the Ports

| Port | Description |
|---|---|
| 5000 | FastAPI application port inside the container. |
| 5000 | Kubernetes Service port. |
| 30080 | NodePort exposed through the Minikube node. |
| 80 | Nginx HTTP port used for browser access. |

### 11.3 Testing the Service

The application can be tested through the Minikube NodePort:

```bash
curl http://$(minikube ip):30080/api/health
```

The Service distributes incoming traffic between the available Pods selected by the label:

```yaml
app: expiryguard
```

## 12. Nginx Reverse Proxy Configuration

Nginx remains the entry point for browser access through the Ubuntu VM's LAN IP.

The existing reverse proxy configuration forwards requests to the Minikube NodePort.

### 12.1 Nginx Configuration

```nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;

    server_name _;

    location / {
        proxy_pass http://<MINIKUBE_NODE_IP>:30080;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Replace `<MINIKUBE_NODE_IP>` with the actual Minikube node IP in the deployment environment.

### 12.2 Configuration Validation

Validate the Nginx configuration:

```bash
sudo nginx -t
```

Reload Nginx:

```bash
sudo systemctl reload nginx
```

### 12.3 Browser Access

The application is accessed through:

```text
http://<VM_LAN_IP>
```

No application port or NodePort needs to be entered in the browser URL.

Nginx receives requests on port 80 and forwards them internally to the Kubernetes NodePort.

## 13. Network Configuration Reference

The following table summarizes the network components used during the tested deployment.

| Component | Address | Port |
|---|---|---:|
| Ubuntu VM (LAN) | `<VM_LAN_IP>` | 80 |
| Ubuntu VM (PostgreSQL interface) | `<VM_DATABASE_IP>` | 5432 |
| Minikube Node | `<MINIKUBE_NODE_IP>` | 30080 |
| Application Pods | Assigned by Kubernetes | 5000 |

**Note:** The placeholders represent environment-specific addresses. VM, Minikube, and Pod IP addresses may change when the environment is recreated or its network configuration changes.

## 14. Deployment Verification

The following commands are used to inspect and verify the deployment.

### Check Minikube

```bash
minikube status
minikube ip
```

### Check Pods

```bash
kubectl get pods -o wide
```

### Check Deployment

```bash
kubectl get deployments
```

### Check Services

```bash
kubectl get services
```

### Check Jobs

```bash
kubectl get jobs
```

### Check Application Logs

```bash
kubectl logs deployment/expiryguard
```

### Check Data Loading Job Logs

```bash
kubectl logs job/expiryguard-load-data
```

### Inspect a Pod

```bash
kubectl describe pod <pod-name>
```

### Check PostgreSQL

```bash
sudo systemctl status postgresql
```

### Check Nginx

```bash
sudo systemctl status nginx
```

### Test the Application Health Endpoint

```bash
curl http://$(minikube ip):30080/api/health
```

### Test Browser Access

```bash
curl -I http://<VM_LAN_IP>
```

## 15. Problems Encountered and Solutions

| Problem | Cause | Solution |
|---|---|---|
| Application could not connect to PostgreSQL | Database connectivity configuration was not suitable for the Pod network. | Configured PostgreSQL listening addresses and client authentication. |
| Database permission denied | The application user lacked required schema permissions. | Granted the required database and schema privileges. |
| Docker image unavailable to Kubernetes | The image needed to be available inside Minikube. | Built the image using `minikube image build`. |
| Dependency installation issues during image build | Some Python packages required additional installation time or system libraries. | Used pip retry and timeout settings and installed `libgomp1`. |
| Application configuration needed updating | Version 3 uses different application and model settings. | Updated the existing Deployment environment variables. |
| Application needed initial data loading | The new application database required its data-loading process. | Used the Kubernetes Job to run the dry-run and data-loading commands. |
| Application inaccessible through the VM LAN IP | Minikube NodePort was not directly exposed through the VM LAN address. | Reused Nginx as a reverse proxy. |

## 16. Important Commands Reference

| Command | Purpose |
|---|---|
| `minikube status` | Checks Minikube status. |
| `minikube ip` | Displays the Minikube node IP. |
| `minikube image build -t expiryguard:v3 .` | Builds the Version 3 image inside Minikube. |
| `minikube image ls` | Lists images available to Minikube. |
| `kubectl apply -f deployment.yaml` | Applies the application Deployment. |
| `kubectl apply -f service.yaml` | Applies the Kubernetes Service. |
| `kubectl apply -f load-data-job.yaml` | Creates the data-loading Job. |
| `kubectl get pods -o wide` | Lists Pods and their IP addresses. |
| `kubectl get deployments` | Lists Deployments. |
| `kubectl get services` | Lists Services. |
| `kubectl get jobs` | Lists Jobs. |
| `kubectl logs deployment/expiryguard` | Displays application logs. |
| `kubectl logs job/expiryguard-load-data` | Displays data-loading logs. |
| `kubectl rollout status deployment/expiryguard` | Checks Deployment rollout progress. |
| `kubectl rollout restart deployment/expiryguard` | Restarts the Deployment. |
| `kubectl scale deployment expiryguard --replicas=2` | Sets the application replica count to two. |
| `sudo systemctl status nginx` | Checks Nginx status. |
| `sudo nginx -t` | Validates Nginx configuration. |
| `sudo systemctl reload nginx` | Reloads Nginx configuration. |
| `sudo systemctl status postgresql` | Checks PostgreSQL status. |

## 17. Final Deployment Status

The Version 3 deployment uses the existing infrastructure and updated application configuration.

| Component | Configuration |
|---|---|
| Ubuntu VM | Existing deployment environment |
| Docker | Existing installation |
| Minikube | Existing Kubernetes cluster |
| PostgreSQL | Existing installation with the ExpiryGuard database |
| Docker Image | expiryguard:v3 |
| Application Framework | FastAPI |
| ASGI Server | Uvicorn |
| Machine Learning Model | expiryguard_model.joblib |
| Database Integration | PostgreSQL |
| Data Loading | Kubernetes Job |
| Deployment | expiryguard |
| Replicas | 2 |
| Container Port | 5000 |
| Kubernetes Service | expiryguard-service |
| NodePort | 30080 |
| Nginx Reverse Proxy | Existing configuration |
| Browser Access | Through the Ubuntu VM IP |

## 18. Final Project Summary

ExpiryGuard Version 3 was deployed using a hybrid infrastructure that combines Ubuntu VM services with Kubernetes-based application hosting.

The updated application uses FastAPI and Uvicorn, with SQLAlchemy and Psycopg for PostgreSQL integration.

The application and its dependencies were packaged into the Docker image:

```text
expiryguard:v3
```

The trained Machine Learning model is included in the project and loaded using the `MODEL_PATH` environment variable.

A Kubernetes Job handles the application data-loading process, while the existing Deployment manages two application replicas.

ConfigMaps and Secrets provide the database configuration and credentials. The existing Kubernetes NodePort Service and Nginx reverse proxy provide access to the application through the Ubuntu VM's LAN IP.

The deployment reuses the existing infrastructure instead of recreating the Kubernetes cluster or network configuration.

**Final Architecture:**

Ubuntu VM + PostgreSQL + Nginx + Docker + Minikube + Kubernetes + FastAPI + Uvicorn + Machine Learning Model + Two Application Replicas.

**Docker Image:** `expiryguard:v3`

**Application URL:** `http://<VM_LAN_IP>`

**Deployment Result:** Version 3 deployed using the existing hybrid infrastructure.
