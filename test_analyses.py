import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs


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

    def test_groupements_decimaux_francais(self):
        values = pd.Series(["1 000,05", " 1\u00a0234 ", "2\u202f345,25", "+.5", "00.75"])
        invalid = pd.Series(["12 34", "12 000 0", "1,2 0", "1\t200", "12\n500", "1e3", "1.0,2", "inf", ""])
        for module in (paris, cars):
            with self.subTest(module=module.__name__):
                self.assertEqual(list(module.to_numeric(values)), [1000.05, 1234, 2345.25, 0.5, 0.75])
                self.assertTrue(module.to_numeric(invalid).isna().all())

    def test_virgule_non_protegee_ne_decale_pas_les_identifiants(self):
        # Pandas peut interpréter la première colonne comme un index implicite.
        paths = [
            ("auto.csv", "id,marque,modele,annee,km,prix_eur\n001,A,B,2020,1200,12000,50\n"),
            ("paris.csv", "id,prix,surface_m2,nb_pieces,nb_chambres,dpe,arrondissement,"
             "type_vendeur,date_publication,lien\n001,120000,50,20,1,1,B,75001,pro,01/10/2025,\n"),
        ]
        for name, text in paths:
            path = self.root / name
            path.write_text(text, encoding="utf-8")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "champs"):
                if name == "auto.csv":
                    cars.load_data(path)
                else:
                    paris.load_data(self.root, name)

    def test_annees_et_prix_invalides_ne_contribuent_pas_a_la_moyenne(self):
        row = dict(id="1", marque="X", modele="90", annee="2024", km="1 100", prix_eur="12 000,50")
        path = self.root / "cars.csv"
        pd.DataFrame([row, dict(row, id="2", annee="2024.5"), dict(row, id="3", annee="0"),
                      dict(row, id="4", prix_eur="12 34"), dict(row, id="5", km="8 00")]).to_csv(
            path, index=False
        )
        df = cars.load_data(path)
        self.assertEqual(df.id.tolist(), ["1"])
        self.assertEqual(df.prix_eur.mean(), 12000.50)

    def test_calcul_du_prix_au_metre_carre_reste_fini(self):
        flat = dict(id="01", prix="120 000,00", surface_m2="20,5", nb_pieces=1, nb_chambres=0,
                    dpe="B", arrondissement="75001", type_vendeur="pro", date_publication="", lien="")
        path = self.root / "paris.csv"
        pd.DataFrame([flat, dict(flat, id="02", surface_m2="0." + "0" * 304 + "1"),
                      dict(flat, id="03", surface_m2="1 2"), dict(flat, id="04", prix="12 34")]).to_csv(
            path, index=False
        )
        df, _ = paris.load_data(self.root, path.name)
        self.assertEqual(df.id.tolist(), ["01"])
        self.assertAlmostEqual(df.prix_m2.median(), 120000 / 20.5)

    def test_separateur_dans_le_nom_du_modele(self):
        df = pd.DataFrame([
            {"marque": "A", "modele": "B · C", "prix_eur": 1500},
            {"marque": "A · B", "modele": "C", "prix_eur": 4000},
        ])
        ranking, prices = cars.model_comparison(df, 2)
        self.assertTrue(ranking.libelle.is_unique)
        self.assertEqual(sorted(prices.groupby("libelle").prix_eur.mean()), [1500, 4000])

    def test_deux_rapports_interactifs_hors_ligne_sur_csv_temporaires(self):
        flat = dict(id="01", prix="120 000,50", surface_m2="20", nb_pieces="", nb_chambres=0,
                    dpe="B", arrondissement="75016", type_vendeur="pro", date_publication="", lien="")
        car = dict(id="1", marque="X", modele="90", annee=2024, km="1 100", prix_eur="12 000,50")
        pd.DataFrame([flat, dict(flat, id="02", arrondissement="75116", prix="200000"),
                      dict(flat, id="03", prix="12 34"), dict(flat, id="04", prix="250000")]).to_csv(
            self.root / "appartements.csv", index=False
        )
        pd.DataFrame([car, dict(car, id="2", prix_eur="12 34")]).to_csv(self.root / "autos.csv", index=False)

        def data(output, number):
            html = next(output.glob(f"{number:02}_*.html")).read_text(encoding="utf-8")
            arguments = html.split("Plotly.newPlot(", 1)[1].split(",", 1)[1].lstrip()
            return json.JSONDecoder().raw_decode(arguments)[0][0]

        for module, options in [
            (paris, ["--input-dir", str(self.root), "--input-glob", "appartements.csv"]),
            (cars, ["--input", str(self.root / "autos.csv")]),
        ]:
            with self.subTest(module=module.__name__):
                output = self.root / module.__name__
                args = [module.__file__, *options, "--output-dir", str(output)]
                with patch.object(sys, "argv", args), patch.object(go.Figure, "write_image", side_effect=ImportError):
                    with redirect_stdout(io.StringIO()) as summary:
                        module.main()
                self.assertTrue((output / "plotly.min.js").read_text(encoding="utf-8") == get_plotlyjs())
                pages = list(output.glob("*.html"))
                self.assertEqual(len(pages), 8)
                for page in pages:
                    html = page.read_text(encoding="utf-8")
                    self.assertIn('src="plotly.min.js"', html)
                    self.assertNotIn('src="https://', html)
                if module is paris:
                    self.assertEqual(data(output, 1)["x"], ["75016"])
                    self.assertEqual(data(output, 1)["y"], [2])
                    self.assertAlmostEqual(data(output, 2)["y"][0], 8000.0125)
                    self.assertIn("160000.25 EUR", summary.getvalue())
                    message = "indisponible"
                    number = "06"
                else:
                    self.assertEqual(data(output, 1)["y"], [1])
                    self.assertEqual(data(output, 5)["y"], [12000.50])
                    message = "seuil"
                    number = "04"
                empty = next(output.glob(f"{number}_*.html")).read_text(encoding="utf-8")
                self.assertIn('"annotations"', empty)
                self.assertIn(message, empty)

    def test_date_invalide_ou_relative_ne_remplace_pas_une_version_datee(self):
        values = pd.Series(["14/02/2025", "2025-02-14", "14/02/2025 16:00:00+02:00", "2025-02-14T14:00Z",
                            "02/14/2025", "2025-14-02", "31/02/2025", "today", "2026", "2025-12"])
        for module in (paris, cars):
            with self.subTest(module=module.__name__):
                dates = module.publication_dates(values)
                self.assertEqual(dates.iloc[0], pd.Timestamp("2025-02-14", tz="UTC"))
                self.assertEqual(dates.iloc[1], dates.iloc[0])
                self.assertEqual(dates.iloc[2], pd.Timestamp("2025-02-14 14:00:00", tz="UTC"))
                self.assertEqual(dates.iloc[3], dates.iloc[2])
                self.assertTrue(dates.iloc[4:].isna().all())
