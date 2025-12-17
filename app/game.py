import random
from enum import Enum


class GameStatus(str, Enum):
    """Estado posible de una partida de Buscaminas."""
    ONGOING = "ongoing"
    LOST = "lost"
    WON = "won"


class Cell:
    """Representa una celda individual del tablero interno."""

    def __init__(self) -> None:
        # ¿Esta celda tiene una mina?
        self.has_mine: bool = False
        # ¿Esta celda ya fue revelada al jugador?
        self.is_revealed: bool = False
        # ¿El jugador puso una bandera en esta celda?
        self.has_flag: bool = False
        # Cantidad de minas en las 8 celdas vecinas (0-8).
        self.adjacent_mines: int = 0


def cell_to_symbol(cell: Cell) -> str:
    """
    Convierte una celda interna a un símbolo para el tablero de la API.

    Convención:
      - "e" : oculta sin bandera
      - "b" : oculta con bandera
      - "m" : mina revelada
      - "0"-"8" : revelada sin mina, número de minas alrededor
    """
    # No revelada
    if not cell.is_revealed:
        if cell.has_flag:
            return "b"
        else:
            return "e"

    # Revelada
    if cell.has_mine:
        return "m"
    else:
        return str(cell.adjacent_mines)


class Game:
    """Modelo de una partida completa de Buscaminas."""

    def __init__(self, game_id: int, rows: int, cols: int, mines: int) -> None:
        self.id = game_id
        self.rows = rows
        self.cols = cols
        self.mines_total = mines
        self.status = GameStatus.ONGOING

        # Matriz rows x cols de objetos Cell
        self.board: list[list[Cell]] = self._create_empty_board()

        # Colocamos minas y calculamos los números
        self._place_mines()
        self._compute_adjacent_mines()

    # ---------- Métodos internos de inicialización ----------

    def _create_empty_board(self) -> list[list[Cell]]:
        """Crea un tablero vacío (sin minas, sin números)."""
        return [
            [Cell() for _ in range(self.cols)]
            for _ in range(self.rows)
        ]

    def _place_mines(self) -> None:
        """
        Coloca las minas en posiciones aleatorias sin repetir celdas.

        Estrategia:
          - Generar la lista de todas las posiciones posibles.
          - Mezclar (shuffle).
          - Tomar las primeras `self.mines_total` posiciones y poner minas ahí.
        """
        all_positions: list[tuple[int, int]] = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
        ]

        random.shuffle(all_positions)
        mine_positions = all_positions[: self.mines_total]

        for r, c in mine_positions:
            self.board[r][c].has_mine = True

    def _compute_adjacent_mines(self) -> None:
        """
        Para cada celda sin mina, calcula cuántas minas tiene alrededor.
        """
        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.board[r][c]

                if cell.has_mine:
                    # Si tiene mina, el número alrededor no nos importa para la lógica.
                    continue

                count = 0
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        # (0,0) sería la celda misma; la salteamos
                        if dr == 0 and dc == 0:
                            continue

                        nr = r + dr
                        nc = c + dc

                        # Chequeo de límites para no salir del tablero
                        if 0 <= nr < self.rows and 0 <= nc < self.cols:
                            neighbor = self.board[nr][nc]
                            if neighbor.has_mine:
                                count += 1

                cell.adjacent_mines = count

    # ---------- Lógica principal del juego ----------

    def reveal(self, row: int, col: int) -> None:
        """
        Revela la celda (row, col) y aplica la lógica de perder, cascada, etc.
        """
        # Si el juego ya terminó, ignoramos
        if self.status != GameStatus.ONGOING:
            return

        # Índices inválidos -> ignoramos (se podría lanzar excepción, si se quiere)
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return

        cell = self.board[row][col]

        # Si ya está revelada, nada que hacer
        if cell.is_revealed:
            return

        # Si tiene bandera, no la revelamos (el jugador debe sacar la bandera antes)
        if cell.has_flag:
            return

        # Si hay mina -> perdemos
        if cell.has_mine:
            cell.is_revealed = True
            self.status = GameStatus.LOST
            # Opcional: mostrar todas las minas al perder
            self._reveal_all_mines()
            return

        # Si no hay mina -> revelar zona segura (cascada de ceros)
        self._reveal_safe_area(row, col)

        # Después de revelar, chequeamos si ya ganamos
        if self._all_safe_cells_revealed():
            self.status = GameStatus.WON

    def _reveal_safe_area(self, start_row: int, start_col: int) -> None:
        """
        Revela la celda inicial. Si es un 0, expande a vecinos sin mina
        hasta agotar la zona segura (cascada).
        """
        stack: list[tuple[int, int]] = [(start_row, start_col)]

        while stack:
            r, c = stack.pop()
            cell = self.board[r][c]

            # Si ya está revelada o tiene bandera, la salteamos
            if cell.is_revealed or cell.has_flag:
                continue

            cell.is_revealed = True

            # Si tiene minas alrededor (>0), revelamos pero no expandimos desde acá
            if cell.adjacent_mines > 0:
                continue

            # Si es 0, expandimos a vecinos sin mina
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue

                    nr = r + dr
                    nc = c + dc

                    if 0 <= nr < self.rows and 0 <= nc < self.cols:
                        neighbor = self.board[nr][nc]
                        if (not neighbor.is_revealed) and (not neighbor.has_mine):
                            stack.append((nr, nc))

    def toggle_flag(self, row: int, col: int) -> None:
        """
        Coloca o quita una bandera en la celda (row, col).
        No permite poner banderas en celdas reveladas ni cuando el juego ya terminó.
        """
        if self.status != GameStatus.ONGOING:
            return

        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return

        cell = self.board[row][col]

        # No ponemos banderas en celdas ya abiertas
        if cell.is_revealed:
            return

        cell.has_flag = not cell.has_flag

    def _all_safe_cells_revealed(self) -> bool:
        """Devuelve True si todas las celdas sin mina están reveladas."""
        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.board[r][c]
                if not cell.has_mine and not cell.is_revealed:
                    return False
        return True

    def _reveal_all_mines(self) -> None:
        """Revela todas las minas (por ejemplo, al perder)."""
        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.board[r][c]
                if cell.has_mine:
                    cell.is_revealed = True

    # ---------- Conversión a formato para API ----------

    def to_tablero(self) -> list[list[str]]:
        """
        Devuelve el tablero en formato de matriz de símbolos para la API.
        """
        result: list[list[str]] = []

        for r in range(self.rows):
            fila_simbolos: list[str] = []
            for c in range(self.cols):
                cell = self.board[r][c]
                symbol = cell_to_symbol(cell)
                fila_simbolos.append(symbol)
            result.append(fila_simbolos)

        return result

    def to_dict(self) -> dict:
        """
        Devuelve un diccionario con el estado de la partida,
        listo para ser convertido a JSON en la API.
        """
        return {
            "id": self.id,
            "filas": self.rows,
            "columnas": self.cols,
            "estado": self.status.value,
            "tablero": self.to_tablero(),
        }
