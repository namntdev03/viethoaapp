"""AES-256-ECB decryption through Windows CNG (bcrypt.dll), so no extra Python package is needed."""
import ctypes
from ctypes import wintypes

_b = ctypes.WinDLL("bcrypt")
_H = ctypes.c_void_p
_b.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(_H), wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.ULONG]
_b.BCryptSetProperty.argtypes = [_H, wintypes.LPCWSTR, ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_b.BCryptGenerateSymmetricKey.argtypes = [_H, ctypes.POINTER(_H), ctypes.c_void_p, wintypes.ULONG,
                                          ctypes.c_char_p, wintypes.ULONG, wintypes.ULONG]
_b.BCryptDecrypt.argtypes = [_H, ctypes.c_char_p, wintypes.ULONG, ctypes.c_void_p, ctypes.c_void_p, wintypes.ULONG,
                             ctypes.c_char_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG), wintypes.ULONG]
_b.BCryptDestroyKey.argtypes = [_H]

_alg = _H()
if _b.BCryptOpenAlgorithmProvider(ctypes.byref(_alg), "AES", None, 0):
    raise OSError("BCryptOpenAlgorithmProvider failed")
_mode = "ChainingModeECB".encode("utf-16le") + b"\0\0"
if _b.BCryptSetProperty(_alg, "ChainingMode", _mode, len(_mode), 0):
    raise OSError("cannot select ECB")


def decrypt(key, data):
    """data length must be a multiple of 16"""
    h = _H()
    if _b.BCryptGenerateSymmetricKey(_alg, ctypes.byref(h), None, 0, key, len(key), 0):
        raise OSError("bad AES key")
    try:
        out = ctypes.create_string_buffer(len(data))
        got = wintypes.ULONG()
        if _b.BCryptDecrypt(h, data, len(data), None, None, 0, out, len(data), ctypes.byref(got), 0):
            raise OSError("AES decrypt failed")
        return out.raw[:got.value]
    finally:
        _b.BCryptDestroyKey(h)
