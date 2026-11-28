from monitoring.services.base_service import BaseService
from monitoring.utils.service_utils import *
from database.db_manager import *
import requests
import time

class HTTP_Service(BaseService):
    def __init__(self, service_id):
        super().__init__(service_id)
        self.start()
        
    def protocol_check(self):
        """Verification pour le protocole HTTP"""
        try:
            try:
                start = time.perf_counter()
                response = requests.get(f"http://{self.host}:{self.port}/", timeout=(HTTP_TIMEOUT, READ_TIMEOUT))
                end = time.perf_counter()
                response_time = round((end - start) * 1000, 2)
            except requests.ReadTimeout:
                response_time = 5
            usage = get_ressource_usage(self.process)
            return {
                'up' : True,
                'status_code' : response.status_code,
                'response_time' : response_time,
                'cpu' : round(usage['cpu'], 2),
                'memory' : round(usage['memory'], 2),
                'disk_read' : usage['disk_read'],
                'disk_write' : usage['disk_write']
            }
        except Exception:
            return {
                'up' : False,
                'status_code' : 0,
                'response_time' : 0,
                'cpu' : 0,
                'memory' : 0,
                'disk_read' : 0,
                'disk_write' : 0
            }