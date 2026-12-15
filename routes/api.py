import datetime
from flask import jsonify, request, Blueprint
from database.db_manager import *
from monitoring.services.service_manager import *
from routes.utils import _build_history_payload, is_valid_IP

api = Blueprint("api", __name__)

service_manager = ServiceManager()
service_manager.start_all()
GRANULARITIES = ('live', 'hour', 'day', 'week', 'month')

def _parse_anchor(raw):
    """Parse the ?anchor= query param (local time 'YYYY-MM-DD HH:MM:SS', matching
    how created_at is stored). Falls back to "now" when missing/invalid."""
    if raw:
        try:
            return datetime.datetime.strptime(raw, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
    return datetime.datetime.now()


@api.route('/api/services', methods=['POST'])
def api_add_service():
    """Ajouter un service"""
    payload = request.get_json(silent=True) or {}
    name = (payload.get('name') or '').strip()
    protocol = (payload.get('protocol') or '').strip().lower()
    host = (payload.get('host') or '').strip()
    if host == 'localhost':
        host = "127.0.0.1"

    if not name or protocol not in ('http', 'tcp') or not host:
        return jsonify({'error': 'le nom, le protocole (http/tcp) et l\'hôte sont requis'}), 400

    try:
        port = int(payload.get('port'))
    except (TypeError, ValueError):
        return jsonify({'error': 'le port doit être un nombre'}), 400
    if not (1 <= port <= 65535):
        return jsonify({'error': 'le port doit être compris entre 1 et 65535'}), 400

    if not is_valid_IP(host):
        return jsonify({'error': 'Adresse hôte invalide'}), 400

    result = service_manager.add_service(name, protocol, host, port)
    if not result:
        return jsonify({'error': f'le port {port} est déjà utilisé par un autre service'}), 409

    service_id, _ = result
    return jsonify({
        'id': service_id, 'name': name, 'protocol': protocol,
        'host': host, 'port': port, 'enabled': True
    }), 201

@api.route('/api/services/<int:service_id>', methods=['PUT'])
def api_update_service(service_id):
    """Modification d'un service"""
    db = get_db_connection()
    try:
        db.get_service_by_id(service_id)
    except IndexError:
        db.close()
        return jsonify({'error': 'service introuvable'}), 404
    db.close()

    payload = request.get_json(silent=True) or {}
    name = (payload.get('name') or '').strip()
    host = (payload.get('host') or '').strip()

    if not name or not host:
        return jsonify({'error': 'le nom et l\'hôte sont requis'}), 400
    try:
        port = int(payload.get('port'))
    except (TypeError, ValueError):
        return jsonify({'error': 'le port doit être un nombre'}), 400
    if not (1 <= port <= 65535):
        return jsonify({'error': 'le port doit être compris entre 1 et 65535'}), 400

    if not is_valid_IP(host):
        return jsonify({'error': 'Adresse hôte invalide'}), 400

    if not service_manager.update_service(service_id, name, host, port):
        return jsonify({'error': f'le port {port} est déjà utilisé par un autre service'}), 409

    return jsonify({'id': service_id, 'name': name, 'host': host, 'port': port})

@api.route('/api/settings', methods=['PUT'])
def api_update_settings():
    """Changement de l'email pour les alertes"""
    payload = request.get_json(silent=True) or {}
    email = (payload.get('email') or '').strip()

    if not email:
        return jsonify({'error': "l'adresse email est requise"}), 400
    local, _, domain = email.partition('@')
    if not local or '.' not in domain or ' ' in email:
        return jsonify({'error': "l'adresse email n'est pas valide"}), 400

    db = get_db_connection()
    try:
        db.update_settings_email(email)
    finally:
        db.close()
    return jsonify({'email': email})

@api.route('/api/services/<int:service_id>', methods=['DELETE'])
def api_delete_service(service_id):
    """Suppression d'un service"""
    db = get_db_connection()
    try:
        db.get_service_by_id(service_id)
    except IndexError:
        db.close()
        return jsonify({'error': 'service introuvable'}), 404
    db.close()

    service_manager.delete_service(service_id)
    return jsonify({'deleted': service_id})

@api.route('/api/services/<int:service_id>/resume', methods=['POST'])
def api_resume_service(service_id):
    """Reprendre et demarrer la supervision d'un service"""
    db = get_db_connection()
    try:
        db.get_service_by_id(service_id)
    except IndexError:
        db.close()
        return jsonify({'error': 'service introuvable'}), 404
    db.close()

    service_manager.start_service(service_id)
    return jsonify({'id': service_id, 'enabled': True})

@api.route('/api/services/<int:service_id>/pause', methods=['POST'])
def api_pause_service(service_id):
    """Mettre en pause et arrêter la supervision d'un service"""
    db = get_db_connection()
    try:
        db.get_service_by_id(service_id)
    except IndexError:
        db.close()
        return jsonify({'error': 'service introuvable'}), 404
    db.close()

    service_manager.stop_service(service_id)
    return jsonify({'id': service_id, 'enabled': False})

@api.route('/api/services/status')
def services_status():
    """API pour la page Tableau de bord"""
    db = get_db_connection()
    data = db.get_latest_history()
    db.close()
    return jsonify(data)

@api.route('/api/services/<int:service_id>/history')
def api_service_history(service_id):
    """Historique d'un service sur une periode"""
    granularity = request.args.get('granularity', 'live')
    if granularity not in GRANULARITIES:
        return jsonify({'error': f'la granularité doit être l\'une de : {", ".join(GRANULARITIES)}'}), 400

    anchor = _parse_anchor(request.args.get('anchor'))
    db = get_db_connection()
    try:
        service = db.get_service_by_id(service_id)
    except IndexError:
        db.close()
        return jsonify({'error': 'service introuvable'}), 404
    payload = _build_history_payload(db, service, granularity, anchor)
    db.close()
    return jsonify(payload)