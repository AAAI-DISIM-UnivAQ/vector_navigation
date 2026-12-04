""" #
# Licensed under 3-Clause BSD license available in the License file. Copyright (c) 2021-2022 iRobot Corporation. All rights reserved.
#
import math
import threading
import time
from typing import List
from src.physical.LoopBodySendThread import LoopBodySendThread
import redis
import numpy as np
from src.redis_vector_client import RedisVectorClient
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import event, hand_over, Color, Robot, Root, Create3
from irobot_edu_sdk.music import Note
import asyncio


RAY_WHEEL = 0.0375
DISTANCE_WHEEL = 0.235

class PhysicalBody:
    
    def __init__(self,robot):
        self._robot = robot
        self._distances = []
        self._sections = [
             -65,
             -40,
             -20,
             0, 
             20,              
             40,
             65
        ]
        
        # Initialize Redis connections for Pub Sub operations and vector data
        self._redis_client = redis.Redis(host="localhost", port=6379)
        self._pub_sub = self._redis_client.pubsub()
        self.redis_vector_client = RedisVectorClient()
        self._pub_sub.subscribe("cmd_ready")
        # State control flags
        self._ready_publish = False
        self._ready_cmd = False
        
    
    
    def polar(self, deg):
        # Convert degrees to radians
        return (deg * (math.pi / 180))
        
     def start_thread(self):
        self._send_thread = LoopBodySendThread(self.send_sensors_data)
        self._send_thread.start()
        self._cmd_stop_event = threading.Event()
        self._cmd_thread = threading.Thread(
            target=self.get_cmd,args=(self._cmd_stop_event,),daemon= True
        ) 
        self._cmd_thread.start()
        
        
    def stop_threads(self):
            # Safely shut down and join all active threads
            if self._send_thread:
                self._send_thread.stop()
                self._send_thread.join()
            if self._cmd_stop_event:
                self._cmd_stop_event.set()
            if self._cmd_thread:
                self._cmd_thread.join()    
            self.stop 

               
    async def stop(self):     
                    await self._robot.stop()    
                    await self._robot.disconnect()


    async def read_sensors(self):
            sensors = (await self._robot.get_ir_proximity()).sensors
            if sensors :
                for ir_data in sensors:
                    # Calcolo in metri: se ir_data è 0 la distanza è 0.3 m, altrimenti applichi la formula e dividi per 100
                    distanza_m = 0.3 if ir_data == 0 else (9500 / ir_data) / 100
                    
                    # Controllo della soglia massima di 0.3 metri
                    if distanza_m < 0.3: 
                        # Arrotonda a 3 cifre decimali per avere la precisione al millimetro (es. 0.125 m)
                        self._distances.append(round(distanza_m, 3))
                    else:
                        self._distances.append(0.3) 
                print(self._distances)
                return self._distances

    async def send_sensors_data(self):
            
            Send the sensor data to the Redis database.
                
            if not self._ready_publish:
                print("body entrato")
                # Wait for CoppeliaSim to initialize and provide valid sensor measurements
                sensor_data = None
                while sensor_data is None :
                    sensor_data = await self.read_sensors()
                      
                # Package and upload initial dataset to Redis hash set once available
                if sensor_data is not None:
                    arr = np.array(sensor_data, dtype=np.float32).tobytes()
                    self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)
                    print("publish_ready")
                    self._redis_client.publish("sensors_ready", "1")
                    self._ready_publish = True        
            else:        
                # Regular update cycle for sensor values
                sensor_data = self.read_seansors()
                if sensor_data is not None:
                    arr = np.array(sensor_data, dtype=np.float32).tobytes()
                    self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)


    async def get_cmd(self):
                if not self._ready_cmd:
                    # Check for initialization message on the command channel without blocking completely
                    message = self._pub_sub.get_message(timeout=0.05)
                    if message and message["type"] == "message":
                        ch = message["channel"].decode()
                        if ch == "cmd_ready":
                            self._ready_cmd = True
                else:
                            # Path parsing for automated navigation mode
                            cmd_bytes = self.redis_vector_client.redis_client.hget("cmd", "value")
                            if cmd_bytes:
                                idx = int(cmd_bytes.decode('ascii'))
                                theta = self._my_sensors[idx][1]
                                
                                if idx == 3 :
                                    await self._robot.set_wheel_speeds(10, 10)
                                else:   
                                    await self._robot.set_wheel_speeds(0, 0) 
                                    await self.robot.move(self._sections[idx])
                        # Add small sleep to avoid busy waiting and minimize high CPU load
                        
                await asyncio.sleep(0.01) """




import math
import asyncio
import redis.asyncio as aioredis  # Redis asincrono per non bloccare l'Event Loop
import numpy as np
from src.redis_vector_client import RedisVectorClient
from irobot_edu_sdk.robots import Create3

RAY_WHEEL = 0.0375
DISTANCE_WHEEL = 0.235

class PhysicalBody:
    
    def __init__(self, robot):
        self._robot = robot
        self._distances = []
        self._sections = [-65, -40, -20, 0, 20, 40, 65]
        
        # Connessione Redis Asincrona
        self._redis_client = aioredis.from_url("redis://localhost:6379")
        self._pub_sub = self._redis_client.pubsub()
        self.redis_vector_client = RedisVectorClient()
        
        # Flag di controllo
        self._ready_publish = False
        self._ready_cmd = False
        self._is_running = True

    async def init_redis(self):
        """Sottoscrizione ai canali Redis all'avvio."""
        await self._pub_sub.subscribe("cmd_ready")

    def polar(self, deg):
        return (deg * (math.pi / 180))

    async def stop(self):     
        self._is_running = False
        await self._robot.set_wheel_speeds(0, 0)    
        await self._redis_client.close()

    async def read_sensors(self):
        ir_packet = await self._robot.get_ir_proximity()
        sensors = ir_packet.sensors if ir_packet else None
        
        self._distances = []
        if sensors:
            for ir_data in sensors:
                distanza_m = 0.3 if ir_data == 0 else (9500 / ir_data) / 100
                if distanza_m < 0.3: 
                    self._distances.append(round(distanza_m, 3))
                else:
                    self._distances.append(0.3) 
            return self._distances
        return None

    async def send_sensors_data(self):
        """Task Daemon 1: Ciclo continuo di lettura e invio sensori"""
        while self._is_running:
            if not self._ready_publish:
                print("[PhysicalBody] Inizializzazione sensori...")
                sensor_data = None
                while sensor_data is None and self._is_running:
                    sensor_data = await self.read_sensors()
                    await asyncio.sleep(0.01)
                      
                if sensor_data is not None:
                    arr = np.array(sensor_data, dtype=np.float32).tobytes()
                    self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)
                    print("[PhysicalBody] Dati sensori pronti. Pubblico 'sensors_ready'.")
                    await self._redis_client.publish("sensors_ready", "1")
                    self._ready_publish = True        
            else:        
                sensor_data = await self.read_sensors()
                if sensor_data is not None:
                    arr = np.array(sensor_data, dtype=np.float32).tobytes()
                    self.redis_vector_client.redis_client.hset('sensors_data', 'data', arr)

            await asyncio.sleep(0.02)  # Frequenza 50Hz

    async def get_cmd(self):
        """Task Daemon 2: Ciclo continuo di ascolto ed esecuzione comandi"""
        while self._is_running:
            if not self._ready_cmd:
                message = await self._pub_sub.get_message(ignore_subscribe_messages=True, timeout=0.01)
                if message and message["type"] == "message":
                    ch = message["channel"].decode()
                    if ch == "cmd_ready":
                        self._ready_cmd = True
                        print("[PhysicalBody] Canale 'cmd_ready' agganciato.")
            else:
                cmd_bytes = self.redis_vector_client.redis_client.hget("cmd", "value")
                if cmd_bytes:
                    idx = int(cmd_bytes.decode('ascii'))
                    theta = self.polar(self._sections[idx])
                    if idx == 3:
                        # Se l'indice è 3 (angolo 0°), il robot prosegue diritto in avanti
                        await self._robot.set_wheel_speeds(15, 15)
                        print("avantiiii")
                    else:   
                        # Altrimenti ruota dell'angolo corrispondente alla sezione selezionata
                        await self._robot.set_wheel_speeds(0, 0) 
                        print("girooooo")
                        await self.move(theta,0.8,0)
                        
            await asyncio.sleep(0.01)  # Frequenza 100Hz


    async def move(self, dtheta, T=0.5, v=0.5): 
            # Calculate angular velocity required to achieve rotation within time horizon T
            omega = dtheta / T
            
            # Apply standard differential inverse kinematics equations
            right = ((v + (DISTANCE_WHEEL / 2) * omega) / RAY_WHEEL)
            left = ((v - (DISTANCE_WHEEL / 2) * omega) / RAY_WHEEL) 
            
            print(f"cmd={dtheta}, theta={dtheta:.3f}, L/R={left:.1f}/{right:.1f}")
            await self._robot.set_wheel_speeds(right * 10, left * 10)        