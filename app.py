from flask import Flask, redirect, url_for
from routes.api import api, service_manager
from routes.view import view
# import logging

# log = logging.getLogger("werkzeug")
# log.setLevel(logging.ERROR)

app = Flask(__name__)
app.register_blueprint(api)
app.register_blueprint(view)

@app.route('/')
def index():
    return redirect(url_for('view.dashboard'))

if __name__ == '__main__':
    app.run("0.0.0.0")