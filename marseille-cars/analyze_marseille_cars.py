#!/usr/bin/env python3
"""Analyse des annonces voitures de Marseille avec visualisations Plotly."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import plotly.express as px


def parse_args() -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parent
    default_input = base_dir / "marseille-cars.csv"
    default_output = base_dir / "outputs"

    parser = argparse.ArgumentParser(
        description="Genere des visualisations Plotly pour le CSV d'analyse."
    )
    parser.add_argument("--input", type=Path, default=default_input, help="CSV d'entree")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output,
        help="Dossier de sortie des visualisations",
    )
    parser.add_argument(
        "--top-brands", type=int, default=12, help="Nombre de marques a afficher"
    )
    parser.add_argument(
        "--top-models", type=int, default=20, help="Nombre de modeles a afficher"
    )
    parser.add_argument(
        "--min-brand-listings",
        type=int,
        default=10,
        help="Seuil min d'annonces pour calculer les marques les plus cheres",
    )
    args = parser.parse_args()
    if min(args.top_brands, args.top_models, args.min_brand_listings) < 1:
        parser.error("Les tailles des classements et le seuil doivent être positifs.")
    return args


def save_figure(fig, output_dir: Path, name: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    html_path = output_dir / f"{name}.html"
    png_path = output_dir / f"{name}.png"

    # Une seule copie locale de Plotly pour tous les rapports du dossier.
    fig.write_html(str(html_path), include_plotlyjs="directory")
    try:
        fig.write_image(str(png_path), width=1400, height=800, scale=2)
        print(f"[OK] HTML + PNG: {name}")
    except OSError:
        print(f"[OK] HTML: {name} (échec d’écriture du PNG, vérifier le dossier de sortie)")
    except (ImportError, ValueError, RuntimeError):
        print(f"[OK] HTML: {name} (PNG non exporté, vérifier kaleido==0.2.1)")


def to_numeric(series: pd.Series) -> pd.Series:
    """Accepter les milliers groupés par trois, sans fusionner des chiffres isolés."""
    text = series.astype("string").str.strip()
    spaces = "[ \u00a0\u2009\u202f]"
    integer = rf"(?:[0-9]+|[0-9]{{1,3}}(?:{spaces}[0-9]{{3}})+)"
    valid = text.str.fullmatch(rf"[+-]?(?:{integer}(?:[.,][0-9]+)?|[.,][0-9]+)")
    cleaned = text.where(valid).str.replace(spaces, "", regex=True).str.replace(",", ".", regex=False)
    values = pd.to_numeric(cleaned, errors="coerce").astype(float)
    return values.where(values.abs() < float("inf"))


def publication_dates(series: pd.Series) -> pd.Series:
    # dayfirst seul peut inverser mois et jour pour sauver une date invalide.
    text = series.str.strip()
    month = r"(?:0?[1-9]|1[0-2])"
    french = rf"[0-9]{{1,2}}[-./]{month}[-./](?:[0-9]{{2}}|[0-9]{{4}})"
    iso = rf"[0-9]{{4}}[-./]{month}[-./][0-9]{{1,2}}"
    valid = text.str.fullmatch(rf"(?:{french}|{iso})(?:[ T].*)?")
    return pd.to_datetime(text.where(valid), format="mixed", dayfirst=True, errors="coerce", utc=True)


def load_data(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV introuvable: {csv_path}")

    df = pd.read_csv(csv_path, keep_default_na=False, dtype="string")
    if not isinstance(df.index, pd.RangeIndex):
        raise ValueError(f"{csv_path.name} — trop de champs, vérifier les virgules et les guillemets")
    required = ["id", "marque", "modele", "annee", "km", "prix_eur"]
    missing = [column for column in required if column not in df]
    if missing:
        raise ValueError(f"{csv_path.name} — colonnes manquantes {missing}")

    for col in ["annee", "km", "prix_eur"]:
        df[col] = to_numeric(df[col])

    for col in ["id", "marque", "modele"]:
        df[col] = df[col].astype("string").str.strip().replace("", pd.NA)
    df = df.dropna(subset=required)
    valid_year = (df["annee"] > 0) & (df["annee"] % 1 == 0)
    df = df[valid_year & (df["prix_eur"] > 0) & (df["km"] >= 0)].copy()
    if "date_publication" in df:
        df["date_publication"] = publication_dates(df["date_publication"])
        df = df.sort_values("date_publication", kind="stable", na_position="first")
    # Une annonce republiée ne doit pas peser davantage dans les statistiques.
    df = df.drop_duplicates(subset="id", keep="last")
    return df


def model_comparison(df: pd.DataFrame, limit: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Le classement et les prix doivent porter sur les mêmes couples marque-modèle."""
    keys = ["marque", "modele"]
    ranking = (
        df.groupby(keys, sort=True).size().reset_index(name="annonces")
        .sort_values("annonces", ascending=False, kind="stable").head(limit).copy()
    )
    ranking["libelle"] = ranking["marque"] + " · " + ranking["modele"]
    if ranking["libelle"].duplicated().any():
        # Le séparateur peut faire partie du nom de la marque ou du modèle.
        ranking["libelle"] = ranking["marque"].map(repr) + " · " + ranking["modele"].map(repr)
    prices = ranking.merge(df[keys + ["prix_eur"]], on=keys, validate="one_to_many")
    return ranking, prices


def main() -> None:
    args = parse_args()
    df = load_data(args.input)
    output_dir = args.output_dir

    if df.empty:
        raise SystemExit("Aucune annonce automobile valide dans le CSV.")

    print(f"CSV charge: {args.input}")
    model_count = len(df[["marque", "modele"]].drop_duplicates())
    print(f"Lignes: {len(df)} | Marques: {df['marque'].nunique()} | Modeles: {model_count}")

    top_brands = df["marque"].value_counts().head(args.top_brands).reset_index()
    top_brands.columns = ["marque", "annonces"]
    fig = px.bar(
        top_brands,
        x="marque",
        y="annonces",
        title=f"Top {args.top_brands} marques les plus representees",
        text_auto=True,
        color="annonces",
        color_continuous_scale="Blues",
    )
    fig.update_layout(template="plotly_white", xaxis_title="Marque", yaxis_title="Nb annonces")
    fig.update_xaxes(type="category")
    save_figure(fig, output_dir, "01_marques_plus_representees")

    top_models, price_by_model = model_comparison(df, args.top_models)
    fig = px.bar(
        top_models,
        x="libelle",
        y="annonces",
        title=f"Top {args.top_models} modeles les plus representes",
        text_auto=True,
        color="annonces",
        color_continuous_scale="Teal",
    )
    fig.update_layout(template="plotly_white", xaxis_title="Marque et modele", yaxis_title="Nb annonces")
    save_figure(fig, output_dir, "02_modeles_plus_representes")

    top_brand_names = top_brands["marque"].head(min(8, len(top_brands))).tolist()
    brand_model_counts = (
        df[df["marque"].isin(top_brand_names)]
        .groupby(["marque", "modele"], as_index=False)
        .size()
        .rename(columns={"size": "annonces"})
        .sort_values(["marque", "annonces"], ascending=[True, False])
        .groupby("marque", as_index=False)
        .head(6)
    )
    fig = px.treemap(
        brand_model_counts,
        path=["marque", "modele"],
        values="annonces",
        title="Modeles les plus publies par marque (top marques)",
        color="annonces",
        color_continuous_scale="Mint",
    )
    fig.update_layout(template="plotly_white")
    save_figure(fig, output_dir, "03_modeles_par_marque_treemap")

    expensive_brands = (
        df.groupby("marque", as_index=False)
        .agg(prix_moyen=("prix_eur", "mean"), annonces=("id", "count"))
        .query("annonces >= @args.min_brand_listings")
        .sort_values("prix_moyen", ascending=False)
        .head(args.top_brands)
    )
    fig = px.bar(
        expensive_brands,
        x="marque",
        y="prix_moyen",
        title=(
            "Marques les plus cheres (prix moyen, "
            f"minimum {args.min_brand_listings} annonces)"
        ),
        text_auto=".0f",
        color="prix_moyen",
        color_continuous_scale="OrRd",
    )
    fig.update_layout(
        template="plotly_white",
        xaxis_title="Marque",
        yaxis_title="Prix moyen (EUR)",
    )
    fig.update_xaxes(type="category")
    if expensive_brands.empty:
        fig.add_annotation(text="Aucune marque n’atteint ce seuil.", showarrow=False,
                           x=0.5, y=0.5, xref="paper", yref="paper")
    save_figure(fig, output_dir, "04_marques_plus_cheres")

    fig = px.box(
        price_by_model,
        x="libelle",
        y="prix_eur",
        color="libelle",
        title=f"Distribution des prix par modele (top {args.top_models})",
        points=False,
    )
    fig.update_layout(
        template="plotly_white",
        showlegend=False,
        xaxis_title="Marque et modele",
        yaxis_title="Prix (EUR)",
    )
    save_figure(fig, output_dir, "05_variance_prix_par_modele")

    fig = px.histogram(
        df,
        x="km",
        nbins=40,
        title="Distribution du kilometrage",
        color_discrete_sequence=["#2a9d8f"],
    )
    fig.update_layout(
        template="plotly_white",
        xaxis_title="Kilometrage",
        yaxis_title="Nb annonces",
    )
    save_figure(fig, output_dir, "06_distribution_km")

    scatter_df = df.copy()
    top_scatter_brands = scatter_df["marque"].value_counts().head(8).index
    scatter_df["marque_cluster"] = scatter_df["marque"].where(
        scatter_df["marque"].isin(top_scatter_brands), "Autres"
    )
    fig = px.scatter(
        scatter_df,
        x="km",
        y="prix_eur",
        color="marque_cluster",
        title="Relation prix vs kilometrage",
        opacity=0.65,
        hover_data=["marque", "modele", "annee"],
    )
    fig.update_layout(
        template="plotly_white",
        xaxis_title="Kilometrage",
        yaxis_title="Prix (EUR)",
    )
    save_figure(fig, output_dir, "07_prix_vs_km")

    fig = px.histogram(
        df,
        x="prix_eur",
        nbins=50,
        title="Distribution des prix",
        color_discrete_sequence=["#e76f51"],
    )
    fig.update_layout(
        template="plotly_white",
        xaxis_title="Prix (EUR)",
        yaxis_title="Nb annonces",
    )
    save_figure(fig, output_dir, "08_distribution_prix")

    print(f"Visualisations generees dans: {output_dir}")


if __name__ == "__main__":
    try:
        main()
    except pd.errors.EmptyDataError:
        raise SystemExit("Le fichier CSV est vide ou ne contient aucun en-tête.") from None
    except (OSError, ValueError) as error:
        raise SystemExit(f"Échec de l’analyse — {error}") from None
