from typing import Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.game import Game, GameStatus


# ---------- Modelos para parsear el JSON de entrada ----------

class CrearPartidaRequest(BaseModel):
    """
    Formato del cuerpo (JSON) para crear una partida nueva.

    Ejemplo de JSON de entrada:
    {
      "filas": 9,
      "columnas": 9,
      "minas": 10
    }
    """
    filas: int
    columnas: int
    minas: int


class CoordenadaCelda(BaseModel):
    """
    Formato del cuerpo (JSON) para revelar o poner bandera
    en una celda.

    Ejemplo:
    {
      "row": 3,
      "col": 5
    }
    """
    row: int
    col: int


# ---------- Inicializamos FastAPI ----------

app = FastAPI(
    title="Buscaminas API",
    description="API para jugar Buscaminas desde un frontend.",
    version="0.2.0",
)

# Middleware CORS para permitir que el frontend (index.html)
# pueda hacer fetch a esta API desde el navegador.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # en desarrollo, dejamos todo abierto
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# "Base de datos" en memoria de partidas
games: Dict[int, Game] = {}
next_id: int = 1

# Registro en memoria de victorias (para ranking)
# Clave: id de partida, Valor: diccionario con datos resueltos
victories: Dict[int, Dict] = {}


# ---------- Endpoints ----------

@app.post("/games", status_code=201)
def crear_partida(req: CrearPartidaRequest):
    """
    Crea una nueva partida de Buscaminas.

    Valida parámetros básicos:
    - al menos 2x2,
    - al menos 1 mina,
    - no más minas que celdas-1.
    """
    # Validaciones de negocio
    if req.filas < 2 or req.columnas < 2:
        raise HTTPException(
            status_code=400,
            detail="El tablero debe tener al menos 2 filas y 2 columnas.",
        )

    total_celdas = req.filas * req.columnas

    if req.minas < 1:
        raise HTTPException(
            status_code=400,
            detail="Debe haber al menos 1 mina.",
        )

    if req.minas >= total_celdas:
        raise HTTPException(
            status_code=400,
            detail="No puede haber tantas minas como celdas (debe quedar al menos una celda libre).",
        )

    global next_id

    # Crear la partida (las minas se colocan en el primer click)
    game = Game(
        game_id=next_id,
        rows=req.filas,
        cols=req.columnas,
        mines=req.minas,
    )

    games[next_id] = game
    game_id = next_id
    next_id += 1

    return game.to_dict()


@app.get("/games/{game_id}")
def obtener_partida(game_id: int):
    """
    Devuelve el estado actual de una partida por id.
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    return game.to_dict()


@app.post("/games/{game_id}/reveal")
def revelar_celda(game_id: int, coord: CoordenadaCelda):
    """
    Revela una celda de la partida indicada.

    El body debe ser un JSON:
    {
      "row": <fila>,
      "col": <columna>
    }
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    # Lógica de revelar (incluye primer click, cascada, chord, etc.)
    game.reveal(coord.row, coord.col)

    # Si se ganó esta partida y todavía no estaba registrada en el ranking, la guardamos
    if game.status == GameStatus.WON and game.id not in victories:
        victories[game.id] = {
            "id": game.id,
            "filas": game.rows,
            "columnas": game.cols,
            "minas": game.mines_total,
            "tiempo_segundos": game.get_elapsed_seconds(),
        }

    return game.to_dict()


@app.post("/games/{game_id}/flag")
def alternar_bandera(game_id: int, coord: CoordenadaCelda):
    """
    Coloca o quita una bandera en una celda de la partida indicada.

    El body debe ser un JSON:
    {
      "row": <fila>,
      "col": <columna>
    }
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    game.toggle_flag(coord.row, coord.col)
    return game.to_dict()


@app.get("/scores")
def listar_victorias() -> List[Dict]:
    """
    Devuelve el listado de victorias ordenadas por mejor tiempo (menos segundos primero).

    Formato de cada entrada:
    {
      "id": <id de partida>,
      "filas": <filas>,
      "columnas": <columnas>,
      "minas": <minas>,
      "tiempo_segundos": <tiempo de la partida en segundos>
    }
    """
    ordenadas = sorted(
        victories.values(),
        key=lambda s: s["tiempo_segundos"],
    )
    return ordenadas
