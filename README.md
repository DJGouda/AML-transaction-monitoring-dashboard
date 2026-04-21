# AML Transaction Monitoring Dashboard

A FastAPI-based web application that analyzes uploaded transaction datasets and flags suspicious activity using rule-based AML monitoring logic.

## Features
- Upload CSV transaction files
- Detect suspicious transactions using AML-style rules
- Flag large transactions, threshold-near behavior, rapid repeated transfers, high-risk geographies, and unusual activity spikes
- Generate risk-scored alerts
- Show summary metrics and top risky customers
- Interactive API documentation at `/docs`

## Tech Stack
- Python
- FastAPI
- Pandas
- HTML / JavaScript

## AML Rules Implemented
- Large transaction above 10,000
- Transaction involving a high-risk country
- Sudden spike versus customer average transaction value
- Transaction near reporting threshold
- Repeated transactions just under threshold in a short time window

## Run Locally

```bash
pip install -r requirements.txt
uvicorn main:app --reload