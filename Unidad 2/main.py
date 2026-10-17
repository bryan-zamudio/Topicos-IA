import numpy as np
import pandas as pd
import json
import matplotlib.pyplot as plt
import re

# Leemos los archivos Excel
df_distancias = pd.read_excel('matriz_distancias.xlsx')
df_costos = pd.read_excel('matriz_costos_combustible.xlsx')

dist = df_distancias.values  # Matriz de distancias
costo = df_costos.values  # Matriz de costos de gasolina

centros = list(range(10))  # Las 10 bodegas (0 al 9)
tiendas = list(range(10, 100))  # Las 90 tiendas (10 al 99)

# Asignar cada tienda a la bodega más cercana
rutas = {c: [] for c in centros}
for t in tiendas:
  bodega_cercana = min(centros, key=lambda c: dist[c, t])
  rutas[bodega_cercana].append(t)

rutas_originales = {c: lista.copy() for c, lista in rutas.items()}


# Función para sumar cuánto nos cuesta la gasolina de toda la ruta
def calcular_costo(rutas_dict):
  total = 0
  for c, lista_tiendas in rutas_dict.items():
    if not lista_tiendas:
      continue
    # Ir de la bodega a la primera tienda
    total += costo[c, lista_tiendas[0]]
    # Ir de tienda en tienda
    for i in range(len(lista_tiendas) - 1):
      total += costo[lista_tiendas[i], lista_tiendas[i + 1]]
    # Regresar de la última tienda a la bodega
    total += costo[lista_tiendas[-1], c]
  return total



# Recocido Simulado
T = 500.0  # Temperatura inicial
alpha = 0.98 
costo_actual = calcular_costo(rutas)
mejor_costo = costo_actual
mejores_rutas = {c: lista.copy() for c, lista in rutas.items()}
historial_costo = []
historial_mejor_costo = []

print('SEGUIMIENTO DEL ALGORITMO')
print(f'Parámetros: T0={T:.1f} | enfriamiento={alpha}')
print(f'Costo de partida: ${costo_actual:.2f} MXN')
print()
print(f'{'Paso':>6} {'Térmica':>12} {'Evaluación':>14} {'Récord':>14}')
print('-' * 50)
print(f'{0:6d} {T:12.4f} ${costo_actual:13.2f} ${mejor_costo:13.2f}')

numero_ciclo = 0
while T > 0.1:
  for x in range(50):
    # Elegir una bodega al azar que tenga tiendas
    c = np.random.choice([c for c, t in rutas.items() if len(t) >= 2])
    nueva_ruta = rutas[c].copy()

    # Voltear un pedazo de la ruta
    i, j = sorted(np.random.choice(len(nueva_ruta), size=2, replace=False))
    nueva_ruta[i : j + 1] = reversed(nueva_ruta[i : j + 1])

    # Guardar temporalmente y probar
    rutas_prueba = rutas.copy()
    rutas_prueba[c] = nueva_ruta
    costo_nuevo = calcular_costo(rutas_prueba)

    diferencia = costo_nuevo - costo_actual

    # Si la ruta es mejor (o por suerte de la temperatura T), la aceptamos
    if diferencia < 0 or np.random.rand() < np.exp(-diferencia / T):
      rutas = rutas_prueba
      costo_actual = costo_nuevo

    if costo_actual < mejor_costo:
      mejor_costo = costo_actual
      mejores_rutas = {c: lista.copy() for c, lista in rutas.items()}
    historial_costo.append(costo_actual)
    historial_mejor_costo.append(mejor_costo)

  T *= alpha  # se enfria la temp un poco
  numero_ciclo += 1
  print(f'{numero_ciclo:6d} {T:12.4f} ${costo_actual:13.2f} ${mejor_costo:13.2f}')

def crear_mapa_rutas(rutas_dict, nombre_archivo):
  with open('mapa_geoespacial_actualizado.html', encoding='utf-8') as archivo:
    mapa_base = archivo.read()

  coordenadas = [
    [float(latitud), float(longitud)]
    for latitud, longitud in re.findall(
      r'circleMarker\(\s*\[\s*([0-9.\-]+)\s*,\s*([0-9.\-]+)\s*\]',
      mapa_base,
    )
  ]
  identificador_mapa = re.search(
    r'var\s+(map_[a-f0-9]+)\s*=\s*L\.map',
    mapa_base,
  ).group(1)

  if len(coordenadas) != 100:
    raise ValueError('El mapa base debe contener 100 marcadores.')

  colores = [
    'red', 'blue', 'green', 'purple', 'orange',
    'darkred', 'darkblue', 'darkgreen', 'cadetblue', 'pink',
  ]
  capas = []

  for c, lista_tiendas in rutas_dict.items():
    recorrido = [c] + lista_tiendas + [c]
    puntos = [coordenadas[nodo] for nodo in recorrido]
    capas.append(
      f'''  var capaBodega{c} = L.layerGroup();
  L.polyline({json.dumps(puntos)}, {{
    color: '{colores[c]}',
    weight: 3,
    opacity: 0.8,
  }}).bindTooltip('Ruta de la bodega {c + 1}').addTo(capaBodega{c});
  {f'capaBodega{c}.addTo({identificador_mapa});' if c == 0 else ''}
  capasRutas['Bodega {c + 1}'] = capaBodega{c};'''
    )

  codigo_rutas = '\n'.join(capas)
  script_rutas = f'''<script>
  var capasRutas = {{}};
{codigo_rutas}
  L.control.layers(null, capasRutas, {{collapsed: false}}).addTo({identificador_mapa});
</script>'''
  mapa_final = mapa_base.replace('</html>', f'{script_rutas}\n</html>')

  with open(nombre_archivo, 'w', encoding='utf-8') as archivo:
    archivo.write(mapa_final)


print()
print('RESUMEN DE LA SOLUCIÓN')
print(f'Menor costo registrado: ${mejor_costo:.2f} MXN')
print()
print('RECORRIDOS CONSERVADOS')
for c, lista_tiendas in mejores_rutas.items():
  nombres_ruta = [f'CD-{c + 1:02d}']
  nombres_ruta.extend(f'T-{tienda - 9:02d}' for tienda in lista_tiendas)
  nombres_ruta.append(f'CD-{c + 1:02d}')
  print(f'CD-{c + 1:02d} | {len(lista_tiendas):2d} tiendas | ' + ' > '.join(nombres_ruta))

crear_mapa_rutas(rutas_originales, 'mapa_rutas_originales.html')
crear_mapa_rutas(mejores_rutas, 'mapa_rutas_optimizadas.html')
plt.figure(figsize=(10, 6))
plt.plot(historial_costo, alpha=0.5, label='Costo actual')
plt.plot(historial_mejor_costo, linewidth=2, label='Mejor costo')
plt.xlabel('Intento')
plt.ylabel('Costo total')
plt.title('Evolución del costo durante el recocido simulado')
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig('evolucion_costo.png', dpi=150)
plt.show()
print('Mapas creados: mapa_rutas_originales.html y mapa_rutas_optimizadas.html')
print('Gráfica creada: evolucion_costo.png')
