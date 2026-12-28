from flask import render_template, request, jsonify
from flask_app import app
from dotenv import load_dotenv
import os
import requests

load_dotenv()  # Load environment variables

# Use the GOOGLE_API_KEY from your .env file
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

@app.route('/places')
def places():
    return render_template('places.html')

@app.route('/search_places')
def search_places():
    # Get the search query from the request's arguments
    query = request.args.get('query')
    if not query:
        return jsonify({"error": "No query provided"}), 400

    if not GOOGLE_API_KEY:
        return jsonify({"error": "Place search is not configured."}), 503

    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"

    try:
        response = requests.get(
            url,
            params={"query": query, "key": GOOGLE_API_KEY},
            timeout=8,
        )
        response.raise_for_status()
        data = response.json()

        return jsonify(data)
    except (requests.exceptions.RequestException, ValueError):
        return jsonify({"error": "Failed to fetch places."}), 503
