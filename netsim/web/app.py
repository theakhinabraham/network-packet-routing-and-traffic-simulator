"""Flask application factory."""

from __future__ import annotations

from typing import Optional

from flask import Flask, render_template

from netsim.services.lab import DataStructuresLab
from netsim.simulation.engine import SimulationEngine

from .api import api


def create_app(engine: Optional[SimulationEngine] = None) -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config["ENGINE"] = engine or SimulationEngine()
    app.config["LAB"] = DataStructuresLab()
    app.config["JSON_SORT_KEYS"] = False
    app.json.sort_keys = False
    app.register_blueprint(api)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.after_request
    def no_cache(resp):
        if resp.mimetype in ("application/json", "text/html", "application/javascript", "text/javascript", "text/css"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    return app
