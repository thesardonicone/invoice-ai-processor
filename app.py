"""
Intelligent Invoice Processing System
======================================
Entry point — Flask application factory.

Run:
    python app.py

Or with gunicorn (production):
    gunicorn -w 4 -b 0.0.0.0:5000 app:app
"""

import os
from flask import Flask
from config import Config
from extensions import db

# Import all models so SQLAlchemy creates the tables
from models.invoice import Invoice  # noqa: F401

# Import blueprints
from routes.upload    import upload_bp
from routes.invoices  import invoices_bp
from routes.export    import export_bp
from routes.dashboard import dashboard_bp


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialise extensions
    db.init_app(app)

    # Register blueprints
    app.register_blueprint(upload_bp)
    app.register_blueprint(invoices_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(dashboard_bp)

    # Ensure upload directory exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Create DB tables on first run
    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
