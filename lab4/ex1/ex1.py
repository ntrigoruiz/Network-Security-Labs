
import struct
from collections import defaultdict

# Abrir captura
with open("capture-7.pcap", "rb") as f:
    pcap = f.read()

# Detectar formato PCAP
if pcap[:4] == b"\xd4\xc3\xb2\xa1":
    endian = "<"
elif pcap[:4] == b"\xa1\xb2\xc3\xd4":
    endian = ">"
else:
    raise ValueError("Formato PCAP desconocido")

# Dirección de acceso de la conexión
target = bytes.fromhex("7685b02a")

fragments = defaultdict(set)
offset = 24

while offset < len(pcap):

    _, _, caplen, _ = struct.unpack_from(
        endian + "IIII", pcap, offset
    )
    offset += 16

    packet = pcap[offset:offset + caplen]
    offset += caplen

    if len(packet) < 22:
        continue

    if packet[10:14] != target:
        continue

    pdu = packet[14:]

    if (pdu[0] & 3) != 2:
        continue

    length = pdu[1]
    l2cap = pdu[2:2 + length]

    if len(l2cap) < 7:
        continue

    cid = int.from_bytes(l2cap[2:4], "little")

    if cid != 4 or l2cap[4] != 0x1b:
        continue

    handle = int.from_bytes(l2cap[5:7], "little")

    if handle != 0x002d:
        continue

    value = l2cap[7:]

    seq = int.from_bytes(value[:2], "little")
    text = value[2:]

    fragments[seq].add(text)

# Reconstruir registro
result = b""

for seq in sorted(fragments):
    result += next(iter(fragments[seq]))

print("Fragmentos encontrados:", len(fragments))
print("\n--- REGISTRO COMPLETO ---")
print(result.decode("utf-8"))
