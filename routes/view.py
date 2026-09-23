import datetime
from flask import render_template, Blueprint
from database.db_manager import *
from monitoring.services.service_manager import *
from routes.utils import _build_history_payload

view = Blueprint("view", __name__)


@view.route('/dashboard')
def dashboard():
    db = get_db_connection()
    services = db.get_services()
    latest_history = db.get_latest_history()
    db.close()
    return render_template('dashboard.html', services=services, latest_history=latest_history, active_page='dashboard')

@view.route('/services')
def services_page():
    db = get_db_connection()
    services = db.get_services()
    db.close()
    return render_template('services.html', services=services, active_page='services')

@view.route('/history')
def history_page():
    db = get_db_connection()
    services = db.get_services()
    initial = None
    if services:
        service = services[0]
        anchor = datetime.datetime.now()
        initial = _build_history_payload(db, service, 'live', anchor)
    db.close()
    return render_template('history.html', services=services, initial_data=initial, active_page='history')

@view.route('/settings')
def settings_page():
    db = get_db_connection()
    email = db.get_settings_email()
    db.close()
    return render_template('settings.html', email=email, active_page='settings')