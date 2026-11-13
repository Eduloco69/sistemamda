"""Entrena el clasificador de subcategorías.

Uso (desde la carpeta ai_service):

    python -m scripts.train --dataset data/dataset_entrenamiento.csv --catalogo data/catalogo.tsv
    python -m scripts.train --backend tfidf        # sin descargar el modelo de embeddings

El CSV debe tener las columnas: titulo, descripcion, subcatId (0 = NO CORRESPONDE).
El TSV del catálogo: id, subcategoria, descripcion, categoriaId.
"""
import argparse
import os
import sys
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.utils.texto import construir_texto  # noqa: E402

CATEGORIAS = {
    1: "Hardware", 2: "Software", 3: "Red", 4: "Seguridad",
    5: "Acceso", 6: "Servicios", 7: "Telefonía", 8: "Parametrización",
}


def cargar_catalogo(ruta):
    cat = pd.read_csv(ruta, sep="\t")
    catalogo = {
        0: {"subcategoria": "NO CORRESPONDE", "categoriaId": None, "categoria": None}
    }
    for r in cat.itertuples():
        catalogo[int(r.id)] = {
            "subcategoria": r.subcategoria,
            "categoriaId": int(r.categoriaId),
            "categoria": CATEGORIAS.get(int(r.categoriaId)),
        }
    return catalogo


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", default="data/dataset_entrenamiento.csv")
    p.add_argument("--catalogo", default="data/catalogo.tsv")
    p.add_argument("--salida", default="modelo/clasificador.joblib")
    p.add_argument("--backend", choices=["sbert", "tfidf"], default="sbert")
    p.add_argument("--modelo", default="paraphrase-multilingual-MiniLM-L12-v2")
    p.add_argument("--min-ejemplos", type=int, default=5,
                   help="Clases con menos ejemplos se excluyen (no se pueden aprender ni validar)")
    args = p.parse_args()

    df = pd.read_csv(args.dataset).dropna(subset=["subcatId"])
    df["subcatId"] = df["subcatId"].astype(int)
    df["titulo"] = df["titulo"].fillna("")
    df["descripcion"] = df["descripcion"].fillna("")

    catalogo = cargar_catalogo(args.catalogo)
    desconocidas = set(df.subcatId) - set(catalogo)
    if desconocidas:
        raise SystemExit(f"subcatId que no existen en el catálogo: {sorted(desconocidas)}")

    cuenta = df.subcatId.value_counts()
    excluidas = cuenta[cuenta < args.min_ejemplos]
    if len(excluidas):
        print("Clases excluidas por pocos ejemplos:", excluidas.to_dict())
    df = df[df.subcatId.isin(cuenta[cuenta >= args.min_ejemplos].index)].reset_index(drop=True)

    textos = [construir_texto(t, d) for t, d in zip(df.titulo, df.descripcion)]
    y = df.subcatId.values

    # Grupos: asuntos casi idénticos van al mismo fold para no inflar la métrica
    grupos = (
        df.titulo.str.lower().str.replace(r"[\d\W_]+", " ", regex=True).str.strip().factorize()[0]
    )

    clf = LogisticRegression(max_iter=3000, C=10, class_weight="balanced")
    vectorizer = None

    if args.backend == "tfidf":
        tfidf = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                strip_accents="unicode")
        pred = cross_val_predict(make_pipeline(tfidf, clf), textos, y,
                                 cv=GroupKFold(5), groups=grupos)
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                     strip_accents="unicode")
        X = vectorizer.fit_transform(textos)
    else:
        from sentence_transformers import SentenceTransformer

        encoder = SentenceTransformer(args.modelo)
        X = encoder.encode(textos, normalize_embeddings=True, show_progress_bar=True, batch_size=64)
        pred = cross_val_predict(clf, X, y, cv=GroupKFold(5), groups=grupos)

    metricas = {
        "exactitud_cv": round(float(accuracy_score(y, pred)), 4),
        "f1_macro_cv": round(float(f1_score(y, pred, average="macro")), 4),
        "ejemplos": int(len(y)),
        "clases": int(len(np.unique(y))),
    }
    print(classification_report(y, pred, zero_division=0))
    print("Métricas:", metricas)

    clf.fit(X, y)

    os.makedirs(os.path.dirname(args.salida) or ".", exist_ok=True)
    joblib.dump(
        {
            "clf": clf,
            "backend": args.backend,
            "model_name": args.modelo if args.backend == "sbert" else None,
            "vectorizer": vectorizer,
            "catalogo": catalogo,
            "version": datetime.now().strftime("%Y%m%d-%H%M"),
            "metricas": metricas,
        },
        args.salida,
    )
    print("Modelo guardado en", args.salida)


if __name__ == "__main__":
    main()
