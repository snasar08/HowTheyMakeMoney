import unittest

from pipeline.toon import ah_kit_place


class KitPlaces(unittest.TestCase):
    def test_positive(self):
        for txt, want in [
            ("He bought a 515 acre amusement park", "themepark"),
            ("Six Flags opened a new ride", "themepark"),
            ("Cargo ships wait at the docks", "port"),
            ("She works at the dock every day", "port"),
            ("A subway station in Tokyo", "station"),
            ("The subway platform was empty", "station"),
            ("The railway station closed", "station"),
            ("Walking the train tracks at night", "station"),
            ("He lives in the royal palace", "throne"),
            ("Inside the palace gates", "throne"),
            ("He bought a house in 2019", "suburb"),
            ("She buys a new home", "suburb"),
        ]:
            with self.subTest(txt=txt):
                self.assertEqual(ah_kit_place(txt), want)

    def test_negative(self):
        for txt in [
            "Subway sold 20,000 stores",
            "Google docks its ships",
            "He buys a home loan",
            "She bought a home run ball",
            "Palace Resorts reported a loss",
            "The Palace Resorts chain grew",
            "The train tracks of data pile up",
            "The railroad of data",
            "A report on the family homes",
            "PlayStation sales rose",
            "The report was late",
        ]:
            with self.subTest(txt=txt):
                self.assertIsNone(ah_kit_place(txt))


if __name__ == "__main__":
    unittest.main()
