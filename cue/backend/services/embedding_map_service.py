from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any

import joblib
import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.decomposition import PCA
from sklearn.preprocessing import normalize


@dataclass
class SongEmbedding:
  song_id: str
  title: str
  artist: str
  embedding: list[float]


@dataclass
class SongMapPoint:
  song_id: str
  title: str
  artist: str
  x: float
  y: float
  cluster_id: int
  cluster_probability: float


class EmbeddingMapService:
  def __init__(
    self,
    reducer_path: str,
    clusterer_path: str,
  ) -> None:
    self.reducer_path = reducer_path
    self.clusterer_path = clusterer_path

  def projection_version(self, songs: list[SongEmbedding], embedding_model: str) -> str:
    song_ids = "|".join(sorted(song.song_id for song in songs))
    raw = f"{embedding_model}::{song_ids}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

  def build_map(
    self,
    songs: list[SongEmbedding],
  ) -> tuple[list[SongMapPoint], dict[str, Any]]:
    if len(songs) < 3:
      raise ValueError("At least three songs are required to build an embedding map.")

    dimensions = {len(song.embedding) for song in songs if song.embedding}
    if len(dimensions) != 1:
      raise ValueError("All embeddings must have the same dimension.")

    matrix = normalize(np.asarray([song.embedding for song in songs], dtype=np.float32))

    reducer_name = "pca"
    clusterer_name = "dbscan"
    reducer: Any = None
    clusterer: Any = None

    try:
      import umap

      n_neighbors = min(15, len(songs) - 1)
      reducer = umap.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=0.15,
        metric="cosine",
        random_state=42,
      )
      reducer_name = "umap"
      coordinates = reducer.fit_transform(matrix)
    except Exception:
      reducer = PCA(n_components=2, random_state=42)
      coordinates = reducer.fit_transform(matrix)

    try:
      import hdbscan

      minimum_cluster_size = max(3, min(10, len(songs) // 10))
      clusterer = hdbscan.HDBSCAN(
        min_cluster_size=minimum_cluster_size,
        metric="euclidean",
        prediction_data=True,
      )
      labels = clusterer.fit_predict(coordinates)
      probabilities = getattr(clusterer, "probabilities_", np.ones(len(songs)))
      clusterer_name = "hdbscan"
    except Exception:
      clusterer = DBSCAN(eps=0.42, min_samples=max(2, min(4, len(songs) // 12 or 2)))
      labels = clusterer.fit_predict(coordinates)
      probabilities = np.ones(len(songs), dtype=np.float32)

    if reducer is not None:
      joblib.dump(reducer, self.reducer_path)
    if clusterer is not None:
      joblib.dump(clusterer, self.clusterer_path)

    points = [
      SongMapPoint(
        song_id=song.song_id,
        title=song.title,
        artist=song.artist,
        x=float(coordinates[index, 0]),
        y=float(coordinates[index, 1]),
        cluster_id=int(labels[index]),
        cluster_probability=float(probabilities[index]) if len(probabilities) > index else 1.0,
      )
      for index, song in enumerate(songs)
    ]
    return points, {
      "reducer": reducer_name,
      "clusterer": clusterer_name,
      "songs": len(songs),
    }
