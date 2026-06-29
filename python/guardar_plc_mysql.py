from pycomm3 import SLCDriver
import mysql.connector
from datetime import datetime
import time

PLC_IP = "192.168.1.30"

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "alexanbi3",
    "database": "planta_de_nivel",
    "port": 3306
}

SENSORES = [
    {"tag": "N7:1", "id": 1},   # Nivel ultrasónico mm
    {"tag": "I:0/1", "id": 2},  # SW1
    {"tag": "I:0/0", "id": 3},  # SW2
    {"tag": "N7:6", "id": 4}    # Presión Pa
]

def convertir_valor(valor):
    if isinstance(valor, bool):
        return 1 if valor else 0
    return float(valor)

def guardar_medicion(cursor, fecha_hora, valor, sensor_id):
    sql = """
    INSERT INTO medicion (fecha_hora, valor, Sensor_idSensor)
    VALUES (%s, %s, %s)
    """
    cursor.execute(sql, (fecha_hora, valor, sensor_id))

def main():
    conexion = mysql.connector.connect(**DB_CONFIG)
    cursor = conexion.cursor()

    print("Conectado a MySQL.")
    print("Conectando al PLC...")

    with SLCDriver(PLC_IP) as plc:
        print("Conectado al PLC MicroLogix 1100.")
        print("Guardando mediciones cada 5 segundos...\n")

        while True:
            fecha_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            for sensor in SENSORES:
                lectura = plc.read(sensor["tag"])

                if lectura.value is not None:
                    valor = convertir_valor(lectura.value)
                    guardar_medicion(cursor, fecha_hora, valor, sensor["id"])

                    print(
                        fecha_hora,
                        "|", sensor["tag"],
                        "| valor:", valor,
                        "| Sensor_id:", sensor["id"]
                    )

            conexion.commit()
            print("-----------------------------")
            time.sleep(5)

if __name__ == "__main__":
    main()