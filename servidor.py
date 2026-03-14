"""
AudioLit - Servidor TCP/IP Principal
Maneja: Chat bidireccional, Mensajes privados, Nodos MIDI, Monitor, Juego Trivia
"""
import socket
import threading
import time
import json
import random
from datetime import datetime
from collections import defaultdict

try:
    import mido
    MIDO_DISPONIBLE = True
except ImportError:
    MIDO_DISPONIBLE = False
    print("[AVISO] mido no instalado - modo simulación MIDI")


class ServidorAudioLit:
    def __init__(self, host='0.0.0.0', port=5000):
        self.host = host
        self.port = port
        self.lock = threading.Lock()
        
        # Gestión de clientes conectados
        self.clientes = {}  # {socket: {"nombre": str, "tipo": str, "direccion": tuple}}
        self.nombres_en_uso = set()
        
        # Monitor/Orquestador
        self.monitor_socket = None
        self.monitor_nombre = None
        
        # Nodos procesadores
        self.nodos = {}  # {nombre_nodo: {"socket": socket, "estado": str, "archivo": str}}
        
        # Chat - historial de mensajes
        self.historial_chat = []
        self.max_historial = 100
        
        # Juego Trivia
        self.juego_activo = False
        self.jugadores = {}  # {nombre: puntuacion}
        self.pregunta_actual = None
        self.respuestas_recibidas = {}
        self.ronda_actual = 0
        self.total_rondas = 10
        
        # Preguntas de trivia sobre El Quijote y Mío Cid
        self.preguntas_trivia = self._cargar_preguntas()
        
        # MIDI
        self.outport = None
        if MIDO_DISPONIBLE:
            try:
                ports = mido.get_output_names()
                if ports:
                    self.outport = mido.open_output(ports[0])
                    print(f"[MIDI] Puerto abierto: {ports[0]}")
            except Exception as e:
                print(f"[MIDI] No disponible: {e}")
        
        # Eventos para API/WebSocket
        self.eventos = []
        self.max_eventos = 500
        self.eventos_lock = threading.Lock()
        
        # Log
        self._init_log()
    
    def _init_log(self):
        """Inicializa archivo de log"""
        import os
        os.makedirs('resultados/logs', exist_ok=True)
        self.log_file = open('resultados/logs/servidor_log.txt', 'w', encoding='utf-8')
    
    def _cargar_preguntas(self):
        """Preguntas de trivia sobre El Quijote y Mío Cid"""
        return [
            # El Quijote
            {"pregunta": "¿Cuál es el nombre real de Don Quijote?", 
             "opciones": ["A) Alonso Quijano", "B) Sancho Panza", "C) Dulcinea", "D) Rocinante"],
             "correcta": "A", "obra": "El Quijote"},
            {"pregunta": "¿Cómo se llama el escudero de Don Quijote?",
             "opciones": ["A) Rocinante", "B) Sancho Panza", "C) Cide Hamete", "D) Sansón Carrasco"],
             "correcta": "B", "obra": "El Quijote"},
            {"pregunta": "¿Cuál es el nombre del caballo de Don Quijote?",
             "opciones": ["A) Babieca", "B) Bucéfalo", "C) Rocinante", "D) Clavileño"],
             "correcta": "C", "obra": "El Quijote"},
            {"pregunta": "¿En qué región de España vivía Don Quijote?",
             "opciones": ["A) Andalucía", "B) Cataluña", "C) La Mancha", "D) Galicia"],
             "correcta": "C", "obra": "El Quijote"},
            {"pregunta": "¿Quién escribió Don Quijote de la Mancha?",
             "opciones": ["A) Lope de Vega", "B) Calderón de la Barca", "C) Miguel de Cervantes", "D) Quevedo"],
             "correcta": "C", "obra": "El Quijote"},
            {"pregunta": "¿Qué confunde Don Quijote con gigantes?",
             "opciones": ["A) Árboles", "B) Molinos de viento", "C) Castillos", "D) Nubes"],
             "correcta": "B", "obra": "El Quijote"},
            {"pregunta": "¿Cómo se llama la amada imaginaria de Don Quijote?",
             "opciones": ["A) Maritornes", "B) Dulcinea del Toboso", "C) Teresa Panza", "D) Dorotea"],
             "correcta": "B", "obra": "El Quijote"},
            {"pregunta": "¿En qué año se publicó la primera parte del Quijote?",
             "opciones": ["A) 1492", "B) 1605", "C) 1615", "D) 1700"],
             "correcta": "B", "obra": "El Quijote"},
            # Mío Cid
            {"pregunta": "¿Cuál es el nombre real del Cid Campeador?",
             "opciones": ["A) Fernando", "B) Alfonso", "C) Rodrigo Díaz de Vivar", "D) García"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Cómo se llama la espada más famosa del Cid?",
             "opciones": ["A) Excalibur", "B) Colada", "C) Tizona", "D) Lobera"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Qué rey desterró al Cid de Castilla?",
             "opciones": ["A) Fernando I", "B) Alfonso VI", "C) Sancho II", "D) Carlos I"],
             "correcta": "B", "obra": "Mío Cid"},
            {"pregunta": "¿Cómo se llama la esposa del Cid?",
             "opciones": ["A) Urraca", "B) Elvira", "C) Jimena", "D) Sol"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Qué ciudad conquistó el Cid y gobernó hasta su muerte?",
             "opciones": ["A) Toledo", "B) Sevilla", "C) Valencia", "D) Granada"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Cuántas hijas tuvo el Cid según el Cantar?",
             "opciones": ["A) Una", "B) Dos", "C) Tres", "D) Ninguna"],
             "correcta": "B", "obra": "Mío Cid"},
            {"pregunta": "¿Cómo se llamaban los yernos cobardes del Cid (Infantes de)?",
             "opciones": ["A) Navarra", "B) Aragón", "C) Carrión", "D) León"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Qué significa 'Cid' en árabe?",
             "opciones": ["A) Rey", "B) Guerrero", "C) Señor", "D) Campeón"],
             "correcta": "C", "obra": "Mío Cid"},
            {"pregunta": "¿Cuál es la otra espada famosa del Cid además de Tizona?",
             "opciones": ["A) Colada", "B) Durindana", "C) Joyosa", "D) Flamígera"],
             "correcta": "A", "obra": "Mío Cid"},
            {"pregunta": "¿En qué siglo vivió el Cid Campeador?",
             "opciones": ["A) Siglo IX", "B) Siglo X", "C) Siglo XI", "D) Siglo XII"],
             "correcta": "C", "obra": "Mío Cid"},
        ]
    
    def log(self, mensaje, tipo="INFO"):
        """Registra eventos con timestamp"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{tipo}] {mensaje}"
        print(log_entry)
        if hasattr(self, 'log_file') and self.log_file:
            self.log_file.write(log_entry + "\n")
            self.log_file.flush()
        
        # Agregar a eventos para WebSocket
        with self.eventos_lock:
            evento = {
                "timestamp": timestamp,
                "tipo": tipo,
                "mensaje": mensaje
            }
            self.eventos.append(evento)
            if len(self.eventos) > self.max_eventos:
                self.eventos = self.eventos[-self.max_eventos:]
    
    def agregar_evento(self, tipo_evento, datos):
        """Agrega evento para WebSocket/API"""
        with self.eventos_lock:
            evento = {
                "timestamp": datetime.now().isoformat(),
                "tipo": tipo_evento,
                "datos": datos
            }
            self.eventos.append(evento)
            if len(self.eventos) > self.max_eventos:
                self.eventos = self.eventos[-self.max_eventos:]
    
    def obtener_eventos(self, desde=0):
        """Obtiene eventos desde un índice"""
        with self.eventos_lock:
            return self.eventos[desde:]
    
    def broadcast(self, mensaje, excluir=None, tipo_cliente=None):
        """Envía mensaje a todos los clientes (o filtrados por tipo)"""
        with self.lock:
            for sock, info in list(self.clientes.items()):
                if sock == excluir:
                    continue
                if tipo_cliente and info.get("tipo") != tipo_cliente:
                    continue
                try:
                    sock.send(mensaje.encode('utf-8'))
                except:
                    pass
    
    def unicast(self, destino_nombre, mensaje, remitente_sock=None):
        """Envía mensaje privado a un cliente específico"""
        with self.lock:
            for sock, info in self.clientes.items():
                if info["nombre"].lower() == destino_nombre.lower():
                    try:
                        sock.send(mensaje.encode('utf-8'))
                        return True
                    except:
                        return False
        return False
    
    def registrar_cliente(self, sock, nombre, tipo="CHAT", direccion=None):
        """Registra un nuevo cliente"""
        with self.lock:
            # Verificar nombre único
            nombre_original = nombre
            contador = 1
            while nombre.lower() in [n.lower() for n in self.nombres_en_uso]:
                nombre = f"{nombre_original}_{contador}"
                contador += 1
            
            self.nombres_en_uso.add(nombre)
            self.clientes[sock] = {
                "nombre": nombre,
                "tipo": tipo,
                "direccion": direccion,
                "conectado": datetime.now().isoformat()
            }
            
            self.log(f"Cliente registrado: {nombre} ({tipo})", "CONEXION")
            self.agregar_evento("cliente_conectado", {"nombre": nombre, "tipo": tipo})
            return nombre
    
    def desregistrar_cliente(self, sock):
        """Elimina un cliente"""
        with self.lock:
            if sock in self.clientes:
                info = self.clientes[sock]
                nombre = info["nombre"]
                self.nombres_en_uso.discard(nombre)
                
                if info["tipo"] == "NODO" and nombre in self.nodos:
                    del self.nodos[nombre]
                
                if info["tipo"] == "MONITOR" and sock == self.monitor_socket:
                    self.monitor_socket = None
                    self.monitor_nombre = None
                
                if nombre in self.jugadores:
                    del self.jugadores[nombre]
                
                del self.clientes[sock]
                self.log(f"Cliente desconectado: {nombre}", "DESCONEXION")
                self.agregar_evento("cliente_desconectado", {"nombre": nombre})
                return nombre
        return None
    
    def obtener_lista_clientes(self):
        """Obtiene lista de clientes conectados"""
        with self.lock:
            return [
                {"nombre": info["nombre"], "tipo": info["tipo"]}
                for info in self.clientes.values()
            ]
    
    def procesar_comando_chat(self, sock, mensaje):
        """Procesa comandos de chat"""
        info = self.clientes.get(sock, {})
        nombre = info.get("nombre", "Anónimo")
        
        if mensaje.startswith("/"):
            partes = mensaje.split(" ", 2)
            comando = partes[0].lower()
            
            # Mensaje privado: /w usuario mensaje o /wo usuario mensaje
            if comando in ["/w", "/wo", "/whisper", "/msg", "/pm"]:
                if len(partes) < 3:
                    return "MSG|SISTEMA|Uso: /w <usuario> <mensaje>"
                destino = partes[1]
                contenido = partes[2]
                msg_privado = f"PRIVADO|{nombre}|{contenido}"
                if self.unicast(destino, msg_privado, sock):
                    # Confirmar al remitente
                    return f"PRIVADO_ENVIADO|{destino}|{contenido}"
                else:
                    return f"MSG|SISTEMA|Usuario '{destino}' no encontrado"
            
            # Lista de usuarios
            elif comando in ["/list", "/users", "/quien"]:
                clientes = self.obtener_lista_clientes()
                lista = ", ".join([f"{c['nombre']} ({c['tipo']})" for c in clientes])
                return f"MSG|SISTEMA|Conectados: {lista}"
            
            # Ayuda
            elif comando in ["/help", "/ayuda", "/?", "/h"]:
                ayuda = """
Comandos disponibles:
/w <usuario> <mensaje> - Mensaje privado
/list - Ver usuarios conectados
/help - Esta ayuda
/quit - Desconectar
                """.strip()
                return f"MSG|SISTEMA|{ayuda}"
            
            # Salir
            elif comando in ["/quit", "/exit", "/salir"]:
                return "DISCONNECT"
            
            else:
                return f"MSG|SISTEMA|Comando desconocido: {comando}"
        else:
            # Mensaje público
            msg_broadcast = f"CHAT|{nombre}|{mensaje}"
            self.historial_chat.append({
                "timestamp": datetime.now().isoformat(),
                "usuario": nombre,
                "mensaje": mensaje
            })
            if len(self.historial_chat) > self.max_historial:
                self.historial_chat = self.historial_chat[-self.max_historial:]
            
            self.broadcast(msg_broadcast, excluir=sock)
            self.agregar_evento("chat_mensaje", {"usuario": nombre, "mensaje": mensaje})
            return f"CHAT_OK|{mensaje}"
    
    def manejar_cliente(self, sock, direccion):
        """Maneja conexión de un cliente"""
        self.log(f"Nueva conexión desde {direccion}", "CONEXION")
        
        try:
            # Recibir handshake inicial
            data = sock.recv(4096).decode('utf-8').strip()
            if not data:
                sock.close()
                return
            
            # Parsear tipo de cliente
            # Formato: TIPO|NOMBRE o simplemente NOMBRE (asume CHAT)
            if "|" in data:
                partes = data.split("|", 1)
                tipo = partes[0].upper()
                nombre = partes[1] if len(partes) > 1 else f"Cliente_{direccion[1]}"
            else:
                tipo = "CHAT"
                nombre = data if data else f"Cliente_{direccion[1]}"
            
            # Registrar cliente
            nombre_asignado = self.registrar_cliente(sock, nombre, tipo, direccion)
            
            # Enviar confirmación
            sock.send(f"BIENVENIDO|{nombre_asignado}|{tipo}\n".encode('utf-8'))
            
            # Configuración específica por tipo
            if tipo == "MONITOR":
                self.monitor_socket = sock
                self.monitor_nombre = nombre_asignado
                self.log(f"Monitor registrado: {nombre_asignado}", "MONITOR")
                # Enviar estado actual
                estado = self._obtener_estado_sistema()
                sock.send(f"ESTADO|{json.dumps(estado)}\n".encode('utf-8'))
            
            elif tipo == "NODO":
                self.nodos[nombre_asignado] = {
                    "socket": sock,
                    "estado": "esperando_config",
                    "archivo": None,
                    "progreso": 0
                }
                self.log(f"Nodo registrado: {nombre_asignado}", "NODO")
                # Notificar al monitor
                if self.monitor_socket:
                    try:
                        self.monitor_socket.send(f"NODO_CONECTADO|{nombre_asignado}\n".encode('utf-8'))
                    except:
                        pass
            
            elif tipo == "JUGADOR":
                self.jugadores[nombre_asignado] = 0
                self.log(f"Jugador registrado: {nombre_asignado}", "JUEGO")
            
            # Bucle principal de mensajes
            while True:
                try:
                    data = sock.recv(4096).decode('utf-8').strip()
                    if not data:
                        break
                    
                    # Procesar múltiples mensajes (pueden venir concatenados)
                    for linea in data.split('\n'):
                        linea = linea.strip()
                        if not linea:
                            continue
                        
                        respuesta = self._procesar_mensaje(sock, tipo, linea)
                        
                        if respuesta == "DISCONNECT":
                            sock.send(b"ADIOS\n")
                            raise ConnectionResetError("Cliente solicitó desconexión")
                        
                        if respuesta:
                            sock.send((respuesta + "\n").encode('utf-8'))
                
                except socket.timeout:
                    continue
                except ConnectionResetError:
                    break
        
        except Exception as e:
            self.log(f"Error con cliente {direccion}: {e}", "ERROR")
        
        finally:
            nombre_desc = self.desregistrar_cliente(sock)
            # Notificar al monitor si un nodo se desconecta
            if tipo == "NODO" and self.monitor_socket:
                try:
                    self.monitor_socket.send(f"NODO_DESCONECTADO|{nombre_desc}\n".encode('utf-8'))
                except:
                    pass
            # Notificar en chat
            if tipo == "CHAT" and nombre_desc:
                self.broadcast(f"SISTEMA|{nombre_desc} ha salido del chat")
            try:
                sock.close()
            except:
                pass
    
    def _procesar_mensaje(self, sock, tipo, mensaje):
        """Procesa un mensaje según el tipo de cliente"""
        info = self.clientes.get(sock, {})
        nombre = info.get("nombre", "Desconocido")
        
        # Parsear comando
        if "|" in mensaje:
            partes = mensaje.split("|")
            cmd = partes[0].upper()
        else:
            cmd = mensaje.upper() if mensaje.startswith("/") else ""
            partes = [mensaje]
        
        # --- Comandos del Monitor ---
        if tipo == "MONITOR":
            if cmd == "CONFIG":
                # CONFIG|nodo_destino|archivo|parametros_json
                if len(partes) >= 3:
                    nodo_destino = partes[1]
                    archivo = partes[2]
                    params = partes[3] if len(partes) > 3 else "{}"
                    return self._enviar_config_nodo(nodo_destino, archivo, params)
            
            elif cmd == "INICIAR_TODOS":
                return self._iniciar_todos_nodos()
            
            elif cmd == "ESTADO":
                estado = self._obtener_estado_sistema()
                return f"ESTADO|{json.dumps(estado)}"
            
            elif cmd == "INICIAR_JUEGO":
                return self._iniciar_juego_trivia()
            
            elif cmd == "DETENER_JUEGO":
                return self._detener_juego_trivia()
        
        # --- Comandos del Nodo ---
        elif tipo == "NODO":
            if cmd == "MIDI_EVENT":
                # MIDI_EVENT|tipo_nota|nota|velocidad|texto
                return self._procesar_evento_midi(nombre, partes)
            
            elif cmd == "EVENTO_SONADO":
                # EVENTO_SONADO|oracion_num|total|nota|velocidad|texto
                return self._procesar_evento_sonado(nombre, partes)
            
            elif cmd == "PROGRESO":
                # PROGRESO|porcentaje|oraciones_procesadas|total
                if len(partes) >= 4:
                    self.nodos[nombre]["progreso"] = int(partes[1])
                    if self.monitor_socket:
                        try:
                            self.monitor_socket.send(f"PROGRESO_NODO|{nombre}|{partes[1]}|{partes[2]}|{partes[3]}\n".encode('utf-8'))
                        except:
                            pass
                    self.agregar_evento("progreso_nodo", {
                        "nodo": nombre,
                        "progreso": int(partes[1]),
                        "actual": int(partes[2]),
                        "total": int(partes[3])
                    })
                return "ACK"
            
            elif cmd == "COMPLETADO":
                self.nodos[nombre]["estado"] = "completado"
                self.nodos[nombre]["progreso"] = 100
                if self.monitor_socket:
                    try:
                        self.monitor_socket.send(f"NODO_COMPLETADO|{nombre}\n".encode('utf-8'))
                    except:
                        pass
                self.agregar_evento("nodo_completado", {"nodo": nombre})
                return "ACK"
        
        # --- Comandos del Jugador ---
        elif tipo == "JUGADOR":
            if cmd == "RESPUESTA":
                # RESPUESTA|opcion
                if len(partes) >= 2:
                    return self._procesar_respuesta_trivia(nombre, partes[1].upper())
            
            elif cmd == "LISTO":
                return "ESPERANDO_JUEGO"
        
        # --- Chat (cualquier tipo puede chatear) ---
        if tipo == "CHAT" or mensaje.startswith("/"):
            return self.procesar_comando_chat(sock, mensaje)
        
        return None
    
    def _enviar_config_nodo(self, nodo_destino, archivo, params):
        """Envía configuración a un nodo"""
        if nodo_destino in self.nodos:
            nodo_info = self.nodos[nodo_destino]
            try:
                config_msg = f"CONFIG|{archivo}|{params}\n"
                nodo_info["socket"].send(config_msg.encode('utf-8'))
                nodo_info["estado"] = "configurado"
                nodo_info["archivo"] = archivo
                self.log(f"Config enviada a {nodo_destino}: {archivo}", "CONFIG")
                self.agregar_evento("nodo_configurado", {"nodo": nodo_destino, "archivo": archivo})
                return f"CONFIG_OK|{nodo_destino}"
            except Exception as e:
                return f"CONFIG_ERROR|{nodo_destino}|{str(e)}"
        return f"CONFIG_ERROR|{nodo_destino}|Nodo no encontrado"
    
    def _iniciar_todos_nodos(self):
        """Envía señal de inicio a todos los nodos configurados"""
        iniciados = []
        for nombre, info in self.nodos.items():
            if info["estado"] == "configurado":
                try:
                    info["socket"].send(b"INICIAR\n")
                    info["estado"] = "procesando"
                    iniciados.append(nombre)
                except:
                    pass
        self.log(f"Nodos iniciados: {iniciados}", "INICIO")
        return f"INICIADOS|{','.join(iniciados)}"
    
    def _obtener_estado_sistema(self):
        """Obtiene estado completo del sistema"""
        return {
            "clientes_conectados": len(self.clientes),
            "nodos": {n: {"estado": i["estado"], "archivo": i["archivo"], "progreso": i["progreso"]} 
                      for n, i in self.nodos.items()},
            "monitor_conectado": self.monitor_socket is not None,
            "juego_activo": self.juego_activo,
            "jugadores": self.jugadores,
            "ronda_actual": self.ronda_actual,
            "chat_mensajes": len(self.historial_chat)
        }
    
    def _procesar_evento_midi(self, nodo_nombre, partes):
        """Procesa evento MIDI de un nodo"""
        if len(partes) >= 4:
            tipo_nota = partes[1]
            nota = int(partes[2])
            velocidad = int(partes[3])
            texto = partes[4] if len(partes) > 4 else ""
            
            self.log(f"MIDI {nodo_nombre}: {tipo_nota} N={nota} V={velocidad}", "MIDI")
            
            # Enviar a puerto MIDI si disponible
            if self.outport:
                try:
                    if tipo_nota == "NOTE_ON":
                        msg = mido.Message('note_on', note=nota, velocity=velocidad)
                        self.outport.send(msg)
                        time.sleep(0.2)
                        msg = mido.Message('note_off', note=nota)
                        self.outport.send(msg)
                except Exception as e:
                    self.log(f"Error MIDI: {e}", "ERROR")
            
            # Notificar al monitor
            if self.monitor_socket:
                try:
                    evento = f"MIDI_EVENTO|{nodo_nombre}|{nota}|{velocidad}|{texto[:30]}\n"
                    self.monitor_socket.send(evento.encode('utf-8'))
                except:
                    pass
            
            self.agregar_evento("midi_evento", {
                "nodo": nodo_nombre,
                "nota": nota,
                "velocidad": velocidad,
                "texto": texto[:50]
            })
            
            return "ACK"
        return "ERROR|Formato inválido"
    
    def _procesar_evento_sonado(self, nodo_nombre, partes):
        """Procesa evento_sonado de un nodo (hito completado)"""
        if len(partes) >= 5:
            oracion_num = int(partes[1])
            total = int(partes[2])
            nota = int(partes[3])
            velocidad = int(partes[4])
            texto = partes[5] if len(partes) > 5 else ""
            
            # Actualizar progreso
            progreso = int((oracion_num / total) * 100)
            self.nodos[nodo_nombre]["progreso"] = progreso
            
            # Notificar al monitor
            if self.monitor_socket:
                try:
                    evento = f"EVENTO_SONADO|{nodo_nombre}|{oracion_num}|{total}|{nota}|{velocidad}|{texto[:30]}\n"
                    self.monitor_socket.send(evento.encode('utf-8'))
                except:
                    pass
            
            self.agregar_evento("evento_sonado", {
                "nodo": nodo_nombre,
                "oracion": oracion_num,
                "total": total,
                "nota": nota,
                "velocidad": velocidad,
                "texto": texto[:50]
            })
            
            return "ACK"
        return "ERROR|Formato inválido"
    
    # --- Juego Trivia ---
    def _iniciar_juego_trivia(self):
        """Inicia el juego de trivia"""
        if self.juego_activo:
            return "ERROR|Juego ya en progreso"
        
        if len(self.jugadores) < 1:
            return "ERROR|Se necesita al menos 1 jugador"
        
        self.juego_activo = True
        self.ronda_actual = 0
        for jugador in self.jugadores:
            self.jugadores[jugador] = 0
        
        # Mezclar preguntas
        random.shuffle(self.preguntas_trivia)
        
        self.log("Juego de trivia iniciado", "JUEGO")
        self.agregar_evento("juego_iniciado", {"jugadores": list(self.jugadores.keys())})
        
        # Notificar a todos los jugadores
        self.broadcast("JUEGO_INICIADO|¡El juego ha comenzado!", tipo_cliente="JUGADOR")
        
        # Enviar primera pregunta
        threading.Thread(target=self._enviar_pregunta, daemon=True).start()
        
        return "JUEGO_OK|Iniciado"
    
    def _enviar_pregunta(self):
        """Envía la siguiente pregunta a todos los jugadores"""
        if not self.juego_activo or self.ronda_actual >= min(self.total_rondas, len(self.preguntas_trivia)):
            self._finalizar_juego()
            return
        
        self.pregunta_actual = self.preguntas_trivia[self.ronda_actual]
        self.respuestas_recibidas = {}
        self.ronda_actual += 1
        
        # Formatear pregunta
        pregunta_msg = json.dumps({
            "ronda": self.ronda_actual,
            "total_rondas": self.total_rondas,
            "pregunta": self.pregunta_actual["pregunta"],
            "opciones": self.pregunta_actual["opciones"],
            "obra": self.pregunta_actual["obra"]
        })
        
        self.broadcast(f"PREGUNTA|{pregunta_msg}", tipo_cliente="JUGADOR")
        self.agregar_evento("nueva_pregunta", {
            "ronda": self.ronda_actual,
            "pregunta": self.pregunta_actual["pregunta"],
            "obra": self.pregunta_actual["obra"]
        })
        
        # Temporizador de 15 segundos
        threading.Timer(15.0, self._tiempo_agotado).start()
    
    def _procesar_respuesta_trivia(self, jugador, respuesta):
        """Procesa respuesta de un jugador"""
        if not self.juego_activo or not self.pregunta_actual:
            return "ERROR|No hay pregunta activa"
        
        if jugador in self.respuestas_recibidas:
            return "ERROR|Ya respondiste"
        
        correcta = self.pregunta_actual["correcta"]
        es_correcta = respuesta == correcta
        
        self.respuestas_recibidas[jugador] = {
            "respuesta": respuesta,
            "correcta": es_correcta
        }
        
        if es_correcta:
            self.jugadores[jugador] = self.jugadores.get(jugador, 0) + 10
            resultado = f"RESPUESTA_OK|¡Correcto! +10 puntos. Total: {self.jugadores[jugador]}"
        else:
            resultado = f"RESPUESTA_MAL|Incorrecto. La respuesta era: {correcta}"
        
        self.agregar_evento("respuesta_recibida", {
            "jugador": jugador,
            "respuesta": respuesta,
            "correcta": es_correcta
        })
        
        # Si todos respondieron, siguiente pregunta
        if len(self.respuestas_recibidas) >= len(self.jugadores):
            threading.Timer(2.0, self._enviar_pregunta).start()
        
        return resultado
    
    def _tiempo_agotado(self):
        """Se acabó el tiempo para la pregunta actual"""
        if not self.juego_activo:
            return
        
        # Notificar respuesta correcta
        if self.pregunta_actual:
            correcta = self.pregunta_actual["correcta"]
            self.broadcast(f"TIEMPO_AGOTADO|La respuesta correcta era: {correcta}", tipo_cliente="JUGADOR")
        
        # Siguiente pregunta
        threading.Timer(2.0, self._enviar_pregunta).start()
    
    def _finalizar_juego(self):
        """Finaliza el juego y muestra resultados"""
        self.juego_activo = False
        
        # Ordenar por puntuación
        ranking = sorted(self.jugadores.items(), key=lambda x: x[1], reverse=True)
        
        resultados = json.dumps({
            "ranking": [{"jugador": j, "puntos": p} for j, p in ranking],
            "ganador": ranking[0][0] if ranking else None
        })
        
        self.broadcast(f"JUEGO_FINALIZADO|{resultados}", tipo_cliente="JUGADOR")
        self.agregar_evento("juego_finalizado", {"ranking": ranking})
        
        self.log(f"Juego finalizado. Ganador: {ranking[0][0] if ranking else 'N/A'}", "JUEGO")
    
    def _detener_juego_trivia(self):
        """Detiene el juego de trivia"""
        if not self.juego_activo:
            return "ERROR|No hay juego activo"
        
        self._finalizar_juego()
        return "JUEGO_DETENIDO"
    
    def iniciar(self):
        """Inicia el servidor"""
        servidor_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        servidor_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        servidor_socket.bind((self.host, self.port))
        servidor_socket.listen(20)
        
        self.log(f"Servidor AudioLit iniciado en {self.host}:{self.port}", "INICIO")
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║           🎵 SERVIDOR AUDIOLIT - SISTEMA DISTRIBUIDO 🎵      ║
╠══════════════════════════════════════════════════════════════╣
║  Puerto: {self.port}                                              ║
║  Host: {self.host}                                            ║
║  MIDI: {'Disponible' if self.outport else 'Simulación'}                                       ║
╠══════════════════════════════════════════════════════════════╣
║  Tipos de cliente soportados:                                ║
║    • CHAT    - Chat bidireccional                            ║
║    • MONITOR - Orquestador del sistema                       ║
║    • NODO    - Procesador de texto MIDI                      ║
║    • JUGADOR - Participante del juego trivia                 ║
╚══════════════════════════════════════════════════════════════╝
        """)
        
        try:
            while True:
                sock, direccion = servidor_socket.accept()
                sock.settimeout(300)  # 5 min timeout
                thread = threading.Thread(target=self.manejar_cliente, args=(sock, direccion), daemon=True)
                thread.start()
        except KeyboardInterrupt:
            self.log("Servidor detenido por usuario", "FIN")
        finally:
            servidor_socket.close()
            if self.log_file:
                self.log_file.close()
            if self.outport:
                self.outport.close()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Servidor AudioLit")
    parser.add_argument("--host", default="0.0.0.0", help="Host del servidor")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Puerto del servidor")
    args = parser.parse_args()
    
    servidor = ServidorAudioLit(host=args.host, port=args.port)
    servidor.iniciar()
