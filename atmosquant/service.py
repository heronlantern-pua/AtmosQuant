"""Unified public, read-only research API and forecast console."""
from functools import lru_cache
import json
import logging
from math import isfinite
import os
import sqlite3
from threading import Thread

from flask import Flask, abort, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from .collect import refresh
from .data import ROOT, PANEL, load
from .forecast import CITIES, SOURCES, Unavailable
from .model import evaluate
from .store import Store

PANELS = {"original": PANEL, "dec17": ROOT / "data" / "shenzhen_1217.csv"}
PAGES = "https://heronlantern-pua.github.io"
ASSETS = {"hub/publications.js", "hub/service.js", "hub/service.css", "demo/engine.js", "demo/quant.js",
          "demo/panels.js", "hub/model.js", "hub/inputs.js"}


@lru_cache(maxsize=2)
def panel(name):
    return load(PANELS[name])


def parameters(*allowed):
    if any(k not in allowed or len(request.args.getlist(k)) != 1 for k in request.args):
        abort(400)


def number(name, default, lo, hi):
    try:
        value = float(request.args.get(name, default))
    except (TypeError, ValueError, OverflowError):
        abort(400)
    if not isfinite(value) or not lo <= value <= hi:
        abort(400)
    return value


def city_arg():
    city = request.args.get("city", "shenzhen")
    if city not in CITIES:
        abort(400)
    return city


def create_app(store=None):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 1024
    cache = store if store is not None else Store()
    app.extensions["forecast_store"] = cache
    try:
        from risk.service import blueprint
    except ModuleNotFoundError as exc:
        if exc.name not in ("risk", "risk.service"):
            raise
        if os.getenv("AQ_REQUIRE_RISK") == "1":
            raise

        @app.get("/api/v1/risk")
        def unconfigured():
            return jsonify(error="risk_module_not_installed"), 503

        attached = False
    else:
        app.register_blueprint(blueprint(cache.weather, CITIES))
        attached = True

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        if request.path.startswith("/api/") or request.path == "/healthz":
            response.headers["Access-Control-Allow-Origin"] = PAGES
        return response

    @app.errorhandler(Unavailable)
    def unavailable(_):
        return jsonify(error="forecast_unavailable"), 503

    @app.errorhandler(sqlite3.Error)
    def storage_failure(_):
        app.logger.exception("SQLite unavailable")
        return jsonify(error="storage_unavailable"), 503

    @app.errorhandler(HTTPException)
    def invalid(exc):
        response = exc.get_response()
        response.data = app.json.dumps(dict(error=exc.name, status=exc.code))
        response.content_type = "application/json"
        return response

    @app.get("/healthz")
    def health():
        cache.history("shenzhen", limit=1)
        return jsonify(service="AtmosQuant", version="1.0", sqlite=True, risk=attached)

    @app.get("/api/v1")
    def catalog():
        return jsonify(cities=CITIES, providers=SOURCES, risk=attached,
                       attribution="Open-Meteo and MET Norway, CC BY 4.0. Aligned and adapted.",
                       routes=sorted(rule.rule for rule in app.url_map.iter_rules()
                                     if rule.rule.startswith("/api/v1/")))

    @app.get("/api/v1/weather")
    def weather():
        parameters("city")
        return jsonify(cache.weather(city_arg()))

    @app.get("/api/v1/history")
    def history():
        parameters("city", "limit")
        count = number("limit", 12, 1, 168)
        if not count.is_integer():
            abort(400)
        return jsonify(records=cache.history(city_arg(), int(count)))

    @app.get("/api/v1/backtest")
    def backtest():
        parameters("panel", "fee_bp", "threshold_bp")
        name = request.args.get("panel", "original")
        if name not in PANELS:
            abort(400)
        response = evaluate(panel(name), fee_bp=number("fee_bp", 8, 0, 100),
                            threshold_bp=number("threshold_bp", 0, -200, 200))
        return jsonify(panel=name, mode="historical", **response)

    @app.get("/api/v1/study")
    def study():
        parameters()
        report = json.loads((ROOT / "docs" / "walkforward.json").read_text(encoding="utf-8"))
        return jsonify(mode="published_walk_forward", report=report)

    @app.get("/")
    @app.get("/service.html")
    def console():
        return send_from_directory(ROOT, "service.html")

    @app.get("/<path:asset>")
    def resource(asset):
        if asset not in ASSETS:
            abort(404)
        return send_from_directory(ROOT, asset)

    return app


def main():
    from waitress import serve

    logging.basicConfig(level=logging.INFO)
    app = create_app()
    if os.getenv("AQ_REFRESH", "0") == "1":
        Thread(target=refresh, args=(app.extensions["forecast_store"],), daemon=True).start()
    serve(app, host="0.0.0.0" if "PORT" in os.environ else "127.0.0.1",
          port=int(os.getenv("PORT", "8080")), threads=6, max_request_header_size=16384,
          max_request_body_size=1024, expose_tracebacks=False)


if __name__ == "__main__":
    main()
