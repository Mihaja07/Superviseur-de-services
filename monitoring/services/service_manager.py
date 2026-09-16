from database.db_manager import *
from monitoring.services.http_service import *
from monitoring.services.tcp_service import *

class ServiceManager:
    def __init__(self):
        self.services = {}

    def add_service(self, name:str, protocol:str, host:str, port:int):
        if protocol not in ("http", "tcp"):
            print(f"Unknown protocol '{protocol}' for service {name}, expected 'http' or 'tcp'")
            return 0

        db = get_db_connection()
        try:
            if not db.add_service(name, protocol, host, port):
                print(f"Failed to add {protocol} service {name} {host}:{port}")
                return 0
            service_id = db.get_service_id_by_port(port)
        finally:
            db.close()

        if protocol == "http":
            service = HTTP_Service(service_id)
        else:
            service = TCP_Service(service_id)
        self.services[service_id] = service

        return (service_id, name)

    def update_service(self, service_id, name:str, host:str, port:int):
        if service_id in self.services:
            return self.services[service_id].update(name, host, port)
        db = get_db_connection()
        try:
            return db.update_service(service_id, name, host, port)
        finally:
            db.close()

    def start_service(self, service_id):
        if service_id in self.services:
            return

        db = get_db_connection()
        try:
            info = db.get_service_by_id(service_id)
        finally:
            db.close()

        if info[SERVICE_PROTOCOL] == 'http':
            self.services[service_id] = HTTP_Service(service_id)
        elif info[SERVICE_PROTOCOL] == 'tcp':
            self.services[service_id] = TCP_Service(service_id)

    def stop_service(self, service_id):
        if service_id in self.services:
            self.services[service_id].stop()
            del self.services[service_id]
        else:
            db = get_db_connection()
            try:
                db.change_service_status(service_id, False)
            finally:
                db.close()
    
    def delete_service(self, service_id):
        if service_id in self.services:
            self.services[service_id].delete()
            del self.services[service_id]
        else:
            db = get_db_connection()
            try:
                db.delete_service(service_id)
            finally:
                db.close()

    def start_all(self, force_start=False):
        db = get_db_connection()
        try:
            services = db.get_services()
        finally:
            db.close()

        count = 0
        for info in services:
            service_id = info[SERVICE_ID]
            if service_id in self.services:
                continue
            if info[SERVICE_PROTOCOL] == 'http' and (info[SERVICE_ENABLED] or force_start):
                self.services[service_id] = HTTP_Service(service_id)
                count += 1
            elif info[SERVICE_PROTOCOL] == 'tcp' and (info[SERVICE_ENABLED] or force_start):
                self.services[service_id] = TCP_Service(service_id)
                count += 1
        print("Started", count, "/", len(services), "services monitor")
    
    def stop_all(self):
        for service in self.services.values():
            service.stop()
        self.services = {}
