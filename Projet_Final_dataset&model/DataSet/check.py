import psycopg2

conn = psycopg2.connect(
    dbname="homefind",
    user="postgres",
    password="Johan",
    host="localhost"
)
cur = conn.cursor()

cur.execute("SELECT DISTINCT commune FROM properties ORDER BY commune")
for row in cur.fetchall():
    print(row[0])

cur.execute("SELECT id, titre FROM properties LIMIT 5")
for row in cur.fetchall():
    print(row[0], "|", row[1])

cur.close()
conn.close()

# verifier l'orthographe des donneé car dans psql ce ne s'affiche pas en UTF8