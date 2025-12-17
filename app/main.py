from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.game import Game, GameStatus
from fastapi.middleware.cors import CORSMiddleware



# --------- Modelos de entrada (lo que el cliente manda en el body) --------- #

class CrearPartidaRequest(BaseModel):
    filas: int
    columnas: int
    minas: int


class CoordenadaCelda(BaseModel):
    row: int
    col: int


# --------- Inicializamos la app FastAPI --------- #

app = FastAPI(
    title="Buscaminas API",
    description="API para jugar Buscaminas desde un cliente (frontend).",
    version="0.1.0",
)

# Habilitar CORS para que el navegador pueda llamar a la API desde otras páginas
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # en desarrollo dejamos todo abierto
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Acá vamos a guardar las partidas en memoria.
# Clave: id de la partida (int), valor: objeto Game.
games: dict[int, Game] = {}
next_id: int = 1


# --------- Endpoints --------- #

@app.post("/games", status_code=201)
def crear_partida(req: CrearPartidaRequest):
    """
    Crea una nueva partida de Buscaminas.

    Espera un JSON como:
    {
      "filas": 9,
      "columnas": 9,
      "minas": 10
    }
    """
    global next_id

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
    Devuelve el estado actual de una partida.
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    return game.to_dict()


@app.post("/games/{game_id}/reveal")
def revelar_celda(game_id: int, coord: CoordenadaCelda):
    """
    Revela una celda (row, col) de la partida indicada.
    Espera un JSON:
    {
      "row": 3,
      "col": 5
    }
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    game.reveal(coord.row, coord.col)
    return game.to_dict()


@app.post("/games/{game_id}/flag")
def alternar_bandera(game_id: int, coord: CoordenadaCelda):
    """
    Coloca o quita una bandera en (row, col) de la partida indicada.
    Espera un JSON:
    {
      "row": 3,
      "col": 5
    }
    """
    game = games.get(game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="Partida no encontrada")

    game.toggle_flag(coord.row, coord.col)
    return game.to_dict()
