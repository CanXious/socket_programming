import argparse
import random
import socket
import threading
from dataclasses import dataclass, field


VALID_MOVES = {"rock", "paper", "scissors"}
TOTAL_ROUNDS = 3


def recv_exact(client_socket: socket.socket, size: int) -> bytes:
    chunks = []
    bytes_remaining = size
    while bytes_remaining > 0:
        chunk = client_socket.recv(bytes_remaining)
        if not chunk:
            raise ConnectionError("The client closed the connection.")
        chunks.append(chunk)
        bytes_remaining -= len(chunk)
    return b"".join(chunks)


def send_message(client_socket: socket.socket, message: str) -> None:
    encoded_message = message.encode("utf-8")
    header = f"{len(encoded_message):08d}".encode("utf-8")
    client_socket.sendall(header + encoded_message)


def receive_message(client_socket: socket.socket) -> str:
    message_size = int(recv_exact(client_socket, 8).decode("utf-8"))
    return recv_exact(client_socket, message_size).decode("utf-8")


def normalize_player_name(raw_name: str) -> str:
    cleaned_name = raw_name.strip()
    if cleaned_name.lower().startswith("name:"):
        cleaned_name = cleaned_name.split(":", 1)[1].strip()
    return cleaned_name


def beats(first_move: str, second_move: str) -> bool:
    winning_pairs = {
        ("rock", "scissors"),
        ("paper", "rock"),
        ("scissors", "paper"),
    }
    return (first_move, second_move) in winning_pairs


@dataclass
class PlayerState:
    name: str
    connection: socket.socket
    address: tuple[str, int]
    score: int = 0
    move: str | None = None


@dataclass
class MatchState:
    players: list[PlayerState] = field(default_factory=list)
    round_number: int = 1
    completed_round: int = 0
    started: bool = False
    finished: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock)
    condition: threading.Condition = field(default_factory=threading.Condition)
    scoreboard_text: str = ""
    server_score: int = 0
    server_move: str = "rock"


def format_scoreboard(match_state: MatchState) -> str:
    lines = [
        "Scoreboard",
        "Name   | Score",
        "-------|------",
        f"Server | {match_state.server_score}",
    ]
    for player in match_state.players:
        lines.append(f"{player.name:<6} | {player.score}")
    return "\n".join(lines)


def evaluate_round(match_state: MatchState) -> str:
    participants = [("Server", match_state.server_move)]
    participants.extend((player.name, player.move) for player in match_state.players)

    wins = {name: 0 for name, _ in participants}
    moves_present = {move for _, move in participants}

    if len(moves_present) == 2:
        for name, move in participants:
            for other_name, other_move in participants:
                if name != other_name and beats(move, other_move):
                    wins[name] += 1

    round_winners = []
    if wins["Server"] > 0:
        match_state.server_score += 1
        round_winners.append("Server")

    for player in match_state.players:
        if wins[player.name] > 0:
            player.score += 1
            round_winners.append(player.name)

    round_lines = [
        f"Round {match_state.round_number} summary:",
        "Moves:",
        f"Server -> {match_state.server_move}",
    ]
    for player in match_state.players:
        round_lines.append(f"{player.name} -> {player.move}")

    if round_winners:
        round_lines.append(f"Winners: {', '.join(round_winners)}")
    else:
        round_lines.append("Winners: None")

    round_lines.append(format_scoreboard(match_state))
    return "\n".join(round_lines)


def handle_player(player: PlayerState, match_state: MatchState) -> None:
    send_message(player.connection, "Please enter your name.")
    player.name = normalize_player_name(receive_message(player.connection))
    send_message(player.connection, f"Welcome Game {player.name}")

    with match_state.condition:
        if len(match_state.players) == 2 and not match_state.started:
            match_state.started = True
            match_state.condition.notify_all()

        while not match_state.started:
            match_state.condition.wait()
    send_message(player.connection, "Two clients connected. The game will run for three rounds.")

    while True:
        with match_state.condition:
            if match_state.finished:
                break
            current_round = match_state.round_number

        send_message(
            player.connection,
            f"Round {current_round}\nPlease enter rock, paper, or scissors.",
        )

        while True:
            move = receive_message(player.connection).lower()
            if move in VALID_MOVES:
                break
            send_message(
                player.connection,
                "Invalid input. Please enter rock, paper, or scissors.",
            )

        with match_state.condition:
            player.move = move
            if all(active_player.move for active_player in match_state.players):
                match_state.server_move = random.choice(tuple(VALID_MOVES))
                match_state.scoreboard_text = evaluate_round(match_state)
                for active_player in match_state.players:
                    active_player.move = None

                match_state.completed_round = current_round
                if match_state.round_number >= TOTAL_ROUNDS:
                    match_state.finished = True
                else:
                    match_state.round_number += 1

                match_state.condition.notify_all()
            else:
                while match_state.completed_round < current_round:
                    match_state.condition.wait()

        send_message(player.connection, match_state.scoreboard_text)

        with match_state.condition:
            if match_state.finished:
                send_message(player.connection, "GAME OVER")
                break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bonus multi-user TCP rock-paper-scissors server for the socket programming homework."
    )
    parser.add_argument(
        "--host",
        required=True,
        help="Server LAN IP address to bind. Use your actual device IP for the homework demo.",
    )
    parser.add_argument("--port", type=int, default=5001, help="Listening port.")
    args = parser.parse_args()

    match_state = MatchState()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((args.host, args.port))
        server_socket.listen(2)
        print(f"Multi-user server listening on {args.host}:{args.port}")

        threads = []
        for index in range(2):
            connection, address = server_socket.accept()
            player = PlayerState(name=f"User{index + 1}", connection=connection, address=address)
            match_state.players.append(player)
            print(f"Client {index + 1} connected from {address[0]}:{address[1]}")

            thread = threading.Thread(target=handle_player, args=(player, match_state), daemon=True)
            thread.start()
            threads.append(thread)

        for thread in threads:
            thread.join()

        for player in match_state.players:
            player.connection.close()


if __name__ == "__main__":
    main()
