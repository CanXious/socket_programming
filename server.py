import argparse
import random
import socket


VALID_MOVES = {"rock", "paper", "scissors"}
WINNING_TARGET = 3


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


def receive_message(client_socket: socket.socket) -> str:
    message_size = int(recv_exact(client_socket, 8).decode("utf-8"))
    return recv_exact(client_socket, message_size).decode("utf-8")


def send_message(client_socket: socket.socket, message: str) -> None:
    encoded_message = message.encode("utf-8")
    header = f"{len(encoded_message):08d}".encode("utf-8")
    client_socket.sendall(header + encoded_message)


def judge_round(client_move: str, server_move: str) -> str:
    if client_move == server_move:
        return "draw"

    winning_pairs = {
        ("rock", "scissors"),
        ("paper", "rock"),
        ("scissors", "paper"),
    }
    if (client_move, server_move) in winning_pairs:
        return "win"
    return "lose"


def normalize_player_name(raw_name: str) -> str:
    cleaned_name = raw_name.strip()
    if cleaned_name.lower().startswith("name:"):
        cleaned_name = cleaned_name.split(":", 1)[1].strip()
    return cleaned_name


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Single-user TCP rock-paper-scissors server for the socket programming homework."
    )
    parser.add_argument(
        "--host",
        required=True,
        help="Server LAN IP address to bind. Use your actual device IP for the homework demo.",
    )
    parser.add_argument("--port", type=int, default=5000, help="Listening port.")
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server_socket:
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server_socket.bind((args.host, args.port))
        server_socket.listen(1)

        print(f"Server listening on {args.host}:{args.port}")
        client_socket, client_address = server_socket.accept()

        with client_socket:
            print(f"Client connected from {client_address[0]}:{client_address[1]}")
            send_message(client_socket, "Please enter your student ID.")

            user_name = normalize_player_name(receive_message(client_socket))
            send_message(client_socket, f"Welcome Game {user_name}")
            print(f"Player name: {user_name}")

            client_wins = 0
            round_number = 1

            while client_wins < WINNING_TARGET:
                send_message(
                    client_socket,
                    f"Round {round_number}\nPlease enter rock, paper, or scissors.",
                )
                client_move = receive_message(client_socket).lower()

                if client_move not in VALID_MOVES:
                    send_message(
                        client_socket,
                        "Invalid input. Please enter rock, paper, or scissors.",
                    )
                    continue

                server_move = random.choice(tuple(VALID_MOVES))
                result = judge_round(client_move, server_move)

                if result == "win":
                    client_wins += 1
                    server_status = "Server Loses"
                    client_status = "Client Wins"
                elif result == "lose":
                    server_status = "Server Wins"
                    client_status = "Client Loses"
                else:
                    server_status = "Draw"
                    client_status = "Draw"

                message = (
                    f"Round {round_number} Result\n"
                    f"Server: {server_move}\n"
                    f"Client: {client_move}\n"
                    f"Client side: {client_status}\n"
                    f"Server side: {server_status}\n"
                    f"Client wins: {client_wins}/{WINNING_TARGET}"
                )

                print(
                    f"Round {round_number} - Client: {client_move}, Server: {server_move}, {server_status}"
                )

                if client_wins >= WINNING_TARGET:
                    message = (
                        f"{message}\nGAME OVER: Client defeated the server three times."
                    )

                send_message(client_socket, message)
                round_number += 1


if __name__ == "__main__":
    main()
