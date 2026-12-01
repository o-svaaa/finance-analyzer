def expense_report(db, user_id, start, end):
    return db.execute(
        """SELECT c.name AS category, SUM(t.amount) AS total
           FROM transactions t JOIN categories c ON c.id = t.category_id
           WHERE t.user_id = %s AND t.kind = 'expense'
               AND t.operation_date BETWEEN %s AND %s
           GROUP BY c.name ORDER BY total DESC, c.name""",
        (user_id, start, end),
    ).fetchall()
