import unittest
from .p3 import *


class Checks(unittest.TestCase):
    def test_future(self):
        rng = np.random.default_rng(seed)
        k = np.arange(40).reshape(10, 4)
        y = rng.random((90, 10, 16), dtype="f")
        f = y < 0.2
        a = rng.random((90, 10, 7), dtype="f")
        a[:, :, 6] = recover(k, y, f, False)
        for end in cuts:
            b = a.copy()
            b[end:] = 999
            v = y.copy()
            v[end:] = 99
            g = f.copy()
            g[end:] = ~g[end:]
            b[:, :, 6] = recover(k, v, g, False)
            np.testing.assert_array_equal(a[:end], b[:end])
            for h in range(1, 8):
                np.testing.assert_array_equal(
                    list(features(k, a, end, h).values()),
                    list(features(k, b, end, h).values()),
                )

    def test_mask(self):
        k = np.arange(16).reshape(4, 4)
        for n, s, b in blocks(hashes(k), 69):
            assert np.all(b + n <= 16) and np.all(b > 0) and np.all((b + n == 16) == s)
        np.testing.assert_array_equal(
            extra(np.array([1, 2, 3]), np.array([2, 1, 1]), np.ones(3, bool)), [0, 1, 2]
        )
        with self.assertRaises(AssertionError):
            features(k, np.empty((30, 4, 7)), 27, 1)


if __name__ == "__main__":
    unittest.main()
