# 🎵 AudioLit - Sistema Distribuido de Análisis Auditivo

## Descripción del Proyecto

**AudioLit** es un sistema distribuido que transforma obras literarias clásicas en composiciones musicales MIDI. El sistema analiza la estructura lingüística de textos como "El Quijote" y "El Cantar de Mío Cid" para generar secuencias de notas musicales basadas en la complejidad gramatical y semántica del texto.

### Características Principales

- 🖥️ **Arquitectura Distribuida**: Servidor central TCP/IP con múltiples nodos procesadores
- 🎹 **Generación MIDI**: Algoritmo de tokenización, cuantificación y normalización para conversión texto→música
- 💬 **Chat Bidireccional**: Sistema de mensajería con soporte para mensajes públicos y privados
- 🎮 **Juego de Trivia**: Preguntas sobre las obras literarias sincronizadas en tiempo real
- 🌐 **API REST + WebSockets**: Interfaz web moderna con actualizaciones en tiempo real
- 📊 **Dashboard de Monitor**: Visualización del estado del sistema y progreso de procesamiento

---

## Arquitectura del Sistema

```
                    ┌─────────────────────────────────────┐
                    │           API FastAPI               │
                    │         (Puerto 8000)               │
                    │   REST + WebSockets + Dashboard     │
                    └──────────────┬──────────────────────┘
                                   │
┌──────────────┐    ┌──────────────┴──────────────┐    ┌──────────────┐
│   Monitor    │◄───│       Servidor TCP/IP       │◄───│    Chat      │
│ Orquestador  │───►│        (Puerto 5000)        │───►│  Clientes    │
└──────────────┘    └──────────────┬──────────────┘    └──────────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
    ┌─────────┴─────────┐ ┌───────┴────────┐ ┌────────┴────────┐
    │  Nodo Quijote     │ │  Nodo Mío Cid  │ │  Nodo Genérico  │
    │  (Procesador)     │ │  (Procesador)  │ │   (Procesador)  │
    └───────────────────┘ └────────────────┘ └─────────────────┘
```

---

## Requisitos del Sistema

### Software Requerido

- **Python 3.8+** (recomendado 3.10+)
- **pip** (gestor de paquetes de Python)

### Dependencias

```bash
pip install -r requirements.txt
```

**Paquetes principales:**
- `fastapi` - Framework web asíncrono
- `uvicorn` - Servidor ASGI
- `websockets` - Comunicación en tiempo real
- `mido` - Generación y manipulación de archivos MIDI
- `pydantic` - Validación de datos

---

## Instalación

### 1. Clonar/Descargar el Proyecto

```bash
cd /ruta/al/proyecto/audiolit_proyecto
```

### 2. Crear Entorno Virtual (Recomendado)

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# o
venv\Scripts\activate     # Windows
```

### 3. Instalar Dependencias

```bash
pip install -r requirements.txt
```

### 4. Verificar Estructura de Archivos

```
audiolit_proyecto/
├── servidor.py           # Servidor TCP/IP principal
├── monitor.py            # Cliente orquestador
├── nodo_procesador.py    # Nodos de procesamiento MIDI
├── cliente_chat.py       # Cliente de chat por terminal
├── main.py               # API FastAPI
├── requirements.txt      # Dependencias
├── INSTRUCCIONES.md      # Este archivo
├── static/               # Archivos web
│   ├── index.html        # Página principal
│   ├── dashboard.html    # Dashboard del monitor
│   ├── chat.html         # Interfaz de chat
│   └── trivia.html       # Juego de trivia
├── textos/               # Textos literarios
│   ├── quijote.txt       # Don Quijote de la Mancha
│   └── mio_cid.txt       # Cantar de mio Cid
├── resources/            # Recursos multimedia
│   └── Video_DemostrativoSD.mp4
└── resultados/           # Salidas del sistema
    ├── logs/             # Logs del servidor
    └── midi/             # Archivos MIDI generados
```

---

## Ejecución del Sistema

### Opción A: Ejecución Completa (Recomendado)

Abrir **4 terminales** y ejecutar en orden:

#### Terminal 1: Servidor TCP/IP
```bash
python servidor.py --port 5000
```

#### Terminal 2: API FastAPI
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
O simplemente:
```bash
python main.py
```

#### Terminal 3: Monitor (Opcional)
```bash
python monitor.py --port 5000
```

#### Terminal 4: Nodo Procesador
```bash
# Para El Quijote:
python nodo_procesador.py --quijote --port 5000

# Para Mío Cid:
python nodo_procesador.py --miocid --port 5000

# Archivo personalizado:
python nodo_procesador.py --nombre MI_NODO --archivo textos/mi_texto.txt
```

### Opción B: Solo Interfaz Web

```bash
# Terminal 1: Servidor
python servidor.py

# Terminal 2: API Web
python main.py
```

Luego acceder a: **http://localhost:8000**

---

## Guía de Uso

### 🌐 Interfaz Web (Puerto 8000)

| URL | Descripción |
|-----|-------------|
| `http://localhost:8000` | Página principal con información del proyecto |
| `http://localhost:8000/dashboard` | Dashboard del monitor en tiempo real |
| `http://localhost:8000/chat` | Chat web bidireccional |
| `http://localhost:8000/trivia` | Juego de trivia literaria |
| `http://localhost:8000/api/docs` | Documentación automática de la API |

### 💬 Chat por Terminal

```bash
python cliente_chat.py --nombre "TuNombre"
```

**Comandos disponibles:**
- `/w usuario mensaje` - Enviar mensaje privado
- `/list` - Ver usuarios conectados
- `/help` - Ver ayuda
- `/quit` - Salir

### 🎛️ Monitor/Orquestador

```bash
python monitor.py
```

**Comandos del monitor:**
- `config NODO_QUIJOTE textos/quijote.txt` - Configurar nodo
- `iniciar` - Iniciar todos los nodos
- `estado` - Ver estado del sistema
- `nodos` - Ver nodos conectados
- `juego` - Iniciar juego de trivia
- `salir` - Desconectar

### 🎹 Nodos Procesadores

```bash
# Modo espera (aguarda configuración del Monitor):
python nodo_procesador.py --quijote --esperar

# Modo directo (procesa inmediatamente):
python nodo_procesador.py --quijote --max 50
```

**Parámetros:**
- `--quijote` / `-q` - Usar configuración El Quijote
- `--miocid` / `-c` - Usar configuración Mío Cid
- `--archivo` / `-a` - Archivo de texto personalizado
- `--max` / `-m` - Máximo de oraciones a procesar (default: 100)
- `--esperar` / `-e` - Esperar configuración del Monitor
- `--host` - Host del servidor (default: localhost)
- `--port` / `-p` - Puerto del servidor (default: 5000)

---

## Puertos Utilizados

| Puerto | Servicio | Descripción |
|--------|----------|-------------|
| 5000 | Servidor TCP/IP | Comunicación de sockets (Chat, Monitor, Nodos, Juego) |
| 8000 | API FastAPI | Interfaz web, REST API, WebSockets |

---

## Algoritmo MIDI

### Proceso de Conversión Texto → Música

1. **Tokenización**
   - División del texto en oraciones (separadores: `.`, `!`, `?`)
   - División de oraciones en palabras

2. **Cuantificación**
   - Longitud promedio de palabras (complejidad léxica)
   - Complejidad sintáctica (comas, conjunciones)
   - Valor ASCII ponderado de letras únicas

3. **Normalización**
   ```
   f(x) = (x - min) × (rango_max - rango_min) / (max - min) + rango_min
   ```
   - Notas: [36, 96] (C2 a C7)
   - Velocidad: [40, 127]

4. **Generación MIDI**
   - Ajuste a escala musical (mayor, menor, pentatónica, dórica)
   - Creación de archivo `.mid` con librería `mido`

---

## Troubleshooting

### Error: "Puerto ya en uso"
```bash
# Linux/Mac:
lsof -i :5000
kill -9 <PID>

# Windows:
netstat -ano | findstr :5000
taskkill /PID <PID> /F
```

### Error: "mido no disponible"
```bash
pip install mido
```
El sistema funciona en "modo simulación" si mido no está instalado.

### Error: "Conexión rechazada"
- Verificar que el servidor esté ejecutándose
- Verificar que el puerto sea correcto
- Verificar firewall/antivirus

### WebSocket no conecta
- Verificar que la API FastAPI esté ejecutándose en puerto 8000
- Probar en otro navegador
- Verificar la consola del navegador (F12)

### Archivos MIDI no se generan
- Verificar que exista la carpeta `resultados/midi/`
- Verificar permisos de escritura
- Verificar que `mido` esté instalado

---

## Ejemplos de Uso

### Ejemplo 1: Procesamiento Básico

```bash
# Terminal 1
python servidor.py

# Terminal 2
python nodo_procesador.py --quijote --max 20

# Los eventos MIDI aparecerán en el log del servidor
```

### Ejemplo 2: Chat Múltiples Usuarios

```bash
# Terminal 1
python servidor.py

# Terminal 2
python cliente_chat.py -n "Usuario1"

# Terminal 3
python cliente_chat.py -n "Usuario2"

# Ahora pueden chatear entre sí
# /w Usuario2 Hola! (mensaje privado)
```

### Ejemplo 3: Sistema Completo con Web

```bash
# Terminal 1
python servidor.py

# Terminal 2
python main.py

# Abrir navegador: http://localhost:8000
# - Usar Dashboard para monitorear
# - Usar Chat web para comunicarse
# - Jugar Trivia literaria
```

---

## Estructura de Mensajes (Protocolo)

### Handshake de Conexión
```
Cliente → Servidor: TIPO|NOMBRE
Servidor → Cliente: BIENVENIDO|NOMBRE_ASIGNADO|TIPO
```

### Mensajes de Chat
```
CHAT|usuario|mensaje          # Mensaje público
PRIVADO|remitente|mensaje     # Mensaje privado
MSG|SISTEMA|mensaje           # Mensaje del sistema
```

### Mensajes de Nodos
```
CONFIG|archivo|parametros_json    # Configuración del Monitor
INICIAR                           # Señal de inicio
MIDI_EVENT|tipo|nota|velocidad|texto
EVENTO_SONADO|num|total|nota|velocidad|texto
PROGRESO|porcentaje|actual|total
COMPLETADO
```

---

## Créditos

**Proyecto de Sistemas Distribuidos 2025-2026**

Desarrollado con:
- Python 3.x
- FastAPI
- WebSockets
- TCP/IP Sockets
- Mido (MIDI)

Textos utilizados:
- "Don Quijote de la Mancha" - Miguel de Cervantes
- "Cantar de mio Cid" - Anónimo

---

## Licencia

Proyecto académico - Uso educativo
