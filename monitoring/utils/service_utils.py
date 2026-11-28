import psutil
import time

HTTP_TIMEOUT = 5     #Connection timeout
READ_TIMEOUT = 4.05
TIMEOUT = 9
MONITORING_INTERVAL = 10

class ProcessDoesNotExistError(Exception):
    pass

def get_ressource_usage(process:psutil.Process):
    """Retourne l'usage des ressources d'un processus"""
    memory_info = process.memory_info()
    memory = memory_info.rss / (1024*1024)
    start = time.perf_counter()
    io1 = process.io_counters()
    cpu = process.cpu_percent(interval=1) / psutil.cpu_count()
    io2 = process.io_counters()
    
    dt = time.perf_counter() - start

    disk_read = (io2.read_bytes - io1.read_bytes) / dt
    disk_write = (io2.write_bytes - io1.write_bytes) / dt
    
    return{
        'cpu': cpu,
        'memory': memory,
        'disk_read' : disk_read,
        'disk_write' : disk_write
    }

def get_process_by_port(port: int):
    """Retourne l'objet Process qui ecoute sur port"""
    for conn in psutil.net_connections('inet'):
        if conn.laddr.port == port and conn.status == 'LISTEN':
            return psutil.Process(conn.pid)
    return None
