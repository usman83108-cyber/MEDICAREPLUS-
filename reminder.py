
from datetime import datetime

VALID_DOSE_STATUSES = {"taken", "skipped"}

def record_dose(con, user_id, medicine_id, status, scheduled_time=None):
    if status not in VALID_DOSE_STATUSES:
        raise ValueError("Invalid dose status")
    med = con.execute(
        "SELECT id, stock FROM medicines WHERE id=? AND user_id=? AND active=1",
        (medicine_id, user_id)
    ).fetchone()
    if not med:
        raise LookupError("Medicine not found")
    scheduled_time = scheduled_time or datetime.now().strftime("%Y-%m-%d %H:%M")
    con.execute(
        "INSERT INTO dose_logs(medicine_id,user_id,scheduled_time,status) VALUES(?,?,?,?)",
        (medicine_id, user_id, scheduled_time, status)
    )
    if status == "taken" and med["stock"] > 0:
        con.execute("UPDATE medicines SET stock=stock-1 WHERE id=?", (medicine_id,))
