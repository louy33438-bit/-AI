import sqlite3

# 连接到数据库
db_path = r"D:\ruanjian\SQLiteStudio\user.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 查询用户表中的所有数据
print("用户表中的数据:")
cursor.execute("SELECT * FROM user")
rows = cursor.fetchall()
for row in rows:
    print(row)

# 关闭连接
conn.close()
