# 创建独立的Flask应用
from flask import Flask, request
from markupsafe import escape

flask_app30 = Flask(__name__)


@flask_app30.route("/")
def flask_main():
    name = request.args.get("name", "World")
    return f"Hello, {escape(name)} from Flask!"


@flask_app30.route("/one")
def flask_one():
    name = request.args.get("name", "World")
    return f"Hello from /one, {escape(name)} from Flask!"
