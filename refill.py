
def get_low_stock_medicines(con, user_id):
    return con.execute(
        "SELECT * FROM medicines WHERE user_id=? AND active=1 AND stock<=refill_threshold ORDER BY stock,name",
        (user_id,)
    ).fetchall()
