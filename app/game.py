import random
from enum import Enum
from datetime import datetime
from typing import Optional


class GameStatus(str, Enum):
    """
    Posibles estados de una partida de Buscaminas.
    Usamos Enum para evitar strings sueltos por todos lados.
    """
    ONGOING = "ongoing"  # La partida sigue en juego
    LOST = "lost"        # El jugador perdió
    WON = "won"          # El jugador ganó


class Cell:
    """
    Representa una celda del tablero interno.
    Acá guardamos TODO lo que importa de esa celda: si tiene mina,
    si está revelada, si tiene bandera, cuántas minas tiene alrededor, etc.
    """

    def __init__(self) -> None:
        # ¿Hay una mina en esta celda?
        self.has_mine: bool = False
        # ¿Está revelada (visible) para el jugador?
        self.is_revealed: bool = False
        # ¿El jugador puso una bandera acá?
        self.has_flag: bool = False
        # Número de minas en las 8 celdas vecinas
        self.adjacent_mines: int = 0


def cell_to_symbol(cell: Cell) -> str:
    """
    Convierte una celda interna (objeto Cell) a un símbolo
    que vamos a mandar al frontend.

    Convención de salida:
      - "e" : celda oculta sin bandera ("empty" escondida)
      - "b" : celda oculta con bandera
      - "m" : mina revelada
      - "0"-"8" : celda revelada sin mina, con número de minas alrededor
    """
    # Si NO está revelada, puede estar con o sin bandera
    if not cell.is_revealed:
        return "b" if cell.has_flag else "e"

    # Si está revelada y tiene mina -> se muestra como mina
    if cell.has_mine:
        return "m"

    # Revelada y sin mina -> mostramos el número
    return str(cell.adjacent_mines)


class Game:
    """
    Representa una partida completa de Buscaminas.

    Acá vive:
    - el tablero (matriz de Cell),
    - la cantidad total de minas,
    - el estado del juego,
    - timer (inicio/fin),
    - la lógica para revelar celdas, poner banderas, etc.
    """

    def __init__(self, game_id: int, rows: int, cols: int, mines: int) -> None:
        self.id = game_id
        self.rows = rows
        self.cols = cols
        self.mines_total = mines
        self.status = GameStatus.ONGOING

        # Matriz de celdas (todas vacías al inicio, sin minas todavía)
        self.board: list[list[Cell]] = self._create_empty_board()

        # Las minas se colocan recién en el primer click (para que no puedas perder de entrada)
        self.mines_placed: bool = False

        # Timer: guardamos cuándo arrancó y cuándo terminó la partida
        self.started_at: Optional[datetime] = None
        self.ended_at: Optional[datetime] = None

    # ---------- Inicialización del tablero ----------

    def _create_empty_board(self) -> list[list[Cell]]:
        """
        Crea una matriz de Cell sin minas.
        Sólo estructura vacía, sin lógica todavía.
        """
        return [
            [Cell() for _ in range(self.cols)]
            for _ in range(self.rows)
        ]

    def _place_mines(self, first_row: int, first_col: int) -> None:
        """
        Coloca las minas de forma aleatoria por el tablero,
        EVITANDO la celda del primer click (first_row, first_col).

        Esto garantiza que el primer click nunca sea una mina.
        """
        # Lista de todas las posiciones posibles, excepto la del primer click
        all_positions: list[tuple[int, int]] = [
            (r, c)
            for r in range(self.rows)
            for c in range(self.cols)
            if not (r == first_row and c == first_col)
        ]

        # Mezclamos el orden aleatoriamente
        random.shuffle(all_positions)

        # Tomamos las primeras N posiciones como minas
        mine_positions = all_positions[: self.mines_total]

        for r, c in mine_positions:
            self.board[r][c].has_mine = True

        self.mines_placed = True

    def _compute_adjacent_mines(self) -> None:
        """
        Recorre todo el tablero y, para cada celda SIN mina,
        cuenta cuántas minas tiene alrededor y guarda ese número.
        """
        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.board[r][c]

                # Si la celda es una mina, no necesitamos contarle vecinos
                if cell.has_mine:
                    continue

                count = 0
                # Recorremos las 8 posiciones vecinas (dr, dc)
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue  # la misma celda no

                        nr = r + dr
                        nc = c + dc

                        if 0 <= nr < self.rows and 0 <= nc < self.cols:
                            if self.board[nr][nc].has_mine:
                                count += 1

                cell.adjacent_mines = count

    # ---------- Timer ----------

    def _mark_game_over_if_needed(self) -> None:
        """
        Si el juego ya terminó (WIN o LOST) y no habíamos fijado
        el final, guardamos el momento de finalización.
        """
        if self.status in (GameStatus.WON, GameStatus.LOST) and self.ended_at is None:
            self.ended_at = datetime.now()

    def get_elapsed_seconds(self) -> int:
        """
        Devuelve el tiempo de partida en segundos.

        - Si la partida no empezó, devuelve 0.
        - Si empezó pero no terminó, calcula desde started_at hasta ahora.
        - Si terminó, calcula desde started_at hasta ended_at.
        """
        if self.started_at is None:
            return 0
        end = self.ended_at or datetime.now()
        delta = end - self.started_at
        return int(delta.total_seconds())

    # ---------- Lógica principal del juego ----------

    def reveal(self, row: int, col: int) -> None:
        """
        Revela la celda (row, col) y aplica la lógica:

        - Si es el primer click, coloca minas evitando esta celda,
          calcula números y arranca el timer.
        - Si la celda es mina -> perder y mostrar todas las minas.
        - Si es segura:
            - si es 0, expandimos en cascada (_reveal_safe_area)
            - si es >0, revelamos sólo esa.
        - Si ya estaba revelada, intentamos el 'chord':
            si la cantidad de banderas alrededor coincide con el número,
            revelamos las celdas ocultas sin bandera vecinas.
        """
        # Si el juego ya terminó, no hacemos nada
        if self.status != GameStatus.ONGOING:
            return

        # Fuera del tablero -> ignoramos
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return

        cell = self.board[row][col]

        # Caso: la celda ya estaba revelada -> intentamos chord (doble click)
        if cell.is_revealed:
            self._chord_reveal(row, col)
            self._mark_game_over_if_needed()
            return

        # Primer click: colocamos minas recién ahora y arrancamos el timer
        if not self.mines_placed:
            self._place_mines(row, col)
            self._compute_adjacent_mines()
            self.started_at = datetime.now()

        # No revelamos celdas donde el jugador puso bandera
        if cell.has_flag:
            return

        # Si hay mina -> perder
        if cell.has_mine:
            cell.is_revealed = True
            self.status = GameStatus.LOST
            self._reveal_all_mines()
            self._mark_game_over_if_needed()
            return

        # Si no hay mina -> cascada de zona segura
        self._reveal_safe_area(row, col)

        # Chequear si ya ganó (todas las celdas sin mina reveladas)
        if self._all_safe_cells_revealed():
            self.status = GameStatus.WON

        self._mark_game_over_if_needed()

    def _reveal_safe_area(self, start_row: int, start_col: int) -> None:
        """
        Revela la celda inicial. Si es un 0, expande a sus vecinos
        repitiendo el proceso (típica cascada de ceros del Buscaminas).
        """
        stack: list[tuple[int, int]] = [(start_row, start_col)]

        while stack:
            r, c = stack.pop()
            cell = self.board[r][c]

            # Ya estaba revelada o marcada con bandera -> no hacemos nada
            if cell.is_revealed or cell.has_flag:
                continue

            cell.is_revealed = True

            # Si tiene número > 0, no expandimos más desde acá
            if cell.adjacent_mines > 0:
                continue

            # Si es 0, agregamos sus vecinos seguros a la pila para seguir expandiendo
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

        Reglas:
        - No se puede modificar nada si el juego ya terminó.
        - No se pueden poner banderas en celdas reveladas.
        - No se pueden tener más banderas que minas totales.
        """
        if self.status != GameStatus.ONGOING:
            return

        if not (0 <= row < self.rows and 0 <= col < self.cols):
            return

        cell = self.board[row][col]

        if cell.is_revealed:
            return

        # Si todavía no tenía bandera y ya alcanzamos el máximo -> no dejamos poner más
        if not cell.has_flag and self._count_flags() >= self.mines_total:
            return

        # Alternar bandera
        cell.has_flag = not cell.has_flag

    def _count_flags(self) -> int:
        """Cuenta cuántas banderas hay actualmente en el tablero."""
        count = 0
        for r in range(self.rows):
            for c in range(self.cols):
                if self.board[r][c].has_flag:
                    count += 1
        return count

    def _all_safe_cells_revealed(self) -> bool:
        """
        Devuelve True si todas las celdas sin mina están reveladas.
        Es la condición de victoria.
        """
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

    def _chord_reveal(self, row: int, col: int) -> None:
        """
        Implementa la jugada tipo "doble click":

        Si la celda (row, col) ya está revelada, no es mina y su número > 0,
        y alrededor tiene exactamente esa cantidad de banderas,
        entonces revela todas las celdas ocultas y sin bandera alrededor.

        Si en esas celdas aparece una mina (porque una bandera estaba mal),
        el jugador pierde.
        """
        cell = self.board[row][col]

        # Sólo tiene sentido sobre celdas reveladas, sin mina, y con número > 0
        if not cell.is_revealed:
            return
        if cell.has_mine:
            return
        if cell.adjacent_mines <= 0:
            return

        flags_around = 0
        neighbors: list[tuple[int, int]] = []

        # Revisamos las 8 celdas vecinas
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue

                nr = row + dr
                nc = col + dc

                if 0 <= nr < self.rows and 0 <= nc < self.cols:
                    neighbors.append((nr, nc))
                    neighbor = self.board[nr][nc]
                    if neighbor.has_flag:
                        flags_around += 1

        # Si la cantidad de banderas no coincide con el número de la celda, no hacemos nada
        if flags_around != cell.adjacent_mines:
            return

        # Cantidad de banderas coincide -> revelamos vecinos ocultos y sin bandera
        for nr, nc in neighbors:
            neighbor = self.board[nr][nc]

            if neighbor.is_revealed or neighbor.has_flag:
                continue

            # Si hay mina -> perder
            if neighbor.has_mine:
                neighbor.is_revealed = True
                self.status = GameStatus.LOST
                self._reveal_all_mines()
                return

            # Si no hay mina:
            if neighbor.adjacent_mines > 0:
                neighbor.is_revealed = True
            else:
                # Si es 0, aprovechamos la lógica de cascada ya implementada
                self._reveal_safe_area(nr, nc)

        # Después de revelar vecinos, chequear condición de victoria
        if self._all_safe_cells_revealed():
            self.status = GameStatus.WON

    # ---------- Conversión a formato para API ----------

    def to_tablero(self) -> list[list[str]]:
        """
        Devuelve el tablero en forma de matriz de símbolos (strings)
        para que el backend lo mande como JSON al frontend.
        """
        result: list[list[str]] = []
        for r in range(self.rows):
            fila_simbolos: list[str] = []
            for c in range(self.cols):
                symbol = cell_to_symbol(self.board[r][c])
                fila_simbolos.append(symbol)
            result.append(fila_simbolos)
        return result

    def to_dict(self) -> dict:
        """
        Devuelve el estado de la partida como diccionario,
        listo para serializar a JSON en la API.
        """
        return {
            "id": self.id,
            "filas": self.rows,
            "columnas": self.cols,
            "estado": self.status.value,
            "tablero": self.to_tablero(),
            "minas_totales": self.mines_total,
            "banderas_colocadas": self._count_flags(),
            "tiempo_segundos": self.get_elapsed_seconds(),
            "empezada": self.started_at is not None,
        }
