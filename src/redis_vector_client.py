"""
Redis Vector Client for Features Navigator.

Uses Redis Search and RedisJSON for vector similarity search.
Implements the same interface as the ChromaDB client for compatibility.
"""

import csv
import numpy as np
import redis

from typing import List, Tuple


class RedisVectorClient:
    """
    Redis-based vector client for cosine similarity search.

    Uses Redis Search for vector indexing and RedisJSON for storage.
    Compatible interface with Chroma_client.
    """

    def __init__(self):
        """
        Initialize Redis vector client.
        """
        self.redis_client = redis.Redis(host='localhost', port=6379, decode_responses=False)
        self.index_name = "virtual_vector_cosin_store"
        # Test connection
        try:
            self.redis_client.ping()
              
        except redis.ConnectionError as e:
            raise ConnectionError(
                f"Failed to connect to Redis at localhost:6379: {e}"
            ) from e


    def create_vectore_store(self,store_name): 
        """  
        Create the Redis index for vector search.
        """
        response = self.redis_client.execute_command(
            'FT.CREATE', store_name,
            'ON', 'HASH',
            'PREFIX', '1', 'vec:',
            'SCHEMA',
            'sensors_embedding', 'VECTOR', 'FLAT', '6',
            'TYPE', 'FLOAT32',
            'DIM', '36',
            'DISTANCE_METRIC', 'COSINE'
        )
        return response

        
    def read_dataset(self, file_path: str) -> Tuple[List[List[float]], List[str]]:
        """
        Read the dataset from the CSV file.
        """
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader)  # Skip header

            vectors = []
            commands = []

            # Read each row of CSV
            for row in reader:
                # Convert sensor values to float
                sensor_values = [float(val) for val in row[:-1]]
                # Extract command (last column)
                command = row[-1]

                vectors.append(sensor_values)
                commands.append(command)
        return vectors, commands

    def norm_vectors(self, vectors: List[List[float]]) -> List[List[float]]:
        """
        Normalize the vectors.
        """
        norm_vectors = []
        for vec in vectors:
            np_vector = np.array(vec)
            norm_vec = np.linalg.norm(np_vector)
            norm_vectors.append(np_vector / (norm_vec + 1e-10))
        return norm_vectors

    def add_to_cosin_collection(self, vectors: List[List[float]], commands: List[str]):
        """
        Add the vectors to the Redis database.
        """
        for i, vector in enumerate(vectors):
            emb = np.array(vector, dtype=np.float32).tobytes()
            vec = {"sensors_embedding" : emb}
            self.redis_client.hset(f"vec:{i}:cmd:{commands[i]}", mapping=vec)

    def select_command_cosin_similarity(self, query_embedding) -> Tuple[float, str]:
        """
        Select the command with the highest cosine similarity to the query embedding.
        """
        if query_embedding is not None and len(query_embedding) > 0:
            emb = np.array(query_embedding, dtype=np.float32).tobytes()
            cosin_result = self.knn_vector_search(index_name="virtual_vector_cosin_store", 
                vector_field="sensors_embedding", query_vector=emb, top_k=1, 
                distance_field="vector_score")
            score_idx = cosin_result[2][1]
            cosine_similarity = 1.0 - float(score_idx)
            command = cosin_result[1].decode().split(":")[-1]
            return cosine_similarity,command
        return 0.0, "Stop"


    def knn_vector_search(self, index_name, vector_field, query_vector, top_k, distance_field="vector_score"):
        """
        Query the Redis database for the nearest neighbors.
        """
        command = [
            "FT.SEARCH",
            index_name,
            f"*=>[KNN {top_k} @{vector_field} $vec AS {distance_field}]",
            "PARAMS", "2",
            "vec", query_vector,
            "SORTBY", distance_field,
            "DIALECT", "2"
        ]
        return self.redis_client.execute_command(*command)     