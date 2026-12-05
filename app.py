"""Root-level launcher for the Flask application in backend.app."""

import logging
import os

from backend.app import app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
