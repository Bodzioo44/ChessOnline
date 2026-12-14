import argparse

from server.server import Server
from shared.protocol import get_local_ip


def main():
    parser = argparse.ArgumentParser(description="Start the ChessOnline server.")
    parser.add_argument("address", nargs="?", default=get_local_ip(), help="Server IP address")
    parser.add_argument("--port", type=int, default=4444, help="Server TCP port")
    args = parser.parse_args()

    server = Server(args.address, args.port)
    server.start()


if __name__ == "__main__":
    main()
