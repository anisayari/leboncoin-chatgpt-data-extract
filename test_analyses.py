from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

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
        row = dict(id="001", prix="123\u202f000", surface_m2="12,3", nb_pieces=1,
                   nb_chambres=0, dpe="e", arrondissement="75116",
                   type_vendeur="pro", date_publication="2024-01-01", lien="")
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
        row = dict(id="1", marque="X", modele="Z", annee=2020, km="1 200", prix_eur="5 000,5")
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
