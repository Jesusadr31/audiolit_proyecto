#!/usr/bin/env python3
"""
AudioLit - Nodo Quijote
Wrapper para procesar El Quijote usando el nodo procesador
"""
from nodo_procesador import NodoQuijote

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Nodo Quijote AudioLit")
    parser.add_argument("--host", default="localhost", help="Host del servidor")
    parser.add_argument("--port", "-p", type=int, default=5000, help="Puerto")
    parser.add_argument("--max", "-m", type=int, default=100, help="Máximo oraciones")
    parser.add_argument("--esperar", "-e", action="store_true", help="Esperar config")
    args = parser.parse_args()
    
    nodo = NodoQuijote(host=args.host, port=args.port)
    nodo.ejecutar(modo_espera=args.esperar, max_oraciones=args.max)
