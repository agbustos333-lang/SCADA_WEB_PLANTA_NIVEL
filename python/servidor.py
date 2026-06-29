from flask import Flask, jsonify
from flask_cors import CORS
import subprocess
import os
import sys
import mysql.connector

app = Flask(__name__)
CORS(app)

def conectar_mysql():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="alexanbi3",
        database="planta_de_nivel",
        port=3306
    )

@app.route("/abrir-hmi")
def abrir_hmi():
    carpeta_actual = os.path.dirname(os.path.abspath(__file__))
    ruta_hmi = os.path.join(carpeta_actual, "hmi.py")
    subprocess.Popen([sys.executable, ruta_hmi], cwd=carpeta_actual)
    return jsonify({"mensaje": "HMI iniciada correctamente"})

@app.route("/api/sensores")
def obtener_sensores():
    conexion = conectar_mysql()
    cursor = conexion.cursor(dictionary=True)

    cursor.execute("SELECT * FROM sensor")
    sensores = cursor.fetchall()

    cursor.close()
    conexion.close()

    return jsonify(sensores)

@app.route("/api/mediciones")
def obtener_mediciones():
    conexion = conectar_mysql()
    cursor = conexion.cursor(dictionary=True)

    cursor.execute("""
        SELECT 
            m.idMedicion,
            m.fecha_hora,
            m.valor,
            s.codigo,
            s.tipo,
            s.unidad
        FROM medicion m
        INNER JOIN sensor s ON m.Sensor_idSensor = s.idSensor
        ORDER BY m.idMedicion DESC
        LIMIT 40
    """)

    mediciones = cursor.fetchall()

    for m in mediciones:
        m["fecha_hora"] = str(m["fecha_hora"])

    cursor.close()
    conexion.close()

    return jsonify(mediciones)

@app.route("/api/actuadores")
def obtener_actuadores():
    conexion = conectar_mysql()
    cursor = conexion.cursor(dictionary=True)

    cursor.execute("SELECT * FROM actuador")
    actuadores = cursor.fetchall()

    cursor.close()
    conexion.close()

    return jsonify(actuadores)

if __name__ == "__main__":
    app.run(debug=True, port=5000)