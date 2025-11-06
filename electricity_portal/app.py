from flask import Flask, render_template, request, redirect, url_for, session
import random
import json

app = Flask(__name__)
app.secret_key = "nitha_dark_theme_secret"  # change to a secure value for production

# ---------------- Sample data ----------------
# The structure of the full_dataset is key. Notice the added 'due_days' for unpaid bills.
full_dataset = {
    "C001": [
        {"month": "Jan", "units_consumed": 150, "paid": True},
        {"month": "Feb", "units_consumed": 160, "paid": True},
        {"month": "Mar", "units_consumed": 145, "paid": True},
        {"month": "Apr", "units_consumed": 170, "paid": False, "due_days": 6}, # Added due_days for unpaid
        {"month": "May", "units_consumed": 180, "paid": True},
    ],
    "C002": [
        {"month": "Feb", "units_consumed": 320, "paid": True},
        {"month": "Mar", "units_consumed": 310, "paid": False, "due_days": 15}, # Added due_days for unpaid
        {"month": "Apr", "units_consumed": 290, "paid": True},
        {"month": "May", "units_consumed": 350, "paid": False, "due_days": 4}, # Added due_days for unpaid
    ],
    "C003": [
        {"month": "Mar", "units_consumed": 90, "paid": True},
        {"month": "Apr", "units_consumed": 110, "paid": True},
    ],
    "C004": [
        {"month": "Apr", "units_consumed": 250, "paid": True},
    ],
    "C005": [
        {"month": "May", "units_consumed": 410, "paid": False, "due_days": 20}, # Added due_days for unpaid
    ],
}

# ... (summary_dataset, ADMIN_USER, ADMIN_PASS, calculate_bill, calculate_summary, find_consumer are unchanged)
summary_dataset = [
    {"consumer_id": "C001", "name": "Nitha", "last_units": 180, "last_month": "May"},
    {"consumer_id": "C002", "name": "Mani",  "last_units": 350, "last_month": "May"},
    {"consumer_id": "C003", "name": "Ravi",  "last_units": 110, "last_month": "Apr"},
    {"consumer_id": "C004", "name": "Anu",   "last_units": 250, "last_month": "Apr"},
    {"consumer_id": "C005", "name": "Meena", "last_units": 410, "last_month": "May"},
]

ADMIN_USER = "admin"
ADMIN_PASS = "1234"

def calculate_bill(units):
    u = float(units)
    if u <= 100:
        return u * 1.5
    elif u <= 300:
        return 100 * 1.5 + (u - 100) * 2.0
    else:
        return 100 * 1.5 + 200 * 2.0 + (u - 300) * 3.0

def calculate_summary():
    """Populate each summary record with last_bill_amount and pending_due."""
    for rec in summary_dataset:
        cid = rec['consumer_id']
        rec['last_bill_amount'] = round(calculate_bill(rec.get('last_units', 0)), 2)
        pending = 0.0
        if cid in full_dataset:
            for e in full_dataset[cid]:
                if not e.get('paid', False):
                    pending += calculate_bill(e['units_consumed'])
        rec['pending_due'] = round(pending, 2)
    return summary_dataset

def find_consumer(cid):
    return next((c for c in summary_dataset if c['consumer_id'] == cid), None)


# ... (index, logout, add_consumer, edit_consumer, delete_consumer are unchanged)
@app.route("/", methods=["GET", "POST"])
def index():
    if not session.get('logged_in'):
        if request.method == "POST":
            username = request.form.get('username')
            password = request.form.get('password')
            if username == ADMIN_USER and password == ADMIN_PASS:
                session['logged_in'] = True
                return redirect(url_for('index'))
            else:
                return render_template('index.html', login_error=True)
        return render_template('index.html')
    calculate_summary()
    q = request.args.get('q', '').strip().lower()
    data = summary_dataset
    if q:
        data = [c for c in summary_dataset if q in c['consumer_id'].lower() or q in c['name'].lower()]
    total_revenue = sum(c['last_bill_amount'] for c in data)
    overdue_count = sum(1 for c in data if c['pending_due'] > 0)
    top_consumers = sorted(summary_dataset, key=lambda x: x['last_units'], reverse=True)[:3]
    return render_template('index.html', consumers=data, total_revenue=round(total_revenue,2),
                           overdue_count=overdue_count, top_consumers=top_consumers)

@app.route("/logout")
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('index'))

@app.route("/add", methods=["POST"])
def add_consumer():
    if not session.get('logged_in'): return redirect(url_for('index'))
    name = request.form.get('name').strip()
    month = request.form.get('month').strip()
    try: units = float(request.form.get('units'))
    except (TypeError, ValueError): units = 0.0

    existing = [int(c['consumer_id'][1:]) for c in summary_dataset if c['consumer_id'].startswith('C')]
    next_num = max(existing)+1 if existing else 1
    cid = f"C{next_num:03}"
    summary_dataset.append({"consumer_id": cid, "name": name, "last_units": units, "last_month": month})
    full_dataset[cid] = [{"month": month, "units_consumed": units, "paid": False}]
    return redirect(url_for('index'))

@app.route("/edit/<cid>", methods=["POST"])
def edit_consumer(cid):
    if not session.get('logged_in'): return redirect(url_for('index'))
    consumer = find_consumer(cid)
    if not consumer: return redirect(url_for('index'))
    consumer['name'] = request.form.get('name', consumer['name']).strip()
    try: consumer['last_units'] = float(request.form.get('last_units', consumer.get('last_units', 0)))
    except (TypeError, ValueError): pass
    consumer['last_month'] = request.form.get('last_month', consumer.get('last_month', ''))
    return redirect(url_for('index'))

@app.route("/delete/<cid>", methods=["POST"])
def delete_consumer(cid):
    if not session.get('logged_in'): return redirect(url_for('index'))
    global summary_dataset, full_dataset
    summary_dataset = [c for c in summary_dataset if c['consumer_id'] != cid]
    full_dataset.pop(cid, None)
    return redirect(url_for('index'))

# Detail / month-wise view
@app.route("/detail/<cid>")
def detail(cid):
    if not session.get('logged_in'):
        return redirect(url_for('index'))
    consumer = find_consumer(cid)
    if not consumer:
        return redirect(url_for('index'))
    records = full_dataset.get(cid, [])
    
    chart_labels = []
    chart_data = []
    
    # annotate each record
    for r in records:
        r['bill_amount'] = round(calculate_bill(r['units_consumed']), 2)
        r['status'] = 'Paid' if r.get('paid', False) else 'Pending'
        
        # Populate chart data
        chart_labels.append(r['month'])
        chart_data.append(r['units_consumed'])

        # Use stored due_days if present and unpaid, otherwise default to 0
        due_days = r.get('due_days', 0) if not r.get('paid', False) else 0
        r['due_days'] = due_days
            
        # action label and class based on your specified thresholds
        if due_days == 0:
            r['action'] = "No Action"
            r['action_class'] = "ok"
        elif due_days < 5: 
            r['action'] = "Send Reminder"
            r['action_class'] = "warning"
        elif due_days <= 14: # Notice (5 days) to Disconnect (14 days)
            r['action'] = "Issue Notice / Disconnect Prep"
            r['action_class'] = "danger"
        else: # Over 14 days
            r['action'] = "Disconnect Supply" # Final Action
            r['action_class'] = "critical"

    # Pass chart data as JSON string
    chart_data_json = json.dumps({
        'labels': chart_labels,
        'data': chart_data
    })
    
    return render_template('detail.html', cid=cid, name=consumer['name'], records=records, 
                           chart_data_json=chart_data_json)

# Toggle paid/unpaid for a particular month (POST)
@app.route("/toggle_paid/<cid>/<int:idx>", methods=["POST"])
def toggle_paid(cid, idx):
    if not session.get('logged_in'):
        return redirect(url_for('index'))
    records = full_dataset.get(cid, [])
    if 0 <= idx < len(records):
        records[idx]['paid'] = not records[idx].get('paid', False)
        # If toggled to unpaid, we should probably set a default or use the last recorded due_days
        # For simplicity, we'll reset to 0 (paid) or leave it (unpaid - will be updated manually later)
        if records[idx]['paid']:
             records[idx]['due_days'] = 0 
    return redirect(url_for('detail', cid=cid))

# Add a new month record for a consumer (POST)
@app.route("/add_month/<cid>", methods=["POST"])
def add_month(cid):
    if not session.get('logged_in'):
        return redirect(url_for('index'))
    month = request.form.get('month', '').strip()
    try:
        units = float(request.form.get('units', 0))
        # NEW: Read due_days
        due_days = int(request.form.get('due_days', 0))
    except (TypeError, ValueError):
        units = 0.0
        due_days = 0

    new_record = {"month": month, "units_consumed": units, "paid": False}
    # Only add due_days if the bill is unpaid and due_days > 0
    if not new_record['paid'] and due_days > 0:
        new_record['due_days'] = due_days
        
    if cid in full_dataset and month and units > 0:
        full_dataset[cid].append(new_record)
        # update summary last values
        c = find_consumer(cid)
        if c:
            c['last_units'] = units
            c['last_month'] = month
            
    return redirect(url_for('detail', cid=cid))

if __name__ == "__main__":
    app.run(debug=True)