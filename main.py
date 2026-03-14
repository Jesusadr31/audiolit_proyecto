"""
AudioLit - API FastAPI Principal
Incluye: REST endpoints, WebSockets en tiempo real, Dashboard integrado
"""
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict, Any
import asyncio
import json
import csv
import os
import socket
import threading
from datetime import datetime

# Crear directorios necesarios
os.makedirs("static", exist_ok=True)
os.makedirs("resources", exist_ok=True)
os.makedirs("resultados/logs", exist_ok=True)
os.makedirs("resultados/midi", exist_ok=True)

app = FastAPI(
    title="AudioLit API",
    description="Sistema Distribuido de Análisis Auditivo - Transformación de literatura a MIDI",
    version="2.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Montar archivos estáticos
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/resources", StaticFiles(directory="resources"), name="resources")
app.mount("/resultados", StaticFiles(directory="resultados"), name="resultados")


# ==================== MODELOS ====================

class UserEmail(BaseModel):
    email: EmailStr

class ChatMessage(BaseModel):
    usuario: str
    mensaje: str

class ConfigNodo(BaseModel):
    nodo: str
    archivo: str
    parametros: Optional[Dict[str, Any]] = {}

class TriviaRespuesta(BaseModel):
    jugador: str
    respuesta: str


# ==================== GESTIÓN DE WEBSOCKETS ====================

class ConnectionManager:
    """Gestiona conexiones WebSocket para tiempo real"""
    
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {
            "dashboard": [],
            "chat": [],
            "trivia": [],
            "eventos": []
        }
    
    async def connect(self, websocket: WebSocket, channel: str = "eventos"):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = []
        self.active_connections[channel].append(websocket)
    
    def disconnect(self, websocket: WebSocket, channel: str = "eventos"):
        if channel in self.active_connections:
            if websocket in self.active_connections[channel]:
                self.active_connections[channel].remove(websocket)
    
    async def send_personal(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except:
            pass
    
    async def broadcast(self, message: str, channel: str = "eventos"):
        if channel in self.active_connections:
            for connection in self.active_connections[channel]:
                try:
                    await connection.send_text(message)
                except:
                    pass
    
    async def broadcast_json(self, data: dict, channel: str = "eventos"):
        await self.broadcast(json.dumps(data), channel)

manager = ConnectionManager()


# ==================== ESTADO GLOBAL ====================

class EstadoSistema:
    """Mantiene estado del sistema para la API"""
    
    def __init__(self):
        self.servidor_host = "localhost"
        self.servidor_port = 5000
        self.eventos = []
        self.max_eventos = 500
        self.chat_historial = []
        self.nodos_estado = {}
        self.juego_estado = {
            "activo": False,
            "jugadores": {},
            "ronda": 0,
            "pregunta_actual": None
        }
    
    def agregar_evento(self, tipo: str, datos: dict):
        evento = {
            "timestamp": datetime.now().isoformat(),
            "tipo": tipo,
            "datos": datos
        }
        self.eventos.append(evento)
        if len(self.eventos) > self.max_eventos:
            self.eventos = self.eventos[-self.max_eventos:]
        return evento
    
    def obtener_estado(self):
        return {
            "servidor": f"{self.servidor_host}:{self.servidor_port}",
            "total_eventos": len(self.eventos),
            "nodos": self.nodos_estado,
            "juego": self.juego_estado,
            "chat_mensajes": len(self.chat_historial)
        }

estado = EstadoSistema()


# ==================== ENDPOINTS REST ====================

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Sirve la página principal"""
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return HTMLResponse(content="<h1>AudioLit - Página en construcción</h1>", status_code=200)

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    """Sirve el dashboard del monitor"""
    try:
        with open("static/dashboard.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Dashboard no disponible</h1>", status_code=404)

@app.get("/chat", response_class=HTMLResponse)
async def chat_page():
    """Sirve la página de chat"""
    try:
        with open("static/chat.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Chat no disponible</h1>", status_code=404)

@app.get("/trivia", response_class=HTMLResponse)
async def trivia_page():
    """Sirve la página del juego trivia"""
    try:
        with open("static/trivia.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Trivia no disponible</h1>", status_code=404)


# --- API de Registro ---

@app.post("/register")
async def register_email(user: UserEmail):
    """Registra un email de usuario interesado"""
    file_exists = os.path.isfile('usuarios.csv')
    try:
        with open('usuarios.csv', mode='a', newline='') as file:
            writer = csv.writer(file)
            if not file_exists:
                writer.writerow(['email', 'fecha'])
            writer.writerow([user.email, datetime.now().isoformat()])
        return {"message": "Correo registrado correctamente", "email": user.email}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al guardar: {str(e)}")


# --- API de Estado del Sistema ---

@app.get("/api/estado")
async def get_estado():
    """Obtiene el estado actual del sistema"""
    return estado.obtener_estado()

@app.get("/api/eventos")
async def get_eventos(desde: int = 0, limite: int = 100):
    """Obtiene eventos del sistema"""
    eventos = estado.eventos[desde:desde + limite]
    return {
        "total": len(estado.eventos),
        "desde": desde,
        "eventos": eventos
    }

@app.get("/api/nodos")
async def get_nodos():
    """Obtiene estado de los nodos procesadores"""
    return {
        "nodos": estado.nodos_estado,
        "total": len(estado.nodos_estado)
    }


# --- API de Documentación del Proyecto ---

@app.get("/api/docs/arquitectura")
async def get_arquitectura():
    """Documentación de la arquitectura del sistema"""
    return {
        "nombre": "AudioLit - Sistema Distribuido de Análisis Auditivo",
        "version": "2.0.0",
        "componentes": {
            "servidor": {
                "descripcion": "Servidor TCP/IP central que coordina todas las comunicaciones",
                "puerto": 5000,
                "funciones": [
                    "Gestión de clientes (Chat, Monitor, Nodos, Jugadores)",
                    "Chat bidireccional con mensajes privados",
                    "Coordinación del juego de trivia",
                    "Recepción y procesamiento de eventos MIDI"
                ]
            },
            "monitor": {
                "descripcion": "Cliente orquestador que distribuye tareas y visualiza estado",
                "funciones": [
                    "Envío de configuración a nodos (archivo, parámetros)",
                    "Recepción de eventos 'evento_sonado'",
                    "Visualización de progreso en tiempo real"
                ]
            },
            "nodos": {
                "descripcion": "Procesadores de texto que generan MIDI",
                "algoritmo": {
                    "1_tokenizacion": "División en oraciones y palabras",
                    "2_cuantificacion": "Cálculo de valor numérico (longitud, frecuencia, ASCII)",
                    "3_normalizacion": "Mapeo a rango MIDI [0,127]: f(x) = (x-min)*127/(max-min)",
                    "4_generacion": "Creación de mensajes MIDI con librería mido"
                }
            },
            "api_fastapi": {
                "descripcion": "API REST y WebSocket para interfaz web",
                "endpoints": [
                    "GET / - Página principal",
                    "GET /dashboard - Monitor web",
                    "GET /chat - Interfaz de chat",
                    "GET /trivia - Juego de preguntas",
                    "GET /api/estado - Estado del sistema",
                    "WebSocket /ws/eventos - Eventos en tiempo real"
                ]
            }
        },
        "flujo_datos": [
            "1. Monitor envía CONFIG a nodos vía servidor",
            "2. Nodos procesan texto → generan eventos MIDI",
            "3. Nodos envían EVENTO_SONADO al completar cada hito",
            "4. Servidor retransmite eventos al Monitor y API",
            "5. WebSocket actualiza dashboard en tiempo real"
        ],
        "obras_literarias": [
            {"nombre": "Don Quijote de la Mancha", "autor": "Miguel de Cervantes"},
            {"nombre": "Cantar de mio Cid", "autor": "Anónimo"}
        ]
    }

@app.get("/api/docs/midi")
async def get_midi_docs():
    """Documentación del algoritmo MIDI"""
    return {
        "algoritmo": "Conversión Texto → MIDI",
        "pasos": {
            "1_tokenizacion": {
                "descripcion": "División del texto en unidades procesables",
                "metodos": [
                    "Oraciones: split por [.!?]",
                    "Palabras: regex \\b[a-záéíóúüñ]+\\b"
                ]
            },
            "2_cuantificacion": {
                "descripcion": "Cálculo de valor numérico para cada oración",
                "metricas": {
                    "longitud_promedio": "Complejidad léxica (peso: 5)",
                    "complejidad_sintactica": "Comas, conjunciones (peso: 3)",
                    "valor_ascii": "Suma ASCII letras únicas (peso: 2)",
                    "num_palabras": "Para velocidad (intensidad)"
                },
                "formula": "valor = long_promedio*5 + complejidad*3 + (ascii/26)*2"
            },
            "3_normalizacion": {
                "descripcion": "Mapeo a rango MIDI estándar",
                "formula": "f(x) = (x - min) * (rango_max - rango_min) / (max - min) + rango_min",
                "rangos": {
                    "nota": "[36, 96] (C2 a C7)",
                    "velocidad": "[40, 127]",
                    "duracion": "[0.2, 1.0] segundos"
                }
            },
            "4_generacion": {
                "descripcion": "Creación de archivo MIDI",
                "libreria": "mido",
                "escalas_disponibles": ["mayor", "menor", "pentatonica", "dorica", "cromatica"],
                "ajuste_escala": "Las notas se ajustan al grado más cercano de la escala"
            }
        }
    }


# --- API del Chat ---

@app.get("/api/chat/historial")
async def get_chat_historial(limite: int = 50):
    """Obtiene historial de chat"""
    return {
        "mensajes": estado.chat_historial[-limite:],
        "total": len(estado.chat_historial)
    }

@app.post("/api/chat/enviar")
async def enviar_mensaje_chat(mensaje: ChatMessage):
    """Envía un mensaje al chat (se retransmite vía WebSocket)"""
    chat_entry = {
        "timestamp": datetime.now().isoformat(),
        "usuario": mensaje.usuario,
        "mensaje": mensaje.mensaje
    }
    estado.chat_historial.append(chat_entry)
    estado.agregar_evento("chat_mensaje", chat_entry)
    
    # Broadcast vía WebSocket
    await manager.broadcast_json({"tipo": "chat", "datos": chat_entry}, "chat")
    
    return {"status": "ok", "mensaje": chat_entry}


# --- API del Juego Trivia ---

@app.get("/api/trivia/estado")
async def get_trivia_estado():
    """Obtiene estado del juego de trivia"""
    return estado.juego_estado

@app.get("/api/trivia/preguntas")
async def get_trivia_preguntas():
    """Obtiene lista de preguntas disponibles (sin respuestas correctas)"""
    # Importar preguntas del servidor
    preguntas = [
        {"pregunta": "¿Cuál es el nombre real de Don Quijote?", "obra": "El Quijote"},
        {"pregunta": "¿Cómo se llama el escudero de Don Quijote?", "obra": "El Quijote"},
        {"pregunta": "¿Cuál es el nombre del caballo de Don Quijote?", "obra": "El Quijote"},
        {"pregunta": "¿Cuál es el nombre real del Cid Campeador?", "obra": "Mío Cid"},
        {"pregunta": "¿Cómo se llama la espada más famosa del Cid?", "obra": "Mío Cid"},
        {"pregunta": "¿Qué ciudad conquistó el Cid y gobernó hasta su muerte?", "obra": "Mío Cid"},
    ]
    return {"preguntas": preguntas, "total": len(preguntas)}


# --- Archivos MIDI Generados ---

@app.get("/api/midi/archivos")
async def get_midi_archivos():
    """Lista archivos MIDI generados"""
    midi_dir = "resultados/midi"
    archivos = []
    if os.path.exists(midi_dir):
        for f in os.listdir(midi_dir):
            if f.endswith('.mid'):
                ruta = os.path.join(midi_dir, f)
                archivos.append({
                    "nombre": f,
                    "ruta": f"/resultados/midi/{f}",
                    "tamaño": os.path.getsize(ruta),
                    "fecha": datetime.fromtimestamp(os.path.getmtime(ruta)).isoformat()
                })
    return {"archivos": archivos}

@app.get("/api/midi/descargar/{nombre}")
async def descargar_midi(nombre: str):
    """Descarga un archivo MIDI"""
    ruta = f"resultados/midi/{nombre}"
    if os.path.exists(ruta):
        return FileResponse(ruta, filename=nombre, media_type="audio/midi")
    raise HTTPException(status_code=404, detail="Archivo no encontrado")


# ==================== WEBSOCKETS ====================

@app.websocket("/ws/eventos")
async def websocket_eventos(websocket: WebSocket):
    """WebSocket para eventos del sistema en tiempo real"""
    await manager.connect(websocket, "eventos")
    try:
        # Enviar estado inicial
        await manager.send_personal(json.dumps({
            "tipo": "estado_inicial",
            "datos": estado.obtener_estado()
        }), websocket)
        
        while True:
            # Mantener conexión y recibir mensajes
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                msg = json.loads(data)
                
                if msg.get("tipo") == "ping":
                    await manager.send_personal(json.dumps({"tipo": "pong"}), websocket)
                
                elif msg.get("tipo") == "solicitar_estado":
                    await manager.send_personal(json.dumps({
                        "tipo": "estado",
                        "datos": estado.obtener_estado()
                    }), websocket)
            
            except asyncio.TimeoutError:
                # Enviar ping para mantener conexión
                await manager.send_personal(json.dumps({"tipo": "ping"}), websocket)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, "eventos")
    except Exception as e:
        manager.disconnect(websocket, "eventos")


@app.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket para chat en tiempo real"""
    await manager.connect(websocket, "chat")
    usuario = "Anónimo"
    
    try:
        # Enviar historial reciente
        await manager.send_personal(json.dumps({
            "tipo": "historial",
            "mensajes": estado.chat_historial[-20:]
        }), websocket)
        
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg.get("tipo") == "identificar":
                usuario = msg.get("usuario", "Anónimo")
                await manager.broadcast_json({
                    "tipo": "sistema",
                    "mensaje": f"{usuario} se ha unido al chat"
                }, "chat")
            
            elif msg.get("tipo") == "mensaje":
                chat_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "usuario": usuario,
                    "mensaje": msg.get("mensaje", "")
                }
                estado.chat_historial.append(chat_entry)
                await manager.broadcast_json({
                    "tipo": "mensaje",
                    "datos": chat_entry
                }, "chat")
            
            elif msg.get("tipo") == "privado":
                # Mensaje privado (se enviaría solo al destinatario)
                pass
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, "chat")
        await manager.broadcast_json({
            "tipo": "sistema",
            "mensaje": f"{usuario} ha salido del chat"
        }, "chat")
    except Exception:
        manager.disconnect(websocket, "chat")


@app.websocket("/ws/trivia")
async def websocket_trivia(websocket: WebSocket):
    """WebSocket para juego de trivia en tiempo real"""
    await manager.connect(websocket, "trivia")
    jugador = "Jugador"
    
    try:
        # Enviar estado actual del juego
        await manager.send_personal(json.dumps({
            "tipo": "estado_juego",
            "datos": estado.juego_estado
        }), websocket)
        
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg.get("tipo") == "unirse":
                jugador = msg.get("nombre", "Jugador")
                estado.juego_estado["jugadores"][jugador] = 0
                await manager.broadcast_json({
                    "tipo": "jugador_unido",
                    "jugador": jugador,
                    "jugadores": estado.juego_estado["jugadores"]
                }, "trivia")
            
            elif msg.get("tipo") == "respuesta":
                # Procesar respuesta
                respuesta = msg.get("respuesta")
                # Aquí se verificaría la respuesta
                await manager.send_personal(json.dumps({
                    "tipo": "resultado_respuesta",
                    "correcto": False,  # Placeholder
                    "puntos": estado.juego_estado["jugadores"].get(jugador, 0)
                }), websocket)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, "trivia")
        if jugador in estado.juego_estado["jugadores"]:
            del estado.juego_estado["jugadores"][jugador]
        await manager.broadcast_json({
            "tipo": "jugador_salio",
            "jugador": jugador
        }, "trivia")


@app.websocket("/ws/dashboard")
async def websocket_dashboard(websocket: WebSocket):
    """WebSocket para dashboard del monitor"""
    await manager.connect(websocket, "dashboard")
    
    try:
        while True:
            # Enviar actualizaciones periódicas
            await manager.send_personal(json.dumps({
                "tipo": "actualizacion",
                "datos": estado.obtener_estado(),
                "eventos_recientes": estado.eventos[-10:]
            }), websocket)
            
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=2)
                msg = json.loads(data)
                
                if msg.get("tipo") == "comando":
                    # Procesar comandos del dashboard
                    pass
            except asyncio.TimeoutError:
                continue
    
    except WebSocketDisconnect:
        manager.disconnect(websocket, "dashboard")


# ==================== INICIALIZACIÓN ====================

@app.on_event("startup")
async def startup_event():
    """Evento de inicio de la aplicación"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║         🎵 AUDIOLIT API - FastAPI + WebSockets 🎵            ║
╠══════════════════════════════════════════════════════════════╣
║  Endpoints principales:                                      ║
║    GET  /           - Página principal                       ║
║    GET  /dashboard  - Dashboard del Monitor                  ║
║    GET  /chat       - Interfaz de Chat                       ║
║    GET  /trivia     - Juego de Trivia                        ║
║    GET  /api/docs   - Documentación automática               ║
║                                                              ║
║  WebSockets:                                                 ║
║    /ws/eventos   - Eventos en tiempo real                    ║
║    /ws/chat      - Chat en tiempo real                       ║
║    /ws/trivia    - Juego trivia en tiempo real               ║
║    /ws/dashboard - Actualizaciones del dashboard             ║
╚══════════════════════════════════════════════════════════════╝
    """)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
