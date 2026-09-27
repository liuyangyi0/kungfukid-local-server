import struct
import unittest

from server.kk_local.wire import Message, ProtocolError
from server.tests import test_shared_rooms as fixtures


def battle_packet(ident, size, room, sender=1001):
    payload = bytearray(size)
    struct.pack_into('<IQ', payload, 0, ident, sender)
    payload[12:14] = b'\x01\x01'
    if ident == 8142:
        struct.pack_into('<I', payload, 39, 789)
        struct.pack_into('<II', payload, 51, room.number, room.serial)
    elif ident == 8276:
        struct.pack_into('<III', payload, 39, 321, room.number, room.serial)
    elif ident == 8282:
        struct.pack_into('<I', payload, 39, 987)
        payload[43:47] = b'WXYZ'
    elif ident == 8394:
        struct.pack_into('<QQ', payload, 39, sender, sender + 1)
        struct.pack_into('<ii', payload, 55, 0, 1)
        payload[63] = 1
    elif ident == 8421:
        payload[39:42] = b'fx\0'
    elif ident == 8452:
        struct.pack_into('<IiIfff', payload, 39, 1, 2, 3, 0.0, 0.0, 0.0)
    return Message(8071, bytes(payload))


class ClientObjectDispatchTests(unittest.TestCase):
    setUp = fixtures.SharedRoomTests.setUp
    tearDown = fixtures.SharedRoomTests.tearDown
    join = fixtures.SharedRoomTests.join
    battle = fixtures.SharedRoomTests.battle

    def test_confirmed_receivers_do_not_relay_or_score(self):
        self.battle()
        before = self.s.snapshot(1001)
        unknown = dict(self.e1.unknown)
        for ident, size in ((8142, 59), (8276, 51), (8282, 47), (8394, 64),
                            (8397, 64), (8421, 139), (8452, 63)):
            message = battle_packet(ident, size, self.e1.room)
            self.assertEqual(self.e1.handle(self.c1, message), [])
            self.assertEqual(self.e2.take_pending(self.c2), [])
        self.assertEqual(self.e1.unknown, unknown)
        self.assertEqual(self.s.snapshot(1001), before)

    def test_room_pair_and_sender_still_reject(self):
        self.battle()
        stale = bytearray(battle_packet(8142, 59, self.e1.room).payload)
        struct.pack_into('<I', stale, 55, self.e1.room.serial + 1)
        self.assertEqual(self.e1.handle(self.c1, Message(8071, bytes(stale))), [])
        self.assertEqual(self.e2.take_pending(self.c2), [])
        self.assertTrue(any(key[1] == 8142 for key in self.e1.unknown))
        spoofed = battle_packet(8282, 47, self.e1.room, sender=1002)
        with self.assertRaises(ProtocolError):
            self.e1.handle(self.c1, spoofed)

    def test_unsafe_8156_stays_unknown_at_every_plausible_size(self):
        self.battle()
        for size in (39, 47, 59, 64, 87, 108):
            payload = bytearray(size)
            struct.pack_into('<IQ', payload, 0, 8156, 1001)
            self.assertEqual(self.e1.handle(self.c1, Message(8071, bytes(payload))), [])
            self.assertEqual(self.e2.take_pending(self.c2), [])
        counted = [key for key in self.e1.unknown if key[1] == 8156]
        self.assertEqual(len(counted), 6)
