import io
import os
import tempfile

import pytest

from loguru._file_sink import Rotation


def test_rotation_size_uses_encoded_byte_length():
    with tempfile.NamedTemporaryFile(mode="w+", encoding="utf-8", delete=False) as tmp:
        path = tmp.name
    try:
        message = "你好世界"  # 4 chars, 12 bytes in UTF-8
        with open(path, "w+", encoding="utf-8") as f:
            assert Rotation.rotation_size(message, f, 10) is True
            assert Rotation.rotation_size(message, f, 12) is False
            f.write(message)
            f.flush()
            assert Rotation.rotation_size("ab", f, 13) is True
            assert Rotation.rotation_size("ab", f, 14) is False
    finally:
        os.remove(path)


def test_rotation_size_respects_file_errors_handler():
    with tempfile.NamedTemporaryFile(
        mode="w+", encoding="ascii", errors="replace", delete=False
    ) as tmp:
        path = tmp.name
    try:
        with open(path, "w+", encoding="ascii", errors="replace") as f:
            # "é" encodes to "?" (1 byte) under ascii/replace
            assert Rotation.rotation_size("éé", f, 2) is False
            assert Rotation.rotation_size("ééé", f, 2) is True
    finally:
        os.remove(path)


def test_rotation_size_without_encoding():
    buf = io.StringIO()
    assert Rotation.rotation_size("abcd", buf, 3) is True
    assert Rotation.rotation_size("abcd", buf, 4) is False
