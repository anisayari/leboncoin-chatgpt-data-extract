import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd


def load_module(name, folder):
    path = Path(__file__).parent / folder / f"{name}.py"
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


paris = load_module("analyze_paris_apartments", "appartement-paris")
cars = load_module("analyze_marseille_cars", "marseille-cars")


class AnalysesTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_arrondissement_et_version_datee(self):
        row = {
            "id": "001", "prix": "123\u202f000", "surface_m2": "12,3", "nb_pieces": 1,
            "nb_chambres": 0, "dpe": "e", "arrondissement": "75116",
            "type_vendeur": "pro", "date_publication": "2024-01-01", "lien": "",
        }
        pd.DataFrame([row, dict(row, id="002", arrondissement="75016")]).to_csv(
            self.root / "a.csv", index=False
        )
        pd.DataFrame([dict(row, date_publication="", prix=1)]).to_csv(
            self.root / "b.csv", index=False
        )
        data, _ = paris.load_data(self.root, "*.csv")
        self.assertEqual(list(data.id), ["001", "002"])
        self.assertEqual(list(data.arrondissement.unique()), ["75016"])
        self.assertEqual(list(data.prix_m2), [10000, 10000])

    def test_schema_par_fichier(self):
        columns = "id,prix,surface_m2,nb_pieces,nb_chambres,dpe,arrondissement"
        (self.root / "a.csv").write_text(columns + ",type_vendeur,date_publication,lien\n")
        (self.root / "b.csv").write_text("id,prix\n")
        with self.assertRaisesRegex(ValueError, "b.csv"):
            paris.load_data(self.root, "*.csv")

    def test_voitures_sans_marque_ou_en_double(self):
        row = {"id": "1", "marque": "X", "modele": "Z", "annee": 2020, "km": "1 200", "prix_eur": "5 000,5"}
        path = self.root / "cars.csv"
        pd.DataFrame([
            dict(row, date_publication="2026-01-01"),
            dict(row, date_publication="2025-01-01", prix_eur="1"),
            dict(row, id="2", marque=None), dict(row, id="3", modele=" "),
            dict(row, id="4", km=-2), dict(row, id="5", prix_eur="inf"),
        ]).to_csv(path, index=False)
        data = cars.load_data(path)
        self.assertEqual(list(data.prix_eur), [5000.5])
        self.assertEqual(list(data.km), [1200])

    def test_voitures_sans_date_garde_derniere_ligne(self):
        path = self.root / "cars.csv"
        path.write_text("id,marque,modele,annee,km,prix_eur\n1,X,Y,2019,0,20\n1,X,Y,2019,0,21\n")
        self.assertEqual(list(cars.load_data(path).prix_eur), [21])

    def test_dates_francaises_et_iso_sur_les_deux_jeux(self):
        flat = {
            "id": "NA", "prix": "170 000", "surface_m2": "20", "nb_pieces": "1,5",
            "nb_chambres": 1, "dpe": "B", "arrondissement": "75011",
            "type_vendeur": "pro", "lien": "",
        }
        car = {"id": "NA", "marque": "Alpha", "modele": "001", "annee": 2024, "km": 4000, "prix_eur": 15000}
        for filename, row, field in [("flats.csv", flat, "prix"), ("cars.csv", car, "prix_eur")]:
            with self.subTest(filename=filename):
                path = self.root / filename
                pd.DataFrame([
                    {**row, "date_publication": "01/02/2025"},
                    {**row, "date_publication": "02/01/2025", field: 1},
                    {**row, "id": "02", "date_publication": "2025-02-01T01:00:00+02:00", field: 2},
                    {**row, "id": "02", "date_publication": "2025-01-31T23:30:00Z", field: 3},
                ]).to_csv(path, index=False)
                if filename == "cars.csv":
                    data = cars.load_data(path)
                    self.assertEqual(list(data.modele), ["001", "001"])
                else:
                    data, _ = paris.load_data(self.root, filename)
                    self.assertEqual(list(data.nb_pieces), [1.5, 1.5])
                self.assertEqual(list(data.id), ["02", "NA"])
                self.assertEqual(list(data[field]), [3, 15000 if field == "prix_eur" else 170000])

    def test_prix_et_classement_distinguent_les_modeles_homonymes(self):
        frame = pd.DataFrame([
            {"marque": "Beta", "modele": "X", "prix_eur": 50000},
            {"marque": "Alpha", "modele": "X", "prix_eur": 15000},
            {"marque": "Alpha", "modele": "X", "prix_eur": 13000},
        ])
        ranking, prices = cars.model_comparison(frame, 1)
        self.assertEqual(list(ranking.libelle), ["Alpha · X"])
        self.assertEqual(list(ranking.annonces), [2])
        self.assertEqual(sorted(prices.prix_eur), [13000, 15000])
        ranking, prices = cars.model_comparison(frame, 2)
        self.assertEqual(list(ranking.annonces), [2, 1])
        self.assertEqual(prices.groupby("libelle").prix_eur.mean().to_dict(), {
            "Alpha · X": 14000, "Beta · X": 50000,
        })
