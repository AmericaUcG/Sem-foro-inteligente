# -*- coding: utf-8 -*-
"""
Created on Sat May  4 23:07:48 2024

@author: puchu
"""

import numpy as np
import datetime
from datetime import timedelta
import cv2
from ultralytics import YOLO
from collections import deque
import serial 
from deep_sort_realtime.deep_sort.deep_sort.tracker import Tracker
from deep_sort_realtime.deep_sort.deep_sort import nn_matching
from deep_sort_realtime.deep_sort.deep_sort.detection import Detection
from deep_sort_realtime.deep_sort.tools import generate_detections as gdet 

# definir parámetros básicos
conf_threshold = 0.5
max_cosine_distance = 0.4
nn_budget = None
points = [deque(maxlen=32) for _ in range(1000)] # lista de "deques" para almacenar puntos
cadena ="";


# Inicializa la conexión serial con el puerto donde está conectado tu Arduino y a la velocidad de transmisión correcta
arduino = serial.Serial('COM5', 115200)


# Define un diccionario para guardar los ID de los autos en cada espacio
space_vehicles = {i: set() for i in range(1, 7)}

# Initializa la captura del vídeo
video_cap = cv2.VideoCapture(0)
video_qr= cv2.VideoCapture(1)

# Crea el objeto detector QRCode
detector = cv2.QRCodeDetector()
# Inicializa el modelo de YOLO con uno por defecto
model = YOLO("yolov8s.pt")

# Inicia temporizador para la comparación
inicio = datetime.datetime.now()

# Inicia temporizador para la comparación
start_time = datetime.datetime.now()

# Inicia temporizador para los semáforos
semTiempo = datetime.datetime.now()
#Inicia los semáforos. 1 es para qr, 2 es para IA
primera = "<S,1,G>"
segunda = "<S,2,R>"
arduino.write(primera.encode())
arduino.write(segunda.encode())

#Cadenas de señal amarilla
amarillo2 = "<S,2,Y>"
amarillo1 = "<S,1,Y>"

#cuentas
semaforo1 = 0
semaforo2= 0
# Initializa el rastreador de deep Sort
model_filename = "config/mars-small128.pb"
encoder = gdet.create_box_encoder(model_filename, batch_size=1)
metric = nn_matching.NearestNeighborDistanceMetric(
    "cosine", max_cosine_distance, nn_budget)
tracker = Tracker(metric)

#Carga el archivo COCO con los nombres del modelo que fue entrenado
classes_path = "config/coco.names"
with open(classes_path, "r") as f:
    class_names = f.read().strip().split("\n")

# crea una lista de colores aleatorios para cada clase
np.random.seed(42)  # para obtener los mismos colores
colors = np.random.randint(0, 255, size=(len(class_names), 3))  # (80, 3)

#Se definen algunos parámetros para conteos y comparaciones

qr_count = 0
qr_values = []
car_count = 0  # Variable para contar los carros
detected_qrs = set()
detected_cars = set()
def avanceIA(qr_valuesS, qr_countS):
    qr_totales = ['1','2','6','7']
    print(qr_valuesS)
    qr_IA = [valor for valor in qr_totales if valor not in qr_valuesS]
    print("LOS QR NO REGISTRADOS SON:")
    for qr in qr_IA:
        cadena = f"<F,{qr},120>"
        arduino.write(cadena.encode())
        print(qr)
    # Espera 2 segundos antes de enviar las siguientes dos cadenas
    tiempo_espera = timedelta(seconds=2)
    tiempo_inicial = datetime.datetime.now()
    while datetime.datetime.now() - tiempo_inicial < tiempo_espera:
        pass
    for qr in qr_IA:
        cadena = f"<F,{qr},0>"
        arduino.write(cadena.encode())     

def avanceQR(qr_values):
    for qr_value in qr_values:
        cadena = f"<F,{qr_value},120>"
        arduino.write(cadena.encode())
    # Espera 2 segundos antes de enviar las siguientes dos cadenas
    tiempo_espera = timedelta(seconds=2)
    tiempo_inicial = datetime.datetime.now()
    while datetime.datetime.now() - tiempo_inicial < tiempo_espera:
        pass
    for qr_value in qr_values:
        cadenaa = f"<F,{qr_value},0>"
        arduino.write(cadenaa.encode())
def cambio(): 
    arduino.write(amarillo1.encode())
    arduino.write(amarillo2.encode())
    print("Señal amarilla enviada a ambos lados.")
        # Espera 3 segundos antes de enviar las siguientes dos cadenas
    tiempo_espera = timedelta(seconds=3)
    tiempo_inicial = datetime.datetime.now()  
    while datetime.datetime.now() - tiempo_inicial < tiempo_espera:
        pass
def diezseg():
    print("Esperando 10 segundos...")
    tiempo_espera = timedelta(seconds=10)
    tiempo_inicial = datetime.datetime.now()
    while datetime.datetime.now() - tiempo_inicial < tiempo_espera:
        pass
    
def controlador(semTiempo, qr_count, car_count, tiempo_total):
    global primera, segunda, qr_values, qr_totales
    if qr_count < car_count:
        if primera == "<S,1,G>":
            primera = "<S,1,R>"
            segunda = "<S,2,G>"
            print("QR sem prendido. Hay más carros que QR.")
            diezseg()
            cambio()
            arduino.write(primera.encode())
            arduino.write(segunda.encode())
            semTiempo = datetime.datetime.now()
            print("IA prendido")
            avanceIA(qr_values, qr_count)
        else: 
            print("IA sem prendido. Hay más carros que QR.")
            avanceIA(qr_values, qr_count)
            semTiempo = datetime.datetime.now()
    elif qr_count > car_count:
        print("Hay más QR.")
        if primera == "<S,1,G>":
            avanceQR(qr_values)
            semTiempo = datetime.datetime.now()
        else:
            primera = "<S,1,G>"
            segunda = "<S,2,R>"
            print("QR sem prendido. Hay más carros que QR.")
            diezseg()
            cambio()
            arduino.write(primera.encode())
            arduino.write(segunda.encode())
            print("QR prendido")
            avanceQR(qr_values)
            semTiempo = datetime.datetime.now()
            
    else:
        print("Igual cantidad de carros y QR.")
        # Verifica si han pasado 90 segundos desde el último cambio
        if tiempo_total >= 90:
            print("Sigue igual después de 90 segundos. Realizando cambio...")
            if primera == "<S,1,R>":
                cambio()
                primera = "<S,1,G>"
                segunda = "<S,2,R>"
                arduino.write(primera.encode())
                arduino.write(segunda.encode())
                semTiempo = datetime.datetime.now()
                avanceQR(qr_values)
                print("Señal cambiada.")
            else:
                print("Sigue igual después de 90 segundos. Realizando cambio...")
                cambio()
                segunda = "<S,2,G>"
                primera = "<S,1,R>"
                arduino.write(primera.encode())
                arduino.write(segunda.encode())
                semTiempo = datetime.datetime.now()
                avanceIA(qr_values, qr_count)
                print("Señal cambiada.")
            
    
while True:
    # Captura de video de la cámara secundaria para QR
    ret1, frame1 = video_qr.read()
    # Captura de video de la cámara principal para carros
    ret, frame = video_cap.read()
    # Verifica si han pasado 30 segundos desde el último temporizador
    current_time = datetime.datetime.now()
    elapsed_time = (current_time - start_time).total_seconds()
    tiempo_total = (current_time - inicio).total_seconds()
    # Muestra el temporizador en la esquina superior izquierda de ambas ventanas
    timer_text = f"Tiempo: {int(elapsed_time)}s"

    if ret1:
        # Detecta y decodifica códigos QR en frame1
        data, bbox, _ = detector.detectAndDecode(frame1)
        
       
        if data:
            # Verifica si el código QR ya ha sido detectado
            if data not in detected_qrs:
                print("QR Code detected: ", data)
                qr_count += 1  # Incrementa el contador de códigos QR
                qr_values.append(data)  # Agrega el valor QR a la lista
                detected_qrs.add(data)  # Marca el código QR como detectado
            
        # Muestra la cantidad de QRs detectados en la ventana
        cv2.putText(frame1, f"QRs: {qr_count}", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # Muestra la ventana de la cámara secundaria
        cv2.imshow("Contador QR", frame1)
        cv2.putText(frame1, timer_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)

    if ret:
        # run the YOLO model on the frame
        results = model(frame)
        
        # loop over the results
        for result in results:
            # initialize the list of bounding boxes, confidences, and class IDs
            bboxes = []
            confidences = []
            class_ids = []
        
            # loop over the detections
            for data in result.boxes.data.tolist():
                x1, y1, x2, y2, confidence, class_id = data
                x = int(x1)
                y = int(y1)
                w = int(x2) - int(x1)
                h = int(y2) - int(y1)
                class_id = int(class_id)
        
                # filter out weak predictions by ensuring the confidence is
                # greater than the minimum confidence
                if confidence > conf_threshold:
                    bboxes.append([x, y, w, h])
                    confidences.append(confidence)
                    class_ids.append(class_id)
                    # cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                    
        ############################################################
        ### Track the objects in the frame using DeepSort        ###
        ############################################################
        
        # get the names of the detected objects
        names = [class_names[class_id] for class_id in class_ids]
        # get the features of the detected objects
        features = encoder(frame, bboxes)
        
        # convert the detections to deep sort format
        dets = []
        for bbox, conf, class_name, feature in zip(bboxes, confidences, names, features):
            dets.append(Detection(bbox, conf, class_name, feature))
            
        # run the tracker on the detections
        tracker.predict()
        tracker.update(dets)
        
        for track in tracker.tracks:
            if not track.is_confirmed() or track.time_since_update > 1:
                continue
            # get the bouqnding box of the object, the name
            # of the object, and the track id
            bbox = track.to_tlbr()        
            track_id = track.track_id
            # Verifica si el carro ya ha sido detectado
            if track.is_confirmed() and track.get_class() == "car":
                car_id = track.track_id
                if car_id not in detected_cars:
                    car_count += 1
                    detected_cars.add(car_id)
            
            class_name = track.get_class()
            # convert the bounding box to integers CONSUME MUCHOS FPS
            x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
            center_x = int((bbox[0] + bbox[2]) / 2)
            center_y = int((bbox[1] + bbox[3]) / 2)

            
            # get the color associated with the class name
            class_id = class_names.index(class_name)
            color = colors[class_id]
            B, G, R = int(color[0]), int(color[1]), int(color[2])

            # draw the bounding box of the object, the name
            # of the predicted object, and the track id
            text = str(track_id) + " - " + class_name
            cv2.rectangle(frame, (x1, y1), (x2, y2), (B, G, R), 3)
            cv2.rectangle(frame, (x1 - 1, y1 - 20),
                          (x1 + len(text) * 12, y1), (B, G, R), -1)
            cv2.putText(frame, text, (x1 + 5, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2) 
            
        # Muestra la cantidad de carros detectados en la ventana
        cv2.putText(frame, f"Carros: {car_count}", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        cv2.putText(frame, timer_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        # Muestra la ventana de la cámara principal
        cv2.imshow("Contador Carros", frame)
    print("tiempo total: ",tiempo_total)
    if elapsed_time >= 30:
        controlador(semTiempo, qr_count, car_count, tiempo_total)
        qr_count = 0
        car_count = 0
        detected_qrs.clear()
        detected_cars.clear()
        qr_values.clear()
        start_time = current_time
    if tiempo_total >= 100:
        inicio = current_time
        start_time = current_time
    # Salir del bucle si se presiona la tecla "q"
    if cv2.waitKey(1) == ord("q"):
        
        break

# Liberar los recursos de video, cerrar las ventanas y el puerto
arduino.close()
video_cap.release()
video_qr.release()
cv2.destroyAllWindows()