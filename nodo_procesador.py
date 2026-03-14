"""
AudioLit - Nodo Procesador de Texto a MIDI
Implementa algoritmo completo: Tokenización → Cuantificación → Normalización → MIDI
"""
import socket
import threading
import time
import re
import json
import os
from datetime import datetime

try:
    import mido
    from mido import MidiFile, MidiTrack, Message
    MIDO_DISPONIBLE = True
except ImportError:
    MIDO_DISPONIBLE = False
    print("[AVISO] mido no instalado - funcionalidad MIDI limitada")


class AlgoritmoMIDI:
    """
    Algoritmo de conversión Texto → MIDI
    
    Proceso:
    1. Tokenización: Dividir texto en oraciones/palabras
    2. Cuantificación: Calcular valor numérico (longitud, frecuencia, ASCII ponderado)
    3. Normalización: Mapear a rango MIDI [0, 127]
    4. Generación: Crear mensajes MIDI con mido
    """
    
    def __init__(self, min_nota=36, max_nota=96):
        self.min_nota = min_nota  # C2
        self.max_nota = max_nota  # C7
        self.rango_notas = max_nota - min_nota
        
        # Escalas musicales (grados en semitonos desde tónica)
        self.escalas = {
            "mayor": [0, 2, 4, 5, 7, 9, 11],
            "menor": [0, 2, 3, 5, 7, 8, 10],
            "pentatonica": [0, 2, 4, 7, 9],
            "dorica": [0, 2, 3, 5, 7, 9, 10],
            "cromatica": list(range(12))
        }
        self.escala_actual = "pentatonica"
        self.tonica = 48  # C3
    
    def tokenizar_oraciones(self, texto):
        """Divide texto en oraciones"""
        # Normalizar espacios y saltos de línea
        texto = re.sub(r'\s+', ' ', texto)
        # Dividir por puntuación final
        oraciones = re.split(r'(?<=[.!?])\s+', texto)
        # Limpiar y filtrar
        oraciones = [o.strip() for o in oraciones if o.strip() and len(o.strip()) > 5]
        return oraciones
    
    def tokenizar_palabras(self, oracion):
        """Divide oración en palabras"""
        palabras = re.findall(r'\b[a-záéíóúüñ]+\b', oracion.lower())
        return palabras
    
    def cuantificar_oracion(self, oracion):
        """
        Cuantifica una oración combinando múltiples métricas:
        - Longitud promedio de palabras
        - Cantidad de palabras
        - Complejidad sintáctica (comas, conjunciones)
        - Valor ASCII ponderado
        """
        palabras = self.tokenizar_palabras(oracion)
        if not palabras:
            return 64, 64  # Valores medios por defecto
        
        # Métrica 1: Longitud promedio de palabras (indica complejidad léxica)
        long_promedio = sum(len(p) for p in palabras) / len(palabras)
        
        # Métrica 2: Cantidad de palabras (indica extensión)
        num_palabras = len(palabras)
        
        # Métrica 3: Complejidad sintáctica
        num_comas = oracion.count(',')
        num_puntos_coma = oracion.count(';')
        num_dos_puntos = oracion.count(':')
        conjunciones = sum(1 for p in palabras if p in ['y', 'e', 'o', 'u', 'que', 'pero', 'sino', 'aunque', 'porque', 'pues'])
        complejidad = num_comas * 2 + num_puntos_coma * 3 + num_dos_puntos * 2 + conjunciones * 1.5
        
        # Métrica 4: Valor ASCII ponderado (suma de valores ASCII de letras únicas)
        letras_unicas = set(''.join(palabras))
        valor_ascii = sum(ord(c) - ord('a') for c in letras_unicas if 'a' <= c <= 'z')
        
        # Combinar métricas con pesos
        valor_nota = (
            long_promedio * 5 +      # Peso para complejidad léxica
            complejidad * 3 +         # Peso para complejidad sintáctica
            (valor_ascii / 26) * 2    # Normalizado y con peso
        )
        
        # Valor para velocidad (intensidad)
        valor_velocidad = (
            num_palabras * 4 +        # Más palabras = más intensidad
            (long_promedio - 4) * 10  # Palabras más largas = más intensidad
        )
        
        return valor_nota, valor_velocidad
    
    def normalizar(self, valor, v_min, v_max, rango_min=0, rango_max=127):
        """
        Normaliza un valor al rango MIDI [0, 127]
        Fórmula: f(x) = (x - min) * (rango_max - rango_min) / (max - min) + rango_min
        """
        if v_max == v_min:
            return (rango_max + rango_min) // 2
        
        normalizado = (valor - v_min) * (rango_max - rango_min) / (v_max - v_min) + rango_min
        return max(rango_min, min(rango_max, int(normalizado)))
    
    def ajustar_a_escala(self, nota_midi):
        """Ajusta una nota MIDI a la escala musical actual"""
        escala = self.escalas[self.escala_actual]
        octava = (nota_midi - self.tonica) // 12
        grado = (nota_midi - self.tonica) % 12
        
        # Encontrar el grado más cercano en la escala
        grado_ajustado = min(escala, key=lambda x: abs(x - grado))
        
        nota_ajustada = self.tonica + octava * 12 + grado_ajustado
        return max(self.min_nota, min(self.max_nota, nota_ajustada))
    
    def procesar_texto(self, texto, max_oraciones=None, usar_escala=True):
        """
        Procesa texto completo y genera lista de eventos MIDI
        
        Retorna: lista de diccionarios con {nota, velocidad, duracion, texto}
        """
        oraciones = self.tokenizar_oraciones(texto)
        if max_oraciones:
            oraciones = oraciones[:max_oraciones]
        
        if not oraciones:
            return []
        
        # Calcular valores crudos para todas las oraciones
        valores_crudos = [self.cuantificar_oracion(o) for o in oraciones]
        valores_nota = [v[0] for v in valores_crudos]
        valores_vel = [v[1] for v in valores_crudos]
        
        # Obtener mín/máx para normalización
        nota_min, nota_max = min(valores_nota), max(valores_nota)
        vel_min, vel_max = min(valores_vel), max(valores_vel)
        
        # Generar eventos MIDI
        eventos = []
        for i, (oracion, (v_nota, v_vel)) in enumerate(zip(oraciones, valores_crudos)):
            # Normalizar nota al rango MIDI
            nota = self.normalizar(v_nota, nota_min, nota_max, self.min_nota, self.max_nota)
            
            # Ajustar a escala musical si está habilitado
            if usar_escala:
                nota = self.ajustar_a_escala(nota)
            
            # Normalizar velocidad [40, 127] (evitar notas muy suaves)
            velocidad = self.normalizar(v_vel, vel_min, vel_max, 40, 127)
            
            # Duración basada en longitud de oración (0.2 - 1.0 segundos)
            palabras = self.tokenizar_palabras(oracion)
            duracion = min(1.0, max(0.2, len(palabras) * 0.05))
            
            eventos.append({
                "indice": i + 1,
                "nota": nota,
                "velocidad": velocidad,
                "duracion": duracion,
                "texto": oracion[:100],
                "palabras": len(palabras)
            })
        
        return eventos
    
    def generar_archivo_midi(self, eventos, archivo_salida, bpm=120):
        """Genera archivo MIDI a partir de los eventos"""
        if not MIDO_DISPONIBLE:
            print("[ERROR] mido no disponible para generar MIDI")
            return False
        
        mid = MidiFile()
        track = MidiTrack()
        mid.tracks.append(track)
        
        # Tempo
        tempo = mido.bpm2tempo(bpm)
        track.append(mido.MetaMessage('set_tempo', tempo=tempo))
        
        # Nombre de la pista
        track.append(mido.MetaMessage('track_name', name='AudioLit'))
        
        ticks_per_beat = mid.ticks_per_beat
        
        for evento in eventos:
            nota = evento["nota"]
            velocidad = evento["velocidad"]
            duracion_seg = evento["duracion"]
            
            # Convertir duración a ticks
            duracion_ticks = int(duracion_seg * ticks_per_beat * (bpm / 60))
            
            # Note on
            track.append(Message('note_on', note=nota, velocity=velocidad, time=0))
            # Note off
            track.append(Message('note_off', note=nota, velocity=0, time=duracion_ticks))
        
        # Guardar archivo
        os.makedirs(os.path.dirname(archivo_salida) if os.path.dirname(archivo_salida) else '.', exist_ok=True)
        mid.save(archivo_salida)
        return True


class NodoProcesador:
    """
    Nodo procesador que se conecta al servidor y procesa textos
    """
    
    def __init__(self, nombre, host='localhost', port=5000):
        self.nombre = nombre
        self.host = host
        self.port = port
        self.socket = None
        self.conectado = False
        
        # Configuración recibida del monitor
        self.archivo_texto = None
        self.parametros = {}
        self.configurado = False
        
        # Algoritmo MIDI
        self.algoritmo = AlgoritmoMIDI()
        
        # Estado
        self.procesando = False
        self.eventos_generados = []
    
    def conectar(self):
        """Conecta al servidor como nodo procesador"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            
            # Enviar identificación
            self.socket.send(f"NODO|{self.nombre}".encode('utf-8'))
            time.sleep(0.3)
            
            # Recibir confirmación
            respuesta = self.socket.recv(4096).decode('utf-8').strip()
            if respuesta.startswith("BIENVENIDO"):
                partes = respuesta.split("|")
                self.nombre = partes[1] if len(partes) > 1 else self.nombre
                self.conectado = True
                print(f"[{self.nombre}] Conectado al servidor")
                return True
            else:
                print(f"[{self.nombre}] Error en conexión: {respuesta}")
                return False
        
        except Exception as e:
            print(f"[{self.nombre}] Error de conexión: {e}")
            return False
    
    def esperar_configuracion(self):
        """Espera configuración del Monitor"""
        print(f"[{self.nombre}] Esperando configuración del Monitor...")
        
        while self.conectado and not self.configurado:
            try:
                data = self.socket.recv(4096).decode('utf-8').strip()
                if not data:
                    break
                
                for linea in data.split('\n'):
                    linea = linea.strip()
                    if linea.startswith("CONFIG|"):
                        partes = linea.split("|")
                        self.archivo_texto = partes[1] if len(partes) > 1 else None
                        try:
                            self.parametros = json.loads(partes[2]) if len(partes) > 2 else {}
                        except:
                            self.parametros = {}
                        
                        self.configurado = True
                        print(f"[{self.nombre}] Configurado: {self.archivo_texto}")
                        return True
                    
                    elif linea == "INICIAR":
                        if self.configurado:
                            return True
            
            except socket.timeout:
                continue
            except Exception as e:
                print(f"[{self.nombre}] Error esperando config: {e}")
                break
        
        return False
    
    def procesar_y_enviar(self, max_oraciones=100):
        """Procesa el texto configurado y envía eventos al servidor"""
        if not self.archivo_texto:
            print(f"[{self.nombre}] No hay archivo configurado")
            return False
        
        # Cargar texto
        try:
            ruta = self.archivo_texto
            if not os.path.isabs(ruta):
                ruta = os.path.join(os.path.dirname(__file__), ruta)
            
            with open(ruta, 'r', encoding='utf-8') as f:
                texto = f.read()
            print(f"[{self.nombre}] Texto cargado: {len(texto)} caracteres")
        except Exception as e:
            print(f"[{self.nombre}] Error cargando texto: {e}")
            return False
        
        # Configurar escala según parámetros
        escala = self.parametros.get("escala", "pentatonica")
        if escala in self.algoritmo.escalas:
            self.algoritmo.escala_actual = escala
        
        # Procesar texto
        print(f"[{self.nombre}] Procesando texto...")
        self.eventos_generados = self.algoritmo.procesar_texto(texto, max_oraciones=max_oraciones)
        total = len(self.eventos_generados)
        print(f"[{self.nombre}] {total} eventos MIDI generados")
        
        # Generar archivo MIDI
        archivo_midi = f"resultados/midi/{self.nombre.lower()}.mid"
        os.makedirs(os.path.dirname(archivo_midi), exist_ok=True)
        if MIDO_DISPONIBLE:
            self.algoritmo.generar_archivo_midi(self.eventos_generados, archivo_midi)
            print(f"[{self.nombre}] Archivo MIDI guardado: {archivo_midi}")
        
        # Enviar eventos al servidor
        self.procesando = True
        for i, evento in enumerate(self.eventos_generados):
            if not self.conectado:
                break
            
            try:
                # Enviar evento MIDI
                msg_midi = f"MIDI_EVENT|NOTE_ON|{evento['nota']}|{evento['velocidad']}|{evento['texto'][:50]}"
                self.socket.send((msg_midi + "\n").encode('utf-8'))
                
                # Esperar ACK
                try:
                    self.socket.settimeout(5)
                    ack = self.socket.recv(1024)
                except:
                    pass
                
                # Enviar evento_sonado (hito)
                msg_sonado = f"EVENTO_SONADO|{evento['indice']}|{total}|{evento['nota']}|{evento['velocidad']}|{evento['texto'][:30]}"
                self.socket.send((msg_sonado + "\n").encode('utf-8'))
                
                # Pausa para simular "sonido"
                time.sleep(evento['duracion'] * 0.3)
                
                # Reportar progreso cada 10 oraciones
                if (i + 1) % 10 == 0:
                    progreso = int((i + 1) / total * 100)
                    print(f"[{self.nombre}] Progreso: {progreso}% ({i + 1}/{total})")
            
            except Exception as e:
                print(f"[{self.nombre}] Error enviando evento: {e}")
        
        # Notificar completado
        self.socket.send(b"COMPLETADO\n")
        self.procesando = False
        print(f"[{self.nombre}] ✅ Procesamiento completado")
        
        return True
    
    def desconectar(self):
        """Desconecta del servidor"""
        self.conectado = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
    
    def ejecutar(self, modo_espera=True, max_oraciones=100):
        """Ejecuta el nodo (conectar, esperar config, procesar)"""
        if not self.conectar():
            return False
        
        if modo_espera:
            # Esperar configuración del Monitor
            if not self.esperar_configuracion():
                print(f"[{self.nombre}] No se recibió configuración")
                self.desconectar()
                return False
        
        # Esperar señal de inicio
        if modo_espera:
            print(f"[{self.nombre}] Esperando señal de inicio...")
            while self.conectado:
                try:
                    data = self.socket.recv(1024).decode('utf-8').strip()
                    if "INICIAR" in data:
                        break
                except:
                    pass
        
        # Procesar y enviar
        resultado = self.procesar_y_enviar(max_oraciones)
        
        # Mantener conexión un momento
        time.sleep(2)
        self.desconectar()
        
        return resultado


class NodoQuijote(NodoProcesador):
    """Nodo especializado para El Quijote"""
    
    def __init__(self, host='localhost', port=5000):
        super().__init__("NODO_QUIJOTE", host, port)
        self.archivo_texto = "textos/quijote.txt"
        self.algoritmo.escala_actual = "mayor"
        self.algoritmo.tonica = 60  # C4
        self.configurado = True  # Pre-configurado


class NodoMioCid(NodoProcesador):
    """Nodo especializado para Mío Cid"""
    
    def __init__(self, host='localhost', port=5000):
        super().__init__("NODO_MIO_CID", host, port)
        self.archivo_texto = "textos/mio_cid.txt"
        self.algoritmo.escala_actual = "dorica"
        self.algoritmo.tonica = 55  # G3
        self.configurado = True  # Pre-configurado


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Nodo Procesador AudioLit")
    parser.add_argument("--nombre", "-n", default="NODO_GENERICO", help="Nombre del nodo")
    parser.add_argument("--archivo", "-a", help="Archivo de texto a procesar")
    parser.add_argument("--host", default="localhost", help="Host del servidor")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Puerto del servidor")
    parser.add_argument("--max", "-m", type=int, default=100, help="Máximo de oraciones")
    parser.add_argument("--esperar", "-e", action="store_true", help="Esperar configuración del Monitor")
    parser.add_argument("--quijote", "-q", action="store_true", help="Usar configuración El Quijote")
    parser.add_argument("--miocid", "-c", action="store_true", help="Usar configuración Mío Cid")
    
    args = parser.parse_args()
    
    if args.quijote:
        nodo = NodoQuijote(host=args.host, port=args.port)
    elif args.miocid:
        nodo = NodoMioCid(host=args.host, port=args.port)
    else:
        nodo = NodoProcesador(args.nombre, host=args.host, port=args.port)
        if args.archivo:
            nodo.archivo_texto = args.archivo
            nodo.configurado = True
    
    nodo.ejecutar(modo_espera=args.esperar, max_oraciones=args.max)
