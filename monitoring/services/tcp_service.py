from monitoring.services.base_service import BaseService
from monitoring.utils.service_utils import *
from database.db_manager import *
import socket
import time

class TCP_Service(BaseService):
    def __init__(self, service_id:int):
        super().__init__(service_id)
        self.start()
    
    def protocol_check(self):
        """Verification pour le protocole TCP"""
        try:
            start = time.perf_counter()
            socket.create_connection((self.host, self.port), timeout=TIMEOUT).close()
            end = time.perf_counter()
            usage = get_ressource_usage(self.process)
            return {
                'up' : True,
                'connection_time' : round((end - start) * 1000, 2),
                'cpu' : round(usage['cpu'], 2),
                'memory' : round(usage['memory'], 2),
                'disk_read' : usage['disk_read'],
                'disk_write' : usage['disk_write']
            }
        except Exception as e:
            return {
                'up' : False,
                'connection_time' : 0,
                'cpu' : 0,
                'memory' : 0,
                'disk_read' : 0,
                'disk_write' : 0
            }