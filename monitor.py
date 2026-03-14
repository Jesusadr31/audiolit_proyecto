"""
AudioLit - Monitor/Orquestador
Cliente especial que distribuye tareas y visualiza estado en tiempo real
"""
import socket
import threading
import json
import time
from datetime import datetime


class MonitorAudioLit:
    def __init__(self, nombre="MONITOR_PRINCIPAL", host='localhost', port=5000):
        self.nombre = nombre
        self.host = host
        self.port = port
        self.socket = None
        self.conectado = False
        self.lock = threading.Lock()
        
        # Estado del sistema
        self.nodos_conectados = {}
        self.eventos_midi = []
        self.eventos_sonados = []
        self.estado_sistema = {}
        
        # Callbacks para eventos
        self.callbacks = {
            "nodo_conectado": [],
            "nodo_desconectado": [],
            "nodo_completado": [],
            "midi_evento": [],
            "evento_sonado": [],
            "progreso_nodo": [],
            "estado_actualizado": []
        }
    
    def conectar(self):
        """Conecta al servidor como Monitor"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            
            # Enviar identificación como Monitor
            self.socket.send(f"MONITOR|{self.nombre}".encode('utf-8'))
            time.sleep(0.3)
            
            # Recibir confirmación
            respuesta = self.socket.recv(4096).decode('utf-8').strip()
            if respuesta.startswith("BIENVENIDO"):
                partes = respuesta.split("|")
                self.nombre = partes[1] if len(partes) > 1 else self.nombre
                self.conectado = True
                print(f"[Monitor] Conectado como: {self.nombre}")
                
                # Iniciar hilo de escucha
                threading.Thread(target=self._escuchar_eventos, daemon=True).start()
                return True
            else:
                print(f"[Monitor] Error en handshake: {respuesta}")
                return False
        
        except Exception as e:
            print(f"[Monitor] Error de conexión: {e}")
            return False
    
    def desconectar(self):
        """Desconecta del servidor"""
        self.conectado = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        print("[Monitor] Desconectado")
    
    def _escuchar_eventos(self):
        """Escucha eventos del servidor en segundo plano"""
        buffer = ""
        while self.conectado:
            try:
                data = self.socket.recv(4096).decode('utf-8')
                if not data:
                    break
                
                buffer += data
                while '\n' in buffer:
                    linea, buffer = buffer.split('\n', 1)
                    linea = linea.strip()
                    if linea:
                        self._procesar_evento(linea)
            
            except socket.timeout:
                continue
            except Exception as e:
                if self.conectado:
                    print(f"[Monitor] Error escuchando: {e}")
                break
        
        self.conectado = False
        print("[Monitor] Conexión perdida")
    
    def _procesar_evento(self, mensaje):
        """Procesa un evento recibido del servidor"""
        partes = mensaje.split("|")
        tipo = partes[0]
        
        timestamp = datetime.now().isoformat()
        
        if tipo == "ESTADO":
            try:
                self.estado_sistema = json.loads(partes[1])
                self._ejecutar_callbacks("estado_actualizado", self.estado_sistema)
            except:
                pass
        
        elif tipo == "NODO_CONECTADO":
            nombre_nodo = partes[1] if len(partes) > 1 else "desconocido"
            self.nodos_conectados[nombre_nodo] = {
                "estado": "conectado",
                "progreso": 0,
                "archivo": None
            }
            print(f"[Monitor] Nodo conectado: {nombre_nodo}")
            self._ejecutar_callbacks("nodo_conectado", {"nombre": nombre_nodo})
        
        elif tipo == "NODO_DESCONECTADO":
            nombre_nodo = partes[1] if len(partes) > 1 else "desconocido"
            if nombre_nodo in self.nodos_conectados:
                del self.nodos_conectados[nombre_nodo]
            print(f"[Monitor] Nodo desconectado: {nombre_nodo}")
            self._ejecutar_callbacks("nodo_desconectado", {"nombre": nombre_nodo})
        
        elif tipo == "NODO_COMPLETADO":
            nombre_nodo = partes[1] if len(partes) > 1 else "desconocido"
            if nombre_nodo in self.nodos_conectados:
                self.nodos_conectados[nombre_nodo]["estado"] = "completado"
                self.nodos_conectados[nombre_nodo]["progreso"] = 100
            print(f"[Monitor] Nodo completado: {nombre_nodo}")
            self._ejecutar_callbacks("nodo_completado", {"nombre": nombre_nodo})
        
        elif tipo == "MIDI_EVENTO":
            # MIDI_EVENTO|nodo|nota|velocidad|texto
            evento = {
                "timestamp": timestamp,
                "nodo": partes[1] if len(partes) > 1 else "",
                "nota": int(partes[2]) if len(partes) > 2 else 0,
                "velocidad": int(partes[3]) if len(partes) > 3 else 0,
                "texto": partes[4] if len(partes) > 4 else ""
            }
            self.eventos_midi.append(evento)
            self._ejecutar_callbacks("midi_evento", evento)
        
        elif tipo == "EVENTO_SONADO":
            # EVENTO_SONADO|nodo|oracion|total|nota|velocidad|texto
            evento = {
                "timestamp": timestamp,
                "nodo": partes[1] if len(partes) > 1 else "",
                "oracion": int(partes[2]) if len(partes) > 2 else 0,
                "total": int(partes[3]) if len(partes) > 3 else 0,
                "nota": int(partes[4]) if len(partes) > 4 else 0,
                "velocidad": int(partes[5]) if len(partes) > 5 else 0,
                "texto": partes[6] if len(partes) > 6 else ""
            }
            self.eventos_sonados.append(evento)
            
            # Actualizar progreso del nodo
            nodo = evento["nodo"]
            if nodo in self.nodos_conectados:
                progreso = int((evento["oracion"] / evento["total"]) * 100)
                self.nodos_conectados[nodo]["progreso"] = progreso
            
            self._ejecutar_callbacks("evento_sonado", evento)
        
        elif tipo == "PROGRESO_NODO":
            # PROGRESO_NODO|nombre|porcentaje|actual|total
            if len(partes) >= 4:
                nombre_nodo = partes[1]
                progreso = int(partes[2])
                if nombre_nodo in self.nodos_conectados:
                    self.nodos_conectados[nombre_nodo]["progreso"] = progreso
                self._ejecutar_callbacks("progreso_nodo", {
                    "nombre": nombre_nodo,
                    "progreso": progreso,
                    "actual": int(partes[3]) if len(partes) > 3 else 0,
                    "total": int(partes[4]) if len(partes) > 4 else 0
                })
    
    def _ejecutar_callbacks(self, tipo_evento, datos):
        """Ejecuta callbacks registrados para un tipo de evento"""
        for callback in self.callbacks.get(tipo_evento, []):
            try:
                callback(datos)
            except Exception as e:
                print(f"[Monitor] Error en callback {tipo_evento}: {e}")
    
    def registrar_callback(self, tipo_evento, callback):
        """Registra un callback para un tipo de evento"""
        if tipo_evento in self.callbacks:
            self.callbacks[tipo_evento].append(callback)
    
    def enviar_comando(self, comando):
        """Envía un comando al servidor"""
        if not self.conectado:
            return None
        try:
            self.socket.send((comando + "\n").encode('utf-8'))
            time.sleep(0.1)
            return True
        except Exception as e:
            print(f"[Monitor] Error enviando comando: {e}")
            return False
    
    def configurar_nodo(self, nombre_nodo, archivo, parametros=None):
        """Envía configuración a un nodo específico"""
        params_json = json.dumps(parametros or {})
        comando = f"CONFIG|{nombre_nodo}|{archivo}|{params_json}"
        return self.enviar_comando(comando)
    
    def iniciar_todos_nodos(self):
        """Inicia el procesamiento en todos los nodos configurados"""
        return self.enviar_comando("INICIAR_TODOS")
    
    def obtener_estado(self):
        """Solicita estado actual del sistema"""
        self.enviar_comando("ESTADO")
        return self.estado_sistema
    
    def iniciar_juego(self):
        """Inicia el juego de trivia"""
        return self.enviar_comando("INICIAR_JUEGO")
    
    def detener_juego(self):
        """Detiene el juego de trivia"""
        return self.enviar_comando("DETENER_JUEGO")


class MonitorCLI:
    """Interfaz de línea de comandos para el Monitor"""
    
    def __init__(self, host='localhost', port=5000):
        self.monitor = MonitorAudioLit(host=host, port=port)
        
        # Registrar callbacks para mostrar eventos
        self.monitor.registrar_callback("nodo_conectado", self._on_nodo_conectado)
        self.monitor.registrar_callback("nodo_completado", self._on_nodo_completado)
        self.monitor.registrar_callback("evento_sonado", self._on_evento_sonado)
        self.monitor.registrar_callback("progreso_nodo", self._on_progreso)
    
    def _on_nodo_conectado(self, datos):
        print(f"\n🟢 Nodo conectado: {datos['nombre']}")
    
    def _on_nodo_completado(self, datos):
        print(f"\n✅ Nodo completado: {datos['nombre']}")
    
    def _on_evento_sonado(self, datos):
        barra = "█" * (datos['oracion'] * 20 // datos['total']) + "░" * (20 - datos['oracion'] * 20 // datos['total'])
        print(f"\r[{datos['nodo']}] {barra} {datos['oracion']}/{datos['total']} | Nota: {datos['nota']} | {datos['texto'][:30]}", end="")
    
    def _on_progreso(self, datos):
        pass  # Ya se muestra en evento_sonado
    
    def ejecutar(self):
        """Ejecuta la interfaz CLI del monitor"""
        print("""
╔══════════════════════════════════════════════════════════════╗
║         🎛️  MONITOR AUDIOLIT - ORQUESTADOR 🎛️               ║
╚══════════════════════════════════════════════════════════════╝
        """)
        
        if not self.monitor.conectar():
            print("❌ No se pudo conectar al servidor")
            return
        
        print("""
Comandos disponibles:
  config <nodo> <archivo>  - Configurar un nodo
  iniciar                  - Iniciar todos los nodos
  estado                   - Ver estado del sistema
  juego                    - Iniciar juego trivia
  parar_juego              - Detener juego trivia
  nodos                    - Ver nodos conectados
  salir                    - Desconectar y salir
        """)
        
        try:
            while self.monitor.conectado:
                try:
                    cmd = input("\n[Monitor]> ").strip().lower()
                    
                    if not cmd:
                        continue
                    
                    partes = cmd.split()
                    comando = partes[0]
                    
                    if comando == "salir" or comando == "exit":
                        break
                    
                    elif comando == "config":
                        if len(partes) >= 3:
                            nodo = partes[1]
                            archivo = partes[2]
                            self.monitor.configurar_nodo(nodo, archivo)
                            print(f"Configuración enviada a {nodo}")
                        else:
                            print("Uso: config <nombre_nodo> <archivo>")
                    
                    elif comando == "iniciar":
                        self.monitor.iniciar_todos_nodos()
                        print("Señal de inicio enviada a todos los nodos")
                    
                    elif comando == "estado":
                        estado = self.monitor.obtener_estado()
                        print(json.dumps(estado, indent=2, ensure_ascii=False))
                    
                    elif comando == "nodos":
                        print("\nNodos conectados:")
                        for nombre, info in self.monitor.nodos_conectados.items():
                            print(f"  • {nombre}: {info['estado']} ({info['progreso']}%)")
                        if not self.monitor.nodos_conectados:
                            print("  (ninguno)")
                    
                    elif comando == "juego":
                        self.monitor.iniciar_juego()
                        print("Juego de trivia iniciado")
                    
                    elif comando == "parar_juego":
                        self.monitor.detener_juego()
                        print("Juego detenido")
                    
                    else:
                        print(f"Comando desconocido: {comando}")
                
                except EOFError:
                    break
        
        except KeyboardInterrupt:
            pass
        
        finally:
            self.monitor.desconectar()
            print("\n👋 Monitor desconectado")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Monitor AudioLit")
    parser.add_argument("--host", default="localhost", help="Host del servidor")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Puerto del servidor")
    args = parser.parse_args()
    
    cli = MonitorCLI(host=args.host, port=args.port)
    cli.ejecutar()
