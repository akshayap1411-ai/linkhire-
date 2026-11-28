import database
from app import app

if __name__ == "__main__":
    database.create_tables()
    database.seed_data()
    app.run(debug=True)
