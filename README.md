# Enterprise Logistics Telemetry Engine

An enterprise-grade logistics tracking application built with FastAPI that ingests, stores, caches, and searches real-time package telemetry.

The application demonstrates scalable backend concepts such as asynchronous processing, Redis caching, OpenSearch indexing, PostgreSQL persistence, JWT authentication, and Role-Based Access Control (RBAC).

---

## Features

- JWT-based Authentication
- Role-Based Access Control (RBAC)
- Real-time Telemetry Ingestion
- Package Tracking
- Full-text Search using OpenSearch
- Redis Cache for faster lookups
- PostgreSQL Persistent Storage
- Asynchronous Background Indexing
- Automatic PostgreSQL fallback when OpenSearch is unavailable
- Dashboard displaying total packages

---

## System Architecture

The application is organized into multiple layers, where each component performs a specific task.

### 1. Frontend
- Built using HTML, CSS, JavaScript, and Bootstrap.
- Allows users to log in, submit telemetry, search packages, and track deliveries.
- Communicates with the backend through REST APIs.

### 2. FastAPI Backend
- Handles all API requests.
- Validates request data using Pydantic.
- Authenticates users using JWT.
- Enforces Role-Based Access Control.

### 3. PostgreSQL
- Stores telemetry records permanently.
- Serves as the primary database for the application.

### 4. Redis
- Stores recently accessed package information.
- Speeds up package tracking by reducing database queries.

### 5. OpenSearch
- Indexes telemetry data for fast searching.
- Supports searching by package ID, courier ID, delivery status, and location.

### 6. Background Tasks
- Telemetry data is indexed into OpenSearch asynchronously.
- Allows API requests to complete quickly without waiting for indexing.

### 7. Fallback Mechanism
- If OpenSearch is unavailable, search requests automatically use PostgreSQL.
- Ensures that search functionality remains available.

---

## Application Workflow

1. Users register and log in to receive a JWT access token.
2. The frontend enables features based on the user's role.
3. Drivers and administrators submit package telemetry.
4. Telemetry is stored in PostgreSQL.
5. The latest package information is cached in Redis.
6. A background task indexes the telemetry into OpenSearch.
7. Package tracking checks Redis first and falls back to PostgreSQL if needed.
8. Search requests use OpenSearch and automatically fall back to PostgreSQL if OpenSearch is unavailable.

---

## Role-Based Access Control

The application supports four user roles, each with different permissions.

### Admin
- Submit telemetry
- Search telemetry records
- Track packages

### Driver
- Submit telemetry
- Cannot search telemetry records
- Cannot track packages

### Warehouse Manager
- Search telemetry records
- Track packages
- Cannot submit telemetry

### Customer
- Track packages
- Cannot submit telemetry
- Cannot search telemetry records

Role-based permissions are enforced on both the frontend (UI visibility) and backend (API authorization).

---

## Tech Stack

### Backend
- FastAPI
- Python
- Uvicorn

### Infrastructure

- Docker
- Docker Compose

### Database
- PostgreSQL
- Redis
- OpenSearch

### ORM
- SQLAlchemy
- Connection Pooling

### Authentication
- JWT
- OAuth2 Password Flow
- Passlib (bcrypt)

### Validation
- Pydantic

### Frontend
- HTML
- CSS
- JavaScript
- Bootstrap 

---

## Installation

Clone the repository.

```bash
git clone https://github.com/your-username/logistics-telemetry-engine.git
```

Move into the project directory.

```bash
cd logistics-telemetry-engine
```

Create a virtual environment.

```bash
python -m venv venv
```

Activate the environment.

**Windows**

```bash
venv\Scripts\activate
```

**Linux/macOS**

```bash
source venv/bin/activate
```

Install dependencies.

```bash
pip install -r requirements.txt
```

Ensure **Docker Desktop** is running.

Start the required services using Docker Compose.

```bash
docker-compose up -d
```

or, if you're using the newer Docker Compose command:

```bash
docker compose up -d
```

Once the containers are running, start the FastAPI server.

```bash
uvicorn app.main:app --reload
```

Finally, open `index.html` in your browser to access the application.

---

## API Endpoints

### Authentication

```
POST /api/v1/auth/signup
```

```
POST /api/v1/auth/login
```

### Telemetry

```
POST /api/v1/telemetry
```

```
GET /api/v1/telemetry/{package_id}
```

### Search

```
GET /api/v1/search?q=<query>
```

---

## Screenshots

### Login Page

![Login Page](screenshots/Login.png)

### Sign Up Page

![Sign Up Page](screenshots/SignUp.png)

### Admin Dashboard

![Admin Dashboard](screenshots/Admin.png)

### Driver - Submit Telemetry

![Driver Submit Telemetry](screenshots/Driver_submit.png)

### Warehouse Manager - Search & Track

![Warehouse Manager](screenshots/Warehouse_manager.png)

### Customer - Track Package

![Customer Track Package](screenshots/Customer_Track.png)

### Search Results

![Search Results](screenshots/Search.png)

---

## Future Improvements
- Kubernetes deployment
- Kafka-based event streaming
- Monitoring with Prometheus and Grafana
---