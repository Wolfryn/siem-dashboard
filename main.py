import os
import glob
import datetime
from flask import Flask, render_template, request

app = Flask(__name__)
LOG_FOLDER = "./logs/"


def _try_parse_datetime(ts_string):
    """
    Try several timestamp styles until one works:
    - Syslog style: "Oct 15 18:30:45"
    - ISO-style: "2025-10-15T18:30:45"
    """
    # Try ISO Timestamp First (more modern format)
    try:
        return datetime.datetime.fromisoformat(ts_string.rstrip('Z'))
    except ValueError:
        pass

    # Fallback to Legacy Syslog Style ("Oct 15 18:30:45")
    parts = ts_string.split()
    if len(parts) < 3:
        return None
    
    try:
        month_map = {
            'Jan': 1, 'Feb': 2, 'Mar': 3, 'Apr': 4, 'May': 5, 'Jun': 6,
            'Jul': 7, 'Aug': 8, 'Sep': 9, 'Oct': 10, 'Nov': 11, 'Dec': 12
        }
        month_abbr = parts[0]
        day = int(parts[1])
        time_part = parts[2]
        h, m, s = map(int, time_part.split(":"))
        year = datetime.datetime.now().year

        dt = datetime.datetime(year, month_map[month_abbr], day, h, m, s)

        # Adjust Year Based on Current Time Wraparound Case
        if (dt.month == 12 and datetime.datetime.now().month == 1):
            dt = dt.replace(year=dt.year - 1)
        elif (dt.month == 1 and datetime.datetime.now().month == 12):
            dt = dt.replace(year=dt.year + 1)

        return dt
    except Exception:
        return None


@app.route("/")
def home():
    logs_per_page = 20
    page = max(1, int(request.args.get("page", 1)))
    start_date_str = request.args.get("start_date", "")
    end_date_str = request.args.get("end_date", "")

    try:
        start_filter = datetime.datetime.strptime(start_date_str, "%Y-%m-%d") if start_date_str else None
    except Exception:
        start_filter = None

    try:
        end_filter = datetime.datetime.strptime(end_date_str, "%Y-%m-%d") + datetime.timedelta(days=1) if end_date_str else None
    except Exception:
        end_filter = None

    collected_logs = []

    # Scan relevant log files in /var/log/*.log
    candidates = sorted(glob.glob(os.path.join(LOG_FOLDER, "*.log")), reverse=True)
    for filepath in candidates:
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as log_file:
                lines = list(log_file)

                # Reverse process to show newest first
                for index in range(len(lines)-1, -1, -1):
                    line = lines[index].strip()
                    parts = line.split(maxsplit=3)

                    # Skip empty lines or non-standard formats
                    if len(parts) < 3:
                        continue

                    ts_part = "{} {} {}".format(*parts[:3])
                    parsed_time = _try_parse_datetime(ts_part)
                    
                    if not parsed_time:
                        continue

                    # Apply filters conditionally
                    if start_filter and parsed_time < start_filter:
                        continue
                    if end_filter and parsed_time >= end_filter:
                        break
                    
                    collected_logs.append({
                        "filename": os.path.basename(filepath),
                        "content": line,
                        "timestamp": parsed_time.isoformat()[:19],
                    })
        except Exception as e:
            print(f"[Warning] Could not read file {filepath}: {str(e)}")

    total_logs = len(collected_logs)
    total_pages = max(1, (total_logs // logs_per_page) + 1)
    start_index = (page - 1) * logs_per_page
    end_index = start_index + logs_per_page
    displayed_logs = collected_logs[start_index:end_index]

    today = datetime.datetime.now().date().strftime("%Y-%m-%d")

    return render_template(
        "index.html",
        logs=displayed_logs,
        start_date=start_date_str or today,
        end_date=end_date_str or today,
        now=today,
        page=page,
        total_pages=total_pages,
    )


@app.route("/alerts")
def alerts():
    demo_alerts = [
        {"id": 1, "desc": "Repeated SSH Failed Logins", "level": "HIGH"},
        {"id": 2, "desc": "New Root Shell Spawned", "level": "CRITICAL"},
        {"id": 3, "desc": "Excessive Outbound Connections", "level": "WARNING"}
    ]
    return render_template("alerts.html", alerts=demo_alerts)


if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
