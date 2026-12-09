from database.db_manager import *
from monitoring.utils.service_utils import *
from monitoring.utils.alerting import alertUser
from abc import ABC, abstractmethod
from threading import Thread, Event
import time

class BaseService(ABC):
    def __init__(self, service_id:int):
        super().__init__()
        db = get_db_connection()
        try:
            info = db.get_service_by_id(service_id)
            db.change_service_status(service_id, True)
        finally:
            db.close()

        self.name = info[SERVICE_NAME]
        self.protocol = info[SERVICE_PROTOCOL]
        self.host = info[SERVICE_HOST]
        self.port = info[SERVICE_PORT]
        self.stop_event = Event()
        self.process = None
        self.service_id = service_id
        self.thread = None
        self.last_status = None
    
    def check(self):
        database = get_db_connection()
        while True:
            if self.stop_event.is_set():
                database.close()
                return 0

            start = time.perf_counter()
            self.process = get_process_by_port(self.port)

            #Collecte et enregistrement des données
            data = self.protocol_check()
            database.add_history(self.service_id, data)

            #Vérifie si il y a un changement de statut
            is_up = bool(data.get('up'))
            if self.last_status is not None and is_up != self.last_status:
                alertUser(is_up, self.name, self.host, self.port, self.protocol)
            self.last_status = is_up

            end = time.perf_counter()

            self.stop_event.wait(max(0, MONITORING_INTERVAL - (end - start)))

    @abstractmethod
    def protocol_check(self) -> dict:
        pass

    def start(self):
        self.thread = Thread(target=self.check, daemon=True)
        self.thread.start()
    
    def stop(self):
        """Arrête la supervision du service"""
        self.stop_event.set()
        db = get_db_connection()
        try:
            db.change_service_status(self.service_id, False)
        finally:
            db.close()

    def delete(self):
        """Arrêter et supprimer de la BD la supervision de ce service"""
        self.stop_event.set()
        if self.thread is not None and self.thread.is_alive():
            self.thread.join(timeout=TIMEOUT + 2)
        db = get_db_connection()
        try:
            db.delete_service(self.service_id)
        finally:
            db.close()

    def update(self, name, host, port):
        """Mettre à jour les informations du service"""
        db = get_db_connection()
        try:
            success = db.update_service(self.service_id, name, host, port)
        finally:
            db.close()
        if not success:
            return False
        self.name = name
        self.host = host
        self.port = port
        return True