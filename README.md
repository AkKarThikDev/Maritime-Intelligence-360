# Marisight Intelligence
### An End-to-End Maritime Intelligence & Analytics Platform

**Marisight Intelligence** is an integrated data analytics platform designed to transform global maritime datasets into meaningful operational insights through data engineering, business intelligence, and machine learning.

The platform combines vessel activity, port operations, fishing activity, international trade, and weather-ocean data to provide a unified view of maritime operations.

---

## Project Overview

The project implements an end-to-end data pipeline:

**Global Data Sources → Python Data Collection → Data Processing & Transformation → MySQL Data Warehouse → Power BI Analytics → Machine Learning Insights**

It follows a structured dimensional data modelling approach to support scalable analytics and reporting.

## Key Features

- **Vessel Intelligence:** Analysis of vessel movements, activity patterns, and geographic distribution.
- **Port Intelligence:** Monitoring and analysis of global port activity.
- **Fishing Intelligence:** Analysis of fishing effort and maritime fishing activity.
- **Trade Intelligence:** Integration and analysis of international trade datasets.
- **Weather & Ocean Intelligence:** Environmental data analysis and ocean condition monitoring.
- **Predictive Analytics:** Machine learning-based vessel activity forecasting.
- **Anomaly Detection:** Identification of unusual patterns in maritime activity.

## Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python |
| Data Processing | Pandas, NumPy |
| Database | MySQL |
| Business Intelligence | Microsoft Power BI |
| Machine Learning | Scikit-learn |
| Data Collection | Global Fishing Watch API, UN Comtrade API |
| Development | VS Code, Jupyter Notebook, Git |

## Power BI Dashboard

The reporting layer consists of five interactive analytical pages:

1. Executive Overview
2. Vessel & Geographic Intelligence
3. Weather & Ocean Intelligence
4. Trends & Analytics
5. AI Intelligence

## Machine Learning

The platform incorporates:

- **Vessel Activity Forecasting:** Random Forest-based forecasting of monthly maritime activity.
- **Anomaly Detection:** Detection of unusual monthly vessel activity patterns.

## Repository Structure

```text
Marisight-Intelligence/
│
├── notebooks/
│
├── sql/
│
├── src/
│   ├── api/
│   ├── database/
│   ├── ingestion/
│   ├── ml/
│   │   ├── anomaly_detection/
│   │   ├── data_preparation/
│   │   └── forecasting/
│   └── processing/
│
├── data/                  # Local datasets (not tracked)
├── models/                # Model artifacts (not tracked)
├── reports/               # Generated reports (not tracked)
│
├── .gitignore
├── requirements.txt
└── README.md
```

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/Marisight-Intelligence.git
cd Marisight-Intelligence
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the appropriate configuration directory and add your API credentials and database configuration.

**Never commit API keys, passwords, or other credentials.**

### 5. Configure MySQL

Execute the SQL scripts in the `sql/` directory in the appropriate order to create the database and tables.

### 6. Run the Pipeline

Run the relevant data collection, processing, and database loading scripts from the `src/` directory.

Refer to individual scripts and notebooks for their execution requirements.

---

## Project Goals

- Integrate multiple global maritime data sources.
- Build a structured maritime data warehouse.
- Develop interactive Power BI dashboards.
- Apply machine learning to maritime forecasting and anomaly detection.
- Demonstrate an end-to-end data engineering and business intelligence workflow.

## Author

**A K Karthik**

Data Analytics | Python | SQL | Power BI | Machine Learning

---

*Marisight Intelligence — Turning Maritime Data into Actionable Intelligence.*git add README.md