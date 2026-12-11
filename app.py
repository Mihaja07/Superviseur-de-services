from flask import Flask, redirect, url_for
from routes.api import api
from routes.view import view
from waitress import serve
from dotenv import load_dotenv
import os, sys

load_dotenv()


if getattr(sys, 'frozen', False):
    base_dir = os.path.dirname(sys.executable)
    os.chdir(base_dir)
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__,
            template_folder=os.path.join(base_dir, "templates"),
            static_folder=os.path.join(base_dir, "static"))
app.register_blueprint(api)
app.register_blueprint(view)

@app.route('/')
def index():
    return redirect(url_for('view.dashboard'))

if __name__ == '__main__':
    print("Visiter https://github.com/Mihaja07/Superviseur-de-services/ pour plus d'informations")
    print("En ecoute sur:")
    print("http://"+str(os.getenv("HOST", "127.0.0.1"))+":"+str(os.getenv("PORT", 5000)))
    serve(app, host=os.getenv("HOST", "127.0.0.1"), port=os.getenv("PORT", 5000), threads=8)
    # app.run("0.0.0.0", 5000)