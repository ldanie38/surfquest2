import os

from dotenv import load_dotenv
from flask import Flask


# Load local configuration before creating the app or importing controllers.
load_dotenv()

app = Flask(__name__)
secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("FLASK_SECRET_KEY must be set before starting SurfQuest.")

app.config["SECRET_KEY"] = secret_key
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
