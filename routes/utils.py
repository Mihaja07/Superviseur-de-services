from monitoring.services.service_manager import *
import ipaddress

def _build_history_payload(db, service, granularity, anchor):
    """Shared by the /history page (initial render) and the JSON API, so both
    stay in sync when navigating hour/day/week/month with prev/next."""
    service_id = service[SERVICE_ID]
    start, end, buckets = db.get_history_range(service_id, granularity, anchor)
    latest = db.get_latest_history().get(service_id)
    now = datetime.datetime.now()
    if granularity == 'live':
        has_previous = False
        has_next = False
    else:
        has_previous = db.has_history_before(service_id, start.strftime('%Y-%m-%d %H:%M:%S'))
        has_next = end <= now

    return {
        'service': {
            'id': service_id,
            'name': service[SERVICE_NAME],
            'protocol': service[SERVICE_PROTOCOL],
            'host': service[SERVICE_HOST],
            'port': service[SERVICE_PORT],
            'enabled': bool(service[SERVICE_ENABLED]),
        },
        'current': latest,
        'granularity': granularity,
        'range': {
            'start': start.strftime('%Y-%m-%d %H:%M:%S'),
            'end': end.strftime('%Y-%m-%d %H:%M:%S'),
        },
        'has_previous': has_previous,
        'has_next': has_next,
        'buckets': buckets,
    }

def is_valid_IP(ip):
    if ip == 'localhost':
        return True
    try:
        ipaddress.ip_address(ip)
        return True
    except Exception:
        return False