import csv
import math
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import pyswarms as ps


# CARGA DE DATOS DESDE EL ARCHIVO CSV

# Columnas esperadas: Humedad,Cultivo,Elevacion,Salinidad,Temperatura,Latitud,Longitud
nombre_archivo = "datos_guasave.csv"

lista_humedad = []
lista_cultivo = []
lista_elevacion = []
lista_salinidad = []
lista_temperatura = []
lista_latitud = []
lista_longitud = []

archivo = open(nombre_archivo, mode="r", encoding="utf-8")
lector = csv.reader(archivo)

# Saltamos la primera fila porque son los encabezados
encabezados = next(lector)

for fila in lector:
    if len(fila) > 0:
        humedad_actual = float(fila[0])
        cultivo_actual = fila[1]
        elevacion_actual = float(fila[2])
        salinidad_actual = float(fila[3])
        temperatura_actual = float(fila[4])
        latitud_actual = float(fila[5])
        longitud_actual = float(fila[6])

        lista_humedad.append(humedad_actual)
        lista_cultivo.append(cultivo_actual)
        lista_elevacion.append(elevacion_actual)
        lista_salinidad.append(salinidad_actual)
        lista_temperatura.append(temperatura_actual)
        lista_latitud.append(latitud_actual)
        lista_longitud.append(longitud_actual)

archivo.close()

cantidad_puntos = len(lista_latitud)
print("Total de puntos de cultivo cargados:", cantidad_puntos)


#  SELECCION DE ESCENARIO DEL TERRENO Y CANTIDAD DE SENSORES

print("\n--- SELECCIONA EL ESCENARIO DEL TERRENO ---")
print("1. Normal (datos originales de Guasave)")
print("2. Sequía extrema (humedad reducida a la mitad y +5 grados de calor)")
print("3. Alta salinidad / mal drenaje (salinidad duplicada en zonas bajas)")

opcion_escenario = 0
while opcion_escenario < 1 or opcion_escenario > 3:
    entrada_esc = input("Elige una opción (1, 2 o 3): ")
    if entrada_esc.isdigit():
        opcion_escenario = int(entrada_esc)
    if opcion_escenario < 1 or opcion_escenario > 3:
        print("Opción no válida. Escribe 1, 2 o 3.")

nombre_escenario = "Normal"

# Aplicamos las modificaciones al terreno segun el escenario elegido
if opcion_escenario == 2:
    nombre_escenario = "Sequía Extrema"
    for i in range(cantidad_puntos):
        lista_humedad[i] = lista_humedad[i] * 0.5
        lista_temperatura[i] = lista_temperatura[i] + 5.0
        if lista_temperatura[i] > 40.0:
            lista_temperatura[i] = 40.0

elif opcion_escenario == 3:
    nombre_escenario = "Alta Salinidad"
    for i in range(cantidad_puntos):
        # En zonas bajas (< 25m) el mal drenaje acumula el doble de sal
        if lista_elevacion[i] < 25.0:
            lista_salinidad[i] = lista_salinidad[i] * 2.0
        else:
            lista_salinidad[i] = lista_salinidad[i] * 1.3

        if lista_salinidad[i] > 4.0:
            lista_salinidad[i] = 4.0

# Pedimos al usuario cuantos sensores quiere optimizar (con validacion basica)
numero_sensores = 0
while numero_sensores <= 0 or numero_sensores > 15:
    entrada = input("\nIngresa la cantidad de sensores a ubicar (de 5 a 15): ")
    if entrada.isdigit():
        numero_sensores = int(entrada)
    if numero_sensores <= 0 or numero_sensores > 15:
        print("Por favor ingresa un numero valido entre 5 y 15.")


# CALCULO DE IMPORTANCIA (CRITICIDAD) DE CADA PUNTO DE CULTIVO

# entre mas baja sea la humedad y mas alta la salinidad, elevacion y temperatura,
# mas urgente es poner un sensor cerca de ese punto.

lista_pesos_puntos = []

for i in range(cantidad_puntos):
    # humedad, si hay poca humedad, el riesgo es mayor (se invierte el valro al restar)
    riesgo_humedad = (45.0 - lista_humedad[i]) / 45.0
    if riesgo_humedad < 0:
        riesgo_humedad = 0.0

    # salinidad (valores en la tabla van aprox de 0.5 a 4.0)
    riesgo_salinidad = lista_salinidad[i] / 4.0

    # elevacion (altitudes van de aprox 10 a 50 metros)
    riesgo_elevacion = lista_elevacion[i] / 50.0

    # temperatura (temperaturas van de 20 a 40 grados)
    riesgo_temperatura = (lista_temperatura[i] - 20.0) / 20.0
    if riesgo_temperatura < 0:
        riesgo_temperatura = 0.0

    # En escenarios extremos le damos mas peso a la variable critica correspondiente
    if opcion_escenario == 2:
        riesgo_humedad = riesgo_humedad * 1.5
    elif opcion_escenario == 3:
        riesgo_salinidad = riesgo_salinidad * 1.5

    # Peso extra segun la sensibilidad del cultivo al agua
    tipo = lista_cultivo[i]
    peso_cultivo = 1.0
    if tipo == "Tomate":
        peso_cultivo = 1.3
    elif tipo == "Chile":
        peso_cultivo = 1.2
    elif tipo == "Maíz" or tipo == "Maiz":
        peso_cultivo = 1.0

    # sumamos los riesgos y multiplicamos por la importancia del cultivo
    suma_riesgos = riesgo_humedad + riesgo_salinidad + riesgo_elevacion + riesgo_temperatura
    importancia_final = suma_riesgos * peso_cultivo
    lista_pesos_puntos.append(importancia_final)


# PARAMETROS DEL PROBLEMA Y LIMITES GEOGRAFICOS

# radio de alcance de cada sensor en grados geoespaciales (~1.5 km aprox)
radio_cobertura = 0.015

# distancia minima permitida entre dos sensores para que no se amontonen
distancia_minima_sensores = 0.012

#encontramos los limites geograficos del terreno
lat_min = lista_latitud[0]
lat_max = lista_latitud[0]
lon_min = lista_longitud[0]
lon_max = lista_longitud[0]

for i in range(cantidad_puntos):
    if lista_latitud[i] < lat_min:
        lat_min = lista_latitud[i]
    if lista_latitud[i] > lat_max:
        lat_max = lista_latitud[i]
    if lista_longitud[i] < lon_min:
        lon_min = lista_longitud[i]
    if lista_longitud[i] > lon_max:
        lon_max = lista_longitud[i]

# Creamos los arreglos de limites inferiores y superiores para PySwarms
# Cada sensor tiene 2 coordenadas (latitud, longitud), asi que son 2 * numero_sensores dimensiones
limites_inferiores = []
limites_superiores = []

for s in range(numero_sensores):
    limites_inferiores.append(lat_min)
    limites_inferiores.append(lon_min)
    limites_superiores.append(lat_max)
    limites_superiores.append(lon_max)

limites_pyswarms = (np.array(limites_inferiores), np.array(limites_superiores))


# FUNCION OBJETIVO (FITNESS) PARA EL ALGORITMO PSO

# PySwarms siempre MINIMIZA la funcion objetivo.
# Por esto, entre mejor sea la ubicacion de los sensores, mas negativo sera el costo.

def evaluar_enjambre(matriz_particulas):
    cantidad_particulas = matriz_particulas.shape[0]
    lista_costos = []

    # Recorremos cada particula (cada propuesta de ubicacion de los N sensores)
    for p in range(cantidad_particulas):
        particula_actual = matriz_particulas[p]

        # separamos las coordenadas de los sensores de la particula para más facilidad en calculos
        sensores_lat = []
        sensores_lon = []
        for s in range(numero_sensores):
            indice_lat = s * 2
            indice_lon = s * 2 + 1
            sensores_lat.append(particula_actual[indice_lat])
            sensores_lon.append(particula_actual[indice_lon])

        # paso 1: Calcular cuantos puntos quedan cubiertos por al menos un sensor
        puntaje_cobertura = 0.0

        for i in range(cantidad_puntos):
            punto_lat = lista_latitud[i]
            punto_lon = lista_longitud[i]
            esta_cubierto = False

            # revisamos si alguno de los sensores alcanza este punto
            for s in range(numero_sensores):
                dif_lat = punto_lat - sensores_lat[s]
                dif_lon = punto_lon - sensores_lon[s]
                # pitagorazo para medir la distancia del sensor al punto
                distancia = math.sqrt((dif_lat * dif_lat) + (dif_lon * dif_lon))

                if distancia <= radio_cobertura:
                    esta_cubierto = True

            if esta_cubierto == True:
                puntaje_cobertura = puntaje_cobertura + lista_pesos_puntos[i]

        # paso 2: Penalizar si dos sensores estan demasiado cerca entre si
        penalizacion = 0.0
        for s1 in range(numero_sensores):
            for s2 in range(s1 + 1, numero_sensores):
                dif_lat = sensores_lat[s1] - sensores_lat[s2]
                dif_lon = sensores_lon[s1] - sensores_lon[s2]
                dist_entre_sensores = math.sqrt((dif_lat * dif_lat) + (dif_lon * dif_lon))

                if dist_entre_sensores < distancia_minima_sensores:
                    diferencia = distancia_minima_sensores - dist_entre_sensores
                    # multiplicamos por 500 para compensar el número pequeño
                    penalizacion = penalizacion + (diferencia * 500.0)

        # ya que PySwarm minimiza, restamos la cobertura y sumamos la penalizacion
        costo_particula = -puntaje_cobertura + penalizacion
        lista_costos.append(costo_particula)

    return np.array(lista_costos)

# EJECUCION DEL ALGORITMO PSO CON PYSWARMS

dimensiones = numero_sensores * 2
cantidad_particulas = 40
iteraciones = 120

# hiperparametros estandar de PSO: c1 (cognitivo), c2 (social), w (inercia)
opciones_pso = {"c1": 1.5, "c2": 1.5, "w": 0.7}
# para que no brinque de un extremo a otro
limites_velocidad = (-0.01, 0.01)

optimizador = ps.single.GlobalBestPSO(
    n_particles=cantidad_particulas,
    dimensions=dimensiones,
    options=opciones_pso,
    bounds=limites_pyswarms,
    velocity_clamp=limites_velocidad
)

print("\nEjecutando optimizacion PSO para escenario [" + nombre_escenario + "], por favor espera...")
mejor_costo, mejores_posiciones = optimizador.optimize(evaluar_enjambre, iters=iteraciones)


# RESULTADOS PSO VS DISTRIBUCION EN CUADRICULA (LINEA BASE)

sensores_optimos_lat = []
sensores_optimos_lon = []

print("\n--- COORDENADAS OPTIMAS PARA LOS SENSORES (PSO - " + nombre_escenario.upper() + ") ---")
for s in range(numero_sensores):
    lat_s = mejores_posiciones[s * 2]
    lon_s = mejores_posiciones[s * 2 + 1]
    sensores_optimos_lat.append(lat_s)
    sensores_optimos_lon.append(lon_s)
    print("Sensor", s + 1, "-> Latitud:", round(lat_s, 6), "| Longitud:", round(lon_s, 6))

puntos_cubiertos_pso = 0
for i in range(cantidad_puntos):
    cubierto = False
    for s in range(numero_sensores):
        d_lat = lista_latitud[i] - sensores_optimos_lat[s]
        d_lon = lista_longitud[i] - sensores_optimos_lon[s]
        dist = math.sqrt((d_lat * d_lat) + (d_lon * d_lon))
        if dist <= radio_cobertura:
            cubierto = True
    if cubierto == True:
        puntos_cubiertos_pso = puntos_cubiertos_pso + 1

porcentaje_cobertura_pso = (puntos_cubiertos_pso / cantidad_puntos) * 100.0

# Generamos una cuadricula uniforme con la misma cantidad de sensores para comparar
columnas = int(math.ceil(math.sqrt(numero_sensores)))
filas = int(math.ceil(numero_sensores / columnas))

paso_lat = (lat_max - lat_min) / (filas + 1)
paso_lon = (lon_max - lon_min) / (columnas + 1)

cuadricula_lat = []
cuadricula_lon = []
vector_cuadricula = []

contador_grid = 0
for f in range(filas):
    for c in range(columnas):
        if contador_grid < numero_sensores:
            lat_g = lat_min + paso_lat * (f + 1)
            lon_g = lon_min + paso_lon * (c + 1)
            cuadricula_lat.append(lat_g)
            cuadricula_lon.append(lon_g)
            vector_cuadricula.append(lat_g)
            vector_cuadricula.append(lon_g)
            contador_grid = contador_grid + 1

# Evaluamos la cuadricula con la misma funcion objetivo del PSO
matriz_prueba_grid = np.array([vector_cuadricula])
costo_grid = evaluar_enjambre(matriz_prueba_grid)[0]

puntos_cubiertos_grid = 0
for i in range(cantidad_puntos):
    cubierto = False
    for s in range(numero_sensores):
        d_lat = lista_latitud[i] - cuadricula_lat[s]
        d_lon = lista_longitud[i] - cuadricula_lon[s]
        dist = math.sqrt((d_lat * d_lat) + (d_lon * d_lon))
        if dist <= radio_cobertura:
            cubierto = True
    if cubierto == True:
        puntos_cubiertos_grid = puntos_cubiertos_grid + 1

porcentaje_cobertura_grid = (puntos_cubiertos_grid / cantidad_puntos) * 100.0

print("\n========================================================")
print("COMPARATIVA DE EFICIENCIA - ESCENARIO:", nombre_escenario.upper())
print("========================================================")
print("1. Distribución en Cuadrícula Uniforme:")
print("   - Parcelas cubiertas:", puntos_cubiertos_grid, "de", cantidad_puntos, "(" + str(round(porcentaje_cobertura_grid, 2)) + "%)")
print("   - Costo Fitness:", round(costo_grid, 2))
print("\n2. Optimización por Enjambre de Partículas (PSO):")
print("   - Parcelas cubiertas:", puntos_cubiertos_pso, "de", cantidad_puntos, "(" + str(round(porcentaje_cobertura_pso, 2)) + "%)")
print("   - Costo Fitness:", round(mejor_costo, 2))
print("========================================================")


# GRAFICAS DE RESULTADOS (MAPA COMPARATIVO Y CONVERGENCIA)

lat_maiz = []
lon_maiz = []
lat_chile = []
lon_chile = []
lat_tomate = []
lon_tomate = []

for i in range(cantidad_puntos):
    if lista_cultivo[i] == "Maíz" or lista_cultivo[i] == "Maiz":
        lat_maiz.append(lista_latitud[i])
        lon_maiz.append(lista_longitud[i])
    elif lista_cultivo[i] == "Chile":
        lat_chile.append(lista_latitud[i])
        lon_chile.append(lista_longitud[i])
    elif lista_cultivo[i] == "Tomate":
        lat_tomate.append(lista_latitud[i])
        lon_tomate.append(lista_longitud[i])

# Grafica 1: Comparacion lado a lado entre Cuadricula y PSO
figura, ejes = plt.subplots(1, 2, figsize=(15, 6))

# Subgrafica izquierda: Cuadricula Uniforme
ejes[0].scatter(lon_maiz, lat_maiz, color="red", label="Maíz", s=30)
ejes[0].scatter(lon_chile, lat_chile, color="blue", label="Chile", s=30)
ejes[0].scatter(lon_tomate, lat_tomate, color="green", label="Tomate", s=30)

for s in range(numero_sensores):
    etiqueta = ""
    if s == 0:
        etiqueta = "Sensor Cuadrícula"
    ejes[0].scatter(cuadricula_lon[s], cuadricula_lat[s], color="black", marker="^", s=110, label=etiqueta)
    circulo_g = plt.Circle((cuadricula_lon[s], cuadricula_lat[s]), radio_cobertura, color="gray", alpha=0.2)
    ejes[0].add_patch(circulo_g)

ejes[0].set_title("Cuadrícula [" + nombre_escenario + "] (" + str(round(porcentaje_cobertura_grid, 1)) + "% cobertura)")
ejes[0].set_xlabel("Longitud")
ejes[0].set_ylabel("Latitud")
ejes[0].legend(loc="lower right")
ejes[0].grid(True)

# Subgrafica derecha: Optimizacion PSO
ejes[1].scatter(lon_maiz, lat_maiz, color="red", label="Maíz", s=30)
ejes[1].scatter(lon_chile, lat_chile, color="blue", label="Chile", s=30)
ejes[1].scatter(lon_tomate, lat_tomate, color="green", label="Tomate", s=30)

for s in range(numero_sensores):
    etiqueta = ""
    if s == 0:
        etiqueta = "Sensor Óptimo (PSO)"
    ejes[1].scatter(sensores_optimos_lon[s], sensores_optimos_lat[s], color="black", marker="X", s=110, label=etiqueta)
    circulo_p = plt.Circle((sensores_optimos_lon[s], sensores_optimos_lat[s]), radio_cobertura, color="orange", alpha=0.2)
    ejes[1].add_patch(circulo_p)

ejes[1].set_title("PSO [" + nombre_escenario + "] (" + str(round(porcentaje_cobertura_pso, 1)) + "% cobertura)")
ejes[1].set_xlabel("Longitud")
ejes[1].set_ylabel("Latitud")
ejes[1].legend(loc="lower right")
ejes[1].grid(True)

plt.tight_layout()
plt.show()

# Grafica 2: Relieve del terreno interpolado a partir de la elevacion
triangulacion = mtri.Triangulation(lista_longitud, lista_latitud)
niveles_elevacion = np.linspace(min(lista_elevacion), max(lista_elevacion), 15)
figura_relieve, eje_relieve = plt.subplots(figsize=(9, 7))
relieve = eje_relieve.tricontourf(
    triangulacion,
    lista_elevacion,
    levels=niveles_elevacion,
    cmap="terrain"
)
eje_relieve.tricontour(
    triangulacion,
    lista_elevacion,
    levels=niveles_elevacion,
    colors="black",
    linewidths=0.4,
    alpha=0.5
)
eje_relieve.scatter(
    lista_longitud,
    lista_latitud,
    c=lista_elevacion,
    cmap="terrain",
    edgecolors="black",
    s=24,
    label="Puntos de muestreo"
)
eje_relieve.scatter(
    sensores_optimos_lon,
    sensores_optimos_lat,
    color="magenta",
    marker="X",
    s=110,
    label="Sensores óptimos (PSO)"
)
figura_relieve.colorbar(relieve, ax=eje_relieve, label="Elevación (m)")
eje_relieve.set_title("Relieve del terreno [" + nombre_escenario + "]")
eje_relieve.set_xlabel("Longitud")
eje_relieve.set_ylabel("Latitud")
eje_relieve.legend(loc="lower right")
eje_relieve.grid(True)
plt.tight_layout()
plt.ticklabel_format(useOffset=False)
plt.show()

# Grafica 3: Curva de convergencia del algoritmo
plt.figure(figsize=(8, 4))
plt.plot(optimizador.cost_history, color="purple")
plt.title("Convergencia del Algoritmo PSO - Escenario: " + nombre_escenario)
plt.xlabel("Iteraciones")
plt.ylabel("Costo (Fitness)")
plt.grid(True)
plt.show()