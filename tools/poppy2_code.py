"""Replace plain string constants inside cooked UE4.27 blueprint bytecode (Poppy Playtime Chapter 2).

A Vietnamese string is longer than the English one (UTF-16), and jump targets in bytecode are absolute memory
offsets, so nothing may move. The statement holding the string is therefore copied, with the new text, to the end of
the script (just before EX_EndOfScript) and its old place is filled with a jump there; the copy jumps back to the
next statement. Every original offset stays valid.

walk() reads every instruction of a script and reproduces ScriptBytecodeSize, the size the code has in memory (object
references take 4 bytes on disk and 8 in memory, names 8 and 12, property paths vary and 8). A script it cannot read
to exactly that size is rejected.
"""
import struct

JUMP, NOTHING, END_OF_SCRIPT, STRING, UNICODE = 0x06, 0x0B, 0x53, 0x1F, 0x34


class _Reader:
    def __init__(self, code):
        self.b, self.o, self.m = code, 0, 0
        self.skips = []         # (disk start, disk end, field position): sizes that cover an inner expression
        self.strings = []       # (disk start, disk end, text) of every string constant
        self.absolute = []      # disk positions of instructions that hold absolute memory offsets
        self.sources = set()    # disk positions of the source strings of localised text literals

    def raw(self, disk, mem=None):
        v = self.b[self.o:self.o + disk]
        if len(v) != disk:
            raise ValueError("script ends inside an instruction")
        self.o += disk
        self.m += disk if mem is None else mem
        return v

    def u8(self):
        return self.raw(1)[0]

    def u32(self):
        return struct.unpack("<I", self.raw(4))[0]

    def obj(self):
        self.raw(4, 8)

    def name(self):
        self.raw(8, 12)

    def path(self):
        count = struct.unpack_from("<i", self.b, self.o)[0]
        if not 0 <= count <= 16:
            raise ValueError("bad property path")
        self.raw(4 + count * 8 + 4, 8)

    def until(self, end):
        while True:
            if self.b[self.o] == end:
                self.raw(1)
                return
            self.expr()

    def expr(self):
        at = self.o
        op = self.u8()
        if op in (0x00, 0x01, 0x02, 0x33, 0x48, 0x6C):
            self.path()
        elif op in (0x04, 0x4E, 0x4F, 0x51, 0x5D, 0x67, 0x6D):
            self.expr()
        elif op in (0x06, 0x4C):
            self.absolute.append(at)
            self.u32()
        elif op == 0x07:
            self.absolute.append(at)
            self.u32()
            self.expr()
        elif op == 0x09:
            self.raw(3)
            self.expr()
        elif op in (0x0B, 0x15, 0x16, 0x17, 0x25, 0x26, 0x27, 0x28, 0x2A, 0x2D, 0x30, 0x32, 0x3A, 0x3C, 0x3E,
                    0x40, 0x4A, 0x4D, 0x50, 0x53, 0x5A, 0x5E, 0x66):
            pass
        elif op in (0x0F, 0x64):
            self.path()
            self.expr()
            if op == 0x0F:
                self.expr()
        elif op in (0x12, 0x19, 0x1A):          # context: object, size of member expression, property, member
            self.expr()
            field = self.o
            skip = self.u32()
            self.path()
            start, mem = self.o, self.m
            self.expr()
            if skip != self.m - mem:
                raise ValueError("context size does not match")
            self.skips.append((start, self.o, field))
        elif op in (0x13, 0x2E, 0x52, 0x54, 0x55):
            self.obj()
            self.expr()
        elif op in (0x14, 0x43, 0x44, 0x5C, 0x5F, 0x60, 0x62, 0x6B):
            self.expr()
            self.expr()
        elif op == 0x18:
            field = self.o
            self.u32()
            start = self.o
            self.expr()
            self.skips.append((start, self.o, field))
        elif op in (0x1B, 0x45):
            self.name()
            self.until(0x16)
        elif op in (0x1C, 0x46, 0x63, 0x68):
            self.obj()
            self.until(0x16)
        elif op in (0x1D, 0x1E, 0x5B):
            self.raw(4)
        elif op == STRING:
            end = self.b.index(b"\0", self.o)
            text = self.raw(end + 1 - self.o)[:-1].decode("latin-1")
            self.strings.append((at, self.o, text))
        elif op == UNICODE:
            end = self.o
            while self.b[end:end + 2] != b"\0\0":
                end += 2
            text = self.raw(end + 2 - self.o)[:-2].decode("utf-16-le")
            self.strings.append((at, self.o, text))
        elif op == 0x20:
            self.obj()
        elif op in (0x21, 0x4B):
            self.name()
        elif op in (0x22, 0x23):
            self.raw(12)
        elif op in (0x24, 0x2C):
            self.raw(1)
        elif op == 0x29:
            kind = self.u8()
            if kind == 4:
                self.obj()
            if kind == 1:
                self.sources.add(self.o)
            for _ in range({0: 0, 1: 3, 2: 1, 3: 1, 4: 2}[kind]):
                self.expr()
        elif op == 0x2B:
            self.raw(40)
        elif op == 0x2F:
            self.obj()
            self.raw(4)
            self.until(0x30)
        elif op == 0x31:
            self.expr()
            self.until(0x32)
        elif op in (0x35, 0x36):
            self.raw(8)
        elif op == 0x38:
            self.raw(1)
            self.expr()
        elif op in (0x39, 0x3B):
            self.expr()
            self.raw(4)
            self.until(0x3A if op == 0x39 else 0x3C)
        elif op in (0x3D, 0x65):
            self.path()
            self.raw(4)
            self.until(0x3E if op == 0x3D else 0x66)
        elif op == 0x3F:
            self.path()
            self.path()
            self.raw(4)
            self.until(0x40)
        elif op == 0x42:
            self.path()
            self.expr()
        elif op == 0x61:
            self.name()
            self.expr()
            self.expr()
        elif op == 0x69:
            self.absolute.append(at)
            cases = struct.unpack("<H", self.raw(2))[0]
            self.u32()
            self.expr()
            for _ in range(cases):
                self.expr()
                self.u32()
                self.expr()
            self.expr()
        else:
            raise ValueError("unknown instruction 0x%02X" % op)


def walk(code):
    """-> (reader, [(disk start, disk end, memory start, memory end)] of the top level statements)"""
    reader, statements = _Reader(code), []
    while reader.o < len(code):
        start, mem = reader.o, reader.m
        reader.expr()
        statements.append((start, reader.o, mem, reader.m))
    if not statements or code[statements[-1][0]] != END_OF_SCRIPT:
        raise ValueError("script does not end with EndOfScript")
    return reader, statements


def const(text):
    """a string constant expression"""
    if all(ord(c) < 128 for c in text):
        return bytes([STRING]) + text.encode("ascii") + b"\0"
    return bytes([UNICODE]) + text.encode("utf-16-le") + b"\0\0"


def patch_script(code, memory_size, table, plain=()):
    """replace strings found in table: the source of a localised text literal, or any string constant listed in
    plain; -> (new code, new memory size, texts replaced)"""
    reader, statements = walk(code)
    if reader.m != memory_size:
        raise ValueError("memory size %d, expected %d" % (reader.m, memory_size))
    hits = [s for s in reader.strings
            if (s[0] in reader.sources or s[2] in plain) and s[2] in table and table[s[2]] != s[2]]
    if not hits:
        return code, memory_size, []
    end_disk, end_mem = statements[-1][0], statements[-1][2]
    head, tail, size = bytearray(code[:end_disk]), bytearray(), end_mem
    for start, stop, mem, mem_stop in reversed(statements[:-1]):
        inside = [h for h in hits if start <= h[0] < stop]
        if not inside:
            continue
        if any(start <= a < stop for a in reader.absolute) or mem_stop - mem < 5:
            raise ValueError("statement at %d cannot be moved" % mem)
        moved = bytearray(code[start:stop])
        grown = {h[0]: len(const(table[h[2]])) - (h[1] - h[0]) for h in inside}
        for first, last, field in reader.skips:
            if start <= first < stop:
                add = sum(d for at, d in grown.items() if first <= at < last)
                if add:
                    value, = struct.unpack_from("<I", code, field)
                    struct.pack_into("<I", moved, field - start, value + add)
        for h in sorted(inside, reverse=True):
            moved[h[0] - start:h[1] - start] = const(table[h[2]])
        # jump to the copy; EX_Nothing keeps the memory size of the old statement
        head[start:stop] = struct.pack("<BI", JUMP, size) + bytes([NOTHING]) * (mem_stop - mem - 5)
        moved_mem = mem_stop - mem + sum(grown.values())
        tail += moved + struct.pack("<BI", JUMP, mem_stop)
        size += moved_mem + 5
    new = bytes(head) + bytes(tail) + code[end_disk:]
    return new, size + (memory_size - end_mem), [h[2] for h in hits]


def find_script(export):
    """offset of the (ScriptBytecodeSize, ScriptStorageSize) pair inside a serialized UFunction, or None"""
    for tail in range(4, 24):                   # function flags and event graph reference follow the script
        stop = len(export) - tail
        if stop < 9 or export[stop - 1] != END_OF_SCRIPT:
            continue
        for at in range(stop - 9, -1, -1):
            memory, storage = struct.unpack_from("<ii", export, at)
            if storage != stop - at - 8 or memory <= 0:
                continue
            try:
                reader, _ = walk(export[at + 8:stop])
            except (ValueError, IndexError, KeyError, struct.error, UnicodeDecodeError):
                continue
            if reader.m == memory:
                return at
    return None


def drop_statements(export, names):
    """blank the top level statements that hold every FName reference of names -> (new bytes, how many)

    Each becomes EX_Nothing bytes of the same memory size, so no jump target moves."""
    at = find_script(export)
    if at is None:
        raise ValueError("no readable script")
    memory, storage = struct.unpack_from("<ii", export, at)
    code = export[at + 8:at + 8 + storage]
    _, statements = walk(code)
    new, done = bytearray(), 0
    for start, stop, mem, mem_stop in statements:
        statement = code[start:stop]
        if all(n in statement for n in names):
            statement = bytes([NOTHING]) * (mem_stop - mem)
            done += 1
        new += statement
    return export[:at] + struct.pack("<ii", memory, len(new)) + bytes(new) + export[at + 8 + storage:], done


def patch_export(export, table, plain=()):
    """serialized UFunction -> (new bytes, texts replaced); unchanged when it holds none of the strings"""
    if not any(const(k) in export for k in table):
        return export, []
    at = find_script(export)
    if at is None:
        raise ValueError("no readable script in an export that holds a string to replace")
    memory, storage = struct.unpack_from("<ii", export, at)
    code, memory, done = patch_script(export[at + 8:at + 8 + storage], memory, table, plain)
    if not done:
        return export, []
    return export[:at] + struct.pack("<ii", memory, len(code)) + code + export[at + 8 + storage:], done
