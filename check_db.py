import sqlite3

def print_database_contents():
    try:
        # Connect to the database
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        
        print("\n--- CHECKING BACKEND DATA ---\n")
        
        # 1. Check Users Table
        print("👤 USERS TABLE:")
        cursor.execute("SELECT id, username, role, full_name FROM users")
        users = cursor.fetchall()
        if users:
            for user in users:
                print(f"  ID: {user[0]} | Name: {user[3]} | User: {user[1]} | Role: {user[2]}")
        else:
            print("  (No users found yet)")
            
        print("\n" + "-"*30 + "\n")
        
        # 2. Check Cases Table
        print("📂 CASES TABLE:")
        cursor.execute("SELECT id, customer_name, amount, status FROM cases")
        cases = cursor.fetchall()
        if cases:
            for case in cases:
                print(f"  ID: {case[0]} | Customer: {case[1]} | Amount: ${case[2]} | Status: {case[3]}")
        else:
            print("  (No cases found. Upload a CSV in Admin Panel!)")
            
        print("\n-----------------------------\n")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print_database_contents()