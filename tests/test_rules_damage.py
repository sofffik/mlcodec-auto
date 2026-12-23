"""Damage robustness of the two byte containers of mlcodec_auto._core.

Every container is damaged 600 times (flip one bit / truncate / overwrite up to 4 bytes, overwrite kinds in turn) plus 64 header copies (one bit flipped in each of the first 64 bytes): a damaged container must be
REFUSED with ValueError or decode to exactly the original; any other exception type, or a wrong value, is a failure.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mlcodec_auto import _core as rules

SEED = 2026                 # fixed seed for building the inputs
DAMAGE_SEED = 9             # fixed seed for the damage
def same_array(o, a):
    """exactly the original array: dtype, shape, bytes"""
    try:
        return o.dtype == a.dtype and o.shape == a.shape and o.tobytes() == a.tobytes()
    except Exception:
        return False


def _run(name, orig, decode, same, kind, k, c, tally):
    """one damaged copy; tally = [refused, exact, wrong]"""
    try:
        o = decode(bytes(c))
    except ValueError:
        tally[0] += 1
    except Exception as e:
        raise AssertionError("container %s, damage kind %s, position k=%d, exception type %s: %s"
                             % (name, kind, k, type(e).__name__, e)) from e
    else:
        if same(o, orig):
            tally[1] += 1
        else:
            tally[2] += 1


def damaged_checks(name, blob, orig, decode, same, rng):
    """600 damaged copies + 64 first-byte header flips; returns (refused, exact); asserts wrong == 0"""
    n = len(blob); tally = [0, 0, 0]
    # undamaged must round-trip exactly first
    o = decode(bytes(blob))
    assert same(o, orig), name + ": undamaged round trip not exact"
    for t in range(600):
        c = bytearray(blob); k = int(rng.integers(0, n))
        if t % 3 == 0:                                                        # flip one random bit of byte k
            c[k] ^= 1 << int(rng.integers(0, 8)); kind = "flip bit"
        elif t % 3 == 1:                                                      # truncate the container to k bytes
            c = c[:k]; kind = "truncate"
        else:                                                                 # overwrite up to 4 bytes at k with random bytes
            c[k:k + 4] = bytes(rng.integers(0, 256, 4, dtype=np.uint8).tolist())[:len(c) - k]; kind = "overwrite"
        _run(name, orig, decode, same, kind, k, c, tally)
    for k in range(64):                                                       # headers sit in the first bytes
        c = bytearray(blob); c[k] ^= 1 << int(rng.integers(0, 8))
        _run(name, orig, decode, same, "flip bit", k, c, tally)
    refused, exact, wrong = tally
    assert wrong == 0, name + ": %d damaged copies decoded to wrong values" % wrong
    return refused, exact


def test_rules():
    """container 1: rules.encode / rules.decode on five arrays; each first round-trips exactly undamaged"""
    rng = np.random.default_rng(SEED)
    plain_signed = rng.integers(-3_000_000, 3_000_000, 6000) * (np.pi / 648000e2)
    offset_levels = (250.0 + rng.integers(0, 4096, (60, 100)) * 1.7e-3).astype(np.float32)
    decimal_grid = np.round(rng.normal(20, 3, 6000), 2)
    no_rule = rng.standard_normal(4000).astype(np.float32)
    cases = [
        ("plain signed", plain_signed),
        ("offset levels", offset_levels),
        ("decimal grid", decimal_grid),
        ("no rule", no_rule),
        ("effort 0", offset_levels),                                          # encoded with effort=0 below
    ]
    r = np.random.default_rng(DAMAGE_SEED); refused = exact = 0
    for label, a in cases:
        a = np.ascontiguousarray(a)
        effort = 0 if label == "effort 0" else 1
        blob = rules.encode(a, effort=effort)
        name = "container1/rules.encode/" + label
        nref, nex = damaged_checks(name, blob, a, rules.decode, same_array, r)
        refused += nref; exact += nex
    print("[PASS] container 1 rules.encode: 5 arrays exact; %d damaged copies refused, %d exact, 0 wrong" % (refused, exact))


def test_encode_each():
    """container 2: rules.encode_each / rules.decode on a 2+D array, every a[i] coded on its own"""
    rng = np.random.default_rng(SEED + 1)
    a = np.stack([(200.0 + 10 * k + rng.integers(0, 2000, (40, 64)) * (0.01 + 0.001 * k)).astype(np.float32) for k in range(5)])
    blob = rules.encode_each(a)
    name = "container2/rules.encode_each"
    refused, exact = damaged_checks(name, blob, a, rules.decode, same_array, np.random.default_rng(DAMAGE_SEED))
    print("[PASS] container 2 rules.encode_each: exact; %d damaged copies refused, %d exact, 0 wrong" % (refused, exact))


def test_wrong_calls():
    """each wrong call must raise ValueError or TypeError"""
    bad = [
        lambda: rules.decode(b"nope"),
        lambda: rules.encode(np.arange(100)),
        lambda: rules.encode_each(np.zeros(8, np.float32)),
    ]
    for f in bad:
        try:
            f(); raise AssertionError("accepted a wrong call")
        except (ValueError, TypeError):
            pass
    print("[PASS] wrong calls: 3 raised ValueError or TypeError")


if __name__ == "__main__":
    test_rules(); test_encode_each(); test_wrong_calls()
    print("rule damage tests passed")
