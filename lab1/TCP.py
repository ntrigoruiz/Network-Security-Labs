import socket
import threading

HOST = '0.0.0.0'
PORT = 9001

store = {}
store_lock = threading.Lock()


# Validar que el texto contiene solo caracteres ASCII imprimibles
def valid_text(line):
    for character in line:
        code = ord(character)
        if code < 32 or code > 126:
            return False
    return True


def command_set(args):
    parts = args.split(' ', 1)

    if len(parts) != 2:
        return 'ERR'

    key, value = parts

    if key == '' or value == '':
        return 'ERR'

    with store_lock:
        store[key] = value

    return 'OK'


def command_get(args):
    key = args

    if key == '' or ' ' in key:
        return 'ERR'

    with store_lock:
        value = store.get(key)

    if value is None:
        return 'NOT_FOUND'

    return value


def process_command(line):
    if not valid_text(line):
        return 'ERR'

    if line == 'PING':
        return 'PONG'

    parts = line.split(' ', 1)
    command = parts[0]
    args = parts[1] if len(parts) > 1 else ''

    if command == 'ECHO':
        if args == '':
            return 'ERR'
        return args

    if command == 'SET':
        return command_set(args)

    if command == 'GET':
        return command_get(args)

    return 'ERR'


# Parte de red: recibe y procesa comandos completos
def handle_client(conn, addr):
    print('Connected by', addr)

    buffer = b''

    try:
        while True:
            data = conn.recv(1024)

            if not data:
                break

            buffer += data

            while b'\n' in buffer:
                line, buffer = buffer.split(b'\n', 1)

                try:
                    line = line.decode('ascii')
                except UnicodeDecodeError:
                    response = 'ERR'
                else:
                    line = line.rstrip('\r')
                    response = process_command(line)

                conn.sendall((response + '\n').encode('ascii'))

    except (ConnectionError, OSError):
        pass

    finally:
        conn.close()
        print('Disconnected by', addr)


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()

    print(f'Server listening on {HOST}:{PORT}')

    try:
        while True:
            conn, addr = server.accept()

            thread = threading.Thread(
                target=handle_client,
                args=(conn, addr),
                daemon=True
            )
            thread.start()

    except KeyboardInterrupt:
        print('Server stopped')

    finally:
        server.close()


if __name__ == '__main__':
    main()
