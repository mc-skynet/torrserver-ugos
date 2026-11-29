"""Read the generated UGREEN UPK and its nested UGB archive."""

from contextlib import contextmanager
from pathlib import PurePosixPath
import re
import tarfile
import tempfile

from common import APP_ID

MAGIC = b"UGREEN-PKG-FORMAT"


def read_field(stream):
    value = bytearray()
    for _ in range(32):
        char = stream.read(1)
        if char == b":":
            return bytes(value)
        if not char:
            break
        value += char
    raise ValueError("Malformed UPK field header")


@contextmanager
def package_files(path):
    with path.open("rb") as stream, tempfile.SpooledTemporaryFile(max_size=1024**2) as payload:
        if stream.read(len(MAGIC)) != MAGIC:
            raise ValueError("Expected a UGREEN UPK package")
        end = path.stat().st_size
        while stream.tell() < end:
            key = read_field(stream)
            size_text = read_field(stream)
            if not re.fullmatch(rb"[0-9]+", size_text):
                raise ValueError("Malformed UPK field length")
            count = int(size_text)
            if stream.tell() + count > end:
                raise ValueError("Truncated UPK payload")
            if key == b"ugb":
                if payload.tell():
                    raise ValueError("Multiple UPK payloads")
                while count:
                    data = stream.read(min(count, 1024**2))
                    payload.write(data)
                    count -= len(data)
            else:
                stream.seek(count, 1)
        payload.seek(0)
        with tarfile.open(fileobj=payload, mode="r:gz") as outer:
            members = [
                member for member in outer.getmembers()
                if PurePosixPath(member.name).name == f"{APP_ID}.ugb" and member.isfile()
            ]
            if len(members) != 1:
                raise ValueError("Expected one UGB archive for TorrServer")
            with outer.extractfile(members[0]) as inner:
                with tarfile.open(fileobj=inner, mode="r|xz") as files:
                    yield files


def member_name(member):
    return str(PurePosixPath(member.name))
