"""
Script that prepares and loads vector data into the Redis 
database for search, creating the index and populating the 
database with normalized vectors and commands.
"""

import numpy as np
from src.redis_vector_client import RedisVectorClient


def test_vector_search(vec_client: RedisVectorClient, embeddings, 
                      index_name: str = "virtual_vector_cosin_store",
                      vector_field: str = "sensors_embedding",
                      top_k: int = 1):
    """
    Test the vector search functionality with a given embeddings string.
    
    Args:
        vec_client: RedisVectorClient instance
        embeddings_string: Comma-separated string of embedding values
        index_name: Name of the Redis index to search
        vector_field: Name of the vector field in the index
        top_k: Number of results to return
    
    Returns:
        The cosine similarity search result
    """
    query_embedding = np.array(embeddings, dtype=np.float32).tobytes()
    result = vec_client.knn_vector_search(
        index_name,
        vector_field,
        query_embedding,
        top_k,
        distance_field="vector_score",
    )
    return result


if __name__ == "__main__":
    vec = RedisVectorClient()
    # Create the index
    vec.create_vectore_store("virtual_vector_cosin_store")
    # Read the dataset
    vectors,commands = vec.read_dataset("./vectors_store.csv")
    # Normalize the vectors
    norm_vecs = vec.norm_vectors(vectors)
    # Add the vectors to the database
    vec.add_to_cosin_collection(norm_vecs,commands)
    
    print("complete")
