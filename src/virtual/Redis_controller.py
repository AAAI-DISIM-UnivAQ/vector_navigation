import random
from typing import List  # Type hints for lists
import math
import numpy as np
import redis
import random

import src.dataset_maker as dataset_maker
from src.redis_vector_client import RedisVectorClient
from src.virtual.Perceptions import Perceptions

# GLOBAL PARAMETERS (easy tuning)

CMAX = 60  # Max value for novelty counters (f * memory_T)
DMIN = 0.20  # Minimum safety distance (sectors < DMIN are blocked)
DSAT = 0.30  # Freedom saturation (beyond this = equally free)
WF = 0.75  # Freedom weight (dominant factor)
WN = 0.6  # Novelty weight (moderate exploration)
WT = 0.9  # Hysteresis weight (stability factor)
CSV_FILE = "vector_store.csv"


class RedisController:
    """
    Reactive greedy controller with novelty + hysteresis for exploration/avoidance.
    Selects the free sector with max S(i) = freedom + novelty - direction_change_penalty.
    """

    def __init__(self, auto_navigation: bool = True):
        self._navigation = auto_navigation
        self._redis_client = redis.Redis(host="localhost", port=6379)
        self._pubsub = self._redis_client.pubsub()
        self.redis_vector_client = RedisVectorClient()
        self._pubsub.subscribe("sensors_ready")
        self._ready = False
        self._should_exit = False
        self._my_perc = Perceptions()
        
        # PERSISTENT STATE
        self._theta_selected = [0] * 7  # Novelty counters per sector (all start at 0)
        self.prev_idx = 3  # Last chosen sector (initial: center)

    def counter(self):
        """
        STEP 1: Update novelty for ALL sectors.
        Every sector not chosen grows in value (becomes more novel).
        Saturation at CMAX prevents overflow.
        """
        for idx, counter in enumerate(self._theta_selected):
            self._theta_selected[idx] = min(counter + 1, CMAX)

    def saturation_reset(self, idx):
        """
        STEP 4: Soft reset of the novelty counter for the CHOSEN sector.
        Saves prev_idx for the hysteresis check in the next cycle.
        Using *= 0.9 retains some memory (an aggressive reset would be = 0).
        """
        self.prev_idx = idx
        self._theta_selected[idx] *= 0.9

    def get_sensors_data(self):
        """
        Read raw distance data for the 7 sectors from Redis.
        Data needs to be clamped and filtered before calling _get_ema().
        """
        vector_bytes = self.redis_vector_client.redis_client.hget(
            "sensors_data", "data"
        )
        return np.frombuffer(vector_bytes, dtype=np.float32)

    def _get_ema(self):
        """
        Get FILTERED distances (median3 + EMA) from Perceptions.
        Output: 7-float array [meters] after filtering.
        """
        clamped = self._my_perc.clamp(self.get_sensors_data())
        ema = self._my_perc.ema_filter(clamped)  # Placeholder (test with fixed values)
        return ema

    def obstacle_avoidance(self):
        """
        CORE: Reactive greedy algorithm.
        1) Safety mask -> candidates (free sectors)
        2) Update novelty counters (ALL sectors age)
        3) Calculate S(i) = freedom + novelty - hysteresis for candidates
        4) Choose i_star = argmax S(i)
        5) Reset the state of the chosen sector
        """

        if not self._ready:
            # Wait for the sensors data to be ready.
            # Use get_message with timeout instead of blocking listen()
            message = self._pubsub.get_message(timeout=0.05)
            if message and message["type"] == "message":
                self._ready = True
                self._redis_client.publish("cmd_ready", "1")
                print("cmd_ready")

        else:
            ema = self._get_ema()  # Filtered distances in meters
            print(ema)
            
            if not self._navigation:
                # STEP 1: Only sectors >= DMIN are eligible (safety mask)
                candidates = [i for i in range(7) if ema[i]]

                # STEP 2: ALL novelty counters grow (unchosen means more attractive)
                self.counter()
                
                if candidates:
                    # STEP 3: Calculate target score for safe sectors
                    scores = []
                    if any(abs(0.3 - i) >= 0.01 for i in ema):
                     
                        for i in candidates:
                            # Normalized freedom [0,1] (saturates at DSAT)
                            g_i = min(ema[i], DSAT) / DSAT

                            # Normalized novelty [0,1] (time elapsed since last use)
                            n_i = self._theta_selected[i] / CMAX

                            # Hysteresis: penalty for changing direction [0,1]
                            h_i = abs(i - self.prev_idx) / 6.0

                            # FINAL SCORE (balances the 3 objectives)
                            s_i = (WF * g_i) + (WN * n_i) - (WT * h_i)
                            scores.append(s_i)
                            
                        # STEP 4: Choose sector with max S(i)
                        i_star = candidates[scores.index(max(scores))]
                    else:
                        # Default to center if all paths are equally open/clear
                        i_star = 3
                
                # STEP 5: Update state for the next execution cycle
                self.saturation_reset(i_star)
                
                # Format float values for CSV recording
                row_data = [f"{x:.6f}" for x in ema]
                row_data.append(str(i_star))

                # Serialize the sensor array into raw bytes
                ema_bytes = np.array(ema, dtype=np.float32).tobytes()

                # Update the active exploration command and vectors in Redis
                self.redis_vector_client.redis_client.hset(
                    "exploration",
                    mapping={
                        "vec": ema_bytes,  # Sensor vector bytes
                        "cmd": str(i_star),  # Selected target sensor index
                    },
                )

                # Save the execution frame to the external dataset
                dataset_maker.dataset_update_maker(row_data, CSV_FILE)
            else:
                # Autonomous navigation fallback based on data vector similarity matching
                if self._navigation:
                    similarity, selected_command = (
                        self.redis_vector_client.select_command_cosin_similarity(ema)
                    )
                    
                    # Safe check if data match confidence is below 60 percent
                    if similarity < 0.60:
                        print(f"{similarity} < 0.6")
                        selected_command = random.choice([0, 6])
                        
                    print(f"sim:{similarity} per il comando {selected_command}")
                    self.redis_vector_client.redis_client.hset(
                        "cmd", "value", selected_command
                    )

    def should_exit(self):
        """
        Check if the controller has requested to exit.
        Returns True if ESC was pressed or window was closed.
        """
        return self._should_exit