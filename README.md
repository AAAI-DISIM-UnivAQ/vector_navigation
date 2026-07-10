Ecco un file `README.md` completo, strutturato e pronto per il tuo progetto. È scritto in un inglese chiaro e accessibile, con tutte le istruzioni necessarie per configurare il container Docker basato su Alpine 3.22 ed eseguire gli script dell'architettura robotica.

---

# Features Navigator - Autonomous Robot Simulation with Redis

This project implements a modular, reactive navigation architecture for a simulated robot (`dr12`) interacting with the **CoppeliaSim** simulator. The core system relies on a **Redis database architecture** serving as a high-speed data bus and vector store for real-time sensor processing, feature extraction, and obstacle avoidance control loops.

---

## Architecture Overview

The system architecture is distributed across four distinct processing layers:

* **`VirtualBody`**: Manages direct high-speed input/output interactions with the CoppeliaSim simulator API. It reads proximity sensors and controls differential drive wheel velocities.
* **`RedisController`**: A reactive greedy controller that guides exploration using normalized obstacle avoidance scores, sector novelty weighting (aging counters), and steering hysteresis loops.
* **`Perceptions`**: A data-filtering pipeline that uses a 3-sample rolling window median filter followed by an Exponential Moving Average (EMA) filter to isolate noise.
* **`RedisVectorClient`**: Coordinates K-Nearest Neighbor (KNN) flat similarity searches using Redis Search (`FT.SEARCH`) and packages sensor state transitions into historical databases.

---

## Infrastructure Setup (Docker & Redis)

The architecture uses an ultra-lightweight **Redis** server running inside an isolated **Docker container** built on an Alpine 3.22 base image. This acts as the centralized broker connecting our simulation loops, memory states, and vector search indexing.

### Prerequisites

Make sure you have Docker installed on your host machine.

### Run the Redis Container

To spin up the container, expose the default communication port (`6379`), and ensure the service is running in detached mode, execute the following command in your terminal:

```bash
docker run -d \
  --name redis-features-navigator \
  -p 6379:6379 \
  redis:7.4-alpine3.22

```

### Verify Container Status

You can check if your Redis server container is up and running correctly with this command:

```bash
docker ps

```

To test the internal database channel availability from your host terminal environment, run:

```bash
docker exec -it redis-features-navigator redis-cli ping

```

*Expected response:* `PONG`

---


### Active Redis Mappings Reference

| Target Channel / Key | Data Type | Purpose |
| --- | --- | --- |
| `sensors_ready` | Pub/Sub Channel | Broadcasted by `VirtualBody` when the first valid sensor matrix has been successfully initialized. |
| `cmd_ready` | Pub/Sub Channel | Broadcasted by `RedisController` to enable active motion loops. |
| `sensors_data` | Hash (`data`) | Raw float32 sensor values converted into packed byte arrays. |
| `exploration` | Hash (`vec`, `cmd`) | Contains normalized EMA vector bytes and the current greedy target sensor index destination. |
| `cmd` | Hash (`value`) | Contains the predicted matching target driving command label obtained from vector store queries. |

---

## Getting Started

### 1. Installation & Environment Setup

Clone this repository workspace into your target workspace environment and install the required dependencies:

```bash
pip install -R requirements.txt

```

### 2. Execution Steps

1. **Launch CoppeliaSim**: Open your simulator environment, load your target scene in the model directory
2. **Start the Docker Redis Container**: Run the Alpine-based initialization command outlined in the Infrastructure section.
3. **Start the Docker Redis Container**: Run the Alpine-based initialization command outlined in the Infrastructure section.
4. **Run the Data Setup (If starting a new run)**:
   If you are starting a fresh session or have updated your data models, run this script to upload, normalize, and index your CSV training dataset onto the Redis server:
   ```bash
   python start_train.py

```