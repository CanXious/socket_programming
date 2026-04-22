import argparse
import socket


VALID_MOVES = {"rock", "paper", "scissors"}


def recv_exact(client_socket: socket.socket, size: int) -> bytes:
    chunks = []
    bytes_remaining = size
    while bytes_remaining > 0:
        chunk = client_socket.recv(bytes_remaining)
        if not chunk:
            raise ConnectionError("The server closed the connection.")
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


def prompt_move() -> str:
    while True:
        move = input("Please enter your move (rock/paper/scissors): ").strip().lower()
        if move in VALID_MOVES:
            return move
        print("Invalid input. Please enter rock, paper, or scissors.")


def prompt_player_name(default_name: str) -> str:
    prompt = f"Please enter your student ID [default: {default_name}]: "
    entered_name = input(prompt).strip()
    if not entered_name:
        return default_name

    if entered_name.lower().startswith("name:"):
        entered_name = entered_name.split(":", 1)[1].strip()

    return entered_name or default_name


def main() -> None:
    parser = argparse.ArgumentParser(
        description="TCP rock-paper-scissors client for the socket programming homework."
    )
    parser.add_argument(
        "--host",
        required=True,
        help="Server LAN IP address. Do not use 127.0.0.1 for the homework submission.",
    )
    parser.add_argument("--port", type=int, default=5000, help="Server port.")
    parser.add_argument(
        "--name",
        default="P76141259",
        help="Default student ID used when you press Enter without typing a name.",
    )
    args = parser.parse_args()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client_socket:
        client_socket.connect((args.host, args.port))
        print(f"Connected to server {args.host}:{args.port}")

        server_prompt = receive_message(client_socket)
        print(server_prompt)

        player_name = prompt_player_name(args.name)
        send_message(client_socket, player_name)

        welcome_message = receive_message(client_socket)
        print(welcome_message)

        while True:
            server_prompt = receive_message(client_socket)
            print(server_prompt)

            if server_prompt.startswith("GAME OVER"):
                break

            move = prompt_move()
            send_message(client_socket, move)
            round_result = receive_message(client_socket)
            print(round_result)

            if round_result.startswith("GAME OVER"):
                break


if __name__ == "__main__":
    main()
