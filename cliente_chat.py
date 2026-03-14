"""
AudioLit - Cliente de Chat por Sockets
Cliente de terminal para el chat bidireccional
"""
import socket
import threading
import sys

class ClienteChat:
    def __init__(self, nombre, host='localhost', port=5000):
        self.nombre = nombre
        self.host = host
        self.port = port
        self.socket = None
        self.conectado = False
    
    def conectar(self):
        """Conecta al servidor como cliente de chat"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            
            # Enviar identificación
            self.socket.send(f"CHAT|{self.nombre}".encode('utf-8'))
            
            # Recibir confirmación
            respuesta = self.socket.recv(4096).decode('utf-8').strip()
            if respuesta.startswith("BIENVENIDO"):
                partes = respuesta.split("|")
                self.nombre = partes[1] if len(partes) > 1 else self.nombre
                self.conectado = True
                print(f"\n✅ Conectado como: {self.nombre}")
                return True
            else:
                print(f"❌ Error: {respuesta}")
                return False
        except Exception as e:
            print(f"❌ Error de conexión: {e}")
            return False
    
    def escuchar_mensajes(self):
        """Escucha mensajes del servidor en segundo plano"""
        while self.conectado:
            try:
                data = self.socket.recv(4096).decode('utf-8').strip()
                if not data:
                    break
                
                for linea in data.split('\n'):
                    self._mostrar_mensaje(linea)
            
            except Exception as e:
                if self.conectado:
                    print(f"\n❌ Error: {e}")
                break
        
        self.conectado = False
        print("\n👋 Desconectado del servidor")
    
    def _mostrar_mensaje(self, mensaje):
        """Procesa y muestra un mensaje recibido"""
        if not mensaje:
            return
        
        partes = mensaje.split("|")
        tipo = partes[0]
        
        if tipo == "CHAT":
            usuario = partes[1] if len(partes) > 1 else "?"
            texto = partes[2] if len(partes) > 2 else ""
            print(f"\n💬 [{usuario}]: {texto}")
        
        elif tipo == "PRIVADO":
            usuario = partes[1] if len(partes) > 1 else "?"
            texto = partes[2] if len(partes) > 2 else ""
            print(f"\n🔒 [Privado de {usuario}]: {texto}")
        
        elif tipo == "PRIVADO_ENVIADO":
            destino = partes[1] if len(partes) > 1 else "?"
            print(f"\n📤 [Privado a {destino}] enviado")
        
        elif tipo == "MSG" or tipo == "SISTEMA":
            texto = partes[1] if len(partes) > 1 else mensaje
            print(f"\n📢 {texto}")
        
        elif tipo == "CHAT_OK":
            pass  # Confirmación de mensaje enviado
        
        else:
            print(f"\n📩 {mensaje}")
        
        print(f"[{self.nombre}]> ", end="", flush=True)
    
    def enviar_mensaje(self, mensaje):
        """Envía un mensaje al servidor"""
        if not self.conectado:
            return
        try:
            self.socket.send((mensaje + "\n").encode('utf-8'))
        except Exception as e:
            print(f"❌ Error enviando: {e}")
    
    def ejecutar(self):
        """Ejecuta el cliente de chat"""
        if not self.conectar():
            return
        
        # Iniciar hilo de escucha
        hilo = threading.Thread(target=self.escuchar_mensajes, daemon=True)
        hilo.start()
        
        print("""
╔════════════════════════════════════════════════════════════╗
║              💬 CHAT AUDIOLIT - CLIENTE TCP 💬             ║
╠════════════════════════════════════════════════════════════╣
║  Comandos:                                                 ║
║    /w <usuario> <mensaje>  - Mensaje privado               ║
║    /list                   - Ver usuarios conectados       ║
║    /help                   - Ver ayuda                     ║
║    /quit                   - Salir                         ║
╚════════════════════════════════════════════════════════════╝
        """)
        
        try:
            while self.conectado:
                mensaje = input(f"[{self.nombre}]> ")
                if not mensaje:
                    continue
                
                if mensaje.lower() in ["/quit", "/exit", "/salir"]:
                    break
                
                self.enviar_mensaje(mensaje)
        
        except (KeyboardInterrupt, EOFError):
            pass
        
        finally:
            self.conectado = False
            if self.socket:
                self.socket.close()
            print("\n👋 ¡Hasta pronto!")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Cliente de Chat AudioLit")
    parser.add_argument("--nombre", "-n", default=None, help="Tu nombre de usuario")
    parser.add_argument("--host", default="localhost", help="Host del servidor")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Puerto del servidor")
    args = parser.parse_args()
    
    nombre = args.nombre
    if not nombre:
        nombre = input("Ingresa tu nombre: ").strip() or "Usuario"
    
    cliente = ClienteChat(nombre, host=args.host, port=args.port)
    cliente.ejecutar()
