import calendar
import datetime
import sqlite3
import json

from monitoring.utils.service_utils import MONITORING_INTERVAL

SERVICE_ID = 0
SERVICE_NAME = 1
SERVICE_PROTOCOL = 2
SERVICE_HOST = 3
SERVICE_PORT = 4
SERVICE_ENABLED = 5

HISTORY_ID = 0
HISTORY_SERVICE_ID = 1
HISTORY_CREATED_AT = 2
HISTORY_DATA = 3


class DataBaseManager:
    def __init__(self, name:str = "database.db"):
        self.name = name
        self.conn = sqlite3.connect(name)
        self.cursor = self.conn.cursor()
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self._init()

    def _init(self):
        """Créer les tables si elles ne sont pas encore crée"""
        #Table services
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS services (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                protocol TEXT,
                host TEXT,
                port INTEGER,
                enabled BOOLEAN DEFAULT TRUE,
                UNIQUE (port)   -- 2 services ne peuvent pas avoir le même port
            )
        ''')
        #Table history
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                service_id INTEGER NOT NULL,
                created_at DATETIME DEFAULT (datetime('now', 'localtime')),
                data TEXT,
                FOREIGN KEY (service_id) REFERENCES services(id)
                UNIQUE (service_id, created_at)
            )
        ''')
        #table settings
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                email TEXT
            )
        ''')
        self.cursor.execute('INSERT OR IGNORE INTO settings (id, email) VALUES (1, NULL)')
        self.conn.commit()

    def add_service(self, name:str, protocol:str, host:str, port:int):
        """Ajouter un service, retourne True si le service a ete ajouté, False si elle existe déjà"""
        try:
            self.cursor.execute('INSERT INTO services (name, protocol, host, port) VALUES (?, ?, ?, ?)', (name, protocol, host, port))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            self.conn.commit()
            return False
    
    def delete_service(self, id:int):
        """Supprimer un service"""
        self.cursor.execute('DELETE FROM services WHERE id = ?', (id,))
        self.cursor.execute('DELETE FROM history WHERE service_id = ?', (id,))
        self.conn.commit()

    def update_service(self, id:int, name:str, host:str, port:int):
        """Modifier un service. Retourne True si succes, False si le port est deja pris par un autre service."""
        try:
            self.cursor.execute('UPDATE services SET name = ?, host = ?, port = ? WHERE id = ?', (name, host, port, id))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            self.conn.commit()
            return False
    
    def change_service_status(self, id, status):
        """Marque un service comme arreté ou activé"""
        self.cursor.execute('UPDATE services SET enabled = ? WHERE id = ?', (status, id))
        self.conn.commit()

    def add_history(self, service_id:int, data:dict):
        """Met à jour les données d'un service surveillé"""
        data = json.dumps(data)     #Converti les donneés en string json
        created_at = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')     #Heure locale de la machine
        try:
            self.cursor.execute('INSERT INTO history (service_id, created_at, data) VALUES (?, ?, ?)', (service_id, created_at, data))
        except sqlite3.IntegrityError:
            pass
        self.conn.commit()

    def get_service_by_id(self, id:int) -> tuple:
        """Retourne les information d'un service"""
        service = self.cursor.execute('SELECT * FROM services WHERE id = ?', (id,)).fetchall()[0]
        return service

    def get_service_id_by_port(self, port:int) -> int:
        id = self.cursor.execute('SELECT id FROM services WHERE port = ?', (port,)).fetchall()[0]
        return id[0]

    def get_services(self) -> list[tuple]:
        """Retourne une liste des informations sur tous les services enregistrés"""
        services = self.cursor.execute('SELECT * FROM services').fetchall()
        return services
    
    def get_history_by_id(self, service_id, rows=10) -> list[dict]:
        """Retourne un nombre d'historique d'un service"""
        histories = self.cursor.execute('SELECT * FROM history WHERE service_id = ? ORDER BY id DESC LIMIT ?', (service_id, rows)).fetchall()
        histories_dict = []
        for history in histories:
            histories_dict.append({
                'service_id':history[HISTORY_SERVICE_ID],
                'created_at':history[HISTORY_CREATED_AT],
                'data':json.loads(history[HISTORY_DATA])
            })
        return histories_dict

    def get_history_by_day(self, service_id, days:int = 30) -> list[dict]:
        since = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S')
        rows = self.cursor.execute(
            'SELECT created_at, data FROM history WHERE service_id = ? AND created_at >= ? ORDER BY created_at ASC',
            (service_id, since)
        ).fetchall()

        buckets = {}
        for created_at, data_json in rows:
            day = created_at[:10]  # "YYYY-MM-DD" prefix de "YYYY-MM-DD HH:MM:SS"
            data = json.loads(data_json)
            bucket = buckets.setdefault(day, {
                'total': 0, 'up': 0,
                'cpu_sum': 0.0, 'cpu_n': 0,
                'memory_sum': 0.0, 'memory_n': 0,
                'latency_sum': 0.0, 'latency_n': 0,
            })
            bucket['total'] += 1
            if data.get('up'):
                bucket['up'] += 1
                if 'cpu' in data:
                    bucket['cpu_sum'] += data['cpu']
                    bucket['cpu_n'] += 1
                if 'memory' in data:
                    bucket['memory_sum'] += data['memory']
                    bucket['memory_n'] += 1
                latency = data.get('response_time', data.get('connection_time'))
                if latency is not None:
                    bucket['latency_sum'] += latency
                    bucket['latency_n'] += 1

        result = []
        for day in sorted(buckets.keys()):
            b = buckets[day]
            result.append({
                'date': day,
                'checks': b['total'],
                'uptime_pct': round(100 * b['up'] / b['total'], 1) if b['total'] else 0,
                'avg_cpu': round(b['cpu_sum'] / b['cpu_n'], 2) if b['cpu_n'] else None,
                'avg_memory': round(b['memory_sum'] / b['memory_n'], 1) if b['memory_n'] else None,
                'avg_latency': round(b['latency_sum'] / b['latency_n'], 3) if b['latency_n'] else None,
            })
        return result
    
    @staticmethod
    def _floor_to_granularity(dt, granularity):
        """Ramène `dt` (datetime naïf en heure locale) au début de sa période (heure/jour/semaine/mois)."""
        if granularity == 'hour':
            return dt.replace(minute=0, second=0, microsecond=0)
        if granularity == 'day':
            return dt.replace(hour=0, minute=0, second=0, microsecond=0)
        if granularity == 'week':
            day = dt.replace(hour=0, minute=0, second=0, microsecond=0)
            return day - datetime.timedelta(days=day.weekday())
        if granularity == 'month':
            return dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        raise ValueError(f"unknown granularity '{granularity}'")

    @staticmethod
    def _advance(dt, granularity, steps=1):
        """Avance `dt` d'un nombre de périodes de la granularité donnée."""
        if granularity == 'hour':
            return dt + datetime.timedelta(hours=steps)
        if granularity == 'day':
            return dt + datetime.timedelta(days=steps)
        if granularity == 'week':
            return dt + datetime.timedelta(weeks=steps)
        if granularity == 'month':
            month_index = dt.month - 1 + steps
            year = dt.year + month_index // 12
            month = month_index % 12 + 1
            day = min(dt.day, calendar.monthrange(year, month)[1])
            return dt.replace(year=year, month=month, day=day)
        raise ValueError(f"unknown granularity '{granularity}'")

    @staticmethod
    def _bucket_keys(start, end, granularity):
        keys = []
        if granularity == 'hour':
            step = datetime.timedelta(minutes=1)
            key_fmt, label_fmt = '%Y-%m-%d %H:%M', '%H:%M'
        elif granularity == 'day':
            step = datetime.timedelta(hours=1)
            key_fmt, label_fmt = '%Y-%m-%d %H', '%H:00'
        else:
            step = datetime.timedelta(days=1)
            key_fmt, label_fmt = '%Y-%m-%d', '%b %d'

        t = start
        while t < end:
            keys.append((t.strftime(key_fmt), t.strftime(label_fmt)))
            t += step
        return keys

    
    LIVE_STEP_SECONDS = MONITORING_INTERVAL
    LIVE_SLOTS = 10
    LIVE_WINDOW_SECONDS = LIVE_STEP_SECONDS * LIVE_SLOTS

    def get_history_range(self, service_id, granularity, anchor):
        if granularity == 'live':
            end = anchor.replace(microsecond=0)
            start = end - datetime.timedelta(seconds=self.LIVE_WINDOW_SECONDS)
            start_str = start.strftime('%Y-%m-%d %H:%M:%S')
            end_str = end.strftime('%Y-%m-%d %H:%M:%S')

            rows = self.cursor.execute(
                'SELECT created_at, data FROM history WHERE service_id = ? AND created_at >= ? AND created_at <= ? ORDER BY created_at ASC',
                (service_id, start_str, end_str)
            ).fetchall()

            step = self.LIVE_STEP_SECONDS
            num_slots = self.LIVE_WINDOW_SECONDS // step
            slots = [None] * num_slots

            for created_at, data_json in rows:
                ts = datetime.datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                idx = int((ts - start).total_seconds() // step)
                idx = min(max(idx, 0), num_slots - 1)
                slots[idx] = (created_at, data_json)

            result = []
            for i in range(num_slots):
                slot_time = start + datetime.timedelta(seconds=i * step)
                entry = slots[i]
                if entry is None:
                    result.append({
                        'label': slot_time.strftime('%H:%M:%S'),
                        'checks': 0,
                        'status': 'unknown',
                        'uptime_pct': 0,
                        'avg_cpu': None,
                        'avg_memory': None,
                        'avg_latency': None,
                        'avg_disk_read': None,
                        'avg_disk_write': None,
                        'status_codes': {},
                    })
                    continue

                created_at, data_json = entry
                data = json.loads(data_json)
                up = bool(data.get('up'))
                latency = data.get('response_time', data.get('connection_time'))
                result.append({
                    'label': created_at[11:19],
                    'checks': 1,
                    'status': 'up' if up else 'down',
                    'uptime_pct': 100 if up else 0,
                    'avg_cpu': data.get('cpu') if up else None,
                    'avg_memory': data.get('memory') if up else None,
                    'avg_latency': latency if up else None,
                    'avg_disk_read': data.get('disk_read') if up else None,
                    'avg_disk_write': data.get('disk_write') if up else None,
                    # HTTP services seulement - TCP n'a pas de status code
                    'status_codes': {str(data['status_code']): 1} if 'status_code' in data else {},
                })
            return start, end, result

        start = self._floor_to_granularity(anchor, granularity)
        end = self._advance(start, granularity)

        start_str = start.strftime('%Y-%m-%d %H:%M:%S')
        end_str = end.strftime('%Y-%m-%d %H:%M:%S')

        rows = self.cursor.execute(
            'SELECT created_at, data FROM history WHERE service_id = ? AND created_at >= ? AND created_at < ? ORDER BY created_at ASC',
            (service_id, start_str, end_str)
        ).fetchall()

        if granularity == 'hour':
            key_fn = lambda created_at: created_at[:16]
        elif granularity == 'day':
            key_fn = lambda created_at: created_at[:13]
        else:
            key_fn = lambda created_at: created_at[:10]

        buckets = {}
        for created_at, data_json in rows:
            key = key_fn(created_at)
            data = json.loads(data_json)
            bucket = buckets.setdefault(key, {
                'total': 0, 'up': 0,
                'cpu_sum': 0.0, 'cpu_n': 0,
                'memory_sum': 0.0, 'memory_n': 0,
                'latency_sum': 0.0, 'latency_n': 0,
                'disk_read_sum': 0.0, 'disk_read_n': 0,
                'disk_write_sum': 0.0, 'disk_write_n': 0,
                'status_codes': {},
            })
            bucket['total'] += 1
            
            if 'status_code' in data:
                code = str(data['status_code'])
                bucket['status_codes'][code] = bucket['status_codes'].get(code, 0) + 1
            if data.get('up'):
                bucket['up'] += 1
                if 'cpu' in data:
                    bucket['cpu_sum'] += data['cpu']
                    bucket['cpu_n'] += 1
                if 'memory' in data:
                    bucket['memory_sum'] += data['memory']
                    bucket['memory_n'] += 1
                if 'disk_read' in data:
                    bucket['disk_read_sum'] += data['disk_read']
                    bucket['disk_read_n'] += 1
                if 'disk_write' in data:
                    bucket['disk_write_sum'] += data['disk_write']
                    bucket['disk_write_n'] += 1
                latency = data.get('response_time', data.get('connection_time'))
                if latency is not None:
                    bucket['latency_sum'] += latency
                    bucket['latency_n'] += 1

        result = []
        for key, label in self._bucket_keys(start, end, granularity):
            b = buckets.get(key)
            if not b or b['total'] == 0:
                status = 'unknown'
            elif b['up'] == b['total']:
                status = 'up'
            else:
                status = 'down'

            if b:
                result.append({
                    'label': label,
                    'checks': b['total'],
                    'status': status,
                    'uptime_pct': round(100 * b['up'] / b['total'], 1) if b['total'] else 0,
                    'avg_cpu': round(b['cpu_sum'] / b['cpu_n'], 2) if b['cpu_n'] else None,
                    'avg_memory': round(b['memory_sum'] / b['memory_n'], 1) if b['memory_n'] else None,
                    'avg_latency': round(b['latency_sum'] / b['latency_n'], 3) if b['latency_n'] else None,
                    'avg_disk_read': round(b['disk_read_sum'] / b['disk_read_n'], 1) if b['disk_read_n'] else None,
                    'avg_disk_write': round(b['disk_write_sum'] / b['disk_write_n'], 1) if b['disk_write_n'] else None,
                    'status_codes': b['status_codes'],
                })
            else:
                result.append({
                    'label': label,
                    'checks': 0,
                    'status': status,
                    'uptime_pct': 0,
                    'avg_cpu': None,
                    'avg_memory': None,
                    'avg_latency': None,
                    'avg_disk_read': None,
                    'avg_disk_write': None,
                    'status_codes': {},
                })

        return start, end, result

    def get_settings_email(self):
        """Retourne l'adresse email configurée pour les alertes, ou None si elle n'a pas encore été définie"""
        row = self.cursor.execute('SELECT email FROM settings WHERE id = 1').fetchone()
        return row[0] if row else None

    def update_settings_email(self, email:str):
        """Met à jour l'adresse email utilisée pour les alertes de changement d'état des services"""
        self.cursor.execute('UPDATE settings SET email = ? WHERE id = 1', (email,))
        self.conn.commit()

    def has_history_before(self, service_id, before:str) -> bool:
        """True s'il existe au moins une vérification enregistrée avant `before`
        (utilisé pour savoir si le bouton "précédent" doit rester actif)."""
        row = self.cursor.execute(
            'SELECT 1 FROM history WHERE service_id = ? AND created_at < ? LIMIT 1',
            (service_id, before)
        ).fetchone()
        return row is not None

    def get_history(self):
        """for degugging and tests purposes"""
        histories = self.cursor.execute("SELECT * FROM history").fetchall()
        return histories

    def get_latest_history(self) -> dict:
        """Retourne la dernière historique de tous les services.\nFormat des données:\n
        {service_id:
            {enabled:Boolean,
                created_at:String,
                data:JSON string}}"""
        query = '''
            SELECT h.* FROM history h
            INNER JOIN (
                SELECT service_id, MAX(created_at) AS max_created_at
                FROM history
                GROUP BY service_id
            ) latest
            ON h.service_id = latest.service_id AND h.created_at = latest.max_created_at
        '''
        histories = self.cursor.execute(query).fetchall()
        histories_dict = {}
        for history in histories:
            histories_dict[history[HISTORY_SERVICE_ID]] = {
                'enabled':self._get_service_enable_status(history[HISTORY_SERVICE_ID]),
                'history':{
                'created_at':history[HISTORY_CREATED_AT],
                'data':json.loads(history[HISTORY_DATA])
                }
            }
        return histories_dict
    
    def _get_service_nb(self):
        nb = len(self.cursor.execute("SELECT * FROM services").fetchall())
        return nb
    
    def _get_service_enable_status(self, service_id):
        row = self.cursor.execute("SELECT enabled FROM services WHERE id = ?", (service_id,)).fetchall()[0]
        return bool(row[0])

    def close(self):
        """Ferme la connection à la base de donnée"""
        self.cursor.close()
        self.conn.close()


def get_db_connection(db = "database.db"):
    return DataBaseManager(db)