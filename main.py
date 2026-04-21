from fastapi import FastAPI, UploadFile, File
from fastapi.responses import HTMLResponse
import pandas as pd
from io import StringIO

app = FastAPI(title="AML Transaction Monitoring Dashboard")

latest_report = None


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
        <head>
            <title>AML Transaction Monitoring Dashboard</title>
            <style>
                body {
                    font-family: Arial, sans-serif;
                    max-width: 1100px;
                    margin: 40px auto;
                    padding: 20px;
                    line-height: 1.6;
                    background: #f7f9fc;
                }
                h1 {
                    color: #1a1a1a;
                }
                .box {
                    border: 1px solid #ddd;
                    border-radius: 10px;
                    padding: 20px;
                    margin-top: 20px;
                    background: white;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
                }
                button {
                    background: #0a66c2;
                    color: white;
                    border: none;
                    padding: 10px 16px;
                    border-radius: 6px;
                    cursor: pointer;
                }
                button:hover {
                    background: #084d92;
                }
                input[type=file] {
                    margin-bottom: 10px;
                }
                pre {
                    background: #111827;
                    color: #f9fafb;
                    padding: 15px;
                    border-radius: 8px;
                    overflow-x: auto;
                    white-space: pre-wrap;
                }
                .note {
                    color: #444;
                    font-size: 14px;
                }
            </style>
        </head>
        <body>
            <h1>AML Transaction Monitoring Dashboard</h1>
            <p>Upload a CSV file of transactions to flag suspicious activity using AML-style alert rules.</p>

            <div class="box">
                <h2>Upload Transactions</h2>
                <form id="uploadForm">
                    <input type="file" id="fileInput" accept=".csv" required />
                    <br />
                    <button type="submit">Analyze Transactions</button>
                </form>
                <p class="note">Required columns: transaction_id, customer_id, account_id, timestamp, amount, transaction_type, country, merchant, channel</p>
            </div>

            <div class="box">
                <h2>Latest Alert Report</h2>
                <pre id="result">No report yet.</pre>
            </div>

            <script>
                const form = document.getElementById("uploadForm");
                const fileInput = document.getElementById("fileInput");
                const result = document.getElementById("result");

                form.addEventListener("submit", async (e) => {
                    e.preventDefault();

                    const file = fileInput.files[0];
                    if (!file) {
                        alert("Please select a CSV file.");
                        return;
                    }

                    const formData = new FormData();
                    formData.append("file", file);

                    result.textContent = "Analyzing transactions...";

                    try {
                        const response = await fetch("/upload", {
                            method: "POST",
                            body: formData
                        });

                        const data = await response.json();
                        result.textContent = JSON.stringify(data, null, 2);
                    } catch (error) {
                        result.textContent = "Error: " + error;
                    }
                });
            </script>
        </body>
    </html>
    """


@app.post("/upload")
async def upload_transactions(file: UploadFile = File(...)):
    global latest_report

    if not file.filename.endswith(".csv"):
        return {"error": "Only CSV files are allowed."}

    contents = await file.read()

    try:
        decoded = contents.decode("utf-8")
        df = pd.read_csv(StringIO(decoded))
    except Exception as e:
        return {"error": f"Could not read CSV file: {str(e)}"}

    required_columns = [
        "transaction_id",
        "customer_id",
        "account_id",
        "timestamp",
        "amount",
        "transaction_type",
        "country",
        "merchant",
        "channel"
    ]

    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        return {
            "error": "Missing required columns.",
            "missing_columns": missing_columns
        }

    try:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    except Exception as e:
        return {"error": f"Data conversion error: {str(e)}"}

    df = df.sort_values(by=["customer_id", "timestamp"]).reset_index(drop=True)

    high_risk_countries = {"Iran", "North Korea", "Syria", "Russia"}
    alerts = []

    customer_avg_amount = df.groupby("customer_id")["amount"].mean().to_dict()

    for _, row in df.iterrows():
        reasons = []
        risk_score = 0

        amount = row["amount"]
        country = str(row["country"]).strip()
        customer_id = row["customer_id"]

        # Rule 1: Large transaction
        if pd.notna(amount) and amount > 10000:
            reasons.append("Large transaction above 10,000")
            risk_score += 30

        # Rule 2: High-risk geography
        if country in high_risk_countries:
            reasons.append("Transaction involves high-risk country")
            risk_score += 25

        # Rule 3: Sudden spike compared to customer average
        avg_amt = customer_avg_amount.get(customer_id, 0)
        if pd.notna(amount) and avg_amt > 0 and amount > avg_amt * 3 and amount > 3000:
            reasons.append("Transaction amount is unusually high versus customer average")
            risk_score += 20

        # Rule 4: Round-dollar / threshold-near pattern
        if pd.notna(amount) and 9000 <= amount < 10000:
            reasons.append("Transaction near reporting threshold")
            risk_score += 15

        if reasons:
            alerts.append({
                "transaction_id": row["transaction_id"],
                "customer_id": customer_id,
                "account_id": row["account_id"],
                "timestamp": str(row["timestamp"]),
                "amount": float(amount) if pd.notna(amount) else None,
                "country": country,
                "transaction_type": row["transaction_type"],
                "alert_reasons": reasons,
                "risk_score": risk_score
            })

    # Rule 5: Rapid repeated transactions / possible structuring
    for customer_id, group in df.groupby("customer_id"):
        group = group.sort_values("timestamp").reset_index(drop=True)

        for i in range(len(group) - 2):
            tx1 = group.iloc[i]
            tx2 = group.iloc[i + 1]
            tx3 = group.iloc[i + 2]

            if (
                pd.notna(tx1["amount"]) and pd.notna(tx2["amount"]) and pd.notna(tx3["amount"])
                and 9000 <= tx1["amount"] < 10000
                and 9000 <= tx2["amount"] < 10000
                and 9000 <= tx3["amount"] < 10000
            ):
                time_diff = (tx3["timestamp"] - tx1["timestamp"]).total_seconds() / 60

                if time_diff <= 15:
                    alerts.append({
                        "transaction_id": f"{tx1['transaction_id']}, {tx2['transaction_id']}, {tx3['transaction_id']}",
                        "customer_id": customer_id,
                        "account_id": tx1["account_id"],
                        "timestamp": str(tx1["timestamp"]),
                        "amount": float(tx1["amount"] + tx2["amount"] + tx3["amount"]),
                        "country": str(tx1["country"]),
                        "transaction_type": "multiple",
                        "alert_reasons": ["Possible structuring: repeated transactions just under threshold in short time"],
                        "risk_score": 40
                    })

    total_transactions = int(len(df))
    total_alerts = int(len(alerts))
    flagged_customers = sorted(list({alert["customer_id"] for alert in alerts}))

    alert_reason_counts = {}
    for alert in alerts:
        for reason in alert["alert_reasons"]:
            alert_reason_counts[reason] = alert_reason_counts.get(reason, 0) + 1

    top_risky_customers = {}
    for alert in alerts:
        cid = alert["customer_id"]
        top_risky_customers[cid] = top_risky_customers.get(cid, 0) + alert["risk_score"]

    top_risky_customers = dict(
        sorted(top_risky_customers.items(), key=lambda x: x[1], reverse=True)
    )

    latest_report = {
        "file_name": file.filename,
        "summary": {
            "total_transactions": total_transactions,
            "total_alerts": total_alerts,
            "flagged_customers_count": len(flagged_customers),
            "flagged_customers": flagged_customers
        },
        "alert_reason_breakdown": alert_reason_counts,
        "top_risky_customers": top_risky_customers,
        "alerts": alerts
    }

    return latest_report


@app.get("/report")
def get_latest_report():
    if latest_report is None:
        return {"message": "No report generated yet. Upload a CSV first."}
    return latest_report