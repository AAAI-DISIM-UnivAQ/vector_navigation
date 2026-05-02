import random
from typing import List  # Type hints per liste
import math
import numpy as np
import redis

import dataset_maker
from redis_vector_client import RedisVectorClient
from virtual.Perceptions import Perceptions

# PARAMETRI GLOBALI (tuning facile)


CMAX = 60          # Max valore novelty contatori (f * T_memoria)
DMIN = 0.15         # Distanza minima sicurezza (settori < DMIN bloccati)
DSAT = DMIN * 2  # Saturazione libertà (oltre = "ugualmente libero")
WF = 1.0           # Peso libertà (dominante)
WN = 0.3            # Peso novelty (esplorazione moderata)
WT = 0.4           # Peso istéresi (stabilità)
CSV_FILE = "virtual_vector_cosin_store.csv"
class RedisController:
    """
    Controller reattivo greedy con novelty + isteresi per esplorazione/avoidance.
    Sceglie settore libero con max S(i) = libertà + novelty - penalità_cambio.
    """

    def __init__(self, auto_navigation: bool = True):
        self._navigation = auto_navigation
        self._redis_client = redis.Redis(host="localhost", port=6379)
        self._pubsub = self._redis_client.pubsub()
        self.redis_vector_client=RedisVectorClient()
        self._pubsub.subscribe("sensors_ready")
        self._ready = False
        self._should_exit = False
        self._my_perc = Perceptions()
        # STATO PERSISTENTE
        self._theta_selected = [0]*7  # Contatori novelty per settore (tutti partono a 0)
        self.prev_idx = 3             # Ultimo settore scelto (iniziale: centro)
        
    def counter(self):
        """
        STEP 1: Aggiorna novelty TUTTI i settori.
        Ogni step non scelto, c[i] cresce (diventa più "novità").
        Saturazione a CMAX evita overflow.
        """
        for idx, counter in enumerate(self._theta_selected):
            self._theta_selected[idx] = min(counter + 1, CMAX)
            
    def saturation_reset(self, idx):
        """
        STEP 4: Reset morbido novelty del settore SCELTO.
        prev_idx salvato per isteresi prossimo ciclo.
        *=0.9 mantiene un po' memoria (reset aggressivo sarebbe =0).
        """
        self.prev_idx = idx
        self._theta_selected[idx] *= 0.9
        
    def get_sensors_data(self):
        """
        TODO: Lettura sensori da Redis (distanza raw 7 settori).
        Da clampare e filtrare prima di _get_ema().
        """
        vector_bytes =  self.redis_vector_client.redis_client.hget('sensors_data','data')
        return np.frombuffer(vector_bytes, dtype=np.float32)
        
        
    
    def _get_ema(self):
        """
        TODO: Get distanze FILTRATE (median3 + EMA) da Perceptions.
        Input: array 7 float [m] post-filtro.
        """
        clamped = self._my_perc.clamp(self.get_sensors_data())
        ema = self._my_perc.ema_filter(clamped)  # Placeholder (test con valori fissi)
        
        return ema 
        
    def obstacle_avoidance(self):
        """
        CORE: Algoritmo greedy reattivo.
        1) Maschera sicurezza → candidates (settori liberi)
        2) Aggiorna novelty (TUTTI invecchiano)
        3) Calcola S(i) = libertà + novelty - isteresi per candidates
        4) Scegli i* = argmax S(i)
        5) Reset stato scelto
        """
        
        if not self._ready :
            # Wait for the sensors data to be ready.
            # Use get_message with timeout instead of blocking listen()
            
            message = self._pubsub.get_message(timeout=0.1)
            if message and message["type"] == "message": 
                
                self._ready = True 
                self._redis_client.publish("cmd_ready","1")
                print("cmd_ready")

        else:        
                ema = self._get_ema()  # Distanze filtrate [m]
            
            
                if not self._navigation:
                             
                    # STEP 1: Solo settori >= DMIN sono candidabili (maschera sicurezza)
                    candidates = [i for i in range(7) if ema[i] >= DMIN]
                    
                    # STEP 2: TUTTI i contatori novelty crescono (non scelti ,più attraenti)
                    self.counter()
                    
                    if candidates:
                        # STEP 3: Calcola punteggio per sett. sicuri
                        scores = []
                        for i in candidates:
                            # Libertà normalizzata [0,1] (satura a DSAT)
                            g_i = min(ema[i], DSAT) / DSAT
                            
                            # Novelty normalizzata [0,1] (tempo da ultimo uso)
                            n_i = self._theta_selected[i] / CMAX
                            
                            # Isteresi: penalità cambio direzione [0,1]
                            h_i = abs(i - self.prev_idx) / 6.0
                            
                            # PUNTEGGIO FINALE (bilancia i 3 obiettivi)
                            s_i = WF * g_i + WN * n_i - WT * h_i
                            scores.append(s_i)
                        
                        # STEP 4: Scegli sett. con max S(i)
                        
                        i_star = candidates[scores.index(max(scores))]

                    else:
                        # EMERGENCY: tutti bloccati → meno bloccato
                        print("eseguito")
                        i_star = np.argmax(ema)
                    
                    # STEP 5: Aggiorna stato per ciclo successivo
                    self.saturation_reset(i_star)
                    
                    row_data =  [f"{x:.6f}" for x in ema] 
                    
                    row_data.append(str(i_star))
                    
                    print(f"row_dat :{row_data}")
                    ema_bytes = np.array(ema, dtype=np.float32).tobytes()
                    

                    self.redis_vector_client.redis_client.hset(
                                    'exploration', 
                                    mapping={
                                        'vec': ema_bytes,  # Vettore sensori (1444 bytes)
                                        'cmd': str(i_star)  #theta sensor
                                    }
                                )
                    
                    #dataset_maker.dataset_update_maker(row_data, CSV_FILE)
                else: 
                    if self._navigation: 
                        similarity , selected_command = self.redis_vector_client.select_command_cosin_similarity(ema)
                        if similarity < 0.60 : 
                            selected_command = random.choice([0, 6])
                        print(similarity,selected_command)
                        self.redis_vector_client.redis_client.hset('cmd','value', selected_command)
                        
                    
    def should_exit(self):
        """
        Check if the controller has requested to exit.
        Returns True if ESC was pressed or window was closed.
        """
        return self._should_exit  