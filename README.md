# Kubernetes Deployment

## Overview

This branch focuses on deploying the **ExpiryGuard** application using Docker and Kubernetes. The application was containerized using Docker, then deployed and managed through Kubernetes within the existing VM environment.

The deployment setup provides a structured way to run the application, manage multiple replicas, expose the application through a Kubernetes Service, and load the required data into the PostgreSQL database.

## Deployment Components

### 1. Docker Containerization
A Dockerfile was created to package the ExpiryGuard application, its dependencies, and the required runtime environment into a Docker image.

### 2. Kubernetes Deployment
The application was deployed using a Kubernetes Deployment with two replicas to maintain multiple running instances of the application.

### 3. Kubernetes Service
A NodePort Service was configured to expose the application and make it accessible through the VM environment.

### 4. Database Data Loading
A Kubernetes Job was created to handle the initial data-loading process and populate the PostgreSQL database.

### 5. Deployment Documentation
The deployment configuration and related resources were organized to make the deployment setup easier to understand and maintain.

## Configuration Files

| File | Purpose |
|---|---|
| `Dockerfile` | Containerizes the application. |
| `deployment.yaml` | Manages the application Pods and replicas. |
| `service.yaml` | Exposes the application through Kubernetes. |
| `load-data-job.yaml` | Handles the database data-loading process. |

## Result

The ExpiryGuard application was successfully deployed within the existing VM and Kubernetes environment. The application became accessible through the configured network setup, with PostgreSQL integration and two running application replicas.
