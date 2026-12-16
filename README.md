# ExpiryGuard – AI-Powered Expiry Risk Prediction

## Overview

ExpiryGuard is an AI-powered web application designed to help Egyptian pharmacies reduce financial losses caused by medicines expiring before being sold.

The system uses machine learning to predict unsold medicine stock, identify batches at risk of expiration, and provide recommendations to support better inventory management.

## Key Features

- Medicine inventory management.
- Sales and stock tracking.
- AI-based expiry-risk prediction.
- Identification of potentially unsold medicine batches.
- Recommendations to support pharmacy inventory decisions.

## Technologies Used

- **Backend:** Python, FastAPI
- **Machine Learning:** Scikit-learn, LightGBM
- **Database:** PostgreSQL
- **Frontend:** HTML, CSS, JavaScript
- **Web Server:** Nginx
- **Containerization:** Docker
- **Orchestration:** Kubernetes (Minikube)
- **Version Control:** Git and GitHub

## Deployment Approaches

As part of the Cloud Computing course project, ExpiryGuard was implemented across four deployment stages:

1. **Virtual Machine:** Deploying the application in an Ubuntu virtual environment.
2. **Docker:** Containerizing the application and its dependencies.
3. **Kubernetes:** Managing application containers using Deployments, Pods, and Services.
4. **Hybrid Deployment:** Running the application on Kubernetes while connecting to a PostgreSQL database hosted on the VM.

## Project Structure

- `app/` – Application backend and frontend components.
- `data/` – Project datasets and seed data.
- `ml/` – Machine learning pipeline and prediction logic.
- `models/` – Trained machine learning models.
- `scripts/` – Data preparation and database loading scripts.
- `sql/` – Database schema and SQL-related files.
- `docs/` – Project overview and deployment documentation.
- `Dockerfile` – Application container configuration.
- `deployment.yaml` – Kubernetes Deployment configuration.
- `service.yaml` – Kubernetes Service configuration.
- `load-data-job.yaml` – Kubernetes data-loading Job.

## Project Documentation

Detailed project information, architecture, datasets, and implementation details are available in the `docs/` directory.

## Disclaimer

This project uses synthetic and openly published datasets for educational purposes. ExpiryGuard is designed to support pharmacy inventory decisions and does not replace professional judgment.
