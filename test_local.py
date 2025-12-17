from app.game import Game


def mostrar_tablero(game: Game) -> None:
    """Imprime el tablero en la consola, en forma legible."""
    tablero = game.to_tablero()
    for fila in tablero:
        print(" ".join(fila))


if __name__ == "__main__":
    # Crear una partida de prueba
    partida = Game(game_id=1, rows=5, cols=5, mines=5)

    print("Estado inicial de la partida:", partida.to_dict()["estado"])
    print("Tablero inicial (todo oculto):")
    mostrar_tablero(partida)

    # Revelamos una celda concreta, por ejemplo (0, 0)
    print("\nRevelo la celda (0, 0):")
    partida.reveal(0, 0)

    print("Estado después de revelar (0, 0):", partida.to_dict()["estado"])
    mostrar_tablero(partida)
